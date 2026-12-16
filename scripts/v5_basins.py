"""Belgian basins hit by the D3 test events: basin-mean rain on CIRRUS, to prepare the proposal of V5 (#42).

- **Basins:** HydroBASINS v1c, Europe, Pfafstetter levels 8, 9 and 10 (Lehner and Grill 2013), from
  data/basins/hybas_eu_levNN_v1c.shp (docs/data.md, *Derived datasets*). A basin is kept when at least half of its
  area is in Belgium (Natural Earth 1:10m border); the half is ours. Each 1 km pixel of the CIRRUS grid goes to the
  basin that contains its centre.
- **Rain:** the store of the test months (`data/stores/cirrus_d3.zarr`, D4: CIRRUS with the fixed clutter filled),
  read as rain rate with IRENE's Marshall–Palmer table (`archive.rr_lut`), as V1 reads it (`opera_ds.nowcast`). A
  basin mean is taken over the pixels inside coverage; a missing frame counts as no rain.
- **Per event and basin:** the highest basin-mean 1 h sum (any 12 consecutive frames, across midnight within the
  event), the basin-mean event sum, and the highest pixel 1 h sum inside the basin.

  uv run python scripts/v5_basins.py --store data/stores/cirrus_d3.zarr --processes 8
  uv run python scripts/v5_basins.py --summary

Writes results/v5_basins/basins_levNN.csv (the basins kept) and results/v5_basins/event_basins_levNN.csv.
"""

import argparse
import os
from multiprocessing import Pool

import numpy as np
import pandas as pd

import zarr

from opera_ds import archive, nowcast
from opera_ds.paths import DATA_DIR, REPO_DIR, RESULTS_DIR

OUT = RESULTS_DIR / "v5_basins"
LEVELS = (8, 9, 10)
SHARE_IN = 0.5                                   # ours: a basin belongs to Belgium if half of it is inside
MIN_KM2 = 50                                     # ours: the summary leaves out slivers along the border and coast
BOX_LONLAT = (2.0, 49.0, 7.0, 52.0)              # wide box around Belgium, to read the shapefiles faster


def full_grid(store):
    """`where` of the full 1 km CIRRUS grid, and the crop offsets of the store."""
    w = zarr.open_group(store, mode="r").attrs["grid"]
    return ({"projdef": w["projdef"], "UL_lon": float(w["full_UL_lon"]), "UL_lat": float(w["full_UL_lat"]),
             "xscale": float(w["xscale"]), "yscale": float(w["yscale"]),
             "xsize": int(w["full_xsize"]), "ysize": int(w["full_ysize"])}, (int(w["crop_row0"]), int(w["crop_col0"])))


def belgium(where):
    import importlib.util

    from pyproj import Proj
    from shapely import transform

    spec = importlib.util.spec_from_file_location("mrm", REPO_DIR / "scripts" / "make_region_mask.py")
    mrm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mrm)
    g = mrm.country_geometry("BEL", str(DATA_DIR / "naturalearth"), download=False)
    p = Proj(where["projdef"])
    return transform(g, lambda c: np.column_stack(p(c[:, 0], c[:, 1])))


def basins(level, where, bel):
    """Basins of one level with at least SHARE_IN of their area in Belgium, projected on the grid."""
    import shapefile  # pyshp
    from pyproj import Proj
    from shapely import transform
    from shapely.geometry import shape

    p = Proj(where["projdef"])
    r = shapefile.Reader(str(DATA_DIR / "basins" / f"hybas_eu_lev{level:02d}_v1c.shp"))
    fields = [f[0] for f in r.fields[1:]]
    x0, y0, x1, y1 = BOX_LONLAT
    rows = []
    for sr in r.iterShapeRecords():
        b = sr.shape.bbox
        if b[2] < x0 or b[0] > x1 or b[3] < y0 or b[1] > y1:
            continue
        g = transform(shape(sr.shape.__geo_interface__), lambda c: np.column_stack(p(c[:, 0], c[:, 1])))
        share = g.intersection(bel).area / g.area
        if share >= SHARE_IN:
            rec = dict(zip(fields, sr.record))
            rows.append({"hybas_id": int(rec["HYBAS_ID"]), "sub_area_km2": float(rec["SUB_AREA"]),
                         "up_area_km2": float(rec["UP_AREA"]), "share_in_belgium": round(share, 3), "geom": g})
    return rows


