"""Static mask of CIRRUS: the fixed points of regular clutter (decided 4/12/2026, with Vito; #105, #106).

The H2 rule (`opera_ds.clean`, `docs/method.md`, *Rule of the first version*) on past CIRRUS composites: a pixel is
masked when it has at least 55 dBZ in at least 1% of the valid times, or more than 70 dBZ in at least 0.1%. The
thresholds are ours. As in notebook 05, section 10: raw CIRRUS of July-December 2024 (the first six months of
CIRRUS), so the mask comes from the past of every later frame, as the real-time rule asks.

CIRRUS is otherwise not cleaned: no Gabella and no > 70 dBZ discard. Only these pixels are filled, as in EURADCLIM
(`opera_ds.clean.static_fill`: inverse-distance mean of the four nearest unmasked pixels, only where lower).

  uv run python scripts/cirrus_static_mask.py --start 2024-07-01 --end 2024-12-31 --processes 8

Writes configs/cirrus_static_mask.npz (the mask packed in bits, its shape, the crop offsets, the period and the
counts), which the CIRRUS store (`scripts/cirrus_store.py build`) applies and the operational chain must apply too.
"""
import argparse
import datetime as dt
import os
from multiprocessing import Pool

import numpy as np

from opera_ds.archive import cirrus_files
from opera_ds.clean import IMPOSSIBLE_SHARE, STRONG_SHARE, StaticCounts
from opera_ds.odim_io import read_odim_composite
from opera_ds.paths import DATA_DIR

OUT = "configs/cirrus_static_mask.npz"


def day_counts(day):
    c, where = None, None
    for p in cirrus_files(str(DATA_DIR / "cirrus_bel"), day):
        try:
            f = read_odim_composite(p, "DBZH")
        except Exception:
            continue
        if c is None:
            c, where = StaticCounts.zeros(f.values.shape), f.where
        c.add(np.where(f.coverage, np.where(f.undetect, 0.0, f.values), np.nan))   # no echo: 0 dBZ, as H2
    return c, where


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", default="2024-07-01")
    ap.add_argument("--end", default="2024-12-31")
    ap.add_argument("--processes", type=int, default=8)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    s, e = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    days = [s + dt.timedelta(days=i) for i in range((e - s).days + 1)]
    with Pool(a.processes) as pool:
        res = [r for r in pool.map(day_counts, days) if r[0] is not None]
    total = sum((r[0] for r in res[1:]), res[0][0])
    where = res[0][1]
    mask = total.mask()
    np.savez_compressed(a.out, mask_bits=np.packbits(mask), shape=np.array(mask.shape),
                        crop_row0=int(where.get("crop_row0", 0)), crop_col0=int(where.get("crop_col0", 0)),
                        period=np.array([a.start, a.end]), strong_share=STRONG_SHARE,
                        impossible_share=IMPOSSIBLE_SHARE, valid=total.valid.astype(np.uint16),
                        strong=total.strong.astype(np.uint16), impossible=total.impossible.astype(np.uint16))
    n = np.maximum(total.valid, 1)
    print(f"{len(res)} days; mask: {int(mask.sum())} pixels ({int((total.strong / n >= STRONG_SHARE).sum())} with "
          f">= 55 dBZ in >= 1%, {int((total.impossible / n >= IMPOSSIBLE_SHARE).sum())} with > 70 dBZ in >= 0.1%); "
          f"written to {a.out} ({os.path.getsize(a.out) / 1e3:.0f} kB)")


if __name__ == "__main__":
    main()
