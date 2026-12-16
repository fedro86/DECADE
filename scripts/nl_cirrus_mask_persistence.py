"""Are the Dutch pixels of the CIRRUS static mask fixed in time? (#105, review of #106 of 4/12/2026)

The static mask of notebook 05, section 10 (pixels with >= 55 dBZ in >= 1% of the valid times, or > 70 dBZ in >= 0.1%,
7-12/2024) is rebuilt as in `nl_overlap_cleaning.py`. For its pixels whose nearest radar listed in 7/2024 is Dutch:
the monthly share of times with >= 55 dBZ in 7-12/2024 (the months the mask is built on) and in 2025 (out of sample,
the yearly catalogue of notebook 05), against the other Dutch pixels at a similar distance from the radar (within
20 km of the median distance of the mask pixels).

  uv run python scripts/nl_cirrus_mask_persistence.py
"""
import glob
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from opera_ds.paths import DATA_DIR, RESULTS_DIR

spec = importlib.util.spec_from_file_location("c", Path(__file__).with_name("nl_overlap_cleaning.py"))
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
from opera_ds.odim_io import read_odim_composite  # noqa: E402

mask = c.cirrus_mask()
first = read_odim_composite(sorted(glob.glob(str(DATA_DIR / "cirrus_bel" / "2024" / "07" / "*.h5")))[0], "DBZH")
radars = c.cirrus_radars(first.where)
db = {r["odimcode"]: r["country"] for r in json.load(open(DATA_DIR / "opera_radars" / "OPERA_RADARS_DB_20261110.json",
                                                          encoding="utf-8")) if r.get("odimcode")}
nd = pd.read_csv(RESULTS_DIR / "h2_artefacts" / "nodes_cirrus_2024.csv")
nd = nd[(nd.day // 100) == 202407]
days = nd.day.nunique()
act = nd[nd.steps_listed >= 0.5 * nd.steps_day].groupby("node").day.nunique()
active = [n for n, k in act.items() if k >= 0.8 * days and n in radars]
ny, nx = mask.shape
yy, xx = np.mgrid[0:ny, 0:nx]
d = np.array([np.hypot(yy - radars[n][0], xx - radars[n][1]) for n in active])
near = np.array(active)[d.argmin(0)]
dist = d.min(0)
dutch = np.isin(near, [n for n in active if db.get(n) == "Netherlands"])
print("Dutch radars:", [n for n in active if db.get(n) == "Netherlands"], "; Dutch pixels", int(dutch.sum()),
      "; Dutch mask pixels", int((mask & dutch).sum()), "of", int(mask.sum()))
m = mask & dutch
print("distance to the nearest radar of the Dutch mask pixels (km): quartiles", np.percentile(dist[m], [25, 50, 75]).round(0))

rows = []
for ym in [f"2024-{k:02d}" for k in range(7, 13)]:
    z = np.load(RESULTS_DIR / "h2_artefacts" / "monthly" / f"catalogue_cirrus_{ym}.npz")
    s55 = z["freq"][-1] / np.maximum(z["valid"], 1)
    rows.append((ym, s55))
z = np.load(RESULTS_DIR / "h2_artefacts" / "catalogue_cirrus_2025.npz")
rows.append(("2025 (out of sample)", z["freq"][-1] / np.maximum(z["valid"], 1)))
ring = dutch & ~mask & (np.abs(dist - np.median(dist[m])) < 20)
print("\nshare of times >= 55 dBZ: Dutch mask pixels (median, share of them >= 1%) | other Dutch pixels at similar distance (median, 99th pct)")
for ym, s in rows:
    print(f"  {ym:22s} {np.median(s[m]):.4f}  {np.mean(s[m] >= 0.01):.2f} | {np.median(s[ring]):.5f}  {np.percentile(s[ring], 99):.4f}")
s25 = rows[-1][1]
print(f"\nDutch mask pixels still >= 1% in 2025: {np.mean(s25[m] >= 0.01):.2f}; >= 0.5%: {np.mean(s25[m] >= 0.005):.2f}")
monthly = np.array([s[m] for _, s in rows[:-1]])
print(f"months (of 6) with >= 1% at each Dutch mask pixel: median {np.median((monthly >= 0.01).sum(0)):.0f};"
      f" share of pixels with all 6: {np.mean((monthly >= 0.01).all(0)):.2f}")
