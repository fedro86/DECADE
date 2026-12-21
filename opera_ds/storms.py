"""ODYSSEY convective storms added to the training data of run A (T10, #121).

The 22 storms of `configs/odyssey_storms.csv` (Federico, 16/12/2026) are taken from archive v1 at their windows and
added to the training split of store A; validation stays A's. Archive v1 (D6, #31) is not produced yet, so its chain
is applied here to the storm windows only, as the method fixes it ([method.md](../docs/method.md), *Applying the
correction (archive v1)*): the cleaning of H2 on the 2 km / 15 min composite, the level correction per country of
the nearest radar, then the interpolation to 1 km / 5 min (`opera_ds.interp`, defaults, output labels on ODYSSEY
times).

- **Windows** (`storm_windows`): the times of the list are hour labels, the first hour of a storm ending at
  `start_utc`; so the storm starts at `start_utc - 1 h`. Each window is extended before that by IRENE's input, 6
  frames of 5 min (`MARGIN_MIN`; method.md, *Feeding IRENE*), and ends at `end_utc`. Overlapping windows are merged.
- **One store for both** (`create_combined`, `copy_days`): IRENE reads one array and the corners of its cubes, so
  the storm frames and the frames of store A go into one store that starts at 00:00 of the first storm day. The
  days of store A are copied shard by shard, unchanged, `offset_days` later; the days without data are never
  written (their frames read as missing, so no cube is drawn there).
- **Corners** (`shift_corners`): the cubes of A keep their place in A's frames, moved by `offset_days * 288`.
"""
from __future__ import annotations

import datetime as dt
import os
import shutil

import numpy as np
import pandas as pd
import zarr

from . import archive

MARGIN_MIN = 30                     # IRENE's input: 6 past frames of 5 min (method.md, *Feeding IRENE*)
STEP = dt.timedelta(minutes=archive.STEP_MIN)


def read_storms(path) -> pd.DataFrame:
    s = pd.read_csv(path)
    for c in ("start_utc", "end_utc"):
        s[c] = pd.to_datetime(s[c]).dt.to_pydatetime()
    return s


def storm_windows(storms: pd.DataFrame, margin_min: int = MARGIN_MIN) -> list[tuple[dt.datetime, dt.datetime, list]]:
    """[(first frame, last frame, storm ids)] of 5 min frames, merged where they overlap or touch. The first hour of a
    storm ends at `start_utc`, so its first frame is `start_utc - 1 h + 5 min`; the window adds `margin_min` before
    that frame's hour and ends at `end_utc`."""
    w = []
    for _, r in storms.sort_values("start_utc").iterrows():
        w0 = r.start_utc - dt.timedelta(hours=1, minutes=margin_min) + STEP
        w1 = r.end_utc
        if w1 < w0:
            raise ValueError(f"storm {r.storm}: end before start")
        if w and w0 <= w[-1][1] + STEP:
            w[-1] = (w[-1][0], max(w[-1][1], w1), w[-1][2] + [int(r.storm)])
        else:
            w.append((w0, w1, [int(r.storm)]))
    return w


def window_frames(windows) -> list[dt.datetime]:
    out = []
    for w0, w1, _ in windows:
        t = w0
        while t <= w1:
            out.append(t)
            t += STEP
    return out


def frames_by_day(frames) -> dict[dt.date, list[dt.datetime]]:
    out: dict[dt.date, list[dt.datetime]] = {}
    for t in frames:
        out.setdefault(t.date(), []).append(t)
    return out


def combined_days(first: dt.date, store_a_start: dt.datetime, store_a_days: int) -> tuple[dt.datetime, int, int]:
    """(start, days, offset_days) of a store from 00:00 of `first` to the last day of store A."""
    start = dt.datetime(first.year, first.month, first.day)
    if start >= store_a_start:
        raise ValueError("the storms must come before store A")
    offset = (store_a_start - start) // dt.timedelta(days=1)
    return start, offset + store_a_days, offset


def create_combined(path: str, store_a: str, first: dt.date, attrs: dict) -> tuple[zarr.Group, int]:
    """An empty store with the grid and the encoding of store A, from 00:00 of `first` to A's last day. Returns the
    group and the offset of A's days, in days."""
    a = zarr.open_group(store_a, mode="r")
    n, ny, nx = a["DBZH"].shape
    start, days, offset = combined_days(first, archive.archive_start(a), n // archive.PER_DAY)
    g = archive.create_archive(path, start, days, (ny, nx), {**dict(a.attrs), **attrs,
                                                             "store_a": os.path.basename(store_a.rstrip("/\\")),
                                                             "store_a_offset_days": offset})
    if a["DBZH"].metadata.to_dict()["codecs"] != g["DBZH"].metadata.to_dict()["codecs"]:
        raise ValueError("store A has another encoding; its shards cannot be copied as they are")
    return g, offset


def copy_days(store_a: str, path: str, offset: int) -> int:
    """Copy every written day of store A into the combined store, `offset` days later: the shard files of DBZH as
    they are (one shard per day, one block in space) and the `valid` flags. Days already there are skipped. Returns
    the days copied."""
    a = zarr.open_group(store_a, mode="r")
    g = zarr.open_group(path, mode="r+")
    n = a["DBZH"].shape[0]
    if a["DBZH"].shape[1:] != g["DBZH"].shape[1:] or g["DBZH"].shape[0] < n + offset * archive.PER_DAY:
        raise ValueError("the combined store does not hold store A")
    src, dst = os.path.join(store_a, "DBZH", "c"), os.path.join(path, "DBZH", "c")
    copied = 0
    for name in sorted(os.listdir(src), key=int):
        d = int(name)
        out_dir = os.path.join(dst, str(d + offset))
        for root, _, files in os.walk(os.path.join(src, name)):
            for f in files:
                rel = os.path.relpath(os.path.join(root, f), os.path.join(src, name))
                target = os.path.join(out_dir, rel)
                if os.path.exists(target):
                    continue
                os.makedirs(os.path.dirname(target), exist_ok=True)
                shutil.copyfile(os.path.join(root, f), target)
                copied += 1
    o = offset * archive.PER_DAY
    g["valid"][o:o + n] = a["valid"][:]
    return copied


def shift_corners(corners: pd.DataFrame, offset_days: int) -> pd.DataFrame:
    """Cube corners of store A in the frames of the combined store."""
    out = corners.copy()
    out["t"] = out["t"] + offset_days * archive.PER_DAY
    return out


def storm_cube_days(frames, start: dt.datetime) -> list[int]:
    """Day indices of the combined store where a storm frame lies, plus the day before each (a cube that starts
    there may reach into the storm)."""
    days = sorted({(dt.datetime(t.year, t.month, t.day) - start).days for t in frames})
    return sorted(set(days) | {d - 1 for d in days if d > 0})
