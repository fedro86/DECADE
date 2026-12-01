"""Unit tests of the estimation of the level offsets (H3, #20): known synthetic offsets come back."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pytest
from scipy import stats

from opera_ds.level import (PERIODS, balanced_offset, bridge_term, drift_term, expanded_uncertainty, hour_index,
                            intensity_log_ratio, month_hours, period_middle, period_of_month, wet_counts)

SEASON = np.array([0.05, 0.03, 0.0, -0.02, -0.04, -0.05, -0.05, -0.03, 0.0, 0.02, 0.04, 0.05])


def months_of(p):
    (y0, m0), (y1, m1) = PERIODS[p]
    return [(y, m) for y in range(y0, y1 + 1) for m in range(1, 13) if (y0, m0) <= (y, m) <= (y1, m1)]


def synthetic(levels, noise=0.0, seed=0):
    """Monthly log10 series with a level per period and the same seasonal cycle everywhere."""
    rng = np.random.default_rng(seed)
    return {ym: levels[p] + SEASON[ym[1] - 1] + noise * rng.standard_normal()
            for p in "ABCD" for ym in months_of(p)}


def test_periods():
    assert period_of_month((2013, 4)) == "A"
    assert period_of_month((2015, 12)) == "B"
    assert period_of_month((2018, 8)) == "C"
    assert period_of_month((2024, 7)) == "D"
    assert period_of_month((2025, 11)) == "D"
    assert period_of_month((2013, 3)) is None
    assert period_of_month((2025, 12)) is None


@pytest.mark.parametrize("p", "ABC")
def test_known_offset_comes_back(p):
    """The seasonal cycle cancels in the balance; the offset is the level difference exactly."""
    levels = {"A": 0.40, "B": 0.50, "C": 0.52, "D": 0.55}
    o = balanced_offset(synthetic(levels), p)
    assert o.log10_k == pytest.approx(levels["D"] - levels[p], abs=1e-12)
    assert o.half95 == pytest.approx(0.0, abs=1e-12)
    assert o.n_months == 12


def test_unbalanced_months_do_not_bias():
    """A period with more winters than summers still gives the level difference (the balance is per calendar
    month)."""
    levels = {"A": 0.40, "B": 0.50, "C": 0.52, "D": 0.55}
    s = synthetic(levels)
    for ym in [k for k in s if period_of_month(k) == "C" and k[1] in (6, 7, 8) and k[0] < 2022]:
        del s[ym]
    assert balanced_offset(s, "C").log10_k == pytest.approx(0.03, abs=1e-12)


def test_interval_covers_with_noise():
    """With noise, the 95% interval covers the true offset in about 95% of the trials."""
    levels = {"A": 0.40, "B": 0.50, "C": 0.52, "D": 0.55}
    hits = [abs(balanced_offset(synthetic(levels, 0.05, seed), "A").log10_k - 0.15) <=
            balanced_offset(synthetic(levels, 0.05, seed), "A").half95 for seed in range(400)]
    assert 0.90 <= np.mean(hits) <= 0.99


def test_missing_calendar_month():
    levels = {"A": 0.40, "B": 0.50, "C": 0.52, "D": 0.55}
    s = {k: v for k, v in synthetic(levels).items() if not (period_of_month(k) == "D" and k[1] == 1)}
    o = balanced_offset(s, "B")
    assert o.n_months == 11 and np.isnan(o.by_month[0])
    assert o.log10_k == pytest.approx(0.05, abs=1e-12)


def test_offset_u():
    levels = {"A": 0.40, "B": 0.50, "C": 0.52, "D": 0.55}
    o = balanced_offset(synthetic(levels, 0.05, 3), "A")
    assert o.u == pytest.approx(o.half95 / stats.t.ppf(0.975, 11))
    assert o.dof == 11


def test_intensity_ratio():
    # radar 10 wet hours summing 30 mm (3 mm/h), reference 20 wet hours summing 30 mm (1.5 mm/h): ratio 2
    assert intensity_log_ratio(10, 30.0, 20, 30.0) == pytest.approx(np.log10(2.0))
    assert np.isnan(intensity_log_ratio(0, 0.0, 20, 30.0))


def test_wet_counts():
    radar = np.array([[0.05, 0.2, np.nan], [1.0, 0.0, 0.3]])
    ref = np.array([[0.2, 0.1, 0.5], [np.nan, 0.4, 0.1]])
    nr, sr, ne, se = wet_counts(radar, ref, axis=None)
    # finite in both: (0,0), (0,1), (1,1), (1,2)
    assert (nr, ne) == (2, 4)
    assert sr == pytest.approx(0.5) and se == pytest.approx(0.8)


def test_expanded_uncertainty():
    # one t term alone: U is its own t half-width
    u = 0.02
    U, k, nu = expanded_uncertainty([(u, 11)])
    assert nu == pytest.approx(11) and U == pytest.approx(stats.t.ppf(0.975, 11) * u)
    # a dominant rectangular term pushes the effective degrees of freedom up and k towards 1.96
    U2, k2, nu2 = expanded_uncertainty([(u, 11), (0.1, np.inf)])
    assert nu2 > 1000 and k2 == pytest.approx(1.96, abs=0.01)
    assert U2 == pytest.approx(k2 * np.hypot(u, 0.1))


def test_numbers_of_g1():
    """The terms of period A in docs/method.md, *Level on the intensity*, table 1: u offset 0.024, bridge over
    Europe 0.030 (gap 0.052), k 1.99, so U Europe about 0.076 (x1.12-1.60 around x1.34)."""
    U, k, _ = expanded_uncertainty([(0.024, 11), (bridge_term(0.052), np.inf)])
    assert bridge_term(0.052) == pytest.approx(0.030, abs=5e-4)
    assert k == pytest.approx(1.99, abs=0.01)
    assert U == pytest.approx(0.076, abs=2e-3)


def test_drift_term():
    assert drift_term(0.002, 155, 10.0) == pytest.approx(0.02 / stats.t.ppf(0.975, 155))
    # D: 7/2024-11/2025, month middles from 2024.54 to 2025.88
    assert period_middle("D") == pytest.approx((2024 + 6.5 / 12 + 2025 + 10.5 / 12) / 2)


def test_hour_index_and_month_boundary():
    start, nh = month_hours(2014, 2)
    assert nh == 28 * 24
    assert hour_index(dt.datetime(2014, 2, 1, 0, 15), start) == 0
    assert hour_index(dt.datetime(2014, 2, 1, 1, 0), start) == 0
    assert hour_index(dt.datetime(2014, 2, 1, 1, 5), start) == 1
    assert hour_index(dt.datetime(2014, 2, 1, 0, 0), start) == -1          # last hour of January
    assert hour_index(dt.datetime(2014, 3, 1, 0, 0), start) == nh - 1      # closes the last hour of February
