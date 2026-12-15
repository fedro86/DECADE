"""Resume, time limit and workers of the IRENE data module (T1, #37). Needs torch and pytorch_lightning, so it runs in IRENE's
environment (`docs/usage.md`, *Training IRENE on a DECADE store*) and is skipped in DECADE's:

  PYTHONPATH=. <IRENE>/.venv/bin/python -m pytest tests/test_irene_torch.py
"""
from __future__ import annotations

import datetime as dt
import sys

import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")
pl = pytest.importorskip("pytorch_lightning")

from pytorch_lightning.callbacks import ModelCheckpoint  # noqa: E402

from opera_ds import archive  # noqa: E402
from opera_ds.irene_torch import JobTimeLimit, RandomState, StoreDataModule, TrackPosition  # noqa: E402
from opera_ds.odim_io import Frame  # noqa: E402

START = dt.datetime(2025, 7, 1)
SHAPE, SIZE = (40, 40), 32
BATCH, N_TRAIN = 4, 40                   # 10 batches per epoch


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    d = tmp_path_factory.mktemp("store")
    path = str(d / "s.zarr")
    archive.create_archive(path, START, 1, SHAPE, {})
    rng = np.random.default_rng(0)
    frames = {str(k): Frame(time=START + dt.timedelta(minutes=5 * k),
                            values=rng.integers(-20, 140, SHAPE).astype(np.float32) / 2,
                            coverage=np.ones(SHAPE, bool), undetect=rng.random(SHAPE) < 0.3)
              for k in range(archive.PER_DAY)}
    archive.write_day(path, START.date(), list(frames), reader=lambda p, q: frames[p])
    c = pd.DataFrame({"t": rng.integers(0, 260, N_TRAIN + 8), "x": rng.integers(0, 9, N_TRAIN + 8),
                      "y": rng.integers(0, 9, N_TRAIN + 8)})
    c.iloc[:N_TRAIN].to_csv(d / "train.csv", index=False)
    c.iloc[N_TRAIN:].to_csv(d / "val.csv", index=False)
    return path, str(d / "train.csv"), str(d / "val.csv")


class Tiny(pl.LightningModule):
    """A one-weight model that records what it trains on: the fingerprint of every sample, in order, and the noise
    it draws from torch, as IRENE draws the noise of its ensemble members."""

    def __init__(self, draw_in_validation=False):
        super().__init__()
        self.w = torch.nn.Parameter(torch.zeros(1))
        self.seen, self.noise = [], []
        self.draw_in_validation, self.validations = draw_in_validation, 0

    def training_step(self, batch, batch_idx):
        x = batch["data"]
        self.seen += [round(float(v), 4) for v in x.flatten(1).double().sum(1) + 0.001 * x[:, 0, 0, 0, :].double().sum(1)]
        z = torch.rand(1)
        self.noise.append(round(float(z), 6))
        return ((x.mean() + z - self.w) ** 2).sum()

    def validation_step(self, batch, batch_idx):
        if self.draw_in_validation:                                # as IRENE, which validates on ensemble members
            torch.rand(1)
        self.log("val_loss", batch["data"].mean())

    def on_validation_end(self):
        self.validations += 1

    def configure_optimizers(self):
        return torch.optim.Adam(self.parameters(), lr=0.1)


# as in scripts/irene_train.py: Windows has only "spawn"
START_METHOD = "spawn" if sys.platform == "win32" else "fork"


def run(store, tmp, steps, ckpt=None, workers=0, save_every=None, limit=None, accumulate=1, draw=False):
    """`limit`: a JobTimeLimit with a clock that moves one second at every look, so that stops are exact, next to
    a ModelCheckpoint(save_last=True) whose periodic checkpoints never come, as in scripts/irene_train.py."""
    path, tr, va = store
    dm = StoreDataModule(path, tr, va, steps=18, batch_size=BATCH, num_workers=workers, seed=5, pin_memory=False,
                         multiprocessing_context=START_METHOD if workers else None, size=SIZE)
    pl.seed_everything(0, verbose=False)
    model = Tiny(draw_in_validation=draw)
    cbs = [TrackPosition(), RandomState()]
    if limit is not None:
        ticks = iter(range(10**6))
        cbs += [JobTimeLimit(limit, str(tmp / "last.ckpt"), clock=lambda: next(ticks)),
                ModelCheckpoint(dirpath=tmp, every_n_train_steps=1000, save_top_k=1, save_last=True)]
    if save_every:
        cbs.append(ModelCheckpoint(dirpath=tmp, filename="step{step}", every_n_train_steps=save_every,
                                   save_top_k=-1, save_last=False, auto_insert_metric_name=False))
    trainer = pl.Trainer(accelerator="cpu", max_steps=steps, max_epochs=-1, logger=False, callbacks=cbs,
                         enable_checkpointing=bool(save_every or limit), enable_progress_bar=False,
                         num_sanity_val_steps=0,
                         enable_model_summary=False, accumulate_grad_batches=accumulate)
    trainer.fit(model, datamodule=dm, ckpt_path=ckpt)
    return model


