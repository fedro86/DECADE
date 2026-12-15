"""Nowcasts of STEPS and IRENE on the test events, and their CRPS per lead time (V1, #43).

The setting is in `opera_ds.nowcast` (IRENE's paper, Camilletti et al. 2026, and #43). Four steps, each resumable
(a forecast already saved is skipped):

  # 0. the store of the test months, as the training store (D4), with the fixed clutter filled
  uv run python scripts/cirrus_store.py build --out data/stores/cirrus_d3.zarr --start 2026-05-01 --end 2026-09-30
  # 1. the start times of the events (every 15 min, all 18 frames present)
  uv run python scripts/nowcast_refs.py starts --store data/stores/cirrus_d3.zarr --events configs/test_events.csv \\
      --out results/v1
  # 2. STEPS, 10 members, on the processor (pysteps: `uv sync --extra pysteps`)
  uv run python scripts/nowcast_refs.py steps --store data/stores/cirrus_d3.zarr --out results/v1 --processes 6
  # 3. IRENE from a checkpoint, 10 members, on the GPU, with the Python of IRENE's environment
  PYTHONPATH=. <IRENE>/.venv/Scripts/python.exe scripts/nowcast_refs.py irene --store data/stores/cirrus_d3.zarr \\
      --out results/v1 --checkpoint runs/A/checkpoints
  # 4. CRPS per lead time on the points where every model and the observation are finite
  uv run python scripts/nowcast_refs.py score --store data/stores/cirrus_d3.zarr --out results/v1

`starts` writes <out>/starts.csv; `steps` and `irene` write <out>/<model>/event_NN/YYYYmmddTHHMM.npz, one per event
and start time, the members as one byte per pixel (`opera_ds.nowcast.save_forecast`); `score` writes
<out>/scores.csv (CRPS sums per start, model and lead time), <out>/crps_by_lead.csv and <out>/crps_by_lead.png.
`--checkpoint` takes a file or a folder of checkpoints: in a folder, the best on validation if one is named so,
otherwise `last.ckpt`.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import sys
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd
import zarr

from opera_ds import archive, nowcast


def _starts(out: str) -> pd.DataFrame:
    s = pd.read_csv(os.path.join(out, "starts.csv"), parse_dates=["issue"])
    return s


def starts(a) -> None:
    g = zarr.open_group(a.store, mode="r")
    times = nowcast.frame_times(g)
    events = pd.read_csv(a.events)
    s = nowcast.start_times(times, g["valid"][:], events, stride=a.stride)
    os.makedirs(a.out, exist_ok=True)
    s.to_csv(os.path.join(a.out, "starts.csv"), index=False)
    with open(os.path.join(a.out, "starts.json"), "w") as fh:
        json.dump({"store": a.store, "events": a.events, "stride_frames": a.stride, "past": nowcast.PAST,
                   "lead": nowcast.LEAD, "created": nowcast.utc_now()}, fh, indent=1)
    per = s.groupby("event").size()
    for ev in events.itertuples():
        # start_times keeps every issue time before the end, so the count of possible starts is a ceiling
        n_max = math.ceil((pd.Timestamp(ev.end_utc) - pd.Timestamp(ev.start_utc))
                          / pd.Timedelta(minutes=archive.STEP_MIN * a.stride))
        print(f"event {ev.event}: {int(per.get(ev.event, 0))} of {n_max} start times")
    print(f"{len(s)} start times in all")


_G = None


def _steps_one(args):
    """One STEPS forecast. Returns (path, seconds, error): error is None, or the exception as text, so that one
    failing start time does not stop the others (its seed is fixed, so a resume would fail at it again)."""
    global _G
    store, out, event, t0, issue, workers = args
    path = nowcast.forecast_path(out, "steps", event, issue)
    t = time.perf_counter()
    try:
        if _G is None:
            _G = zarr.open_group(store, mode="r")
        past = nowcast.read_rr(_G, t0, nowcast.PAST)
        rr = nowcast.steps_forecast(past, seed=nowcast.seed_of(issue), num_workers=workers)
        nowcast.save_forecast(path, rr, issue=str(issue), t0=t0, model="STEPS (pysteps)")
    except Exception as e:  # noqa: BLE001 - any failure of one start time is reported, not raised
        return path, time.perf_counter() - t, f"{type(e).__name__}: {e}"
    return path, time.perf_counter() - t, None


def steps(a) -> None:
    s = _starts(a.out)
    if a.limit:
        s = s.head(a.limit)
    # the starts already written are dropped here, not in the worker: maxtasksperchild=1 would spawn a process for each
    todo = [(a.store, a.out, int(r.event), int(r.t0), r.issue, a.threads) for r in s.itertuples()
            if not os.path.exists(nowcast.forecast_path(a.out, "steps", int(r.event), r.issue))]
    print(f"STEPS: {len(s) - len(todo)} of {len(s)} start times already written", flush=True)
    done, failed = 0, []
    t_start = time.perf_counter()
    with Pool(a.processes, maxtasksperchild=1) as pool:    # a fresh worker per start: pysteps 2 holds on to memory
        for path, sec, err in pool.imap_unordered(_steps_one, todo):
            done += 1
            if err:
                failed.append((path, err))
                print(f"{done}/{len(todo)} {os.path.basename(path)} FAILED {err}", flush=True)
            else:
                print(f"{done}/{len(todo)} {os.path.basename(path)} {sec:.1f} s", flush=True)
    print(f"STEPS: {len(todo)} start times in {time.perf_counter() - t_start:.0f} s, {len(failed)} failed")
    for path, err in sorted(failed):
        print(f"failed {path}: {err}")


def pick_checkpoint(path: str) -> str:
    """A file as it is; in a folder, the best on validation if one is named so, otherwise last.ckpt.

    With more than one `*best*.ckpt` (files left from an earlier run), the lowest `loss<value>` in the names
    (`irene_train.py` writes best-val-step<step>-loss<value>.ckpt); if a name has no loss, stop rather than guess."""
    if os.path.isfile(path):
        return path
    best = sorted(glob.glob(os.path.join(path, "*best*.ckpt")))
    if len(best) == 1:
        return best[0]
    if best:
        losses = [re.search(r"loss([0-9]+(?:\.[0-9]+)?)", os.path.basename(b)) for b in best]
        if not all(losses):
            sys.exit(f"{len(best)} best checkpoints in {path}, not all with a loss in the name: pass a file")
        return min(zip((float(m.group(1)) for m in losses), best))[1]
    last = os.path.join(path, "last.ckpt")
    if os.path.exists(last):
        return last
    sys.exit(f"no checkpoint in {path}")


def irene(a) -> None:
    import torch
    from convgru_ensemble.lightning_model import RadarLightningModel

    ckpt = pick_checkpoint(a.checkpoint)
    device = "cuda" if torch.cuda.is_available() and a.device == "auto" else ("cpu" if a.device == "auto" else a.device)
    model = RadarLightningModel.from_checkpoint(ckpt, device=device)
    print(f"checkpoint {ckpt} on {device}", flush=True)
    g = zarr.open_group(a.store, mode="r")
    s = _starts(a.out)
    if a.limit:
        s = s.head(a.limit)
    t_start = time.perf_counter()
    for i, r in enumerate(s.itertuples(), 1):
        path = nowcast.forecast_path(a.out, "irene", int(r.event), r.issue)
        if os.path.exists(path):
            continue
        t = time.perf_counter()
        past = nowcast.read_rr(g, int(r.t0), nowcast.PAST)
        # one seed per start time, as STEPS: the members do not depend on how many starts ran before (resume)
        torch.manual_seed(a.seed + nowcast.seed_of(r.issue))
        rr = model.predict(past, forecast_steps=nowcast.LEAD, ensemble_size=nowcast.MEMBERS)
        nowcast.save_forecast(path, rr, issue=str(r.issue), t0=int(r.t0), model=f"IRENE {os.path.basename(ckpt)}")
        print(f"{i}/{len(s)} {os.path.basename(path)} {time.perf_counter() - t:.1f} s", flush=True)
    print(f"IRENE: {len(s)} start times in {time.perf_counter() - t_start:.0f} s")


def score(a) -> None:
    g = zarr.open_group(a.store, mode="r")
    s = _starts(a.out)
    models = [m for m in a.models.split(",") if m]
    parts, missing = [], 0
    for r in s.itertuples():
        paths = {m: nowcast.forecast_path(a.out, m, int(r.event), r.issue) for m in models}
        if not all(os.path.exists(p) for p in paths.values()):
            missing += 1
            continue
        obs = nowcast.read_rr(g, int(r.t0) + nowcast.PAST, nowcast.LEAD)
        f = {m: nowcast.load_forecast(p) for m, p in paths.items()}
        sc = nowcast.score_start(obs, f)
        sc.insert(0, "issue", r.issue)
        sc.insert(0, "event", int(r.event))
        parts.append(sc)
    if not parts:
        sys.exit("no start time has a forecast of every model")
    scores = pd.concat(parts, ignore_index=True)
    scores.to_csv(os.path.join(a.out, "scores.csv"), index=False)
    table = nowcast.crps_by_lead(scores)
    table.to_csv(os.path.join(a.out, "crps_by_lead.csv"), index=False)
    print(f"{len(parts)} start times scored, {missing} without every model")
    print(table.pivot(index="lead_min", columns="model", values="crps").round(4).to_string())
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 4))
    for m, d in table.groupby("model"):
        ax.plot(d.lead_min, d.crps, marker="o", label=m)
    ax.set_xlabel("Lead time (min)")
    ax.set_ylabel("CRPS (mm/h)")
    ax.set_title(f"D3 events, {len(parts)} start times")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "crps_by_lead.png"), dpi=150)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("starts")
    p.add_argument("--store", required=True)
    p.add_argument("--events", required=True, help="CSV of the test events (D3, configs/test_events.csv)")
    p.add_argument("--out", required=True)
    p.add_argument("--stride", type=int, default=nowcast.STRIDE, help="frames between start times (3 = 15 min)")
    p = sub.add_parser("steps")
    p.add_argument("--store", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--processes", type=int, default=4,
                   help="start times run at once; one start time takes up to about 6 GB of memory on the whole crop")
    p.add_argument("--threads", type=int, default=1, help="pysteps workers inside one start time")
    p.add_argument("--limit", type=int, default=0, help="only the first n start times (a test)")
    p = sub.add_parser("irene")
    p.add_argument("--store", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--checkpoint", required=True, help="a .ckpt file or a folder of checkpoints")
    p.add_argument("--device", default="auto")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--limit", type=int, default=0, help="only the first n start times (a test)")
    p = sub.add_parser("score")
    p.add_argument("--store", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--models", default="steps,irene", help="comma-separated, as the folders under --out")
    a = ap.parse_args()
    {"starts": starts, "steps": steps, "irene": irene, "score": score}[a.cmd](a)


if __name__ == "__main__":
    main()
