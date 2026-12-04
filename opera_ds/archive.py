"""Radar archive as one Zarr store, and the cubes IRENE trains on (D4, #30).

The layout follows IRENE's own loader (Camilletti et al. 2026; FBK code, `convgru_ensemble/datamodule.py`): one
array of the whole archive, (time, y, x) at 1 km / 5 min, plus a CSV of cube coordinates (t, x, y) per split.
Windows overlap without copies, so the store does not grow with the number of cubes.

- **Encoding** (tested on CIRRUS on 4/12/2026, docs/method.md, *Training store*): DBZH as one byte. The CIRRUS
  values are on 0.5 dB steps, so code = (dBZ + 32.5) / 0.5 keeps them exactly from -32 to 94.5 dBZ; 0 is "no
  echo" (undetect) and 255 "outside coverage" or a missing frame. About a third of float32 rain rates on disk.
- **Chunks** of 24 frames x 256 x 256 pixels, one cube of IRENE; **one shard per day** (288 frames), so that a day
  is one file and days can be written by separate processes.
- `valid` (time,) marks the frames present; `time` holds the frame labels in minutes since 1970-01-01 UTC.
- **Cubes** are sampled as in IRENE (sections 3.2-3.3): candidates every `step_t` frames and `step_px` pixels,
  wholly inside the array (windows near the edge are kept, as in IRENE; decided 4/12/2026 on #110), dropped when
  a frame is missing or more than `max_nan` pixels are outside coverage, and kept with probability
  q = min(1, q_min + m * mean(1 - exp(-R/s))).
- **Splits** as in IRENE, sequential in time; the test set is the held-out block of D3 (`configs/test_block.csv`),
  so only training and validation are cut here, with a gap of one cube between them.
"""
from __future__ import annotations

import dataclasses
import datetime as dt
import glob
import logging
import os

import numpy as np
import pandas as pd
import zarr
from zarr.codecs import BloscCodec


log = logging.getLogger(__name__)

STEP_MIN = 5
PER_DAY = 24 * 60 // STEP_MIN           # 288 frames
DBZ_GAIN, DBZ_OFFSET = 0.5, -32.5      # dBZ = code * gain + offset; code 1 -> -32 dBZ, 254 -> 94.5 dBZ
UNDETECT, NODATA = 0, 255
CHUNKS = (24, 256, 256)
SHARD_PX = 1024
EPOCH = dt.datetime(1970, 1, 1)


def encode_dbz(values: np.ndarray, coverage: np.ndarray, undetect: np.ndarray) -> np.ndarray:
    """dBZ to one byte: exact on 0.5 dB steps from -32 to 94.5 dBZ, values beyond clipped to that range."""
    code = np.clip(np.round((np.nan_to_num(values) - DBZ_OFFSET) / DBZ_GAIN), 1, 254)
    return np.where(~coverage, NODATA, np.where(undetect, UNDETECT, code)).astype(np.uint8)


def dbz_lut() -> np.ndarray:
    """Code to dBZ (float32): NaN for outside coverage, -inf for no echo."""
    lut = (np.arange(256, dtype=np.float32) * DBZ_GAIN + DBZ_OFFSET).astype(np.float32)
    lut[UNDETECT], lut[NODATA] = -np.inf, np.nan
    return lut


def irene_lut(clip_dbz: float = 60.0) -> np.ndarray:
    """Code to IRENE's normalised input: dBZ clipped to [0, clip_dbz] and scaled to [-1, 1] (Camilletti et al.
    2026, section 3.1); no echo and echoes below 0 dBZ give -1, outside coverage NaN (IRENE then counts and fills
    it)."""
    d = dbz_lut()
    lut = np.clip(np.nan_to_num(d, nan=0.0, neginf=0.0), 0.0, clip_dbz) / (clip_dbz / 2) - 1.0
    lut[NODATA] = np.nan
    return lut.astype(np.float32)


def rr_lut(clip_dbz: float = 60.0) -> np.ndarray:
    """Code to rain rate (mm/h), Marshall-Palmer as in IRENE (as `opera_ds.windows.dbz_to_rr`): dBZ clipped to
    [0, clip_dbz], 0 mm/h at or below 0 dBZ and for no echo; NaN outside coverage."""
    d = np.nan_to_num(dbz_lut(), nan=0.0, neginf=-100.0)
    lut = np.where(d > 0, (10 ** (np.clip(d, 0, clip_dbz) / 10) / 200.0) ** (1 / 1.6), 0.0).astype(np.float32)
    lut[NODATA] = np.nan
    return lut


def frame_index(t: dt.datetime, start: dt.datetime) -> int:
    return int((t - start) / dt.timedelta(minutes=STEP_MIN))


