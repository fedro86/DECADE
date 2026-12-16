"""Unit tests of the level correction (H3, #20): known synthetic offsets, one per period, are removed."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pytest

from opera_ds.clean import rain_rate
from opera_ds.correct import V1, LevelOffsets, correct_composite, correction_attrs, period_index, shift_dbz

KNOWN = LevelOffsets(name="test", target="synthetic", log10_k=(0.15, -0.05, 0.02), source="test")
TIMES = (dt.datetime(2014, 6, 1, 12), dt.datetime(2017, 1, 15), dt.datetime(2021, 9, 30, 23, 45))


def rain_field(shape=(40, 40), peak=45.0, sigma=6.0):
    """A smooth rain cell in dBZ on a dry (0 dBZ) background, with an edge of no coverage."""
    y, x = np.mgrid[0:shape[0], 0:shape[1]]
    d2 = (y - shape[0] / 2) ** 2 + (x - shape[1] / 2) ** 2
    f = np.maximum(peak - d2 / (2 * sigma ** 2) * 10.0, 0.0).astype(np.float32)
    f[:, :3] = np.nan
    return f


def test_period_boundaries():
    assert period_index(dt.datetime(2013, 4, 1)) == 0
    assert period_index(dt.datetime(2015, 11, 30, 23, 45)) == 0
    assert period_index(dt.datetime(2015, 12, 1)) == 1
    assert period_index(dt.datetime(2018, 7, 31, 23, 45)) == 1
    assert period_index(dt.datetime(2018, 8, 1)) == 2
    assert period_index(dt.datetime(2024, 7, 5, 6)) == 2       # last ODYSSEY file, overlap days
    with pytest.raises(ValueError):
        period_index(dt.datetime(2013, 3, 31, 23, 45))


def test_v1_shifts():
    assert V1.shift_db(0) == pytest.approx(16 * 0.127)          # A about +2 dB
    assert V1.shift_db(1) == pytest.approx(16 * 0.023)
    assert V1.shift_db(2) == pytest.approx(16 * 0.006)


@pytest.mark.parametrize("p", [0, 1, 2])
def test_known_offset_removed(p):
    """A field made weaker by a known offset of its period comes back to the truth once corrected."""
    t = TIMES[p]
    truth = rain_field()
    weak = shift_dbz(truth, -KNOWN.shift_db(p))
    back = correct_composite(weak, t, KNOWN)
    # echoes that the weakening kept above 0 dBZ come back exactly
    kept = np.isfinite(truth) & (truth + min(0.0, -KNOWN.shift_db(p)) > 0)
    np.testing.assert_allclose(back[kept], truth[kept], atol=1e-4)
    assert np.isnan(back[:, :3]).all()


@pytest.mark.parametrize("p", [0, 1, 2])
def test_rain_rate_scales_by_k(p):
    """Between the rain threshold and the cap, every rain rate is multiplied by k."""
    f = rain_field()
    out = correct_composite(f, TIMES[p], KNOWN)
    s = KNOWN.shift_db(p)
    inside = np.isfinite(f) & (f >= 7.0 - min(s, 0)) & (f + max(s, 0) <= 55.0) & (f + s >= 7.0)
    ratio = rain_rate(out[inside]) / rain_rate(f[inside])
    np.testing.assert_allclose(ratio, 10 ** KNOWN.log10_k[p], rtol=1e-4)


def test_no_echo_and_coverage_kept():
    f = rain_field()
    out = correct_composite(f, TIMES[0], V1)
    dry = f == 0
    assert (out[dry] == 0).all()
    assert np.isnan(out[np.isnan(f)]).all()
    assert out.dtype == f.dtype


def test_negative_shift_stops_at_floor():
    f = np.array([[0.0, 0.5, 3.0, np.nan, 30.0]], np.float32)
    out = shift_dbz(f, -2.0)
    np.testing.assert_array_equal(out[0, [0, 1, 2, 4]], [0.0, 0.0, 1.0, 28.0])
    assert np.isnan(out[0, 3])


def test_attrs():
    a = correction_attrs(dt.datetime(2014, 1, 1), V1)
    assert a["level_period"] == "A"
    assert a["level_shift_db"] == pytest.approx(2.032)
    assert a["level_correction"] == "h3-intensity-v1"
    assert correction_attrs(dt.datetime(2019, 1, 1))["level_period"] == "C"


# --- offsets per country of the nearest radar (decided 30/11/2026)

from opera_ds.correct import CROP, EXTRAPOLATED, OWN, CountryOffsets, nearest_radar_country, offset_map  # noqa: E402

TABLE = CountryOffsets(name="test-country", target="synthetic",
                       by_country={"BE": (0.127, 0.023, 0.006), "NL": (0.29, 0.14, 0.26),
                                   "CH": (np.nan, 0.01, -0.1)},
                       crop=(0.107, 0.068, 0.0), source="test")
RADARS = {"bewid": (5.5056, 49.9135, "BE"), "nlhrw": (5.1381, 51.8371, "NL"), "frabb": (1.8, 50.1, "FR")}


def test_nearest_radar_country():
    lon = np.array([[5.4, 5.2, 1.9]])
    lat = np.array([[50.0, 51.7, 50.0]])
    np.testing.assert_array_equal(nearest_radar_country(lon, lat, RADARS), [["BE", "NL", "FR"]])


def test_offset_map_labels():
    country = np.array([["BE", "NL", "FR"], ["BE", "NL", "FR"]], dtype=object)
    land = np.array([[True, True, True], [False, False, False]])
    k, lab = offset_map(TIMES[1], TABLE, country, land)
    np.testing.assert_allclose(k[0], [0.023, 0.14, 0.068], atol=1e-6)        # B: own, own, whole crop
    np.testing.assert_array_equal(lab[0], [OWN, OWN, CROP])
    np.testing.assert_array_equal(lab[1], [EXTRAPOLATED] * 3)                # sea: labelled, same offsets
    np.testing.assert_allclose(k[1], k[0])


def test_country_correction_per_pixel():
    """Each pixel moves by the shift of its own country; a field weakened country by country comes back."""
    truth = rain_field((40, 40))
    country = np.where(np.arange(40)[None, :] < 20, "BE", "NL").astype(object).repeat(40, 0)
    k, _ = offset_map(TIMES[0], TABLE, country)
    weak = shift_dbz(truth, -16 * k)
    back = correct_composite(weak, TIMES[0], TABLE, country=country)
    kept = np.isfinite(truth) & (truth - 16 * k > 0)
    np.testing.assert_allclose(back[kept], truth[kept], atol=1e-4)
    with pytest.raises(ValueError):
        correct_composite(weak, TIMES[0], TABLE)


def test_country_table_from_csv(tmp_path):
    path = tmp_path / "offsets.csv"
    rows = ["country,period,log10_k,cells"] + [f"{c},{p},{v},100" for c, vals in
                                                (("BE", (0.127, 0.023, 0.006)), ("crop", (0.107, 0.068, 0.0)))
                                                for p, v in zip("ABC", vals)]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    t = CountryOffsets.from_csv(path, name="from-csv")
    assert t.by_country == {"BE": (0.127, 0.023, 0.006)}
    assert t.crop == (0.107, 0.068, 0.0)
    a = correction_attrs(TIMES[0], t)
    assert a["level_period"] == "A" and a["level_log10_k_crop"] == pytest.approx(0.107)


def test_country_short_of_cells_in_one_period():
    country = np.array([["CH"]], dtype=object)
    k, lab = offset_map(TIMES[0], TABLE, country)            # A: too few cells, whole crop
    assert lab[0, 0] == CROP and k[0, 0] == pytest.approx(0.107)
    k, lab = offset_map(TIMES[2], TABLE, country)            # C: its own
    assert lab[0, 0] == OWN and k[0, 0] == pytest.approx(-0.1)


def test_v2_is_the_default_and_v1_is_kept():
    """Target D with the fixed clutter of CIRRUS filled (H10, #108): V2 is the default, V1 stays for traceability."""
    from opera_ds.correct import V2
    assert V2.log10_k == (0.106, 0.002, -0.016)
    assert V2.shift_db(0) == pytest.approx(16 * 0.106)
    assert V2.shift_db(2) == pytest.approx(-16 * 0.016)
    assert correction_attrs(dt.datetime(2014, 1, 1))["level_correction"] == "h3-intensity-v2"
    assert V1.log10_k == (0.127, 0.023, 0.006)


def test_archive_v1_country_table_is_in_git_with_belgium_as_v2():
    from pathlib import Path

    from opera_ds.correct import ARCHIVE_V1_COUNTRY_TABLE, V2
    path = Path(__file__).resolve().parents[1] / ARCHIVE_V1_COUNTRY_TABLE
    t = CountryOffsets.from_csv(path, name="archive-v1")
    assert t.by_country["Belgium"] == pytest.approx(V2.log10_k)
    assert all(np.isfinite(t.crop))
