"""Does our cleaning make part of the Dutch step? Overlap days 1-5/7/2024, both products on the same footing (#105,
review of #106 of 3/12/2026).

`scripts/nl_overlap_days.py` compares ODYSSEY cleaned as in H2 with CIRRUS as it is. Here the same comparison is run
with both products treated alike:

- raw ODYSSEY against raw CIRRUS;
- cleaned ODYSSEY against CIRRUS cleaned with the same H2 steps;
- raw ODYSSEY against cleaned CIRRUS;
- cleaned ODYSSEY against raw CIRRUS (the comparison of `nl_overlap_days.py`, as a check).

The hourly sums are recomputed from the frames of 1-5/7/2024 on the workstation, on every land ERA5-Land cell of the
crop, as `scripts/odyssey_clean_era5grid.py --crop`:

- **raw:** the field as it is, rain rate as everywhere (Marshall-Palmer from 7 dBZ, capped at 55 dBZ, values above
  70 dBZ as no rain);
- **cleaned** (`opera_ds.clean.clean_composite`): above 70 dBZ removed, Gabella filter, static mask switched with the
  radars listed that day.
  - ODYSSEY: the static mask of the last period (`static_mask_proposal_P3.npy`), radars and lists as in
    `odyssey_clean_era5grid.py`.
  - CIRRUS: the static mask of notebook 05, section 10, rebuilt from its monthly catalogues of 7-12/2024 (pixels with
    at least 55 dBZ in at least 1% of the valid times, or above 70 dBZ in at least 0.1%), radars from the OPERA radar
    database placed on the 1 km crop and listed from `nodes_cirrus_2024.csv`. The mask is built on months that
    include these days, so for CIRRUS it is in-sample (method.md, *First version on CIRRUS, July-December 2024*).

The recomputed cleaned ODYSSEY and raw CIRRUS are checked against the stored sums. Cells, hours, hourly scaling,
quantiles and intervals as in `nl_overlap_days.py`.

  uv run python scripts/nl_overlap_cleaning.py --processes 12

Writes results/h105/overlap_sums_<product>.npz (cached) and results/h105/nl_overlap_cleaning.json, prints the tables.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import importlib.util
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from opera_ds.paths import DATA_DIR, RESULTS_DIR

HERE = Path(__file__).resolve().parent
H2 = RESULTS_DIR / "h2_artefacts"
H3 = RESULTS_DIR / "h3_level"
OUT = RESULTS_DIR / "h105"
START = dt.datetime(2024, 7, 1)
NH = 5 * 24 + 6  # hours ending 1/7 01:00 ... 5/7 06:00
STEP_H = {"odyssey": 0.25, "cirrus": 5 / 60}


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def cirrus_mask() -> np.ndarray:
    f55 = val = g70 = 0.0
    for m in range(7, 13):
        z = np.load(H2 / "monthly" / f"catalogue_cirrus_2024-{m:02d}.npz")
        f55, val, g70 = f55 + z["freq"][-1].astype(float), val + z["valid"].astype(float), g70 + z["gt70"].astype(float)
    return ((f55 / np.maximum(val, 1)) >= 0.01) | ((g70 / np.maximum(val, 1)) >= 0.001)


def cirrus_radars(where) -> dict:
    from pyproj import Proj

    db = {r["odimcode"]: (float(r["longitude"]), float(r["latitude"]))
          for r in json.load(open(DATA_DIR / "opera_radars" / "OPERA_RADARS_DB_20261110.json", encoding="utf-8"))
          if r.get("odimcode") and r.get("longitude") and r.get("latitude")}
    nodes = set(pd.read_csv(H2 / "nodes_cirrus_2024.csv").node.str.strip("'"))
    p = Proj(where["projdef"])
    x0, y0 = p(float(where["UL_lon"]), float(where["UL_lat"]))
    out = {}
    for n in sorted(nodes & set(db)):
        x, y = p(*db[n])
        out[n] = ((y0 - y) / float(where["yscale"]), (x - x0) / float(where["xscale"]))
    return out


def listed(product: str) -> dict[int, set[str]]:
    name = "nodes_odyssey.csv" if product == "odyssey" else "nodes_cirrus_2024.csv"
    nd = pd.read_csv(H2 / name)
    nd = nd[nd.steps_listed >= 0.5 * nd.steps_day].assign(node=lambda x: x.node.str.strip("'"))
    return nd.groupby("day").node.apply(set).to_dict()


_STATE = {}


def _init(product: str):
    from opera_ds.clean import StaticMask
    from opera_ds.odim_io import read_odim_composite

    g = load("odyssey_clean_era5grid")
    first = read_odim_composite(files(product)[0], "DBZH")
    win, idx = g.crop_index(first.where, first.values.shape, g.land_cells())
    sel = idx >= 0
    cells, inv = np.unique(idx[sel], return_inverse=True)
    if product == "odyssey":
        radars = {k: (v["row"], v["col"]) for k, v in json.loads((H2 / "db_rowcol_odyssey_crop.json").read_text(
            encoding="utf-8")).items()}
        static = StaticMask(np.load(H2 / "static_mask_proposal_P3.npy").astype(bool), radars=radars, pixel_km=2.0)
    else:
        static = StaticMask(cirrus_mask(), radars=cirrus_radars(first.where), pixel_km=1.0)
    _STATE.update(product=product, win=win, sel=sel, cells=cells, inv=inv, static=static, listed=listed(product),
                  rain=g.rain)


def one(path: str):
    from opera_ds.clean import clean_composite
    from opera_ds.level import hour_index
    from opera_ds.odim_io import read_odim_composite

    s = _STATE
    try:
        f = read_odim_composite(path, "DBZH")
    except Exception:  # noqa: BLE001
        return None
    k = hour_index(f.time, START)
    if not 0 <= k < NH:
        return None
    a, b = int(f.where.get("crop_row0", 0)), int(f.where.get("crop_col0", 0))
    win = s["win"]
    sl = (slice(win[0] - a, win[1] - a), slice(win[2] - b, win[3] - b))
    dbz = f.to_field(0.0)
    clean = clean_composite(dbz, s["static"], s["listed"].get(int(f.time.strftime("%Y%m%d")), set()), gabella=True)
    out = {}
    n = len(s["cells"])
    for key, field in (("raw", dbz), ("clean", clean)):
        r = s["rain"](field[sl])[s["sel"]]
        ok = np.isfinite(r)
        out[key] = np.bincount(s["inv"][ok], weights=r[ok] * STEP_H[s["product"]], minlength=n)
        if key == "raw":
            out["cover"] = np.bincount(s["inv"][ok], minlength=n)
    return k, out


def files(product: str) -> list[str]:
    folder = DATA_DIR / f"{product}_bel" / "2024" / "07"
    return sorted(p for p in glob.glob(str(folder / "*.h5")) if "202407" in Path(p).name
                  and "20240701T0000" <= Path(p).name.split("@")[1][:13] <= "20240705T0600")


def sums(product: str, processes: int) -> dict:
    path = OUT / f"overlap_sums_{product}.npz"
    if path.exists():
        return dict(np.load(path))
    fl = files(product)
    _init(product)
    n = len(_STATE["cells"])
    acc = {k: np.zeros((NH, n)) for k in ("raw", "clean")}
    cover, frames = np.zeros((NH, n), np.int64), np.zeros(NH, np.int32)
    with ProcessPoolExecutor(processes, initializer=_init, initargs=(product,)) as ex:
        for res in ex.map(one, fl, chunksize=8):
            if res is None:
                continue
            k, o = res
            acc["raw"][k] += o["raw"]
            acc["clean"][k] += o["clean"]
            cover[k] += o["cover"]
            frames[k] += 1
    out = {f"rain_{k}": (v * frames[:, None] / np.maximum(cover, 1)).astype(np.float32) for k, v in acc.items()}
    cells = _STATE["cells"]
    nlon = load("odyssey_clean_era5grid").NLON
    hours = np.array([(START + dt.timedelta(hours=h + 1)).isoformat() for h in range(NH)])
    out.update(frames=frames, cover=cover, cells=np.stack([cells // nlon, cells % nlon], 1), hour_end=hours)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, **out)
    return out


def on_cells(z: dict, key: str, cells: np.ndarray, rows: np.ndarray, full: int) -> np.ndarray:
    pos = {tuple(c): i for i, c in enumerate(z["cells"])}
    sel = np.array([pos.get(tuple(c), -1) for c in cells])
    r = z[key][rows][:, np.maximum(sel, 0)].astype(float) * full / z["frames"][rows][:, None]
    r[:, sel < 0] = np.nan
    return r


def check(ody: dict, cir: dict):
    """Recomputed sums against the stored ones, on the hours and cells they share."""
    for name, z, key, stored, skey in (
            ("ODYSSEY cleaned", ody, "rain_clean", "era5grid_odyssey_clean_crop_2024-07.npz", "rain_clean"),
            ("CIRRUS raw", cir, "rain_raw", "era5grid_cirrus_crop_2024-07.npz", "rain")):
        s = np.load(H3 / stored)
        he = list(np.array(s["hour_end"], dtype="datetime64[m]"))
        rows = [he.index(h) for h in np.array(z["hour_end"], dtype="datetime64[m]")]
        pos = {tuple(c): i for i, c in enumerate(s["cells"])}
        both = [(i, pos[tuple(c)]) for i, c in enumerate(z["cells"]) if tuple(c) in pos]
        a = z[key][:, [i for i, _ in both]]
        b = s[skey][rows][:, [j for _, j in both]]
        same = z["frames"] == s["frames"][rows]
        d = np.abs(a[same] - b[same])
        print(f"check {name}: {len(both)} cells, {int(same.sum())} hours with the same frames, "
              f"max |difference| {np.nanmax(d):.2e} mm, total {np.nansum(a[same]):.1f} against {np.nansum(b[same]):.1f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--processes", type=int, default=8)
    args = ap.parse_args()
    d = load("nl_overlap_days")
    ody, cir = sums("odyssey", args.processes), sums("cirrus", args.processes)
    check(ody, cir)
    he = np.array(ody["hour_end"], dtype="datetime64[m]")
    assert (he == np.array(cir["hour_end"], dtype="datetime64[m]")).all()
    keep = (he >= d.FIRST) & (he <= d.LAST) & (ody["frames"] == 4) & (cir["frames"] == 8)
    rows = np.flatnonzero(keep)
    pairs = {"raw ODYSSEY / raw CIRRUS": ("rain_raw", "rain_raw"),
             "cleaned ODYSSEY / cleaned CIRRUS": ("rain_clean", "rain_clean"),
             "raw ODYSSEY / cleaned CIRRUS": ("rain_raw", "rain_clean"),
             "cleaned ODYSSEY / raw CIRRUS (as nl_overlap_days)": ("rain_clean", "rain_raw")}
    result = {"hours": [str(h) for h in he[rows]], "pairs": {}}
    for country, cells in d.country_cells().items():
        if len(cells) < d.MIN_CELLS:
            continue
        for label, (ko, kc) in pairs.items():
            o, c = on_cells(ody, ko, cells, rows, 4), on_cells(cir, kc, cells, rows, 12)
            good = np.isfinite(o) & np.isfinite(c)
            o, c = np.where(good, o, np.nan), np.where(good, c, np.nan)
            allrows = np.arange(len(rows))
            result["pairs"].setdefault(label, {})[country] = {
                "cells": int(len(cells)),
                "wet": {"ODYSSEY": d.wet_counts(o), "CIRRUS": d.wet_counts(c)},
                "qq_ratio": d.qq(o, c, allrows).tolist(), "qq_ci": d.bootstrap(o, c, d.qq).tolist(),
                "mean_wet_ratio": float(d.mean_ratio(o, c, allrows)),
                "mean_wet_ci": d.bootstrap(o, c, d.mean_ratio).tolist()}
    (OUT / "nl_overlap_cleaning.json").write_text(json.dumps(result, indent=1))

    print(f"\nHours kept: {len(rows)}, {result['hours'][0]} to {result['hours'][-1]}")
    for label, per in result["pairs"].items():
        nl = per["Netherlands"]
        print(f"\n{label}, Netherlands ({nl['cells']} cells), wet cell-hours ODYSSEY "
              f"{nl['wet']['ODYSSEY']['wet_cell_hours']}, CIRRUS {nl['wet']['CIRRUS']['wet_cell_hours']}")
        print("  quantile  " + "  ".join(f"{q:>17.2f}" for q in d.QUANTILES))
        print("  ratio     " + "  ".join(f"{r:5.2f} [{a:.2f}, {b:.2f}]" for r, a, b in
                                         zip(nl["qq_ratio"], nl["qq_ci"][0], nl["qq_ci"][1])))
        print("  country          median ratio [95%]   mean wet ratio [95%]")
        for k, v in per.items():
            print(f"  {k:15s}  {v['qq_ratio'][2]:5.2f} [{v['qq_ci'][0][2]:.2f}, {v['qq_ci'][1][2]:.2f}]"
                  f"   {v['mean_wet_ratio']:5.2f} [{v['mean_wet_ci'][0]:.2f}, {v['mean_wet_ci'][1]:.2f}]")


if __name__ == "__main__":
    main()
