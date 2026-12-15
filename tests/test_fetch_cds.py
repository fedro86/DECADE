"""EURADCLIM v4 in scripts/fetch_cds.py: the days of a CDS zip cut to the crop, without lat/lon, and checked."""
import importlib.util
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import xarray as xr

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fetch_cds.py"


@pytest.fixture(scope="module")
def fc():
    spec = importlib.util.spec_from_file_location("fetch_cds", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def day_file(path, t, rng):
    ny, nx = 40, 50
    lat = np.linspace(60, 40, ny)[:, None] + np.zeros((1, nx))
    lon = np.zeros((ny, 1)) + np.linspace(-10, 20, nx)[None, :]
    rain = rng.gamma(0.5, 2.0, (1, ny, nx)).astype(np.float32)
    # as the files of the CDS: dimension t, a variable time, lat/lon as 2D coordinates
    ds = xr.Dataset({"precipitation_amount": (("t", "y", "x"), rain), "time": (("t",), [np.datetime64(t)])},
                    coords={"lat": (("y", "x"), lat), "lon": (("y", "x"), lon)})
    ds.to_netcdf(path, engine="h5netcdf")


def test_cut_keeps_the_window_drops_lat_lon_and_checks(fc, tmp_path):
    rng = np.random.default_rng(0)
    raw = tmp_path / "month.part"
    with zipfile.ZipFile(raw, "w") as z:
        for i, t in enumerate(pd.date_range("2021-07-01 06:00", periods=3, freq="D")):
            f = tmp_path / f"d{i}.nc"
            day_file(f, t.to_datetime64(), rng)
            z.write(f, f"EURADCLIM_{i}.nc")
    days, win = fc.cut_euradclim(raw, (55.0, -3.9, 45.6, 11.8))
    assert days.sizes["t"] == 3 and "lat" not in days.variables and "lon" not in days.variables
    assert 0 < days.sizes["y"] < 40 and 0 < days.sizes["x"] < 50
    assert days.attrs["window_y_start"] == win["y"].start and days.attrs["window_x_size"] == days.sizes["x"]
    out = tmp_path / "cut.nc"
    days.to_netcdf(out, engine="h5netcdf")
    fc.check_cut(raw, out, win)                       # the same values as the download
    changed = days.copy(deep=True)
    changed["precipitation_amount"].values[0, 0, 0] += 1
    bad = tmp_path / "bad.nc"
    changed.to_netcdf(bad, engine="h5netcdf")
    with pytest.raises(ValueError):
        fc.check_cut(raw, bad, win)


def test_request_asks_for_the_24h_files_at_06(fc):
    r = fc.request("euradclim", 2021, [2], fc.AREA)
    assert r["accumulation_period"] == ["24_h_accumulation"] and r["time"] == ["06:00"] and r["version"] == ["4"]
    assert r["day"][-1] == "28"
