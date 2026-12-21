"""Tests of opera_ds/storms.py (T10, #121)."""
import datetime as dt

import numpy as np
import pandas as pd
import pytest
import zarr

from opera_ds import archive, storms


def _storms(rows):
    return pd.DataFrame([dict(storm=i + 1, start_utc=dt.datetime.fromisoformat(a), end_utc=dt.datetime.fromisoformat(b),
                              kind="short") for i, (a, b) in enumerate(rows)])


def test_window_starts_one_hour_and_the_input_before_the_first_label():
    w = storms.storm_windows(_storms([("2013-07-27T06:00", "2013-07-27T14:00")]))
    assert w == [(dt.datetime(2013, 7, 27, 4, 35), dt.datetime(2013, 7, 27, 14, 0), [1])]
    f = storms.window_frames(w)
    # the hour ending at 06:00 holds 05:05 ... 06:00; six frames of input before it, 04:35 ... 05:00
    assert f[0] == dt.datetime(2013, 7, 27, 4, 35) and f[6] == dt.datetime(2013, 7, 27, 5, 5)
    assert len(f) == (14 * 60 - (4 * 60 + 35)) // 5 + 1


def test_overlapping_or_touching_windows_are_merged():
    w = storms.storm_windows(_storms([("2018-09-04T17:00", "2018-09-05T08:00"),
                                      ("2018-09-05T09:00", "2018-09-06T19:00"),
                                      ("2018-09-08T12:00", "2018-09-08T14:00")]))
    assert [ids for *_, ids in w] == [[1, 2], [3]]
    assert w[0][1] == dt.datetime(2018, 9, 6, 19, 0)


def test_end_before_start_is_refused():
    with pytest.raises(ValueError):
        storms.storm_windows(_storms([("2013-07-27T06:00", "2013-07-27T03:00")]))


def test_frames_by_day_and_the_days_to_sample():
    f = storms.window_frames(storms.storm_windows(_storms([("2013-07-28T01:00", "2013-07-28T02:00")])))
    by = storms.frames_by_day(f)
    assert sorted(by) == [dt.date(2013, 7, 27), dt.date(2013, 7, 28)]      # starts at 23:35 of the day before
    assert storms.storm_cube_days(f, dt.datetime(2013, 7, 27)) == [0, 1]


def test_combined_days():
    start, days, off = storms.combined_days(dt.date(2013, 7, 27), dt.datetime(2013, 8, 1), 3)
    assert (start, days, off) == (dt.datetime(2013, 7, 27), 8, 5)
    with pytest.raises(ValueError):
        storms.combined_days(dt.date(2013, 8, 2), dt.datetime(2013, 8, 1), 3)


def test_store_a_is_copied_frame_for_frame(tmp_path):
    a_path = str(tmp_path / "a.zarr")
    a = archive.create_archive(a_path, dt.datetime(2024, 7, 1), 3, (40, 30), {"product": "test"})
    rng = np.random.default_rng(0)
    data = rng.integers(0, 256, size=(2 * archive.PER_DAY, 40, 30), dtype=np.uint8)
    a["DBZH"][:2 * archive.PER_DAY] = data                     # day 2 left unwritten
    a["valid"][:2 * archive.PER_DAY] = True
    out = str(tmp_path / "s.zarr")
    g, off = storms.create_combined(out, a_path, dt.date(2024, 6, 28), {"ticket": "test"})
    assert off == 3 and g["DBZH"].shape == (6 * archive.PER_DAY, 40, 30)
    assert g.attrs["store_a_offset_days"] == 3
    storms.copy_days(a_path, out, off)
    g = zarr.open_group(out, mode="r")
    o = off * archive.PER_DAY
    assert np.array_equal(g["DBZH"][o:o + 2 * archive.PER_DAY], data)
    assert (g["DBZH"][o + 2 * archive.PER_DAY:] == archive.NODATA).all()
    assert (g["DBZH"][:o] == archive.NODATA).all()
    assert g["valid"][o:o + 2 * archive.PER_DAY].all() and not g["valid"][:o].any()
    assert not g["valid"][o + 2 * archive.PER_DAY:].any()
    assert storms.copy_days(a_path, out, off) == 0             # a second run copies nothing


def test_shift_corners():
    c = pd.DataFrame({"t": [0, 10], "x": [1, 2], "y": [3, 4]})
    s = storms.shift_corners(c, 2)
    assert s.t.tolist() == [2 * archive.PER_DAY, 2 * archive.PER_DAY + 10] and s.x.tolist() == [1, 2]
    assert c.t.tolist() == [0, 10]


def test_the_storm_list_stops_before_cirrus():
    s = storms.read_storms("configs/odyssey_storms.csv")
    f = storms.window_frames(storms.storm_windows(s))
    assert len(s) == 22 and max(f) < dt.datetime(2024, 7, 1) and min(f) >= dt.datetime(2013, 4, 1)