def label_grid(rows, where):
    """Basin index (0..n-1) of every pixel of the full grid, -1 outside; the box (r0, r1, c0, c1) of the basins."""
    from pyproj import Proj
    from shapely import contains_xy

    x0, y0 = Proj(where["projdef"])(where["UL_lon"], where["UL_lat"])
    s = where["xscale"]
    lab = np.full((where["ysize"], where["xsize"]), -1, np.int32)
    for i, row in enumerate(rows):
        minx, miny, maxx, maxy = row["geom"].bounds
        c0, c1 = int((minx - x0) // s), int((maxx - x0) // s) + 1
        r0, r1 = int((y0 - maxy) // s), int((y0 - miny) // s) + 1
        X, Y = np.meshgrid(x0 + (np.arange(c0, c1) + 0.5) * s, y0 - (np.arange(r0, r1) + 0.5) * s)
        inside = contains_xy(row["geom"], X, Y)
        sub = lab[r0:r1, c0:c1]
        sub[inside] = i
    rr, cc = np.nonzero(lab >= 0)
    return lab, (int(rr.min()), int(rr.max()) + 1, int(cc.min()), int(cc.max()) + 1)


def event_basins(args):
    """Per basin of each label grid: highest basin-mean 1 h sum, event sum, highest pixel 1 h sum."""
    ev, start, end, labs, box, store, crop = args
    g = zarr.open_group(store, mode="r")
    times = nowcast.frame_times(g)
    i0, i1 = int(np.searchsorted(times, start)), int(np.searchsorted(times, end))
    R0, R1, C0, C1 = box[0] - crop[0], box[1] - crop[0], box[2] - crop[1], box[3] - crop[1]
    lut = archive.rr_lut()
    valid = g["valid"][i0:i1]
    nstep = i1 - i0
    mean = {lv: np.zeros((nstep, n)) for lv, (lab, n) in labs.items()}
    acc = np.zeros((nstep, R1 - R0, C1 - C0), np.float32)
    for k in range(nstep):
        if not valid[k]:
            continue                                  # missing frame: no rain
        mm = lut[g["DBZH"][i0 + k, R0:R1, C0:C1]] * (archive.STEP_MIN / 60)
        ok = np.isfinite(mm)
        acc[k] = np.where(ok, mm, 0.0)
        for lv, (lab, n) in labs.items():
            m = (lab >= 0) & ok
            with np.errstate(invalid="ignore"):
                mean[lv][k] = np.nan_to_num(np.bincount(lab[m], mm[m], n) / np.bincount(lab[m], minlength=n))
    cs = np.cumsum(acc, 0)
    h1pix = (cs[11:] - np.concatenate([np.zeros((1,) + cs.shape[1:], np.float32), cs[:-12]])).max(0)
    out = []
    for lv, (lab, n) in labs.items():
        c = np.cumsum(mean[lv], 0)
        h1 = (c[11:] - np.concatenate([np.zeros((1, n)), c[:-12]])).max(0)
        m = lab >= 0
        pmax = np.zeros(n)
        np.maximum.at(pmax, lab[m], h1pix[m])
        for i in range(n):
            out.append({"level": lv, "event": ev, "basin": i, "frames": int(valid.sum()), "frames_expected": nstep,
                        "h1_mean_max_mm": round(float(h1[i]), 2), "event_mean_mm": round(float(c[-1, i]), 2),
                        "h1_pixel_max_mm": round(float(pmax[i]), 1)})
    return out


def build(store, processes):
    OUT.mkdir(parents=True, exist_ok=True)
    where, crop = full_grid(store)
    bel = belgium(where)
    labs, boxes = {}, []
    for lv in LEVELS:
        rows = basins(lv, where, bel)
        lab, box = label_grid(rows, where)
        npx = np.bincount(lab[lab >= 0], minlength=len(rows))
        pd.DataFrame([{k: v for k, v in r.items() if k != "geom"} | {"basin": i, "pixels_1km": int(npx[i])}
                      for i, r in enumerate(rows)]).to_csv(OUT / f"basins_lev{lv:02d}.csv", index=False)
        labs[lv], boxes = (lab, len(rows)), boxes + [box]
    box = (min(b[0] for b in boxes), max(b[1] for b in boxes), min(b[2] for b in boxes), max(b[3] for b in boxes))
    labs = {lv: (lab[box[0]:box[1], box[2]:box[3]], n) for lv, (lab, n) in labs.items()}
    ev = pd.read_csv(REPO_DIR / "configs" / "test_events.csv", parse_dates=["start_utc", "end_utc"])
    jobs = [(int(e.event), e.start_utc.to_pydatetime(), e.end_utc.to_pydatetime(), labs, box, store, crop)
            for e in ev.itertuples()]
    with Pool(processes) as pool:
        res = [r for rr in pool.map(event_basins, jobs, chunksize=1) for r in rr]
    df = pd.DataFrame(res)
    for lv in LEVELS:
        df[df.level == lv].drop(columns="level").to_csv(OUT / f"event_basins_lev{lv:02d}.csv", index=False)


def summary(thresholds=(10.0, 20.0)):
    """Per level: the basins of at least MIN_KM2, and per event how many reach each basin-mean 1 h threshold."""
    for lv in LEVELS:
        b = pd.read_csv(OUT / f"basins_lev{lv:02d}.csv")
        b = b[b.sub_area_km2 >= MIN_KM2]
        e = pd.read_csv(OUT / f"event_basins_lev{lv:02d}.csv")
        e = e[e.basin.isin(b.basin)]
        q = b.sub_area_km2.quantile([0, 0.25, 0.5, 0.75, 1]).round(0).astype(int).tolist()
        print(f"\nlevel {lv}: {len(b)} basins of at least {MIN_KM2} km2; area min, quartiles, max (km2) {q}; "
              f"{(b.sub_area_km2 < 100).sum()} below 100 km2")
        rows = []
        for k, g in e.groupby("event"):
            r = {"event": k, "frames": f"{g.frames.iloc[0]}/{g.frames_expected.iloc[0]}"}
            for t in thresholds:
                r[f"basins_1h>={t:g}mm"] = int((g.h1_mean_max_mm >= t).sum())
            r["median_h1_mm"] = round(float(g.h1_mean_max_mm.median()), 1)
            rows.append(r)
        print(pd.DataFrame(rows).to_string(index=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--store", default=str(DATA_DIR / "stores" / "cirrus_d3.zarr"))
    ap.add_argument("--processes", type=int, default=os.cpu_count() // 2)
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    if not a.summary:
        build(a.store, a.processes)
    summary()


if __name__ == "__main__":
    main()
