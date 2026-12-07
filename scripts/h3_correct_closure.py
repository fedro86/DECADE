"""Closure test of the level correction (H3, #20): does the shift in dBZ on the pixels give back the intensity
offset on the ERA5-Land cell-hours?

The offsets of `opera_ds.correct` were estimated on hourly sums over the Belgian ERA5-Land cells (docs/method.md,
*Volume or intensity* and *Level on the intensity*). They are applied as one shift in dBZ on the 2 km / 15 min
pixels, where the rain threshold (7 dBZ) and the cap (55 dBZ) make the effect not exactly a factor k. This
script sums each month twice, uncorrected and corrected, the same way, and compares the two:

- intensity: log10 of the ratio of the mean rain of the wet cell-hours (at least 0.1 mm), corrected / uncorrected,
  each over its own wet cell-hours, as in the trial; it should equal log10 k of the period;
- frequency: log10 of the ratio of the wet cell-hours, corrected / uncorrected: echoes below the rain threshold
  and hours below 0.1 mm become wet, so part of the shift goes here;
- volume: log10 of the ratio of the totals.

ERA5-Land is the same on both sides, so it cancels: the residual of the intensity offset against CIRRUS D after
the correction is log10 k minus the measured intensity change.

Cleaning: as in `scripts/odyssey_clean_era5grid.py` (#96), where the offsets were estimated: values above 70 dBZ,
the Gabella filter and the static mask of the period (`opera_ds.clean.clean_composite`), read from
`results/h2_artefacts/` (`static_mask_proposal_P<k>.npy`, `db_rowcol_odyssey_crop.json`, `nodes_odyssey.csv`), each
masked pixel switched on with its radar listed that day. With --no-static the mask is left out (first run, on a PC
without those files); the closure then is not on the pixels of the estimation. Rain rate: `opera_ds.clean.rain_rate`
(Marshall-Palmer from 7 dBZ, capped at 55 dBZ). The cells and hours are built as in
`scripts/odyssey_clean_era5grid.py` (#96): each 15 min frame closes the hour that ends at or after its label,
so the frame at 00:00 of the 1st closes the last hour of the month before (`opera_ds.level.hour_index`);
per cell and hour, the mean rain of its covered Belgian pixels times the number of frames of the hour.

Whole crop with the offsets per country (--crop, asked on #100, 1/12/2026). The same sums on every ERA5-Land land
cell of the crop, as `scripts/odyssey_clean_era5grid.py --crop`, with the correction of archive v1: each pixel takes
the offset of the country of its nearest radar, among the radars listed on at least 80% of the days of the month,
from `results/h3_level/level_offsets_by_country.csv` (`opera_ds.correct.CountryOffsets`, `offset_map`; table of
`scripts/crop_offsets.py --write-table`). Each cell stores the country of its own nearest radar, as in
`scripts/crop_offsets.py`, and the mean log10 k of its pixels. The table is given for the whole crop and for each
country, on the cells fully covered of `crop_monthly.npz`, with the log10 k applied there (mean over the wet
cell-hours).

  uv run python scripts/h3_correct_closure.py --months 2014-01:2014-12 2017-01:2017-12 2021-01:2021-12
  uv run python scripts/h3_correct_closure.py --summary
  uv run python scripts/h3_correct_closure.py --crop --months 2014-01:2014-12 2017-01:2017-12 2021-01:2021-12
  uv run python scripts/h3_correct_closure.py --crop --cirrus-mask --months 2014-01:2014-12 2017-01:2017-12 \
      2021-01:2021-12

With --cirrus-mask (H10, #108) the offsets per country are those against CIRRUS with its fixed clutter filled
(`level_offsets_by_country_cirrusmask.csv`, from `scripts/crop_offsets.py --cirrus-mask --write-table`).

Writes results/h3_level/closure_<YYYY-MM>.npz (closure-nostatic_<YYYY-MM>.npz with --no-static, closure-crop_ with
--crop), skips the months already written, and prints the table.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

from opera_ds.paths import DATA_DIR, RESULTS_DIR

OUT = RESULTS_DIR / "h3_level"
H2 = RESULTS_DIR / "h2_artefacts"
LAT_N, LON_W, STEP, NLAT, NLON = 55.0, -3.9, 0.1, 95, 158     # ERA5-Land grid of data/era5land_bel.zarr
STEP_H = 0.25
WET_MM = 0.1
TABLE = OUT / "level_offsets_by_country.csv"


def belgian_window():
    """Window of the ODYSSEY crop (rows, cols at 2 km) and its Belgian pixels, from the 1 km Belgium mask."""
    mask = np.load(DATA_DIR / "mask_BEL_1km.npy")
    r, c = np.where(mask.any(1))[0], np.where(mask.any(0))[0]
    r0, r1 = r[0] // 2 * 2, (r[-1] + 2) // 2 * 2
    c0, c1 = c[0] // 2 * 2, (c[-1] + 2) // 2 * 2
    m1 = mask[r0:r1, c0:c1]
    m2 = m1.reshape(m1.shape[0] // 2, 2, m1.shape[1] // 2, 2).sum((1, 3)) >= 2
    return (r0 // 2, r1 // 2, c0 // 2, c1 // 2), m2


def cell_index(where, win, m):
    """ERA5-Land cell (flat index) of each pixel centre of the window, nearest cell centre; -1 if not Belgian."""
    from pyproj import Proj

    from opera_ds.bridge import cell_index as bridge_cell_index

    p = Proj(where["projdef"])
    sx, sy = float(where["xscale"]), float(where["yscale"])
    xu, yu = p(float(where["UL_lon"]), float(where["UL_lat"]))
    a, b = int(where.get("crop_row0", 0)), int(where.get("crop_col0", 0))
    rr, cc = np.mgrid[win[0] - a:win[1] - a, win[2] - b:win[3] - b]
    lon, lat = p(xu + (cc + 0.5) * sx, yu - (rr + 0.5) * sy, inverse=True)
    elat = np.round(LAT_N - STEP * np.arange(NLAT), 4)
    elon = np.round(LON_W + STEP * np.arange(NLON), 4)
    return np.where(m, bridge_cell_index(elat, elon, lat, lon), -1)


def prefix(static: bool, crop: bool = False, cirrus_mask: bool = False, boost: str | None = None) -> str:
    return ("closure" if static else "closure-nostatic") + ("-crop" if crop else "") + (
        "-cirrusmask" if cirrus_mask else "") + (f"-boost-{boost.replace(':', '-').replace(' ', '')}" if boost else "")


def boosted(offsets, boost: str):
    """H10 (#108), the run *with* a further correction: `boost` = "country:period:factor" multiplies the log10 k of
    that country in that period by factor (a larger shift, chosen so that the intensity reaches k); the rest as is."""
    import dataclasses

    from opera_ds.correct import PERIOD_NAMES

    country, period, factor = boost.split(":")
    i = PERIOD_NAMES.index(period)
    by = dict(offsets.by_country)
    v = list(by[country])
    v[i] = v[i] * float(factor)
    by[country] = tuple(v)
    return dataclasses.replace(offsets, by_country=by, name=offsets.name + f"-boost-{country}-{period}-x{factor}")


def table(cirrus_mask: bool = False):
    """The offsets per country: against CIRRUS as it is, or (H10, #108) against CIRRUS with its fixed clutter
    filled, written by `scripts/crop_offsets.py --cirrus-mask --write-table`."""
    return OUT / ("level_offsets_by_country_cirrusmask.csv" if cirrus_mask else "level_offsets_by_country.csv")


def land_cells() -> np.ndarray:
    """Flat indices of the land cells of the ERA5-Land grid (the sea is NaN), as scripts/odyssey_clean_era5grid.py."""
    import xarray as xr

    era = xr.open_zarr(DATA_DIR / "era5land_bel.zarr", consolidated=False)
    assert era.sizes["latitude"] == NLAT and era.sizes["longitude"] == NLON
    return np.flatnonzero(np.isfinite(era["tp"].isel(valid_time=12).values).ravel())


def crop_index(where, shape, land):
    """Whole crop, as scripts/odyssey_clean_era5grid.py: window of the file, the ERA5-Land land cell of each pixel
    centre (-1 beyond half a cell from the nearest centre or over the sea), and the pixel centres (lon, lat)."""
    from pyproj import Proj

    a, b = int(where.get("crop_row0", 0)), int(where.get("crop_col0", 0))
    win = (a, a + shape[0], b, b + shape[1])
    idx = cell_index(where, win, np.ones(shape, bool))
    p = Proj(where["projdef"])
    sx, sy = float(where["xscale"]), float(where["yscale"])
    xu, yu = p(float(where["UL_lon"]), float(where["UL_lat"]))
    rr, cc = np.mgrid[0:shape[0], 0:shape[1]]
    lon, lat = p(xu + (cc + 0.5) * sx, yu - (rr + 0.5) * sy, inverse=True)
    clat, clon = LAT_N - STEP * (idx // NLON), LON_W + STEP * (idx % NLON)
    inside = (np.abs(lat - clat) <= STEP / 2 + 1e-9) & (np.abs(lon - clon) <= STEP / 2 + 1e-9)
    return win, np.where(inside & np.isin(idx, land), idx, -1), lon, lat


def active_radars(y: int, m: int) -> dict[str, tuple[float, float, str]]:
    """{odim code: (lon, lat, country)} of the radars listed (at least half of the day's time steps) on at least 80%
    of the days of the month, positions from the OPERA radar database of 10/11/2026, as scripts/crop_offsets.py."""
    import pandas as pd

    nd = pd.read_csv(H2 / "nodes_odyssey.csv")
    nd = nd[nd.day // 100 == y * 100 + m]
    listed = nd[nd.steps_listed >= 0.5 * nd.steps_day].groupby("node").day.nunique()
    act = set(listed[listed >= 0.8 * nd.day.nunique()].index)
    db = json.load(open(DATA_DIR / "opera_radars" / "OPERA_RADARS_DB_20261110.json", encoding="utf-8"))
    return {r["odimcode"]: (float(r["longitude"]), float(r["latitude"]), r["country"]) for r in db
            if r.get("odimcode") in act and r.get("longitude") and r.get("latitude")}


def listed_by_day() -> dict[int, set[str]]:
    """Radars listed in at least half of the day's time steps, per day (YYYYMMDD), as scripts/odyssey_clean_era5grid.py."""
    import pandas as pd

    nd = pd.read_csv(H2 / "nodes_odyssey.csv")
    nd = nd[nd.steps_listed >= 0.5 * nd.steps_day]
    return nd.groupby("day").node.apply(set).to_dict()


def static_mask(period: int):
    """Static mask of H2 for period index `period` (0 = A), on the 2 km crop, with the radars of the crop."""
    from opera_ds.clean import StaticMask

    radars = {k: (v["row"], v["col"]) for k, v in json.loads((H2 / "db_rowcol_odyssey_crop.json").read_text()).items()}
    mask = np.load(H2 / f"static_mask_proposal_P{period + 1}.npy").astype(bool)
    return StaticMask(mask, radars=radars, pixel_km=2.0)


def month(ym: str, static: bool = True, crop: bool = False, cirrus_mask: bool = False,
          boost: str | None = None) -> str:
    from opera_ds.clean import clean_composite, rain_rate
    from opera_ds.correct import (MP_B, V1, CountryOffsets, correct_composite, nearest_radar_country, offset_map,
                                  period_index, shift_dbz)
    from opera_ds.level import hour_index, month_files, month_hours
    from opera_ds.odim_io import read_odim_composite

    path = OUT / f"{prefix(static, crop, cirrus_mask, boost)}_{ym}.npz"
    if path.exists():
        return f"{ym}: already written"
    y, m = map(int, ym.split("-"))
    p = period_index(dt.datetime(y, m, 1))
    mask, listed = (static_mask(p), listed_by_day()) if static else (None, {})
    files = month_files(DATA_DIR / "odyssey_bel", y, m)
    start, nh = month_hours(y, m)
    if crop:
        land, radars = land_cells(), active_radars(y, m)
        offsets = CountryOffsets.from_csv(table(cirrus_mask), name="h3-intensity-v1-by-country"
                                          + ("-cirrusmask" if cirrus_mask else ""))
        if boost:
            offsets = boosted(offsets, boost)
    else:
        win, m2 = belgian_window()
    idx = None
    frames = np.zeros(nh, np.int32)
    bad = 0
    for fp in files:
        try:
            f = read_odim_composite(fp, "DBZH")
        except Exception:  # noqa: BLE001
            bad += 1
            continue
        if idx is None:
            if crop:
                win, idx, lon, lat = crop_index(f.where, f.values.shape, land)
            else:
                idx = cell_index(f.where, win, m2)
            sel = idx >= 0
            cells, inv = np.unique(idx[sel], return_inverse=True)
            sums = {k: np.zeros((nh, len(cells))) for k in ("raw", "corr")}
            cover = np.zeros((nh, len(cells)), np.int64)
            if crop:
                # per pixel: country of the nearest radar and its offset; the period is the same all month, so the
                # shift field is built once (what correct_composite does on each frame)
                log10_k, _ = offset_map(dt.datetime(y, m, 1), offsets, nearest_radar_country(lon, lat, radars))
                shift = (10.0 * MP_B * log10_k).astype(np.float64)
                npix = np.bincount(inv, minlength=len(cells))
                cell_k = np.bincount(inv, weights=log10_k[sel], minlength=len(cells)) / npix
                cell_country = nearest_radar_country(LON_W + STEP * (cells % NLON), LAT_N - STEP * (cells // NLON),
                                                     radars).astype(str)
        k = hour_index(f.time, start)
        if not 0 <= k < nh:
            continue
        day = int(f.time.strftime("%Y%m%d"))
        clean = clean_composite(f.to_field(0.0), mask, listed.get(day, set()), gabella=True)
        corr = shift_dbz(clean, shift) if crop else correct_composite(clean, f.time, V1)
        a, b = int(f.where.get("crop_row0", 0)), int(f.where.get("crop_col0", 0))
        s = (slice(win[0] - a, win[1] - a), slice(win[2] - b, win[3] - b))
        for key, field in (("raw", clean), ("corr", corr)):
            z = field[s][sel]
            ok = np.isfinite(z)
            sums[key][k] += np.bincount(inv[ok], weights=rain_rate(z[ok]) * STEP_H, minlength=len(cells))
            if key == "raw":
                cover[k] += np.bincount(inv[ok], minlength=len(cells))
        frames[k] += 1
    if idx is None:
        return f"{ym}: no readable file"
    out = {f"rain_{key}": (v * frames[:, None] / np.maximum(cover, 1)).astype(np.float32) for key, v in sums.items()}
    extra = dict(country=cell_country, log10_k=cell_k, npix=npix) if crop else {}
    np.savez_compressed(path, frames=frames, cover=cover, period=p, n_bad=bad,
                        cells=np.stack([cells // NLON, cells % NLON], 1), **extra, **out)
    return (f"{ym}: {len(files)} files, period {'ABC'[p]}, {bad} unreadable, static mask {'on' if static else 'off'}"
            + (f", {len(cells)} cells, {len(radars)} radars" if crop else ""))


def split(raw: np.ndarray, corr: np.ndarray) -> dict:
    """log10 ratios corrected / uncorrected of the wet cell-hours, their mean rain and the total."""
    wr, wc = raw >= WET_MM, corr >= WET_MM
    return {
        "frequency": np.log10(wc.sum() / wr.sum()),
        "intensity": np.log10(corr[wc].mean() / raw[wr].mean()),
        "volume": np.log10(corr.sum() / raw.sum()),
        "wet_raw": int(wr.sum()),
    }


def summary(static: bool = True) -> None:
    from opera_ds.correct import V1

    print(f"static mask {'on' if static else 'off'}")
    by_period: dict[int, list] = {}
    for fp in sorted(OUT.glob(f"{prefix(static)}_*.npz")):
        z = np.load(fp)
        ok = z["frames"] > 0
        raw, corr = z["rain_raw"][ok].ravel(), z["rain_corr"][ok].ravel()
        good = np.isfinite(raw) & np.isfinite(corr)
        by_period.setdefault(int(z["period"]), []).append((fp.stem[-7:], raw[good], corr[good]))
    print("period | months | log10 k applied | intensity | residual (k - intensity) | frequency | volume | "
          "monthly intensity, min to max")
    for p in sorted(by_period):
        rows = by_period[p]
        raw = np.concatenate([r for _, r, _ in rows])
        corr = np.concatenate([c for _, _, c in rows])
        s = split(raw, corr)
        mon = [split(r, c)["intensity"] for _, r, c in rows if (r >= WET_MM).any()]
        k = V1.log10_k[p]
        print(f"{'ABC'[p]} | {rows[0][0]} to {rows[-1][0]} ({len(rows)}) | {k:+.4f} | {s['intensity']:+.4f} | "
              f"{k - s['intensity']:+.4f} | {s['frequency']:+.4f} | {s['volume']:+.4f} | "
              f"{min(mon):+.4f} to {max(mon):+.4f}")


def crop_summary(static: bool = True, cirrus_mask: bool = False, boost: str | None = None) -> None:
    """Closure on the whole crop, per period, for the whole crop and each country of the nearest radar."""
    full = {tuple(c) for c in np.load(OUT / "crop_monthly.npz")["cells"]}
    print(f"whole crop, offsets per country ({table(cirrus_mask).name}), static mask {'on' if static else 'off'}, "
          f"{len(full)} cells fully covered")
    rows: dict[tuple[int, str], list] = {}
    for fp in sorted(OUT.glob(f"{prefix(static, True, cirrus_mask, boost)}_*.npz")):
        z = np.load(fp)
        ok = z["frames"] > 0
        keep = np.array([tuple(c) in full for c in z["cells"]])
        country = z["country"]
        for name, mem in [("whole crop", keep)] + [(c, keep & (country == c)) for c in sorted(set(country[keep]))]:
            raw, corr = z["rain_raw"][ok][:, mem], z["rain_corr"][ok][:, mem]
            k = np.broadcast_to(z["log10_k"][mem], raw.shape)
            good = np.isfinite(raw) & np.isfinite(corr)
            rows.setdefault((int(z["period"]), name), []).append(
                (fp.stem[-7:], int(mem.sum()), raw[good], corr[good], k[good]))
    print("period | group | cells | months | log10 k applied | intensity | residual (k - intensity) | frequency | "
          "volume | monthly intensity, min to max")
    for (p, name), r in sorted(rows.items(), key=lambda kv: (kv[0][0], kv[0][1] != "whole crop", kv[0][1])):
        raw = np.concatenate([x[2] for x in r])
        corr = np.concatenate([x[3] for x in r])
        k = np.concatenate([x[4] for x in r])
        if not (raw >= WET_MM).any():
            continue
        s = split(raw, corr)
        ka = float(k[raw >= WET_MM].mean())
        mon = [split(x[2], x[3])["intensity"] for x in r if (x[2] >= WET_MM).any() and (x[3] >= WET_MM).any()]
        print(f"{'ABC'[p]} | {name} | {np.mean([x[1] for x in r]):.0f} | {len(r)} | {ka:+.4f} | "
              f"{s['intensity']:+.4f} | {ka - s['intensity']:+.4f} | {s['frequency']:+.4f} | {s['volume']:+.4f} | "
              f"{min(mon):+.4f} to {max(mon):+.4f}")


def months(spec: str) -> list[str]:
    first, _, last = spec.partition(":")
    last = last or first
    y, m = map(int, first.split("-"))
    out = []
    while f"{y}-{m:02d}" <= last:
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--months", nargs="*", default=[], help="YYYY-MM or YYYY-MM:YYYY-MM")
    ap.add_argument("--processes", type=int, default=8)
    ap.add_argument("--summary", action="store_true", help="only print the table of the months written")
    ap.add_argument("--crop", action="store_true",
                    help="whole crop with the offsets per country of level_offsets_by_country.csv")
    ap.add_argument("--no-static", dest="static", action="store_false",
                    help="leave out the static mask of H2 (not the cleaning of the estimation)")
    ap.add_argument("--cirrus-mask", action="store_true",
                    help="with --crop: the offsets against CIRRUS with its fixed clutter filled "
                         "(level_offsets_by_country_cirrusmask.csv); writes closure-crop-cirrusmask_<YYYY-MM>.npz "
                         "(H10, #108)")
    ap.add_argument("--boost", default=None,
                    help="with --crop: country:period:factor, a larger shift for one country and period (H10, #108)")
    args = ap.parse_args()
    if args.boost and not args.crop:
        ap.error("--boost goes with --crop")
    if args.cirrus_mask and not args.crop:
        ap.error("--cirrus-mask goes with --crop")
    OUT.mkdir(parents=True, exist_ok=True)
    todo = [ym for spec in args.months for ym in months(spec)]
    if todo and not args.summary:
        if args.processes == 1:
            for ym in todo:
                print(month(ym, args.static, args.crop, args.cirrus_mask, args.boost), flush=True)
        else:
            with ProcessPoolExecutor(args.processes) as ex:
                jobs = [ex.submit(month, ym, args.static, args.crop, args.cirrus_mask, args.boost) for ym in todo]
                for fut in as_completed(jobs):
                    print(fut.result(), flush=True)
    crop_summary(args.static, args.cirrus_mask, args.boost) if args.crop else summary(args.static)


if __name__ == "__main__":
    main()
