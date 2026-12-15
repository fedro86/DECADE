"""Convective days of CIRRUS over Belgium in a held-out period, to choose the test events (D3, #27).

Same quantities as notebooks/12-mr-test-events.ipynb (docs/method.md, *Test events (D3)*), on the CIRRUS crops of
data/cirrus_bel/ (5 min, 1 km), for the days from --start to --end:

- **Rain rate:** Marshall–Palmer, Z = 200 R^1.6, on 7–55 dBZ (Imhoff et al. 2020); values above 70 dBZ count as
  no rain, as in H2. CIRRUS is not cleaned: it stays as IRENE will receive it.
- **Per day and pixel of Belgium:** the highest 1 h sum (any 12 consecutive frames), the 24 h sum, and the sums of
  the 24 clock hours (UTC). A missing frame counts as no rain; the number of frames per day is kept.
- **Ranking:** days ranked by the area of the contiguous objects of at least 9 km² whose highest 1 h sum reaches
  25 mm (CatRaRE, Lengfeld et al. 2021). The sums are an index: the composite is a column maximum.
- **Fixed points:** pixels that reach 25 mm in 1 h on at least 5% of the days of the period are reported, and the
  area is also given without them (`area_km2_nofixed`). The 5% is ours, as in notebook 12; it only flags days whose
  area may come from clutter, and nothing is removed from the data.

  uv run python scripts/d3_test_events.py --start 2026-05-01 --end 2026-09-30 --processes 8
  uv run python scripts/d3_test_events.py --start 2026-05-01 --end 2026-09-30 --summary

Writes results/d3_events/cirrus_bel_days_<start>_<end>.npz and results/d3_events/cirrus_bel_ranking_<start>_<end>.csv.
"""

import argparse
import datetime as dt
import glob
import os
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import ndimage

from opera_ds.odim_io import read_odim_composite
from opera_ds.paths import DATA_DIR, RESULTS_DIR

OUT = RESULTS_DIR / "d3_events"
MP_A, MP_B = 200.0, 1.6
DBZ_MIN, DBZ_CAP, DBZ_BAD = 7.0, 55.0, 70.0   # Imhoff et al. 2020; > 70 dBZ discarded as in H2
H1_MM, MIN_KM2 = 25.0, 9                      # CatRaRE (Lengfeld et al. 2021)
FIXED_SHARE = 0.05                            # ours, as in notebook 12
STEPS = 288

_MASK = np.load(DATA_DIR / "mask_BEL_1km.npy")
_rows, _cols = np.where(_MASK.any(1))[0], np.where(_MASK.any(0))[0]
R0, R1, C0, C1 = int(_rows[0]), int(_rows[-1]) + 1, int(_cols[0]), int(_cols[-1]) + 1
BEL = _MASK[R0:R1, C0:C1]


def rate(path):
    """Rain rate (mm/h) on the Belgian box of the 1 km grid, and the time of the frame."""
    f = read_odim_composite(path, "DBZH")
    r0, c0 = int(f.where.get("crop_row0", 0)), int(f.where.get("crop_col0", 0))
    sl = (slice(R0 - r0, R1 - r0), slice(C0 - c0, C1 - c0))
    z = f.values[sl]
    ok = f.coverage[sl] & ~f.undetect[sl] & (z <= DBZ_BAD) & (z >= DBZ_MIN)
    zc = np.minimum(z, DBZ_CAP)
    return np.where(ok, (10 ** (zc / 10) / MP_A) ** (1 / MP_B), 0.0).astype(np.float32), f.time


