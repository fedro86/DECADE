"""Download pan-European bridge data from the Copernicus Climate Data Store (S7, #13), one file per month.

- `era5-land`: ERA5-Land hourly total precipitation, cut on the server to `--area`. The CDS field is
  accumulated from 00 UTC: the value at 00 UTC is the total of the previous day, and hourly amounts are
  differences of consecutive hours (docs/data.md).
- `cerra-land`: CERRA-Land daily total precipitation (analysis, 06 UTC). The CDS serves only the whole
  European grid (1069 x 1069, 5.5 km), so the data are downloaded whole, cut to the smallest window of grid
  cells that covers `--area`, and the whole file is deleted. CERRA-Land is read from the ECMWF MARS archive,
  which runs one request per user and has a long shared queue, so one request covers all the missing months
  of a year (about 1.9 GB downloaded per year), newest year first: H3 needs the years around the product
  change of July 2024 first.
- `euradclim`: EURADCLIM v4 (KNMI, on the CDS since 3/12/2026), the 24 h accumulations ending at 06 UTC (the ECA&D
  day), one request per month. The CDS serves only the whole OPERA grid, as a zip of one netCDF per day with 2D
  `lat`/`lon`, so each day is cut to the smallest window of grid cells that covers `--area`, `lat`/`lon` are dropped
  (the window's place in the full grid is kept in the attributes), the days of the month are written as one file,
  and the raw zip is deleted only after the cut file has been read back and checked against it (#105, H10 #108;
  Federico, 7/12/2026, on #114). The 1 h files are not fetched for now.

Requests already waiting on the CDS (accepted or running) are picked up again instead of being sent twice, so a
restarted run never has two requests in the queue for the same months.

Files are netCDF, one per month, `<out>/<YYYY>/<dataset>_<YYYYMM>.nc`. Months already on disk are skipped, so
an interrupted run resumes, except ERA5-Land months that hold preliminary hours (`expver` other than 0001,
replaced by the final data about two months later): those are fetched again. Failures are listed in
`<out>/failed.txt`. `scripts/bridge_to_zarr.py` turns the ERA5-Land files into one Zarr store. The token is read from `COPERNICUS_CDS_API_KEY`, in the
environment or in `.env` at the repository root; the dataset licence must be accepted on the CDS website.

The default `--area` is the lon/lat box of the Belgian working crop (Belgium + 350 km; docs/data.md, *Derived
datasets*) plus one ERA5-Land cell.

Example (sizes and times in docs/usage.md, *Costs*):
  uv run python scripts/fetch_cds.py --dataset era5-land --start 2012-01 --end 2026-10 --out data/era5land_bel
  uv run python scripts/fetch_cds.py --dataset cerra-land --start 2012-01 --end 2025-12 --out data/cerraland_bel
  uv run python scripts/fetch_cds.py --dataset euradclim --start 2013-01 --end 2025-12 --out data/euradclim_bel
"""
from __future__ import annotations

import argparse
import calendar
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from opera_ds.paths import REPO_DIR

CDS_URL = "https://cds.climate.copernicus.eu/api"
AREA = (55.0, -3.9, 45.6, 11.8)  # N, W, S, E
DATASETS = {"era5-land": "reanalysis-era5-land", "cerra-land": "reanalysis-cerra-land",
            "euradclim": "insitu-gridded-observations-euradclim"}
EURADCLIM_TIME = "06:00"  # the 24 h accumulation ending at 06 UTC, as the ECA&D day (docs/data.md)


def cds_key() -> str:
    key = os.environ.get("COPERNICUS_CDS_API_KEY", "")
    env = REPO_DIR / ".env"
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\s*COPERNICUS_CDS_API_KEY\s*=\s*(.*)", line)
            if m:
                key = m.group(1).strip().strip("\"'")
    if not key:
        raise SystemExit("COPERNICUS_CDS_API_KEY is not set (environment or .env)")
    return key


def months(start: str, end: str):
    y, m = map(int, start.split("-"))
    y1, m1 = map(int, end.split("-"))
    while (y, m) <= (y1, m1):
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def request(dataset: str, y: int, ms: list[int], area) -> dict:
    ndays = max(calendar.monthrange(y, m)[1] for m in ms)
    if dataset == "euradclim":
        return {"variable": ["precipitation_amount"], "accumulation_period": ["24_h_accumulation"], "version": ["4"],
                "year": [f"{y}"], "month": [f"{m:02d}" for m in ms], "day": [f"{d:02d}" for d in range(1, ndays + 1)],
                "time": [EURADCLIM_TIME]}
    req = {"variable": ["total_precipitation"], "year": f"{y}", "month": [f"{m:02d}" for m in ms],
           "day": [f"{d:02d}" for d in range(1, ndays + 1)], "data_format": "netcdf"}
    if dataset == "era5-land":
        req |= {"time": [f"{h:02d}:00" for h in range(24)], "area": list(area), "download_format": "unarchived"}
    else:
        req |= {"time": ["06:00"], "level_type": "surface", "product_type": "analysis"}
    return req


