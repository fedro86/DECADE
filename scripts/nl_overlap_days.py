"""CIRRUS against ODYSSEY over the Dutch cells on the overlap days, 1-5/7/2024 (#105, review of #106 of 3/12/2026).

On the same hours the weather is the same, so a difference between the products can only come from the processing.
Two steps, as asked in the review:

1. **Did it rain?** Wet cell-hours (at least 0.1 mm, as in the closure test) over the Dutch cells, from ERA5-Land and
   from both products, and the number of hours with at least one wet Dutch cell.
2. **CIRRUS / ODYSSEY per intensity quantile.** On the wet cell-hours of each product, the ratio of the quantiles
   (q-q), with the number of wet cell-hours and of distinct hours above each quantile. Labelled 1-5/7/2024: these
   days cover early-July intensities only, so the ratio is not a factor for the Netherlands.

Input: the hourly crop sums of `scripts/odyssey_clean_era5grid.py --crop` for 2024-07 (ODYSSEY cleaned as for A-C,
CIRRUS as it is for D; results/h3_level/era5grid_*_crop_2024-07.npz) and ERA5-Land (data/era5land_bel.zarr).

- **Cells:** the cells of `scripts/crop_offsets.py` (results/h3_level/crop_monthly.npz) whose nearest listed radar is
  in the same country in 6/2024 and in 7/2024. The other countries are shown as a control.
- **Hours:** the hours ending from 1/7/2024 01:00 to 5/7/2024 06:00 with all 4 ODYSSEY frames and 8 CIRRUS frames.
  On these days CIRRUS has no frames at the quarter hours (docs/data.md, *Overlap between products*), so a CIRRUS
  hour has 8 frames of 5 min, not 12. The hourly sums are therefore taken per frame and scaled to the full hour
  (ODYSSEY x 4/4, CIRRUS x 12/8): the mean rate of the available frames, times one hour.
- **Interval:** 95% block bootstrap over the hours (blocks of 6 hours, 1000 draws, seed 0).

  uv run python scripts/nl_overlap_days.py

Writes results/h105/nl_overlap_days.json and prints the tables.
"""
from __future__ import annotations

import json

import numpy as np

from opera_ds.paths import DATA_DIR, RESULTS_DIR

H3 = RESULTS_DIR / "h3_level"
OUT = RESULTS_DIR / "h105"
THR = 0.1
FIRST, LAST = np.datetime64("2024-07-01T01:00"), np.datetime64("2024-07-05T06:00")
QUANTILES = (0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99)
BLOCK, DRAWS = 6, 1000
MIN_CELLS = 30


def country_cells():
    """{country: cells (n x 2)} for cells with the same country of the nearest radar in 6/2024 and 7/2024."""
    z = np.load(H3 / "crop_monthly.npz", allow_pickle=False)
    months = [tuple(int(v) for v in m) for m in z["months"]]
    c6, c7 = z["country"][months.index((2024, 6))], z["country"][months.index((2024, 7))]
    same = c6 == c7
    return {c: z["cells"][same & (c6 == c)] for c in sorted(set(c6[same])) if c not in ("", "None")}


def hourly(cells):
    """Hours kept and, on them, rain (mm) of ODYSSEY, CIRRUS and ERA5-Land on the given cells (hours x cells)."""
    import xarray as xr

    ody = np.load(H3 / "era5grid_odyssey_clean_crop_2024-07.npz")
    cir = np.load(H3 / "era5grid_cirrus_crop_2024-07.npz")
    he = np.array(ody["hour_end"], dtype="datetime64[m]")
    assert (he == np.array(cir["hour_end"], dtype="datetime64[m]")).all()
    keep = (he >= FIRST) & (he <= LAST) & (ody["frames"] == 4) & (cir["frames"] == 8)
    out = {}
    for name, z, key, full in (("ODYSSEY", ody, "rain_clean", 4), ("CIRRUS", cir, "rain", 12)):
        pos = {tuple(c): k for k, c in enumerate(z["cells"])}
        sel = np.array([pos.get(tuple(c), -1) for c in cells])
        r = z[key][keep][:, np.maximum(sel, 0)].astype(float) * full / z["frames"][keep][:, None]
        r[:, sel < 0] = np.nan
        out[name] = r
    era = xr.open_zarr(DATA_DIR / "era5land_bel.zarr", consolidated=False)
    hours = he[keep].astype("datetime64[ns]")
    assert (era["expver"].sel(valid_time=hours).values == 1).all(), "ERA5-Land not final on these hours"
    out["ERA5-Land"] = era["tp"].sel(valid_time=hours).values[:, cells[:, 0], cells[:, 1]].astype(float)
    good = np.isfinite(out["ODYSSEY"]) & np.isfinite(out["CIRRUS"]) & np.isfinite(out["ERA5-Land"])
    for k in out:
        out[k] = np.where(good, out[k], np.nan)
    return he[keep], out


