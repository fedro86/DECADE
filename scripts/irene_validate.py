"""Validate IRENE checkpoints, and means of the weights of the latest ones, on the validation split (T1).

Picks the model that goes to the comparisons as the IRENE paper does (Camilletti and Franch 2026, section 4.4: the
checkpoint with the lowest validation loss), among single checkpoints and means of the weights of the latest k
(LAWA, Kaddour 2022, section 2, tested with k up to 16; averaging a run at a constant rate, Izmailov et al. 2018,
section 4.4). Every model is validated as the training run validates: IRENE's own validation step (10 members),
the same fixed subset of the validation split (`--val-stride`, 10 as run A) and the same random draws (the seed
is set before each validation), with the precision of the run (`run.json` next to the checkpoint folder) and
IRENE's own number of frames, as `irene_train.py` sets them, so the losses differ only by the weights. IRENE has no normalisation layers, so
a mean of weights needs no statistics recomputed. Only the validation split is read; the test split and the D3
events are not.

Runs with the Python of the IRENE environment, with DECADE on PYTHONPATH:

  PYTHONPATH=<DECADE> <IRENE>/.venv/Scripts/python.exe scripts/irene_validate.py --store STORE.zarr \\
      --checkpoints runs/A/archive --every 11 --also runs/A/checkpoints/last.ckpt --average 2,4,8,16 \\
      --out runs/A/validation.csv

(`--every 11`: about every 5 h with a checkpoint every 250 steps of about 27 min.) Writes one row per model
(name, last step, number of checkpoints averaged, validation loss, seconds) as it goes; `--save-best FILE`
writes the model with the lowest loss as a checkpoint for the comparisons (`nowcast_refs.py irene --checkpoint`).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import re
import sys
import time

MAX_K = 16          # the largest k of Kaddour (2022)


def step_of(path: str) -> int:
    """The step in a checkpoint's name (`step00012500.ckpt`, `best-val-step00012500-...`), -1 if none."""
    m = re.search(r"step(\d+)", os.path.basename(path))
    return int(m.group(1)) if m else -1


def version_of(path: str) -> int:
    """The version Lightning appends when a checkpoint's name already exists (`step00007750-v1.ckpt`), 0 if none."""
    m = re.search(r"-v(\d+)\.ckpt$", os.path.basename(path))
    return int(m.group(1)) if m else 0


def one_per_step(ckpts: list[str]) -> tuple[list[str], list[str]]:
    """(kept, dropped): one periodic checkpoint per step. When a step has several files, Lightning wrote the
    later ones with `-v1`, `-v2`, ... because the name existed, as after a resume that trains that step again;
    the highest version is the one the run went on from, so it is kept."""
    by_step: dict[int, list[str]] = {}
    for c in ckpts:
        by_step.setdefault(step_of(c), []).append(c)
    kept, dropped = [], []
    for step in sorted(by_step):
        files = sorted(by_step[step], key=version_of)
        kept.append(files[-1])
        dropped += files[:-1]
    return kept, dropped


def candidates(ckpts: list[str], every: int = 1, also: list[str] = (), average: list[int] = (),
               average_at: list[int] = ()) -> list[tuple[str, int, list[str]]]:
    """(name, last step, checkpoints) of the models to validate: every `every`-th of the periodic checkpoints
    `ckpts`, counted back from the last; the files `also`; and for each k of `average`, the mean of the k
    periodic checkpoints that end at the last one and at each step of `average_at`. `ckpts` has one file per step
    (`one_per_step`)."""
    if every < 1:
        raise ValueError(f"--every {every}: must be 1 or more")
    ckpts = sorted(ckpts, key=step_of)
    if len({step_of(c) for c in ckpts}) < len(ckpts):
        raise ValueError("two periodic checkpoints share a step: keep one per step (one_per_step)")
    by_step = {step_of(c): c for c in ckpts}
    out = [(os.path.basename(c), step_of(c), [c]) for c in ckpts[::-1][::every][::-1]]
    out += [(os.path.basename(c), step_of(c), [c]) for c in also]
    for end in [step_of(ckpts[-1])] + list(average_at):
        if end not in by_step:
            raise ValueError(f"no periodic checkpoint at step {end}")
        upto = [c for c in ckpts if step_of(c) <= end]
        for k in average:
            if not 2 <= k <= MAX_K:
                raise ValueError(f"k = {k}: means of 2 to {MAX_K} checkpoints (Kaddour 2022)")
            if k <= len(upto):
                out.append((f"mean of {k} to step {end}", end, upto[-k:]))
    return out


def mean_state(paths: list[str]) -> dict:
    """The mean of the weights stored in the checkpoints `paths`, in float64 then back to each tensor's type;
    tensors that are not floating point are taken from the last checkpoint."""
    import torch

    total, last = None, None
    for path in paths:
        last = torch.load(path, map_location="cpu", weights_only=False)["state_dict"]
        if total is None:
            total = {k: v.double() for k, v in last.items() if v.is_floating_point()}
        else:
            for k in total:
                total[k] += last[k].double()
    return {k: (total[k] / len(paths)).to(v.dtype) if k in total else v for k, v in last.items()}