def cut_to_area(src: Path, area):
    """The smallest window of grid cells of a CERRA-Land file whose cells cover `area`, loaded in memory."""
    import xarray as xr

    n, w, s, e = area
    with xr.open_dataset(src) as ds:
        lat = ds["latitude"].values
        lon = (ds["longitude"].values + 180.0) % 360.0 - 180.0
        inside = (lat >= s) & (lat <= n) & (lon >= w) & (lon <= e)
        rows, cols = np.flatnonzero(inside.any(1)), np.flatnonzero(inside.any(0))
        win = ds.isel(y=slice(max(rows[0] - 1, 0), rows[-1] + 2), x=slice(max(cols[0] - 1, 0), cols[-1] + 2))
        return win.assign_coords(longitude=(win["longitude"] + 180.0) % 360.0 - 180.0).load()


def cut_euradclim(src: Path, area):
    """The days of a EURADCLIM zip (or one netCDF), each cut to the smallest window of grid cells whose centres
    fall in `area`, without `lat`/`lon`, as one dataset along time; the window's start in the full grid is kept in
    the attributes (`window_<dim>_start`), so it can be placed again on the OPERA grid."""
    import io
    import zipfile

    import xarray as xr

    n, w, s, e = area
    blobs = []
    if zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as z:
            blobs = [z.read(name) for name in sorted(z.namelist()) if name.endswith(".nc")]
    else:
        blobs = [Path(src).read_bytes()]
    days, win = [], None
    for blob in blobs:
        with xr.open_dataset(io.BytesIO(blob), engine="h5netcdf") as ds:
            if win is None:
                lat, lon = ds["lat"].values, ds["lon"].values
                inside = (lat >= s) & (lat <= n) & (lon >= w) & (lon <= e)
                dy, dx = ds["lat"].dims
                rows, cols = np.flatnonzero(inside.any(1)), np.flatnonzero(inside.any(0))
                win = {dy: slice(int(rows[0]), int(rows[-1]) + 1), dx: slice(int(cols[0]), int(cols[-1]) + 1)}
            days.append(ds.isel(win).drop_vars(["lat", "lon"], errors="ignore").load())
    tdim = days[0]["precipitation_amount"].dims[0]       # "t" in the files of the CDS, with a variable `time`
    out = xr.concat(days, dim=tdim, data_vars="minimal", coords="minimal", compat="override") if len(days) > 1         else days[0]
    out = out.isel({tdim: np.argsort(out["time"].values, kind="stable")})
    out.attrs.update({f"window_{d}_start": sl.start for d, sl in win.items()})
    out.attrs.update({f"window_{d}_size": sl.stop - sl.start for d, sl in win.items()})
    out.attrs["cut"] = f"cut to the cells of {list(area)} (N, W, S, E) by scripts/fetch_cds.py; lat/lon dropped"
    out.attrs["title"] = "EURADCLIM v4, 24 h accumulations ending at 06 UTC, one month cut to the Belgian crop"
    return out, win


def check_cut(src: Path, path: Path, win) -> None:
    """Read the cut file back and compare it with the window of the raw days: same times and same values."""
    import io
    import zipfile

    import xarray as xr

    blobs = []
    if zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as z:
            blobs = [z.read(name) for name in sorted(z.namelist()) if name.endswith(".nc")]
    else:
        blobs = [Path(src).read_bytes()]
    with xr.open_dataset(path, engine="h5netcdf") as cut:
        tdim = cut["precipitation_amount"].dims[0]
        times = cut["time"].values
        if cut.sizes[tdim] != len(blobs):
            raise ValueError(f"{path.name}: {cut.sizes[tdim]} days written, {len(blobs)} in the download")
        for blob in blobs:
            with xr.open_dataset(io.BytesIO(blob), engine="h5netcdf") as ds:
                raw = ds["precipitation_amount"].isel(win)
                i = np.flatnonzero(times == ds["time"].values[0])
                if len(i) != 1:
                    raise ValueError(f"{path.name}: {ds['time'].values[0]} is not once in the cut file")
                got = cut["precipitation_amount"].isel({tdim: int(i[0])})
                if not np.array_equal(np.asarray(raw.values)[0], np.asarray(got.values), equal_nan=True):
                    raise ValueError(f"{path.name}: the cut differs from the download at {ds['time'].values[0]}")


def month_path(out: Path, dataset: str, y: int, m: int) -> Path:
    return out / f"{y}" / f"{dataset}_{y}{m:02d}.nc"


def preliminary(path: Path) -> bool:
    """True if an ERA5-Land file holds hours that are not final (`expver` other than 0001)."""
    import xarray as xr

    with xr.open_dataset(path, engine="h5netcdf") as ds:
        return "expver" in ds and bool(np.any(np.atleast_1d(ds["expver"].values).astype(int) != 1))


