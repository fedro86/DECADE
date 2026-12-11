"""Nowcasts of IRENE and STEPS on the test events, and their CRPS per lead time (V1, #43).

The setting follows IRENE's paper (Camilletti et al. 2026) and Federico's points on #43 (10/12/2026):

- **Inputs and lead times:** 6 frames in (30 min) and 12 out (60 min), as IRENE is trained (section 4.4); the
  same start times, lead times and grid for every model. The frames come from a store of `opera_ds.archive`
  (CIRRUS, fixed clutter filled), read as rain rate with IRENE's Marshall-Palmer table (`archive.rr_lut`).
- **Start times:** every `stride` frames from the start of each event; 3 frames (15 min) by default, the time
  stride of IRENE's cube grid (section 3.2). A start needs all 18 frames present.
- **STEPS** as in section 5.5.1: pysteps, Lucas-Kanade motion from the input frames, 6 cascade levels, AR(2),
  non-parametric noise, perturbed velocities (Bowler et al. 2006), CDF matching, incremental masking below
  5 dBZ, 10 members; in dB of rain rate, as pysteps does.
- **IRENE:** `RadarLightningModel.predict` of IRENE's code on the whole grid, 10 members.
- **Score:** CRPS per lead time in mm/h, the ensemble estimator of Eq. (8) averaged over points and starts
  (Eq. 22), on the points where the observation and every model are finite at that lead time (section 6).

A forecast is saved as one byte per pixel with the codes of `opera_ds.archive` (0.5 dB steps; 0 = below 0 dBZ,
255 = not finite), one `.npz` per event and start time.
"""
from __future__ import annotations

import datetime as dt
import os

import numpy as np
import pandas as pd

from . import archive

PAST, LEAD = 6, 12                   # frames in and out, as IRENE is trained (Camilletti et al. 2026, section 4.4)
MEMBERS = 10                         # members of every model at inference (section 5.5.1)
STRIDE = 3                           # frames between start times: the time stride of IRENE's cubes (section 3.2)
STEPS_THR_DBZ = 5.0                  # STEPS masks precipitation below 5 dBZ (section 5.5.1)


def mp_rain_rate(dbz):
    """Marshall-Palmer Z = 200 R^1.6, as IRENE (`convgru_ensemble.utils.reflectivity_to_rainrate`)."""
    return (10 ** (np.asarray(dbz, dtype=np.float64) / 10) / 200.0) ** (1 / 1.6)


def frame_times(g) -> pd.DatetimeIndex:
    """The frame labels of a store (UTC, naive)."""
    return pd.to_datetime(archive.EPOCH) + pd.to_timedelta(g["time"][:].astype(np.int64), unit="min")


def start_times(times: pd.DatetimeIndex, valid: np.ndarray, events: pd.DataFrame, stride: int = STRIDE,
                past: int = PAST, lead: int = LEAD) -> pd.DataFrame:
    """Start times inside each event: the issue time (the last input frame) runs from the event start every
    `stride` frames while it is before the event end; a start is kept when its `past + lead` frames are all present.
    Returns one row per start: event, t0 (index of the first input frame) and issue (time of the last input frame)."""
    step = pd.Timedelta(minutes=archive.STEP_MIN)
    t_first = times[0]
    rows = []
    for ev in events.itertuples():
        start, end = pd.Timestamp(ev.start_utc), pd.Timestamp(ev.end_utc)
        issue = start
        while issue < end:
            i_issue = int((issue - t_first) / step)
            t0 = i_issue - past + 1
            if t0 >= 0 and i_issue + lead < len(times) and valid[t0:i_issue + lead + 1].all():
                rows.append((int(ev.event), t0, issue))
            issue += stride * step
    return pd.DataFrame(rows, columns=["event", "t0", "issue"])


def read_rr(g, t0: int, n: int) -> np.ndarray:
    """n frames from index t0 as rain rate (mm/h), NaN outside coverage."""
    return archive.rr_lut()[g["DBZH"][t0:t0 + n]]


def encode_rr(rr: np.ndarray) -> np.ndarray:
    """Rain rate to the one-byte codes of `opera_ds.archive`: 0.5 dB steps, 0 (no echo) at or below 0 dBZ, as
    `rr_lut` reads it back, and 255 where the value is not finite."""
    rr = np.asarray(rr, dtype=np.float32)
    finite = np.isfinite(rr)
    with np.errstate(divide="ignore", invalid="ignore"):
        dbz = 10 * np.log10(200.0 * np.where(finite, rr, 0.0) ** 1.6)
    dbz = np.where(dbz > 0, dbz, -100.0)                    # no rain: any value, it becomes "no echo"
    return archive.encode_dbz(dbz, finite, ~(dbz > 0))


def forecast_path(out_dir: str, model: str, event: int, issue: pd.Timestamp) -> str:
    return os.path.join(out_dir, model, f"event_{event:02d}", issue.strftime("%Y%m%dT%H%M") + ".npz")


