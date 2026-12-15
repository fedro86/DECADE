"""CIRRUS store for configuration A: the archive as one Zarr, and the cubes of each split (D4, #30).

Three steps, each resumable:

  # 1. the archive: CIRRUS DBZH of data/cirrus_bel/ as one byte per pixel, one shard per day (period D by default),
  #    with the fixed points of regular clutter filled (configs/cirrus_static_mask.npz, decided 4/12/2026)
  uv run python scripts/cirrus_store.py build --out STORE.zarr --start 2024-07-01 --end 2025-11-17 --processes 8
  # 2. the cubes, sampled as in IRENE (parameters of D2, #29, when set; IRENE's until then)
  uv run python scripts/cirrus_store.py sample --store STORE.zarr --processes 8
  # 3. the splits: validation = the last 5% of the cubes in time, as IRENE; held-out blocks of D3 dropped
  uv run python scripts/cirrus_store.py split --store STORE.zarr --test-block configs/test_block.csv

`build` writes STORE.zarr (arrays DBZH, valid, time; see `opera_ds.archive`) and skips the days already written
(their `valid` frames are counted); `sample` writes STORE.zarr/../<name>_cubes.csv with every accepted cube and a
JSON of the parameters and counts; `split` writes <name>_train.csv and <name>_val.csv with the three columns
(t, x, y) that IRENE's `SampledRadarDataset` reads: t the frame index, x the row and y the column of the corner.

Period D is CIRRUS 1/7/2024-17/11/2025 (docs/method.md, *Level on the intensity*); training uses D by default
(docs/roadmap.md, *Decisions taken*). The days of 1-5/7/2024 have no CIRRUS frame at the quarter hours, so their
cubes fall out as cubes with a missing frame.
"""
import argparse
import datetime as dt
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
import zarr

from opera_ds import archive
from opera_ds.odim_io import read_odim_composite
from opera_ds.paths import DATA_DIR


_STATIC = None


def _load_static(mask_path):
    """The static mask of regular clutter (`scripts/cirrus_static_mask.py`), with its EURADCLIM fill tables. No radar
    positions are given, so every masked pixel is always in use: the H2 switch by `how/nodes` is left out for
    CIRRUS, whose radars over the masked pixels are listed throughout D."""
    from opera_ds.clean import StaticMask
    z = np.load(mask_path)
    mask = np.unpackbits(z["mask_bits"])[:int(np.prod(z["shape"]))].reshape(tuple(z["shape"])).astype(bool)
    return StaticMask(mask), {"static_mask": mask_path, "static_mask_period": [str(x) for x in z["period"]],
                              "static_mask_pixels": int(mask.sum()),
                              "static_mask_crop": [int(z["crop_row0"]), int(z["crop_col0"])]}


def _build_day(args):
    global _STATIC
    path, day, data_dir, mask_path = args
    if mask_path and _STATIC is None:
        _STATIC = _load_static(mask_path)[0]
    return archive.write_day(path, day, archive.cirrus_files(data_dir, day), static=_STATIC if mask_path else None)