def test_resumed_training_equals_a_continuous_one(store, tmp_path):
    full = run(store, tmp_path / "a", 25)
    first = run(store, tmp_path / "b", 13, save_every=13)          # stops in the middle of the second epoch
    second = run(store, tmp_path / "c", 25, ckpt=str(tmp_path / "b" / "step13.ckpt"))
    assert len(full.seen) == 25 * BATCH
    assert first.seen + second.seen == full.seen                   # the same samples, in the same order
    assert first.noise + second.noise == full.noise                # the same random draws of the model
    assert torch.equal(second.w.detach(), full.w.detach())         # and the same weights


def test_a_job_stopped_by_its_time_limit_resumes_as_a_continuous_one(store, tmp_path):
    # 2 batches per step, 10 batches per epoch; the clock reads 0 at the start, then 1, 2, ... at every whole step,
    # so a limit of 7 stops the first job after step 7, in the middle of the second epoch and of no periodic
    # checkpoint. Validation draws random numbers, as IRENE's does, and Lightning validates once more at the stop.
    full = run(store, tmp_path / "a", 12, accumulate=2, draw=True)
    first = run(store, tmp_path / "b", 12, limit=7, accumulate=2, draw=True)
    second = run(store, tmp_path / "c", 12, ckpt=str(tmp_path / "b" / "last.ckpt"), limit=7, accumulate=2, draw=True)
    assert len(first.seen) == 7 * 2 * BATCH                          # stopped after a whole step, at the limit
    stop = torch.load(tmp_path / "b" / "last.ckpt", weights_only=False)
    assert stop["global_step"] == 7 and stop["StoreDataModule"] == {"epoch": 1, "used": 16}
    assert first.validations == 2                                   # end of epoch 1, and at the stop
    assert len(second.seen) == 5 * 2 * BATCH                        # the limit counts from the start of each job
    assert first.seen + second.seen == full.seen
    assert first.noise + second.noise == full.noise
    assert torch.equal(second.w.detach(), full.w.detach())
    end = torch.load(tmp_path / "c" / "last.ckpt", weights_only=False)     # a job ending on max_steps
    assert end["global_step"] == 12 and end["StoreDataModule"] == {"epoch": 2, "used": 16}


def test_workers_draw_different_samples_and_the_same_as_one_process(store, tmp_path):
    one = run(store, tmp_path / "a", 20)
    two = run(store, tmp_path / "b", 20, workers=2)
    assert two.seen == one.seen                                    # samples fixed by (seed, epoch, index)
    first_epoch = one.seen[:N_TRAIN]
    assert len(set(first_epoch)) == N_TRAIN                        # no two samples alike within an epoch
    assert one.seen[:N_TRAIN] != one.seen[N_TRAIN:2 * N_TRAIN]     # and a new epoch draws anew


def test_validation_subset_and_batch(store):
    path, tr, va = store
    full = StoreDataModule(path, tr, va, steps=18, batch_size=BATCH, num_workers=0, pin_memory=False, size=SIZE)
    sub = StoreDataModule(path, tr, va, steps=18, batch_size=BATCH, num_workers=0, pin_memory=False, size=SIZE,
                          val_batch_size=3, val_stride=3)
    full.setup(), sub.setup()
    assert len(full.val_dataset) == 8 and len(sub.val_dataset) == 3              # cubes 0, 3 and 6 of the split
    assert [len(b["data"]) for b in sub.val_dataloader()] == [3]
    assert [len(b["data"]) for b in full.val_dataloader()] == [BATCH, BATCH]
    assert (sub.val_dataset.source.corners == full.val_dataset.source.corners[::3]).all()
    first = next(iter(sub.val_dataloader()))["data"]
    assert torch.equal(first, next(iter(sub.val_dataloader()))["data"])          # fixed from one validation to the next
    assert torch.equal(first[0], next(iter(full.val_dataloader()))["data"][0])   # cube 0 as in the whole split
    assert [len(b["data"]) for b in sub.train_dataloader()][0] == BATCH         # training batch as before
