"""Unit tests of what IRENE reads from a store (T1, #37), without torch: values, views, orders."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pytest

from opera_ds import archive
from opera_ds.irene_data import CubeSource, View, apply_view, draw_view, epoch_order, sample_rng
from opera_ds.odim_io import Frame

START = dt.datetime(2025, 7, 1)
SHAPE = (48, 48)
SIZE = 32


def irene_normalised(rr):
    """IRENE's rainrate_to_normalized (FBK code, commit 676ffe7, utils.py), copied for the comparison."""
    return (10 * np.log10(200 * rr**1.6 + 1e-16)).clip(0, 60) / 30.0 - 1.0


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("s") / "s.zarr")
    archive.create_archive(path, START, 1, SHAPE, {})
    rng = np.random.default_rng(0)
    frames = {}
    for k in range(archive.PER_DAY):
        v = (np.arange(SHAPE[0] * SHAPE[1]).reshape(SHAPE) % 130).astype(np.float32) / 2 + (k % 4)  # 0-66.5 dBZ
        cov = np.ones(SHAPE, bool)
        cov[:2, :] = k % 7 != 0                       # two rows outside coverage in one frame in seven
        und = rng.random(SHAPE) < 0.2
        frames[str(k)] = Frame(time=START + dt.timedelta(minutes=5 * k), values=v, coverage=cov, undetect=und & cov)
    archive.write_day(path, START.date(), list(frames), reader=lambda p, q: frames[p])
    return path, frames


def test_values_are_irene_normalisation_in_float32(store):
    path, frames = store
    src = CubeSource(path, np.array([[0, 0, 0]]), steps=18, cube_t=24, size=SIZE, augment=False)
    data, mask, v = src.sample(0, epoch=0)
    assert data.dtype == np.float32 and data.shape == (18, 1, SIZE, SIZE) and mask.shape == (1, 1, SIZE, SIZE)
    f = frames[str(v.start)]
    dbz = np.where(f.undetect, -np.inf, f.values)[:SIZE, :SIZE]
    rr = np.where(np.isinf(dbz), 0.0, (10 ** (dbz / 10) / 200.0) ** (1 / 1.6))
    ref = np.where(f.coverage[:SIZE, :SIZE], irene_normalised(rr), -1.0)
    assert np.allclose(data[0, 0], ref, atol=1e-5)
    # 48-60 dBZ (37-205 mm/h), which float16 rain rates turned into 60 dBZ in T0, keep their value
    strong = (dbz >= 48) & (dbz <= 60) & f.coverage[:SIZE, :SIZE]
    assert strong.any() and np.allclose(data[0, 0][strong], dbz[strong] / 30 - 1, atol=1e-6)


def test_mask_marks_pixels_outside_coverage(store):
    path, _ = store
    src = CubeSource(path, np.array([[0, 0, 0]]), steps=18, cube_t=24, size=SIZE, augment=False)
    data, mask, v = src.sample(0, 0)
    # frame 0 (k % 7 == 0) has its first two rows outside coverage; a view that contains it masks them
    if v.start == 0:
        assert (mask[0, 0, :2] == 0).all() and (data[0, 0, :2] == -1).all()
    assert (mask[0, 0, 2:] == 1).all()


def test_views_follow_irene_choices():
    v = [draw_view(sample_rng(0, 0, i), 24, 18, True) for i in range(400)]
    starts = {x.start for x in v}
    assert starts == set(range(7))
    assert 0.4 < np.mean([x.k_rot > 0 for x in v]) < 0.6
    assert {x.k_rot for x in v} == {0, 1, 2, 3}
    assert 0.4 < np.mean([x.hflip for x in v]) < 0.6 and 0.4 < np.mean([x.vflip for x in v]) < 0.6
    assert all(x == View(x.start, 0, False, False) for x in (draw_view(sample_rng(0, 0, i), 24, 18, False)
                                                             for i in range(50)))


def test_views_differ_between_samples_and_repeat_for_the_same_key():
    a = [draw_view(sample_rng(3, 2, i), 24, 18, True) for i in range(64)]
    b = [draw_view(sample_rng(3, 2, i), 24, 18, True) for i in range(64)]
    assert a == b                                          # same (seed, epoch, index): same view
    assert len(set(a)) > 20                                # different indices (and workers): different views
    c = [draw_view(sample_rng(3, 3, i), 24, 18, True) for i in range(64)]
    assert a != c                                          # a new epoch draws anew


def test_apply_view_is_a_rotation_and_flips():
    a = np.arange(2 * 4 * 4).reshape(2, 4, 4)
    assert np.array_equal(apply_view(a, View(0, 1, False, False)), np.rot90(a, 1, axes=(-2, -1)))
    assert np.array_equal(apply_view(a, View(0, 0, True, False)), a[..., ::-1])
    assert np.array_equal(apply_view(a, View(0, 0, False, True)), a[..., ::-1, :])


def test_epoch_order_is_a_permutation_fixed_by_seed_and_epoch():
    o = epoch_order(100, 1, 0)
    assert sorted(o) == list(range(100)) and np.array_equal(o, epoch_order(100, 1, 0))
    assert not np.array_equal(o, epoch_order(100, 1, 1))
