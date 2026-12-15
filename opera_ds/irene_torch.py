"""DataModule that feeds IRENE from a DECADE store, with exact resume (T1, #37). Needs torch and pytorch_lightning,
so it runs in IRENE's environment, not in DECADE's (`docs/usage.md`, *Training IRENE on a DECADE store*).

- `CubeDataset` returns IRENE's batch items ({"data": (steps, 1, H, W), "mask": (1, 1, H, W)}) for the keys
  (index, epoch) that `ResumableSampler` yields, so every random choice is fixed by (seed, epoch, index)
  (`opera_ds.irene_data`) and does not depend on the worker that loads it.
- `ResumableSampler` gives the training order of each epoch (`irene_data.epoch_order`) and can start an epoch
  after the samples already used.
- `StoreDataModule` holds (epoch, samples used in it) in its state, which Lightning saves in every checkpoint and
  gives back on resume; `TrackPosition` keeps that position up to date after every training batch.
- `JobTimeLimit` stops a job after a given time from its own start, only after a whole optimiser step, and writes
  `last.ckpt` when the job ends.
"""
from __future__ import annotations

import time

import numpy as np
import pytorch_lightning as pl
import torch
from torch.utils.data import DataLoader, Dataset, Sampler

from .irene_data import CubeSource, epoch_order, read_corners


class CubeDataset(Dataset):
    def __init__(self, source: CubeSource):
        self.source = source

    def __len__(self) -> int:
        return len(self.source)

    def __getitem__(self, key):
        index, epoch = key if isinstance(key, tuple) else (key, 0)
        data, mask, _ = self.source.sample(int(index), int(epoch))
        return {"data": torch.from_numpy(data), "mask": torch.from_numpy(mask)}


class ResumableSampler(Sampler):
    """Training order of an epoch, as (index, epoch) keys; `skip` samples of epoch `skip_epoch` are left out once."""

    def __init__(self, n: int, seed: int, shuffle: bool = True):
        self.n, self.seed, self.shuffle = n, seed, shuffle
        self.epoch, self.skip_epoch, self.skip = 0, None, 0

    def set_epoch(self, epoch: int) -> None:          # called by Lightning at the start of every epoch
        self.epoch = epoch

    def resume_at(self, epoch: int, used: int) -> None:
        self.epoch, self.skip_epoch, self.skip = epoch, epoch, used

    def _order(self) -> np.ndarray:
        order = epoch_order(self.n, self.seed, self.epoch) if self.shuffle else np.arange(self.n)
        if self.skip_epoch == self.epoch and self.skip:
            order = order[self.skip:]
        return order

    def __iter__(self):
        order = self._order()
        self.skip_epoch, self.skip = None, 0          # only the first pass after a resume is shortened
        return iter([(int(i), self.epoch) for i in order])

    def __len__(self) -> int:
        # The whole epoch, also when resuming in its middle: Lightning restores the batches already done and stops
        # the epoch after len - done, so the shortened order of `__iter__` ends exactly there (tested).
        return self.n


class StoreDataModule(pl.LightningDataModule):
    """Training and validation from a DECADE store and its split files (the test is the D3 block, scored apart)."""

    def __init__(self, store: str, train_csv: str, val_csv: str, steps: int = 18, batch_size: int = 16,
                 num_workers: int = 4, seed: int = 0, pin_memory: bool = True, multiprocessing_context=None,
                 persistent_workers: bool = False, cube_t: int = 24, size: int = 256, val_batch_size: int | None = None,
                 val_stride: int = 1):
        """`val_batch_size` (default `batch_size`): IRENE validates on 10 members, which need more memory per sample
        than training on 2. `val_stride`: validate on every n-th cube of the validation split, a fixed subset spread
        over the whole split."""
        super().__init__()
        self.store, self.train_csv, self.val_csv = store, train_csv, val_csv
        self.steps, self.batch_size, self.num_workers, self.seed = steps, batch_size, num_workers, seed
        self.val_batch_size, self.val_stride = val_batch_size or batch_size, val_stride
        self.pin_memory, self.multiprocessing_context = pin_memory, multiprocessing_context
        self.persistent_workers = persistent_workers and num_workers > 0
        self.cube_t, self.size = cube_t, size
        self.position = {"epoch": 0, "used": 0}       # samples of the current epoch already trained on
        self._resume = None

    def setup(self, stage=None):
        kw = dict(steps=self.steps, cube_t=self.cube_t, size=self.size, seed=self.seed)
        self.train_dataset = CubeDataset(CubeSource(self.store, read_corners(self.train_csv), augment=True, **kw))
        val = read_corners(self.val_csv)[::self.val_stride]
        self.val_dataset = CubeDataset(CubeSource(self.store, val, augment=False, **kw))

    def _loader(self, ds, sampler, batch_size):
        return DataLoader(ds, batch_size=batch_size, sampler=sampler, num_workers=self.num_workers,
                          pin_memory=self.pin_memory, persistent_workers=self.persistent_workers,
                          multiprocessing_context=self.multiprocessing_context if self.num_workers else None)

    def train_dataloader(self):
        self.train_sampler = ResumableSampler(len(self.train_dataset), self.seed, shuffle=True)
        if self._resume is not None:
            self.train_sampler.resume_at(self._resume["epoch"], self._resume["used"])
            self._resume = None
        return self._loader(self.train_dataset, self.train_sampler, self.batch_size)

    def val_dataloader(self):
        return self._loader(self.val_dataset, ResumableSampler(len(self.val_dataset), self.seed, shuffle=False),
                            self.val_batch_size)

    def state_dict(self):
        return dict(self.position)

    def load_state_dict(self, state):
        self.position = dict(state)
        self._resume = dict(state)