def save_forecast(path: str, rr: np.ndarray, **meta) -> None:
    """rr (members, lead, y, x) in mm/h; written to a temporary file first, so that a stopped run leaves no
    half-written forecast behind."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path[:-4] + ".tmp.npz"
    np.savez_compressed(tmp, code=encode_rr(rr), **{k: np.asarray(v) for k, v in meta.items()})
    os.replace(tmp, path)


def load_forecast(path: str) -> np.ndarray:
    """A saved forecast as rain rate (members, lead, y, x), NaN where it was not finite."""
    with np.load(path) as z:
        return archive.rr_lut()[z["code"]]


def steps_forecast(past_rr: np.ndarray, members: int = MEMBERS, lead: int = LEAD, seed: int | None = None,
                   num_workers: int = 1) -> np.ndarray:
    """STEPS of pysteps on `past_rr` (frames, y, x) in mm/h, NaN outside coverage, as section 5.5.1; returns
    (members, lead, y, x) in mm/h, NaN where the advection brings no data in."""
    thr = float(mp_rain_rate(STEPS_THR_DBZ))                  # 5 dBZ as rain rate, about 0.075 mm/h
    if not (np.nan_to_num(past_rr[-3:]) >= thr).any():         # no rain at all: STEPS has nothing to evolve
        return np.zeros((members, lead) + past_rr.shape[1:], np.float32)

    import datetime as _dt

    from pysteps import motion, nowcasts, utils               # optional dependency (`uv sync --extra pysteps`)
    from pysteps.xarray_helpers import convert_input_to_xarray_dataset
    ny, nx = past_rr.shape[1:]
    meta = {"unit": "mm/h", "transform": None, "accutime": float(archive.STEP_MIN), "threshold": thr,
            "zerovalue": 0.0, "zr_a": 200.0, "zr_b": 1.6, "x1": 0.0, "x2": float(nx), "y1": 0.0, "y2": float(ny),
            "xpixelsize": 1.0, "ypixelsize": 1.0, "yorigin": "upper", "cartesian_unit": "km",
            "institution": "OPERA CIRRUS (DECADE store)",
            "projection": "+proj=laea +lat_0=55 +lon_0=10 +x_0=1950000 +y_0=-2100000 +units=m +ellps=WGS84"}
    rr = np.where(np.nan_to_num(past_rr) < thr, 0.0, past_rr).astype(np.float64)  # NaN outside coverage stays
    ds = convert_input_to_xarray_dataset(rr, None, meta, _dt.datetime(2000, 1, 1), archive.STEP_MIN * 60)
    db = utils.get_method("dB")
    ds = db(ds, threshold=thr)                                 # dB of rain rate, as pysteps' STEPS examples
    var = ds.attrs["precip_var"]
    ds[var].values[~np.isfinite(ds[var].values)] = ds[var].attrs["zerovalue"]
    ds = motion.get_method("LK")(ds)                           # Lucas-Kanade on the consecutive input frames
    fc = nowcasts.get_method("steps")(
        ds.isel(time=slice(-3, None)), lead, n_ens_members=members, n_cascade_levels=6,
        precip_thr=ds[var].attrs["threshold"], kmperpixel=1.0, timestep=float(archive.STEP_MIN), ar_order=2,
        noise_method="nonparametric", vel_pert_method="bps", probmatching_method="cdf",
        mask_method="incremental", seed=seed, num_workers=num_workers)
    out = db(fc, inverse=True)[var].values                    # back to mm/h; NaN where no data was advected in
    return np.where(out < thr, 0.0, out).astype(np.float32)


def crps_ensemble(ens: np.ndarray, obs: np.ndarray) -> np.ndarray:
    """CRPS of an ensemble (members first) against `obs`, pointwise, Eq. (8) of Camilletti et al. (2026):
    mean |x_k - y| - (1 / 2K^2) sum_k sum_j |x_k - x_j|. The double sum uses the sorted members:
    sum_k sum_j |x_k - x_j| = 2 sum_k (2k - K - 1) x_(k), k = 1..K."""
    ens = np.asarray(ens, dtype=np.float64)
    K = ens.shape[0]
    first = np.abs(ens - obs).mean(axis=0)
    w = (2 * np.arange(1, K + 1) - K - 1).reshape((K,) + (1,) * (ens.ndim - 1))
    spread = (w * np.sort(ens, axis=0)).sum(axis=0) * 2 / (2 * K * K)
    return first - spread


def score_start(obs: np.ndarray, forecasts: dict[str, np.ndarray]) -> pd.DataFrame:
    """CRPS sums and point counts per model and lead time for one start; obs (lead, y, x), each forecast
    (members, lead, y, x). The points are those where the observation and every member of every model are finite
    at that lead time (section 6), so that the models are scored on the same points."""
    common = np.isfinite(obs)
    for f in forecasts.values():
        common &= np.isfinite(f).all(axis=0)
    rows = []
    for name, f in forecasts.items():
        for k in range(obs.shape[0]):
            m = common[k]
            c = crps_ensemble(f[:, k][:, m], obs[k][m]) if m.any() else np.zeros(0)
            rows.append((name, k + 1, float(c.sum()), int(m.sum())))
    return pd.DataFrame(rows, columns=["model", "lead", "crps_sum", "n"])


def crps_by_lead(scores: pd.DataFrame) -> pd.DataFrame:
    """Eq. (22): the CRPS per model and lead time, averaged over every scored point of every start."""
    s = scores.groupby(["model", "lead"])[["crps_sum", "n"]].sum()
    s["crps"] = s.crps_sum / s.n
    s["lead_min"] = s.index.get_level_values("lead") * archive.STEP_MIN
    return s.reset_index()[["model", "lead", "lead_min", "crps", "n"]]


def seed_of(issue: pd.Timestamp) -> int:
    """A fixed seed per start time, so that a rerun gives the same members."""
    return int(issue.strftime("%Y%m%d%H%M")) % (2 ** 31)


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