def requests_to_make(dataset: str, start: str, end: str, out: Path):
    """(year, months) of each request: one month for ERA5-Land, all the missing months of a year for CERRA-Land,
    newest year first. ERA5-Land months with preliminary hours count as missing."""
    def missing(y, m):
        path = month_path(out, dataset, y, m)
        return not path.exists() or (dataset == "era5-land" and preliminary(path))

    todo = [(y, m) for y, m in months(start, end) if missing(y, m)]
    if dataset in ("era5-land", "euradclim"):
        return [(y, [m]) for y, m in todo]
    years = sorted({y for y, _ in todo}, reverse=True)
    return [(y, [m for yy, m in todo if yy == y]) for y in years]


def waiting(client, dataset: str) -> dict[tuple[int, tuple[int, ...]], str]:
    """Requests of `dataset` already accepted or running on the CDS, as {(year, months): request id}."""
    found = {}
    for rid in client.client.get_jobs(limit=100, status=["accepted", "running"]).request_ids:
        remote = client.client.get_remote(rid)
        if remote.collection_id == DATASETS[dataset]:
            req = remote.request
            year = req["year"][0] if isinstance(req["year"], list) else req["year"]
            found[(int(year), tuple(int(m) for m in req["month"]))] = rid
    return found


def fetch(client, dataset: str, y: int, ms: list[int], out: Path, area, rid: str | None = None) -> str:
    (out / f"{y}").mkdir(parents=True, exist_ok=True)
    part = out / f"{y}" / f"{dataset}_{y}{ms[0]:02d}-{ms[-1]:02d}.part"
    if rid:
        client.client.get_remote(rid).download(str(part))
    else:
        client.retrieve(DATASETS[dataset], request(dataset, y, ms, area), str(part))
    if dataset == "era5-land":
        path = month_path(out, dataset, y, ms[0])
        part.replace(path)                 # replaces a month with preliminary hours
        return f"{path.name} {path.stat().st_size / 1e6:.1f} MB"
    if dataset == "euradclim":
        raw_mb = part.stat().st_size / 1e6
        days, win = cut_euradclim(part, area)
        path = month_path(out, dataset, y, ms[0])
        cut = path.with_suffix(".cut")
        days.to_netcdf(cut, engine="h5netcdf", encoding={v: {"zlib": True, "complevel": 4} for v in days.data_vars})
        check_cut(part, cut, win)          # the raw zip stays until the cut file is checked
        cut.replace(path)
        part.unlink()
        ndays = days.sizes[days["precipitation_amount"].dims[0]]
        return f"{path.name} {ndays} days, {path.stat().st_size / 1e6:.1f} MB (download {raw_mb:.1f} MB)"
    win = cut_to_area(part, area)
    done = []
    for m in ms:
        path = month_path(out, dataset, y, m)
        cut = path.with_suffix(".cut")
        one = win.sel(valid_time=win["valid_time"].dt.month == m)
        one.to_netcdf(cut, engine="h5netcdf", encoding={v: {"zlib": True, "complevel": 4} for v in one.data_vars})
        cut.rename(path)
        done.append(f"{path.name} {path.stat().st_size / 1e6:.1f} MB")
    part.unlink()
    return "\n".join(done)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dataset", choices=sorted(DATASETS), required=True)
    ap.add_argument("--start", required=True, help="first month, YYYY-MM")
    ap.add_argument("--end", required=True, help="last month, YYYY-MM")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--area", type=float, nargs=4, default=AREA, metavar=("N", "W", "S", "E"))
    # ECMWF asks for sequential requests and may suspend accounts that send them in parallel
    # (https://forum.ecmwf.int/t/data-stores-service-protection-measures-affecting-data-downloads-and-account-access-cds-ads-ewds-ecds/15481)
    ap.add_argument("--workers", type=int, default=1, help="requests queued on the CDS at the same time")
    a = ap.parse_args()

    import cdsapi

    client = cdsapi.Client(url=CDS_URL, key=cds_key(), quiet=True, progress=False)
    a.out.mkdir(parents=True, exist_ok=True)
    failed = []

    queued = waiting(client, a.dataset)

    def one(yms):
        y, ms = yms
        label = f"{y}-{ms[0]:02d}" + (f"..{ms[-1]:02d}" if len(ms) > 1 else "")
        rid = queued.get((y, tuple(ms)))
        if rid:
            print(f"{label}: request {rid} already on the CDS, waiting for it", flush=True)
        try:
            print(fetch(client, a.dataset, y, ms, a.out, a.area, rid), flush=True)
        except Exception as exc:  # noqa: BLE001 - log every failure and go on with the other requests
            failed.append(f"{label} {exc}".replace("\n", " "))
            print(f"FAILED {label}: {exc}", flush=True)

    todo = requests_to_make(a.dataset, a.start, a.end, a.out)
    todo.sort(key=lambda yms: (yms[0], tuple(yms[1])) not in queued)  # requests already queued first
    with ThreadPoolExecutor(a.workers) as pool:
        list(pool.map(one, todo))
    if failed:
        (a.out / "failed.txt").write_text("\n".join(sorted(failed)) + "\n", encoding="utf-8")
        raise SystemExit(f"{len(failed)} months failed, see {a.out / 'failed.txt'}")


if __name__ == "__main__":
    main()