def wet_counts(rain):
    wet = rain >= THR
    return {"wet_cell_hours": int(wet.sum()), "cell_hours": int(np.isfinite(rain).sum()),
            "hours_with_a_wet_cell": int(wet.any(1).sum()), "wet_hours_cells_ge_10pct": int((wet.mean(1) >= 0.1).sum())}


def qq(o, c, rows):
    """Ratio CIRRUS / ODYSSEY of the quantiles of the wet cell-hours, on the hours in rows."""
    a, b = o[rows], c[rows]
    a, b = a[a >= THR], b[b >= THR]
    if a.size < 10 or b.size < 10:
        return np.full(len(QUANTILES), np.nan)
    return np.quantile(b, QUANTILES) / np.quantile(a, QUANTILES)


def mean_ratio(o, c, rows):
    a, b = o[rows], c[rows]
    return b[b >= THR].mean() / a[a >= THR].mean()


def bootstrap(o, c, fn):
    rng = np.random.default_rng(0)
    nh = o.shape[0]
    starts = np.arange(0, nh - BLOCK + 1)
    nb = int(np.ceil(nh / BLOCK))
    draws = []
    for _ in range(DRAWS):
        rows = np.concatenate([np.arange(s, s + BLOCK) for s in rng.choice(starts, nb)])[:nh]
        draws.append(fn(o, c, rows))
    return np.nanpercentile(np.array(draws), [2.5, 97.5], axis=0)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    result = {"hours": None, "countries": {}}
    for country, cells in country_cells().items():
        if len(cells) < MIN_CELLS:
            continue
        hours, r = hourly(cells)
        o, c, e = r["ODYSSEY"], r["CIRRUS"], r["ERA5-Land"]
        allrows = np.arange(len(hours))
        res = {"cells": int(len(cells)), "wet": {k: wet_counts(v) for k, v in r.items()}}
        res["qq_ratio"] = qq(o, c, allrows).tolist()
        res["qq_ci"] = bootstrap(o, c, qq).tolist()
        cq = c[c >= THR]
        res["above_quantile"] = [{"cirrus_q_mm": float(np.quantile(cq, q)),
                                  "cell_hours": int((c >= np.quantile(cq, q)).sum()),
                                  "hours": int((c >= np.quantile(cq, q)).any(1).sum())} for q in QUANTILES]
        res["mean_wet_ratio"] = float(mean_ratio(o, c, allrows))
        res["mean_wet_ci"] = bootstrap(o, c, mean_ratio).tolist()
        res["radar_over_era5_log10"] = {k: float(np.log10(np.nanmean(np.where(v >= THR, v, np.nan))
                                                          / np.nanmean(np.where(e >= THR, e, np.nan))))
                                        for k, v in (("ODYSSEY", o), ("CIRRUS", c))}
        result["countries"][country] = res
        result["hours"] = [str(h) for h in hours]
    (OUT / "nl_overlap_days.json").write_text(json.dumps(result, indent=1))

    nl = result["countries"]["Netherlands"]
    print(f"Hours kept: {len(result['hours'])}, {result['hours'][0]} to {result['hours'][-1]}")
    print(f"\n1. Wet cell-hours over the {nl['cells']} Dutch cells, 1-5/7/2024 (>= {THR} mm)")
    for k, w in nl["wet"].items():
        print(f"  {k:10s} {w['wet_cell_hours']:6d} of {w['cell_hours']} cell-hours; "
              f"hours with a wet cell {w['hours_with_a_wet_cell']}, with >= 10% of cells wet {w['wet_hours_cells_ge_10pct']}")
    print("\n2. CIRRUS / ODYSSEY per quantile of the wet cell-hours, Netherlands, 1-5/7/2024")
    print("  quantile  ratio  [95% interval]   CIRRUS q (mm)  cell-hours above  hours above")
    for i, q in enumerate(QUANTILES):
        a = nl["above_quantile"][i]
        print(f"  {q:8.2f}  {nl['qq_ratio'][i]:5.2f}  [{nl['qq_ci'][0][i]:.2f}, {nl['qq_ci'][1][i]:.2f}]"
              f"   {a['cirrus_q_mm']:12.2f}  {a['cell_hours']:16d}  {a['hours']:11d}")
    print("\nControl: all countries, 1-5/7/2024")
    print("  country          cells  wet CIRRUS / ODYSSEY / ERA5  median ratio [95%]   mean wet ratio [95%]")
    for k, v in result["countries"].items():
        w = v["wet"]
        print(f"  {k:15s} {v['cells']:6d}  {w['CIRRUS']['wet_cell_hours']:6d} / {w['ODYSSEY']['wet_cell_hours']:6d} / "
              f"{w['ERA5-Land']['wet_cell_hours']:6d}   {v['qq_ratio'][2]:5.2f} [{v['qq_ci'][0][2]:.2f}, {v['qq_ci'][1][2]:.2f}]"
              f"   {v['mean_wet_ratio']:5.2f} [{v['mean_wet_ci'][0]:.2f}, {v['mean_wet_ci'][1]:.2f}]")


if __name__ == "__main__":
    main()
