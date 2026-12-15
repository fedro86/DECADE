"""Unit tests of the training store (D4, #30): exact encoding, days written in place, cube sampling, splits."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd
import pytest
import zarr

from opera_ds import archive
from opera_ds.odim_io import Frame

START = dt.datetime(2025, 7, 1)
SHAPE = (60, 70)


def frame(t, rng, rain=True):
    v = rng.integers(-64, 190, SHAPE).astype(np.float32) / 2          # 0.5 dB steps, -32 to 94.5 dBZ
    cov = np.ones(SHAPE, bool)
    cov[:, :5] = False                                                  # an edge outside coverage
    und = rng.random(SHAPE) < (0.3 if rain else 1.0)
    return Frame(time=t, values=v, coverage=cov, undetect=und & cov)


def test_encoding_is_exact_on_half_db_steps():
    rng = np.random.default_rng(0)
    f = frame(START, rng)
    code = archive.encode_dbz(f.values, f.coverage, f.undetect)
    back = archive.dbz_lut()[code]
    echo = f.coverage & ~f.undetect
    assert np.array_equal(back[echo], f.values[echo])
    assert (code[~f.coverage] == archive.NODATA).all()
    assert (code[f.undetect] == archive.UNDETECT).all()


def test_irene_lut():
    lut = archive.irene_lut()
    code = lambda d: int(round((d - archive.DBZ_OFFSET) / archive.DBZ_GAIN))
    assert lut[code(0.0)] == -1.0 and lut[code(60.0)] == 1.0 and lut[code(70.0)] == 1.0
    assert lut[code(-10.0)] == -1.0 and lut[archive.UNDETECT] == -1.0
    assert np.isnan(lut[archive.NODATA])
    assert lut[code(30.0)] == pytest.approx(0.0)


def make_store(tmp_path, days=2, missing=(), rain=True):
    path = str(tmp_path / "s.zarr")
    archive.create_archive(path, START, days, SHAPE, {"test": True})
    rng = np.random.default_rng(1)
    frames = {}
    for d in range(days):
        day = (START + dt.timedelta(days=d)).date()
        names = []
        for k in range(archive.PER_DAY):
            t = START + dt.timedelta(days=d, minutes=5 * k)
            if t in missing:
                continue
            frames[t.isoformat()] = frame(t, rng, rain)
            names.append(t.isoformat())
        archive.write_day(path, day, names, reader=lambda p, q: frames[p])
    return path, frames


def test_days_are_written_in_place(tmp_path):
    gap = START + dt.timedelta(hours=3)
    path, frames = make_store(tmp_path, missing={gap})
    g = zarr.open_group(path, mode="r")
    assert g["DBZH"].shape == (2 * archive.PER_DAY,) + SHAPE
    assert int(g["valid"][:].sum()) == 2 * archive.PER_DAY - 1
    i = archive.frame_index(gap, START)
    assert not g["valid"][i] and (g["DBZH"][i] == archive.NODATA).all()
    t = START + dt.timedelta(days=1, hours=7, minutes=35)
    f = frames[t.isoformat()]
    assert np.array_equal(g["DBZH"][archive.frame_index(t, START)], archive.encode_dbz(f.values, f.coverage, f.undetect))
    assert archive.archive_start(g) == START


def test_cubes_skip_missing_frames_and_stay_inside(tmp_path):
    gap = START + dt.timedelta(hours=3)
    path, _ = make_store(tmp_path, missing={gap})
    cfg = archive.CubeConfig(T=24, H=32, W=32, step_t=3, step_px=8, max_nan=10**9, q_min=1.0, m=0.0)
    cubes, stats = archive.sample_day(path, 0, cfg, seed=0)
    assert stats["with_missing_frame"] > 0
    ig = archive.frame_index(gap, START)
    assert not ((cubes.t <= ig) & (cubes.t + cfg.T > ig)).any()
    assert (cubes.t % cfg.step_t == 0).all()
    assert (cubes.x + cfg.H <= SHAPE[0]).all() and (cubes.y + cfg.W <= SHAPE[1]).all()
    # q = 1: every valid candidate is kept, including the ones on the edge of the array
    assert stats["accepted"] == stats["valid"]
    assert cubes.y.min() == 0


def test_cubes_with_too_many_nan_are_dropped(tmp_path):
    path, _ = make_store(tmp_path, days=1)
    cfg = archive.CubeConfig(T=24, H=32, W=32, step_t=3, step_px=8, max_nan=0, q_min=1.0, m=0.0)
    cubes, _ = archive.sample_day(path, 0, cfg, seed=0)
    assert (cubes.y >= 5).all()                    # columns 0-4 are outside coverage
    assert (cubes.n_nan == 0).all()


def test_sampling_does_not_depend_on_process_order(tmp_path):
    path, _ = make_store(tmp_path)
    cfg = archive.CubeConfig(T=24, H=32, W=32, step_t=3, step_px=8, max_nan=10**9, q_min=0.2, m=0.0)
    a = archive.sample_day(path, 1, cfg, seed=7)[0]
    archive.sample_day(path, 0, cfg, seed=7)
    b = archive.sample_day(path, 1, cfg, seed=7)[0]
    pd.testing.assert_frame_equal(a, b)


def test_splits_are_disjoint_with_a_gap_and_without_held_out_blocks():
    T = 24
    times = np.datetime64("2025-01-01T00:00") + np.arange(20_000).astype("timedelta64[m]") * 5
    cubes = pd.DataFrame({"t": np.arange(0, 19_000, 3), "x": 0, "y": 0})
    block = (dt.datetime(2025, 1, 20), dt.datetime(2025, 1, 25))
    parts = archive.split_cubes(cubes, times, 0.05, T, [block])
    tr, va = parts["train"], parts["val"]
    f0, f1 = times[cubes.t.to_numpy()], times[cubes.t.to_numpy() + T - 1]
    n_out = int(((f1 >= np.datetime64(block[0])) & (f0 < np.datetime64(block[1]))).sum())
    assert len(va) == round(0.05 * (len(cubes) - n_out))         # the last 5% in time, as IRENE
    assert tr.t.max() + T <= va.t.min()                          # no shared frame
    assert len(tr) == len(cubes) - n_out - len(va) - (T // 3 - 1) # only the cubes that overlap the first one dropped
    for df in (tr, va):
        first = times[df.t.to_numpy()]
        last = times[df.t.to_numpy() + T - 1]
        assert not ((last >= np.datetime64(block[0])) & (first < np.datetime64(block[1]))).any()
    assert set(map(tuple, tr.values)).isdisjoint(map(tuple, va.values))


def test_static_mask_fills_only_its_pixels():
    from opera_ds.clean import StaticMask
    values = np.full(SHAPE, 20.0, np.float32)
    values[10, 10] = 60.0                       # a clutter point
    values[30, 30] = 5.0                        # a masked pixel weaker than its neighbours
    cov, und = np.ones(SHAPE, bool), np.zeros(SHAPE, bool)
    und[40:, :] = True
    values[45, 45] = 50.0                       # a clutter point in an area with no echo around it
    und[45, 45] = False
    mask = np.zeros(SHAPE, bool)
    mask[10, 10] = mask[30, 30] = mask[45, 45] = True
    v, u = archive.fill_static(values, cov, und, StaticMask(mask))
    assert v[10, 10] == pytest.approx(20.0, abs=1e-4)          # the neighbours' rain
    assert v[30, 30] == 5.0                                     # never raised
    assert u[45, 45]                                            # filled with no rain: no echo
    keep = ~mask
    assert np.array_equal(v[keep], values[keep]) and np.array_equal(u[keep], und[keep])