def create_archive(path: str, start: dt.datetime, days: int, shape: tuple, attrs: dict) -> zarr.Group:
    """An empty archive of `days` whole days from `start` (00:00 UTC), all frames missing."""
    if start != dt.datetime(start.year, start.month, start.day):
        raise ValueError("the archive starts at 00:00 UTC, so that one shard is one day")
    n = days * PER_DAY
    g = zarr.open_group(path, mode="w-")
    g.attrs.update(attrs)
    comp = [BloscCodec(cname="zstd", clevel=5, shuffle="bitshuffle")]
    d = g.create_array("DBZH", shape=(n,) + tuple(shape), chunks=CHUNKS, shards=(PER_DAY, SHARD_PX, SHARD_PX),
                       dtype="uint8", fill_value=NODATA, compressors=comp, dimension_names=("time", "y", "x"))
    d.attrs.update({"gain": DBZ_GAIN, "offset": DBZ_OFFSET, "undetect": UNDETECT, "nodata": NODATA,
                    "units": "dBZ", "encoding": "dBZ = code * gain + offset; undetect = no echo, nodata = outside "
                                                "coverage or missing frame"})
    v = g.create_array("valid", shape=(n,), chunks=(PER_DAY,), dtype="bool", fill_value=False,
                       dimension_names=("time",))
    v.attrs["description"] = "True where the frame was read"
    t = g.create_array("time", shape=(n,), chunks=(n,), dtype="int64", fill_value=0, dimension_names=("time",))
    t[:] = [(start - EPOCH) // dt.timedelta(minutes=1) + i * STEP_MIN for i in range(n)]
    t.attrs.update({"units": "minutes since 1970-01-01 00:00:00", "calendar": "proleptic_gregorian",
                    "long_name": "frame label (UTC)"})
    return g


def archive_start(g: zarr.Group) -> dt.datetime:
    return EPOCH + dt.timedelta(minutes=int(g["time"][0]))


def fill_static(values: np.ndarray, coverage: np.ndarray, undetect: np.ndarray, static) -> tuple:
    """The static mask of regular clutter applied to one frame, as H2 (`opera_ds.clean.static_fill`): masked pixels
    take the inverse-distance mean rain rate of their unmasked neighbours where it is lower than their own; a pixel
    filled with no rain becomes "no echo". Returns (values, undetect)."""
    from .clean import static_fill
    dbz = np.where(coverage, np.where(undetect, 0.0, values), np.nan)
    filled = static_fill(dbz, static)
    changed = coverage & (filled != dbz)
    return np.where(changed, filled, values), undetect | (changed & (filled <= 0))


def write_day(path: str, day: dt.date, files: list[str], reader=None, box=None, static=None) -> tuple[str, int]:
    """Read the frames of one day and write them in place; `box` = (r0, r1, c0, c1) of the crop file to keep;
    `static` an `opera_ds.clean.StaticMask` of regular clutter to fill (`fill_static`), on the kept grid.
    Frames whose label falls on another day are ignored. Returns (day, frames written). `reader` defaults to
    `opera_ds.odim_io.read_odim_composite`."""
    if reader is None:
        from .odim_io import read_odim_composite as reader
    g = zarr.open_group(path, mode="r+")
    start = archive_start(g)
    d0 = (dt.datetime(day.year, day.month, day.day) - start) // dt.timedelta(days=1) * PER_DAY
    ny, nx = g["DBZH"].shape[1:]
    out = np.full((PER_DAY, ny, nx), NODATA, np.uint8)
    ok = np.zeros(PER_DAY, bool)
    for p in files:
        try:
            f = reader(p, "DBZH")
        except Exception as e:   # unreadable file: counted as missing
            log.warning("unreadable %s: %s", p, e)
            continue
        if f.time.date() != day:
            continue
        sl = (slice(None), slice(None)) if box is None else (slice(box[0], box[1]), slice(box[2], box[3]))
        i = frame_index(f.time, start) - d0
        values, cov, und = f.values[sl], f.coverage[sl], f.undetect[sl]
        if static is not None:
            values, und = fill_static(values, cov, und, static)
        out[i] = encode_dbz(values, cov, und)
        ok[i] = True
    g["DBZH"][d0:d0 + PER_DAY] = out
    g["valid"][d0:d0 + PER_DAY] = ok
    return day.isoformat(), int(ok.sum())


def cirrus_files(data_dir: str, day: dt.date) -> list[str]:
    key = day.strftime("%Y%m%d")
    return sorted(glob.glob(os.path.join(data_dir, day.strftime("%Y"), day.strftime("%m"), f"*@{key}T*@DBZH.h5")))


@dataclasses.dataclass
class CubeConfig:
    """IRENE's cube sampling (Camilletti et al. 2026, sections 3.2-3.3); its parameters are the defaults until D2
    (#29) sets ours."""
    T: int = 24
    H: int = 256
    W: int = 256
    step_t: int = 3          # frames (15 min)
    step_px: int = 16        # pixels (16 km)
    max_nan: int = 10_000    # pixels outside coverage per cube
    q_min: float = 1e-4
    m: float = 0.1
    s: float = 1.0           # mm/h


def _box_sums(a: np.ndarray, rows: np.ndarray, cols: np.ndarray, h: int, w: int) -> np.ndarray:
    ii = np.zeros((a.shape[0] + 1, a.shape[1] + 1), np.float64)
    np.cumsum(np.cumsum(a, axis=0, dtype=np.float64), axis=1, out=ii[1:, 1:])
    r, c = rows[:, None], cols[None, :]
    return ii[r + h, c + w] - ii[r, c + w] - ii[r + h, c] + ii[r, c]


def sample_day(path: str, day_index: int, cfg: CubeConfig, seed: int) -> tuple[pd.DataFrame, dict]:
    """Cubes that start on one day of the archive (start index multiple of `step_t`, counted from the archive
    start). The seed of a day does not depend on the others, so days can run in any order or process."""
    g = zarr.open_group(path, mode="r")
    dbz, valid = g["DBZH"], g["valid"]
    n, ny, nx = dbz.shape
    t0 = day_index * PER_DAY
    t1 = min(t0 + PER_DAY + cfg.T - 1, n)
    rows = np.arange(0, ny - cfg.H + 1, cfg.step_px)
    cols = np.arange(0, nx - cfg.W + 1, cfg.step_px)
    rr = rr_lut()
    nan_s = np.zeros((t1 - t0, rows.size, cols.size))
    rain_s = np.zeros_like(nan_s)
    codes = dbz[t0:t1]
    ok = valid[t0:t1]
    for k in range(t1 - t0):
        c = codes[k]
        nan_s[k] = _box_sums((c == NODATA).astype(np.float32), rows, cols, cfg.H, cfg.W)
        r = rr[c]
        rain_s[k] = _box_sums(np.where(c == NODATA, 0, 1 - np.exp(-np.nan_to_num(r) / cfg.s)).astype(np.float32),
                              rows, cols, cfg.H, cfg.W)
    cn, cr = np.cumsum(nan_s, 0), np.cumsum(rain_s, 0)
    zero = np.zeros((1, rows.size, cols.size))
    cn, cr = np.concatenate([zero, cn]), np.concatenate([zero, cr])
    ck = np.concatenate([[0], np.cumsum(~ok)])
    rng = np.random.default_rng(np.random.SeedSequence([seed, day_index]))
    out, stats = [], {"start_times": 0, "with_missing_frame": 0, "candidates": 0, "valid": 0}
    px = cfg.T * cfg.H * cfg.W
    for k in range(0, PER_DAY):
        t = t0 + k
        if t % cfg.step_t or t + cfg.T > n or k + cfg.T > t1 - t0:
            continue
        stats["start_times"] += 1
        if ck[k + cfg.T] - ck[k]:
            stats["with_missing_frame"] += 1
            continue
        n_nan = cn[k + cfg.T] - cn[k]
        score = (cr[k + cfg.T] - cr[k]) / np.maximum(px - n_nan, 1)
        good = n_nan <= cfg.max_nan
        q = np.minimum(1.0, cfg.q_min + cfg.m * score)
        hit = (rng.random(q.shape) <= q) & good
        stats["candidates"] += q.size
        stats["valid"] += int(good.sum())
        for i, j in zip(*np.nonzero(hit)):
            out.append((t, int(rows[i]), int(cols[j]), float(q[i, j]), float(score[i, j]), int(n_nan[i, j])))
    stats["accepted"] = len(out)
    return pd.DataFrame(out, columns=["t", "x", "y", "q", "rain_score", "n_nan"]), stats


def split_cubes(cubes: pd.DataFrame, times: np.ndarray, val_frac: float, T: int,
                blocks: list[tuple[dt.datetime, dt.datetime]]) -> dict[str, pd.DataFrame]:
    """Sequential split as IRENE (Camilletti et al. 2026, section 3.3): the cubes in time order, the last
    `val_frac` for validation, the rest for training. Cubes that touch a held-out block (D3) are dropped first.
    Training cubes that share frames with the first validation cube are dropped, so the two sets share no frame
    (IRENE accepts that leak at its boundaries). `times` are the frame labels of the archive (datetime64)."""
    c = cubes.sort_values(["t", "x", "y"]).reset_index(drop=True)
    t_first = pd.to_datetime(times[c.t.to_numpy()])
    t_last = pd.to_datetime(times[c.t.to_numpy() + T - 1])
    keep = np.ones(len(c), bool)
    for b0, b1 in blocks:
        keep &= ~((t_last >= pd.Timestamp(b0)) & (t_first < pd.Timestamp(b1)))
    c = c[keep].reset_index(drop=True)
    n_val = int(round(len(c) * val_frac))
    val = c.iloc[len(c) - n_val:]
    v0 = int(val.t.min()) if n_val else int(c.t.max()) + T
    train = c.iloc[:len(c) - n_val]
    train = train[train.t + T <= v0]
    return {"train": train.reset_index(drop=True), "val": val.reset_index(drop=True)}


def read_blocks(csv_path: str) -> list[tuple[dt.datetime, dt.datetime]]:
    b = pd.read_csv(csv_path)
    return [(dt.datetime.fromisoformat(s), dt.datetime.fromisoformat(e)) for s, e in zip(b.start_utc, b.end_utc)]
