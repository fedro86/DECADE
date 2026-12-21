"""Store A plus the ODYSSEY convective storms, for run A+S (T10, #121).

Four steps, each resumable (`opera_ds.storms`; docs/method.md, *Run A plus ODYSSEY convective storms (T10)*):

  # 1. an empty store with A's grid, from the first storm day to A's last day, and A's days copied into it
  uv run python scripts/storm_store.py create --store-a data/stores/cirrus_d.zarr --out data/stores/cirrus_d_s.zarr
  # 2. the storm frames: ODYSSEY cleaned (H2), corrected per country (archive v1) and interpolated to 1 km / 5 min
  uv run python scripts/storm_store.py build --out data/stores/cirrus_d_s.zarr --processes 8
  # 3. the storm cubes, sampled with A's parameters and seed (store A's <name>_cubes.json)
  uv run python scripts/storm_store.py sample --store-a data/stores/cirrus_d.zarr --out data/stores/cirrus_d_s.zarr
  # 4. the splits: A's training cubes plus the storm cubes; A's validation cubes; the share of the storms
  uv run python scripts/storm_store.py split --store-a data/stores/cirrus_d.zarr --out data/stores/cirrus_d_s.zarr

`--storms` defaults to configs/odyssey_storms.csv, `--days` (build) limits step 2 to some days (YYYY-MM-DD), for
a trial. The chain of step 2, per 15 min ODYSSEY composite of the Belgian crop (data/odyssey_bel/):
- cleaning as in H2 and H3 (`opera_ds.clean.clean_composite`: above 70 dBZ, the Gabella filter, the static mask of
  the period switched with the radars listed that day; results/h2_artefacts/);
- the level correction of archive v1: each pixel takes the offset of the country of its nearest radar among the
  radars active that month (`opera_ds.correct`, ARCHIVE_V1_COUNTRY_TABLE, periods of phase 1);
- the interpolation to 1 km / 5 min (`opera_ds.pipeline.FrameSource`, `DownscaleConfig()` defaults, method `lk`),
  labels on ODYSSEY times (shift 0, H6), and the 1 km grid of the crop, which is store A's grid;
- one byte per pixel as store A (`opera_ds.archive.encode_dbz`); echoes at or below 0 dBZ count as "no echo", as
  for IRENE's input and the rain rate, where both are 0.
Writes, next to the store, <name>_storm_frames.csv (frames per storm), <name>_storm_cubes.csv and .json, and
<name>_train.csv, <name>_val.csv.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import importlib.util
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import zarr

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from opera_ds import archive, storms  # noqa: E402
from opera_ds.paths import DATA_DIR  # noqa: E402

_spec = importlib.util.spec_from_file_location("h3c", REPO / "scripts" / "h3_correct_closure.py")
h3c = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(h3c)

QUARTER = dt.timedelta(minutes=15)
LEVEL_NAME = "h3-intensity-v1-by-country-cirrusmask"


def stem(path: str) -> str:
    return os.path.splitext(path.rstrip("/\\"))[0]


def odyssey_files(t0: dt.datetime, t1: dt.datetime) -> dict[dt.datetime, str]:
    out = {}
    t = t0
    while t <= t1:
        p = DATA_DIR / "odyssey_bel" / f"{t:%Y}" / f"{t:%m}" / f"OPERA@{t:%Y%m%dT%H%M}@0@DBZH_QIND.h5"
        if p.exists():
            out[t] = str(p)
        t += QUARTER
    return out


def pixel_lonlat(where, shape):
    from pyproj import Proj

    p = Proj(where["projdef"])
    sx, sy = float(where["xscale"]), float(where["yscale"])
    xu, yu = p(float(where["UL_lon"]), float(where["UL_lat"]))
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]]
    return p(xu + (cc + 0.5) * sx, yu - (rr + 0.5) * sy, inverse=True)


def build_day(args) -> tuple[str, int, int]:
    """The storm frames of one day, written as the whole day shard. Returns (day, frames wanted, frames written)."""
    out, day, times = args
    from opera_ds.clean import clean_composite
    from opera_ds.correct import ARCHIVE_V1_COUNTRY_TABLE, CountryOffsets, correct_composite, nearest_radar_country
    from opera_ds.interp import DownscaleConfig
    from opera_ds.odim_io import read_odim_composite
    from opera_ds.pipeline import FrameSource

    g = zarr.open_group(out, mode="r+")
    start = archive.archive_start(g)
    d0 = (dt.datetime(day.year, day.month, day.day) - start) // dt.timedelta(days=1) * archive.PER_DAY
    if g["valid"][d0:d0 + archive.PER_DAY].any():
        return day.isoformat(), len(times), -1                      # already written
    ny, nx = g["DBZH"].shape[1:]
    want = set(times)
    q0 = min(times).replace(minute=min(times).minute // 15 * 15)
    files = odyssey_files(q0 - 2 * QUARTER, max(times) + 2 * QUARTER)
    offsets = CountryOffsets.from_csv(REPO / ARCHIVE_V1_COUNTRY_TABLE, name=LEVEL_NAME)
    listed = h3c.listed_by_day()
    masks, countries = {}, {}

    def country(t):
        key = (t.year, t.month)
        if key not in countries:
            f = read_odim_composite(next(iter(files.values())), "DBZH")
            lon, lat = pixel_lonlat(f.where, f.values.shape)
            countries[key] = nearest_radar_country(lon, lat, h3c.active_radars(*key))
        return countries[key]

    def static(t):
        from opera_ds.correct import period_index
        p = period_index(t)
        if p not in masks:
            masks[p] = h3c.static_mask(p)
        return masks[p]

    cfg = DownscaleConfig()

    class ArchiveV1Source(FrameSource):
        def field(self, t):
            fr = self.frame(t)
            if fr is None:
                return None
            c = clean_composite(fr.to_field(0.0), static(t), listed.get(int(t.strftime("%Y%m%d")), set()),
                                gabella=True)
            c = correct_composite(c, t, offsets, country=country(t))
            return np.where(np.isfinite(c), np.maximum(c, 0.0), np.nan).astype(np.float32)

    src = ArchiveV1Source(files, cfg)
    block = np.full((archive.PER_DAY, ny, nx), archive.NODATA, np.uint8)
    ok = np.zeros(archive.PER_DAY, bool)
    t0 = q0
    while t0 <= max(times):
        need = [t0 + j * storms.STEP for j in range(cfg.n_sub) if t0 + j * storms.STEP in want]
        if need:
            pi = src.pair(t0)
            if pi is not None:
                for t in need:
                    a = (t - t0) / QUARTER
                    val, cov, und = pi.get(a, "lk")
                    if val.shape != (ny, nx):
                        raise ValueError(f"interpolated grid {val.shape} is not the store's {(ny, nx)}")
                    i = archive.frame_index(t, start) - d0
                    block[i] = archive.encode_dbz(val, cov, und | (val <= 0))
                    ok[i] = True
        t0 += QUARTER
    g["DBZH"][d0:d0 + archive.PER_DAY] = block
    g["valid"][d0:d0 + archive.PER_DAY] = ok
    return day.isoformat(), len(times), int(ok.sum())


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["create", "build", "sample", "split"])
    p.add_argument("--out", required=True, help="the combined store, e.g. data/stores/cirrus_d_s.zarr")
    p.add_argument("--store-a", default=str(DATA_DIR / "stores" / "cirrus_d.zarr"))
    p.add_argument("--storms", default=str(REPO / "configs" / "odyssey_storms.csv"))
    p.add_argument("--processes", type=int, default=8)
    p.add_argument("--days", nargs="*", help="build: only these days (YYYY-MM-DD)")
    a = p.parse_args()

    s = storms.read_storms(a.storms)
    windows = storms.storm_windows(s)
    frames = storms.window_frames(windows)
    if max(frames) >= dt.datetime(2024, 7, 1):
        raise ValueError("storm frames in CIRRUS time: the list must stop before 7/2024")

    if a.what == "create":
        if not os.path.exists(a.out):
            attrs = {"product": "store A (CIRRUS, D4) plus ODYSSEY convective storms from archive v1 (T10)",
                     "ticket": "T10, #121", "storms": os.path.relpath(a.storms, REPO).replace("\\", "/"),
                     "storm_margin_min": storms.MARGIN_MIN, "storm_level_correction": LEVEL_NAME,
                     "storm_interpolation": "opera_ds.interp DownscaleConfig() defaults, lk, shift 0",
                     "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
            g, offset = storms.create_combined(a.out, a.store_a, min(frames).date(), attrs)
        else:
            offset = int(zarr.open_group(a.out, mode="r").attrs["store_a_offset_days"])
        n = storms.copy_days(a.store_a, a.out, offset)
        print(f"store A copied {offset} days later: {n} shard files written")
        rows = [dict(storms=" ".join(map(str, ids)), first=w0, last=w1,
                     frames=int((w1 - w0) / storms.STEP) + 1) for w0, w1, ids in windows]
        pd.DataFrame(rows).to_csv(stem(a.out) + "_storm_frames.csv", index=False)
    elif a.what == "build":
        by_day = storms.frames_by_day(frames)
        if a.days:
            keep = {dt.date.fromisoformat(d) for d in a.days}
            by_day = {d: v for d, v in by_day.items() if d in keep}
        jobs = [(a.out, d, v) for d, v in sorted(by_day.items())]
        with Pool(a.processes) as pool:
            for day, n_want, n_done in pool.imap_unordered(build_day, jobs):
                print(f"{day}: {'already written' if n_done < 0 else f'{n_done} of {n_want} frames'}", flush=True)
    elif a.what == "sample":
        info = json.load(open(stem(a.store_a) + "_cubes.json", encoding="utf-8"))
        cfg = archive.CubeConfig(**info["config"])
        g = zarr.open_group(a.out, mode="r")
        days = storms.storm_cube_days(frames, archive.archive_start(g))
        parts, total = [], {}
        for d in days:
            c, st = archive.sample_day(a.out, d, cfg, info["seed"])
            parts.append(c)
            for k, v in st.items():
                total[k] = total.get(k, 0) + v
        cubes = pd.concat(parts, ignore_index=True)
        off = int(g.attrs["store_a_offset_days"]) * archive.PER_DAY
        cubes = cubes[cubes.t + cfg.T <= off]                  # storm cubes only, none reaching A's days
        cubes.to_csv(stem(a.out) + "_storm_cubes.csv", index=False)
        json.dump({"config": info["config"], "seed": info["seed"], "days": days, "stats": total,
                   "storm_cubes": len(cubes)}, open(stem(a.out) + "_storm_cubes.json", "w", encoding="utf-8"),
                  indent=1)
        print(f"{len(cubes)} storm cubes; {total}")
    elif a.what == "split":
        g = zarr.open_group(a.out, mode="r")
        offset = int(g.attrs["store_a_offset_days"])
        train_a = storms.shift_corners(pd.read_csv(stem(a.store_a) + "_train.csv"), offset)
        val_a = storms.shift_corners(pd.read_csv(stem(a.store_a) + "_val.csv"), offset)
        st = pd.read_csv(stem(a.out) + "_storm_cubes.csv")[["t", "x", "y"]]
        train = pd.concat([st, train_a], ignore_index=True).sort_values(["t", "x", "y"])
        train.to_csv(stem(a.out) + "_train.csv", index=False)
        val_a.to_csv(stem(a.out) + "_val.csv", index=False)
        print(f"training: {len(train_a)} cubes of A + {len(st)} storm cubes = {len(train)} "
              f"(storms {len(st) / len(train):.2%} of training, {len(st) / len(train_a):.2%} of A's); "
              f"validation: {len(val_a)} cubes of A")


if __name__ == "__main__":
    main()