def build(a):
    data_dir = str(DATA_DIR / "cirrus_bel")
    start, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    days = [start + dt.timedelta(days=i) for i in range((end - start).days + 1)]
    if not os.path.exists(a.out):
        first = next(p for d in days for p in archive.cirrus_files(data_dir, d))
        f = read_odim_composite(first, "DBZH")
        mask_info = {}
        if a.static_mask:
            static, mask_info = _load_static(a.static_mask)
            crop = [int(f.where.get("crop_row0", 0)), int(f.where.get("crop_col0", 0))]
            if static.mask.shape != f.values.shape or mask_info["static_mask_crop"] != crop:
                sys.exit(f"{a.static_mask} is not on the grid of the CIRRUS crops")
        attrs = {"product": "OPERA CIRRUS DBZH (maximum reflectivity), as it is"
                            + (", with the static mask of regular clutter filled" if a.static_mask else ""),
                 "source": "data/cirrus_bel/", **mask_info,
                 "grid": {k: (v if isinstance(v, (int, float, str)) else str(v)) for k, v in f.where.items()},
                 "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                 "ticket": "D4, #30", "period": f"{start} to {end}"}
        archive.create_archive(a.out, dt.datetime(start.year, start.month, start.day), len(days),
                               f.values.shape, attrs)
    g = zarr.open_group(a.out, mode="r")
    start0 = archive.archive_start(g)
    valid = g["valid"][:]
    todo = []
    for d in days:
        i = (dt.datetime(d.year, d.month, d.day) - start0) // dt.timedelta(days=1)
        if not valid[i * archive.PER_DAY:(i + 1) * archive.PER_DAY].any():
            todo.append((a.out, d, data_dir, a.static_mask))
    print(f"{len(days)} days, {len(days) - len(todo)} already written, {len(todo)} to write", flush=True)
    with Pool(a.processes) as pool:
        for day, n in pool.imap_unordered(_build_day, todo):
            if n < archive.PER_DAY:
                print(f"{day}: {n} frames", flush=True)
    zarr.consolidate_metadata(a.out)          # so that xarray opens it without listing the store
    g = zarr.open_group(a.out, mode="r")
    v = g["valid"][:]
    print(f"frames present: {int(v.sum())} of {v.size}")


def _sample_day(args):
    return archive.sample_day(*args)


def stem(store):
    return os.path.splitext(store.rstrip("/"))[0]


def sample(a):
    cfg = archive.CubeConfig(step_t=a.step_t, step_px=a.step_px, max_nan=a.max_nan, q_min=a.q_min, m=a.m)
    g = zarr.open_group(a.store, mode="r")
    n_days = g["DBZH"].shape[0] // archive.PER_DAY
    with Pool(a.processes) as pool:
        res = pool.map(_sample_day, [(a.store, d, cfg, a.seed) for d in range(n_days)], chunksize=1)
    cubes = pd.concat([r[0] for r in res], ignore_index=True).sort_values(["t", "x", "y"])
    stats = {k: int(sum(r[1][k] for r in res)) for k in res[0][1]}
    cubes.to_csv(stem(a.store) + "_cubes.csv", index=False)
    with open(stem(a.store) + "_cubes.json", "w") as fh:
        json.dump({"config": vars(cfg), "seed": a.seed, "stats": stats}, fh, indent=1)
    print(json.dumps(stats), f"\nmean rain score of the accepted cubes: {cubes.rain_score.mean():.3f}")


def split(a):
    g = zarr.open_group(a.store, mode="r")
    times = np.datetime64("1970-01-01T00:00") + g["time"][:].astype("timedelta64[m]")
    cubes = pd.read_csv(stem(a.store) + "_cubes.csv")
    blocks = archive.read_blocks(a.test_block) if a.test_block else []
    parts = archive.split_cubes(cubes, times, a.val_frac, a.T, blocks)
    for name, df in parts.items():
        df[["t", "x", "y"]].to_csv(f"{stem(a.store)}_{name}.csv", index=False)
        t = times[df.t.to_numpy()] if len(df) else []
        span = f"{t.min()} to {t.max()}" if len(df) else "empty"
        print(f"{name}: {len(df)} cubes, {span}")
    print(f"dropped: {len(cubes) - sum(len(d) for d in parts.values())} (held-out blocks and the gap)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", required=True)
    b.add_argument("--start", default="2024-07-01")
    b.add_argument("--end", default="2025-11-17", help="last day, included (D ends on 17/11/2025)")
    b.add_argument("--processes", type=int, default=8)
    b.add_argument("--static-mask", default="configs/cirrus_static_mask.npz",
                   help="static mask of regular clutter to fill (decided 4/12/2026); empty string for none")
    s = sub.add_parser("sample")
    s.add_argument("--store", required=True)
    s.add_argument("--processes", type=int, default=8)
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--step-t", type=int, default=3)
    s.add_argument("--step-px", type=int, default=16)
    s.add_argument("--max-nan", type=int, default=10_000)
    s.add_argument("--q-min", type=float, default=1e-4)
    s.add_argument("--m", type=float, default=0.1)
    p = sub.add_parser("split")
    p.add_argument("--store", required=True)
    p.add_argument("--test-block", default="configs/test_block.csv",
                   help="CSV of held-out blocks (start_utc, end_utc); empty string for none")
    p.add_argument("--val-frac", type=float, default=0.05, help="as IRENE (Camilletti et al. 2026, section 3.3)")
    p.add_argument("--T", type=int, default=24)
    a = ap.parse_args()
    if a.cmd == "split" and a.test_block and not os.path.exists(a.test_block):
        sys.exit(f"{a.test_block} not found: it comes with D3 (#76)")
    {"build": build, "sample": sample, "split": split}[a.cmd](a)


if __name__ == "__main__":
    main()