class RandomState(pl.Callback):
    """Saves the random generators of the main process (torch, CUDA, numpy, Python) in every checkpoint and puts
    them back on resume. Lightning saves neither, and IRENE draws its ensemble noise from torch at every step, so
    without them a resumed run would draw other noise than a continuous one."""

    # Only tensors and plain Python values, so that the checkpoint loads with torch.load(weights_only=True).

    def state_dict(self):
        import random
        name, keys, pos, has_gauss, gauss = np.random.get_state()
        s = {"torch": torch.get_rng_state(), "numpy": [name, keys.tolist(), int(pos), int(has_gauss), float(gauss)],
             "python": random.getstate()}
        if torch.cuda.is_available():
            s["cuda"] = torch.cuda.get_rng_state_all()
        return s

    def load_state_dict(self, state):
        # Applied at the first training batch, not now: creating the DataLoader iterators draws from torch
        # (their base seed), which the continuous run did before the checkpoint was written (tested).
        self._pending = state

    def on_train_batch_start(self, trainer, pl_module, batch, batch_idx):
        state = getattr(self, "_pending", None)
        if state is None:
            return
        import random
        torch.set_rng_state(state["torch"])
        name, keys, pos, has_gauss, gauss = state["numpy"]
        np.random.set_state((name, np.array(keys, dtype=np.uint32), pos, has_gauss, gauss))
        random.setstate(state["python"])
        if "cuda" in state and torch.cuda.is_available():
            torch.cuda.set_rng_state_all(state["cuda"])
        self._pending = None


class TrackPosition(pl.Callback):
    """Keeps the data module's position (epoch, samples used) up to date, so that a checkpoint written after a
    training batch resumes with the next sample."""

    def on_train_epoch_start(self, trainer, pl_module):
        dm = trainer.datamodule
        if dm.position["epoch"] != trainer.current_epoch:
            dm.position = {"epoch": trainer.current_epoch, "used": 0}

    def on_train_batch_end(self, trainer, pl_module, outputs, batch, batch_idx):
        dm = trainer.datamodule
        dm.position = {"epoch": trainer.current_epoch, "used": dm.position["used"] + len(batch["data"])}


class JobTimeLimit(pl.Callback):
    """Stops a job `seconds` after its own start, after a whole optimiser step, and writes `last_path` there; also
    at the last step when the job ends on `max_steps`. Put it after `TrackPosition` in the callbacks.

    Lightning's `max_time` does not fit a chain of jobs (all checked with Lightning 2.6): it stores the time used in
    the checkpoint, so a resumed job counts the time of the jobs before it and stops at once; it can stop in the
    middle of an accumulation of gradients; and `ModelCheckpoint(save_last=True)` does not write `last.ckpt` again
    when the job stops, so the steps since the last periodic checkpoint are lost. A checkpoint written when
    training ends (`on_train_end`) does not help either: by then Lightning has marked the epoch as finished, and a
    resume would skip the rest of it. So the checkpoint is written at the step where the job stops, as a periodic
    one, and the checkpoint callbacks are told that `last.ckpt` is written, so that they do not write it again at
    the end of training. As with any stop, Lightning then runs one more validation before the job ends."""

    def __init__(self, seconds: float | None, last_path: str, clock=time.monotonic):
        self.seconds, self.last_path, self.clock = seconds, str(last_path), clock

    def on_train_start(self, trainer, pl_module):
        self.start = self.clock()

    def on_train_batch_end(self, trainer, pl_module, outputs, batch, batch_idx):
        if trainer.fit_loop.epoch_loop.batch_progress.current.ready % trainer.accumulate_grad_batches:
            return                                                  # in the middle of an accumulation
        last_step = 0 < trainer.max_steps <= trainer.global_step
        out_of_time = self.seconds is not None and self.clock() - self.start >= self.seconds
        if not (last_step or out_of_time):
            return
        trainer.should_stop = True
        trainer.save_checkpoint(self.last_path)
        print(f"job ends at step {trainer.global_step} ({'time limit' if out_of_time else 'max_steps'}); "
              f"{self.last_path} written", flush=True)
        for cb in trainer.checkpoint_callbacks:
            if getattr(cb, "save_last", False):
                cb._last_checkpoint_saved = self.last_path          # Lightning's own record of last.ckpt


def parse_duration(text: str | None) -> float | None:
    """'DD:HH:MM:SS' (as Lightning's `max_time`) in seconds; None stays None."""
    if not text:
        return None
    d, h, m, s = (int(v) for v in text.split(":"))
    return ((d * 24 + h) * 60 + m) * 60 + s
