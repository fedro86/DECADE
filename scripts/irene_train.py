"""Train IRENE on a DECADE store, with checkpoints that resume exactly (T1, #37).

IRENE's model and its settings come from IRENE's own code, unchanged (`convgru_ensemble.train.experiment()`, FBK,
IT4LIA-FBK-Seminar `module2-irene-nowcasting` at commit 676ffe7); the data come from a DECADE store through
`opera_ds.irene_torch.StoreDataModule` (`docs/method.md`, *Training store (D4)* and *Feeding IRENE (T1)*). IRENE's
own `train()` resumes only the weights; here `Trainer.fit(ckpt_path=...)` restores weights, optimiser, learning-rate
schedule, step and epoch, the position in the data and the random generators.

Runs with the Python of the IRENE environment, with DECADE on PYTHONPATH (`docs/usage.md`, *Training IRENE on a
DECADE store*):

  PYTHONPATH=<DECADE> <IRENE>/.venv/Scripts/python.exe scripts/irene_train.py --store STORE.zarr --out runs/A \\
      --max-steps 400000 --max-time 00:23:30:00

The same command run again resumes from <out>/checkpoints/last.ckpt (`--resume auto`, the default), so a run
longer than one job is a chain of identical jobs. `--max-time` stops a job that long after its own start (not
counting the jobs before it), after a whole optimiser step and one more validation, and writes `last.ckpt`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--store", required=True, help="the Zarr archive; the splits are <store stem>_train/val.csv")
    p.add_argument("--train-csv")
    p.add_argument("--val-csv")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--batch-size", type=int, default=16, help="IRENE default 16 (the paper: 32)")
    p.add_argument("--num-workers", type=int, default=8)
    p.add_argument("--ensemble-size", type=int, default=2, help="members in training (IRENE default 2; paper 10)")
    p.add_argument("--loss-class", default="crps", help="key of IRENE's PIXEL_LOSSES: crps, afcrps, mse, mae")
    p.add_argument("--precision", default="32-true")
    p.add_argument("--accumulate", type=int, default=1)
    p.add_argument("--lr", type=float, default=1e-4, help="IRENE 1e-4")
    p.add_argument("--max-steps", type=int, default=-1)
    p.add_argument("--max-time", default=None,
                   help="DD:HH:MM:SS from the start of this job, e.g. 00:23:30:00 for 24-hour jobs; when it is up, "
                        "one more validation runs before the job stops")
    p.add_argument("--val-every", type=int, default=2000, help="training batches between validations")
    p.add_argument("--val-batch-size", type=int, default=None,
                   help="validation batch (IRENE validates on 10 members); default --batch-size")
    p.add_argument("--val-stride", type=int, default=1, help="validate on every n-th cube of the validation split")
    p.add_argument("--save-every", type=int, default=1000, help="training steps between checkpoints")
    p.add_argument("--resume", default="auto", help="auto (last.ckpt if any), none, or a checkpoint path")
    p.add_argument("--accelerator", default="auto")
    a = p.parse_args()

    import fiddle as fdl
    import pytorch_lightning as pl
    import torch
    from pytorch_lightning.callbacks import EarlyStopping, LearningRateMonitor, ModelCheckpoint
    from pytorch_lightning.loggers import TensorBoardLogger

    from convgru_ensemble import train as irene_train
    from opera_ds.irene_torch import JobTimeLimit, RandomState, StoreDataModule, TrackPosition, parse_duration

    stem = os.path.splitext(a.store.rstrip("/\\"))[0]
    train_csv, val_csv = a.train_csv or stem + "_train.csv", a.val_csv or stem + "_val.csv"
    a.out.mkdir(parents=True, exist_ok=True)
    ckpt_dir = a.out / "checkpoints"
    resume = None
    if a.resume == "auto":
        resume = str(ckpt_dir / "last.ckpt") if (ckpt_dir / "last.ckpt").exists() else None
    elif a.resume != "none":
        resume = a.resume
    if resume is None:
        pl.seed_everything(a.seed, workers=False)

    cfg = irene_train.experiment()                       # IRENE's model settings, unchanged unless set here
    cfg.model.ensemble_size = a.ensemble_size
    cfg.model.loss_class = a.loss_class
    cfg.model.optimizer_params = {"lr": a.lr, "fused": torch.cuda.is_available()}
    model = fdl.build(cfg.model)

    windows = sys.platform == "win32"
    dm = StoreDataModule(a.store, train_csv, val_csv, steps=cfg.datamodule.steps, batch_size=a.batch_size,
                         num_workers=a.num_workers, seed=a.seed, pin_memory=torch.cuda.is_available(),
                         multiprocessing_context="spawn" if windows else "fork",
                         persistent_workers=a.num_workers > 0, val_batch_size=a.val_batch_size,
                         val_stride=a.val_stride)

    callbacks = [
        TrackPosition(), RandomState(), JobTimeLimit(parse_duration(a.max_time), ckpt_dir / "last.ckpt"),
        ModelCheckpoint(dirpath=ckpt_dir, filename="step{step:08d}", every_n_train_steps=a.save_every,
                        save_top_k=2, monitor="step", mode="max", save_last=True, auto_insert_metric_name=False),
        ModelCheckpoint(dirpath=ckpt_dir, filename="best-val-step{step:08d}-loss{val_loss:.4f}", monitor="val_loss",
                        mode="min", save_top_k=1, auto_insert_metric_name=False),
        EarlyStopping(monitor="val_loss", patience=100, mode="min"),     # as IRENE, counted in validations
        LearningRateMonitor(logging_interval="step"),
    ]
    trainer = pl.Trainer(accelerator=a.accelerator, max_steps=a.max_steps, max_epochs=-1,  # time: JobTimeLimit
                         precision=a.precision, accumulate_grad_batches=a.accumulate, callbacks=callbacks,
                         logger=TensorBoardLogger(save_dir=str(a.out / "logs"), name="", version="run"),
                         val_check_interval=a.val_every, check_val_every_n_epoch=None, log_every_n_steps=50)
    (a.out / "run.json").write_text(json.dumps({**{k: str(v) for k, v in vars(a).items()}, "resume": resume,
                                                "train_csv": train_csv, "val_csv": val_csv}, indent=1))
    print(f"store {a.store}; train {train_csv}; val {val_csv}; resume {resume}", flush=True)
    trainer.fit(model, datamodule=dm, ckpt_path=resume, weights_only=False)


if __name__ == "__main__":
    main()