def write_checkpoint(paths: list[str], out: str) -> None:
    """A checkpoint with the mean of the weights of `paths`, for the comparisons (`RadarLightningModel.
    from_checkpoint`): the last one's file with its weights replaced, without the optimiser state, so that it
    cannot be resumed as if it were a step of the run."""
    import torch

    ckpt = torch.load(paths[-1], map_location="cpu", weights_only=False)
    ckpt["state_dict"] = mean_state(paths)
    ckpt["averaged_from"] = [os.path.basename(p) for p in paths]
    for key in ("optimizer_states", "lr_schedulers"):
        ckpt.pop(key, None)
    torch.save(ckpt, out)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--store", required=True, help="the Zarr archive; the split is <store stem>_val.csv")
    p.add_argument("--val-csv")
    p.add_argument("--checkpoints", required=True, help="folder of periodic step*.ckpt checkpoints")
    p.add_argument("--every", type=int, default=1, help="validate every n-th checkpoint, counted back from the last")
    p.add_argument("--also", default="", help="more checkpoint files to validate, comma-separated")
    p.add_argument("--average", default="", help=f"k values (2 to {MAX_K}), comma-separated: means of the latest k")
    p.add_argument("--average-at", default="", help="more last steps for the means, comma-separated")
    p.add_argument("--val-batch-size", type=int, default=8)
    p.add_argument("--val-stride", type=int, default=10)
    p.add_argument("--num-workers", type=int, default=8)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--accelerator", default="auto")
    p.add_argument("--run", help="the run's run.json (default: next to the checkpoint folder) for its precision")
    p.add_argument("--precision", help="overrides the precision of run.json (default 32-true without run.json)")
    p.add_argument("--out", required=True, help="CSV file (rows are appended)")
    p.add_argument("--save-best", help="write the model with the lowest validation loss here as a checkpoint")
    a = p.parse_args()

    ckpts, dropped = one_per_step(glob.glob(os.path.join(a.checkpoints, "step*.ckpt")))
    if not ckpts:
        sys.exit(f"no step*.ckpt in {a.checkpoints}")
    for c in dropped:
        print(f"{os.path.basename(c)}: same step as a later file, left out", flush=True)
    run_json = a.run or os.path.join(os.path.dirname(os.path.abspath(a.checkpoints.rstrip("/\\"))), "run.json")
    run = json.load(open(run_json)) if os.path.exists(run_json) else {}
    precision = a.precision or run.get("precision", "32-true")
    ints = lambda text: [int(v) for v in text.split(",") if v]          # noqa: E731
    try:
        models = candidates(ckpts, a.every, [c for c in a.also.split(",") if c], ints(a.average),
                            ints(a.average_at))
    except ValueError as e:
        sys.exit(str(e))

    import pytorch_lightning as pl
    import torch

    from convgru_ensemble import train as irene_train
    from convgru_ensemble.lightning_model import RadarLightningModel
    from opera_ds.irene_torch import StoreDataModule

    stem = os.path.splitext(a.store.rstrip("/\\"))[0]
    val_csv = a.val_csv or stem + "_val.csv"
    model = RadarLightningModel.from_checkpoint(models[-1][2][-1], device="cpu")   # settings of the run
    steps = irene_train.experiment().datamodule.steps              # the frames irene_train.py trains with
    dm = StoreDataModule(a.store, val_csv, val_csv, steps=steps, batch_size=a.val_batch_size,
                         num_workers=a.num_workers, seed=a.seed, pin_memory=torch.cuda.is_available(),
                         multiprocessing_context="spawn" if sys.platform == "win32" else "fork",
                         persistent_workers=a.num_workers > 0, val_batch_size=a.val_batch_size,
                         val_stride=a.val_stride)
    trainer = pl.Trainer(accelerator=a.accelerator, precision=precision, logger=False, enable_checkpointing=False,
                         enable_model_summary=False, enable_progress_bar=False)
    print(f"store {a.store}; val {val_csv} every {a.val_stride}; {steps} frames; precision {precision}"
          f" ({run_json if run else 'no run.json'}); {len(models)} models", flush=True)

    new, results = not os.path.exists(a.out), []
    with open(a.out, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["model", "last_step", "checkpoints", "val_loss", "seconds"])
        for name, step, paths in models:
            t = time.time()
            model.load_state_dict(mean_state(paths))
            pl.seed_everything(a.seed, verbose=False)
            loss = trainer.validate(model, datamodule=dm, verbose=False)[0]["val_loss"]
            if step < 0:                                            # a file without the step in its name
                step = int(torch.load(paths[-1], map_location="cpu", weights_only=False, mmap=True)
                           .get("global_step", -1))
            w.writerow([name, step, len(paths), f"{loss:.6f}", f"{time.time() - t:.0f}"])
            f.flush()
            print(f"{name}: val_loss {loss:.6f} ({time.time() - t:.0f} s)", flush=True)
            results.append((loss, name, paths))
    if a.save_best:
        finite = [r for r in results if math.isfinite(r[0])]
        if not finite:
            sys.exit("no finite validation loss: nothing written")
        loss, name, paths = min(finite, key=lambda r: r[0])
        write_checkpoint(paths, a.save_best)
        print(f"best: {name}, val_loss {loss:.6f}, written to {a.save_best}", flush=True)


if __name__ == "__main__":
    main()