def day_maps(args):
    day, files = args
    acc = np.zeros((STEPS,) + BEL.shape, np.float32)
    n = 0
    for p in files:
        try:
            r, t = rate(p)
        except Exception:      # unreadable file: counted as missing
            continue
        if t.strftime("%Y%m%d") != day:
            continue
        acc[(t.hour * 60 + t.minute) // 5] = r * (5 / 60)
        n += 1
    cs = np.cumsum(acc, 0)
    h1 = cs[11:] - np.concatenate([np.zeros((1,) + BEL.shape, np.float32), cs[:-12]])
    hourly = acc.reshape(24, 12, *BEL.shape).sum(1)
    keep = lambda a: np.where(BEL, a, 0).astype(np.float16)
    return day, n, keep(h1.max(0)), keep(cs[-1]), np.stack([keep(h) for h in hourly])


def files_by_day(start, end):
    days = {}
    d = start
    while d <= end:
        key = d.strftime("%Y%m%d")
        # a frame at 00:00 belongs to its own day; files are listed by the time in their name
        days[key] = sorted(glob.glob(str(DATA_DIR / "cirrus_bel" / d.strftime("%Y/%m") / f"*@{key}T*@DBZH.h5")))
        d += dt.timedelta(days=1)
    return days


def build(start, end, processes):
    path = OUT / f"cirrus_bel_days_{start:%Y%m%d}_{end:%Y%m%d}.npz"
    if path.exists():
        return path
    jobs = list(files_by_day(start, end).items())
    with Pool(processes) as pool:
        res = sorted(pool.map(day_maps, jobs, chunksize=1))
    np.savez_compressed(path, days=np.array([r[0] for r in res]), nframes=np.array([r[1] for r in res]),
                        h1max=np.stack([r[2] for r in res]), d24=np.stack([r[3] for r in res]),
                        hourly=np.stack([r[4] for r in res]), bbox=np.array([R0, R1, C0, C1]), mask=BEL)
    return path


def ranking(path):
    z = np.load(path)
    days, h1, d24, hourly = list(z["days"]), z["h1max"].astype(np.float32), z["d24"].astype(np.float32), z["hourly"]
    fixed = (h1 >= H1_MM).sum(0) >= FIXED_SHARE * len(days)
    rows = []
    for i, d in enumerate(days):
        b = (h1[i] >= H1_MM) & BEL
        lab, n = ndimage.label(b)
        size = ndimage.sum(b, lab, range(1, n + 1)) if n else np.array([])
        big = np.isin(lab, np.where(size >= MIN_KM2)[0] + 1)
        b2 = b & ~fixed
        lab2, n2 = ndimage.label(b2)
        size2 = ndimage.sum(b2, lab2, range(1, n2 + 1)) if n2 else np.array([])
        vol_h = (hourly[i].astype(np.float32) * BEL).sum((1, 2))     # Belgian volume per clock hour, mm·km²
        wet = BEL & ~fixed
        rows.append(dict(
            day=d, frames=int(z["nframes"][i]), objects=int((size >= MIN_KM2).sum()), area_km2=int(big.sum()),
            area_km2_nofixed=int(np.isin(lab2, np.where(size2 >= MIN_KM2)[0] + 1).sum()),
            share_fixed=float(fixed[big].mean()) if big.any() else 0.0,
            max_1h_mm=float(h1[i][wet].max()), max_24h_mm=float(d24[i][wet].max()),
            px_1h_20=int(((h1[i] >= 20) & wet).sum()), px_1h_31=int(((h1[i] >= 31) & wet).sum()),
            px_1h_50=int(((h1[i] > 50) & wet).sum()), mean_24h_mm=float(d24[i][BEL].mean()),
            peak_hour_utc=int(vol_h.argmax())))
    rank = pd.DataFrame(rows)
    rank["rank"] = rank.area_km2_nofixed.rank(ascending=False, method="min").astype(int)
    return rank.sort_values("rank"), int(fixed.sum())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", required=True, type=dt.date.fromisoformat)
    ap.add_argument("--end", required=True, type=dt.date.fromisoformat)
    ap.add_argument("--processes", type=int, default=8)
    ap.add_argument("--summary", action="store_true", help="only the ranking, from the saved day maps")
    ap.add_argument("--top", type=int, default=30)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"cirrus_bel_days_{a.start:%Y%m%d}_{a.end:%Y%m%d}.npz"
    if not a.summary:
        path = build(a.start, a.end, a.processes)
    rank, nfixed = ranking(path)
    rank.to_csv(OUT / f"cirrus_bel_ranking_{a.start:%Y%m%d}_{a.end:%Y%m%d}.csv", index=False)
    print(f"{len(rank)} days, {a.start} to {a.end}; fixed points (>= {H1_MM:g} mm in 1 h on >= "
          f"{FIXED_SHARE:.0%} of the days): {nfixed} pixels")
    print(f"days with missing frames: {int((rank.frames < STEPS).sum())} (fewest: {int(rank.frames.min())})")
    print(rank.head(a.top).to_string(index=False))


if __name__ == "__main__":
    main()
