"""Tests of opera_ds/breaks.py on synthetic series (H9, #103)."""
import numpy as np
import pytest

from opera_ds import breaks as b


def test_snht_profile_matches_the_formula():
    rng = np.random.default_rng(1)
    x = rng.standard_normal(40)
    z = (x - x.mean()) / x.std()
    t = b.snht_profile(x, nmin=1)[0]
    for v in (1, 7, 20, 39):
        want = v * z[:v].mean() ** 2 + (40 - v) * z[v:].mean() ** 2
        assert t[v - 1] == pytest.approx(want)


def test_snht_dates_the_last_value_of_the_old_level():
    x = np.r_[np.zeros(30), np.ones(30)] + 0.05 * np.random.default_rng(2).standard_normal(60)
    t0, v = b.snht(x)
    assert v == 30                      # 30 values with the old level; the new level starts at index 30


def test_white_noise_critical_values_match_alexandersson_1986():
    # Alexandersson 1986, figure 1: T95 = 9.15 (n = 100), 9.35 (n = 150), with standardised series and nmin = 1
    assert b.critical(100, 0.0, nmin=1) == pytest.approx(9.15, abs=0.35)
    assert b.critical(150, 0.0, nmin=1) == pytest.approx(9.35, abs=0.35)


def test_critical_values_grow_with_autocorrelation():
    assert b.critical(135, 0.5) > b.critical(135, 0.2) > b.critical(135, 0.0)


def test_false_alarm_rate_on_ar1_series_is_near_nominal():
    # ticket #103: on AR(1) series without breaks the rate is within the Monte Carlo interval of 5 %
    rng = np.random.default_rng(3)
    n, k, phi = 135, 300, 0.3
    hits = sum(bool(b.stepwise(x, reps=2000)["breaks"]) for x in b.ar1(n, phi, k, rng))
    lo, hi = 0.05 - 2.6 * np.sqrt(0.05 * 0.95 / k), 0.05 + 2.6 * np.sqrt(0.05 * 0.95 / k)
    assert lo <= hits / k <= hi


def test_stepwise_finds_two_known_breaks():
    rng = np.random.default_rng(4)
    x = 0.4 * b.ar1(135, 0.3, 1, rng)[0]
    x[32:] -= 0.8
    x[64:] -= 0.8
    found = [r["split"] for r in b.stepwise(x, reps=2000)["breaks"]]
    # each segment is tested at 5 %, so an extra break can come with the true ones (the power study counts them)
    assert any(abs(f - 32) <= 2 for f in found) and any(abs(f - 64) <= 2 for f in found)


def test_residuals_remove_segment_means():
    x = np.r_[np.full(5, 1.0), np.full(5, 3.0)]
    assert np.allclose(b.residuals(x, [5]), 0)


def test_date_interval_is_narrower_for_larger_steps():
    small = b.date_interval(135, 64, 0.5, 1.0, 0.2, reps=500)
    large = b.date_interval(135, 64, 2.0, 1.0, 0.2, reps=500)
    assert large[0] <= 64 <= large[1]
    assert large[1] - large[0] < small[1] - small[0]


def test_known_date_t_on_a_step():
    rng = np.random.default_rng(5)
    x = rng.standard_normal(100)
    x[40:] += 1.5
    r = b.known_date_t(x, 40, 0.0)
    assert r["p"] < 1e-6 and r["n_before"] == 39 and r["n_after"] == 60


def test_coincidence_rate_counts_each_event_once():
    ev = [np.array([10.0, 50.0]), np.array([11.0, 12.0, 90.0])]
    # series 0: 10 has partners, 50 not; series 1: 11 and 12 have a partner, 90 not -> 3 of 5
    assert b.coincidence_rate(ev, 2, [(0, 1)]) == pytest.approx(3 / 5)
    assert b.coincidence_rate(ev, 0, [(0, 1)]) == 0


def test_coincidence_test_finds_common_dates_and_not_random_ones():
    rng = np.random.default_rng(6)
    times = [np.arange(135)] * 12
    pairs = [(i, j) for i in range(12) for j in range(i + 1, 12)]
    common = [np.sort(np.clip(np.array([32, 64]) + rng.integers(-1, 2, 2), 0, 134)) for _ in range(12)]
    rnd = [np.sort(rng.choice(135, 2, replace=False)) for _ in range(12)]
    draw = b.uniform_draw(times)
    assert b.coincidence_test(common, 2, pairs, draw, reps=200)["p"] < 0.01
    assert b.coincidence_test(rnd, 2, pairs, draw, reps=200)["p"] > 0.01


def test_detector_draw_prefers_the_ends():
    times = [np.arange(135)]
    draw = b.detector_draw(times, [0.3], reps=2000)
    rng = np.random.default_rng(7)
    d = np.concatenate([draw(0, 1, rng) for _ in range(2000)])
    ends = np.mean((d < 20) | (d >= 115))       # 40 of 131 possible splits, about 31 % if uniform
    assert ends > 0.4


def test_power_without_breaks_is_the_false_alarm_rate():
    r = b.power(135, 0.3, 1.0, [], [], reps=200, crit_reps=2000)
    assert r["hit"] == [] and r["false"] < 0.12


def test_power_grows_with_the_step():
    small = b.power(135, 0.3, 1.0, [64], [0.3], reps=100, crit_reps=2000)["hit"][0]
    large = b.power(135, 0.3, 1.0, [64], [2.0], reps=100, crit_reps=2000)["hit"][0]
    assert large > 0.8 and large > small


def test_the_two_steps_on_a_synthetic_network():
    # step 1 on 12 radars with breaks near 32 and 64, then step 2 finds that the dates cluster
    rng = np.random.default_rng(8)
    events, times, phis = [], [], []
    for _ in range(12):
        x = 0.4 * b.ar1(135, 0.3, 1, rng)[0]
        x[32 + rng.integers(-1, 2):] -= 1.0
        x[64 + rng.integers(-1, 2):] -= 1.0
        r = b.stepwise(x, reps=2000)
        events.append(np.array([q["split"] for q in r["breaks"]]))
        times.append(np.arange(135))
        phis.append(r["phi"])
    pairs = [(i, j) for i in range(12) for j in range(i + 1, 12)]
    t = b.coincidence_test(events, 2, pairs, b.detector_draw(times, phis, reps=2000), reps=200)
    assert t["p"] < 0.01 and t["rate"] > t["null_q95"]


def test_merge_dates_documented_first_then_the_most_common():
    # three breaks around 10 with 12 documented; a pair at 40; one wide interval that covers both
    dates = [9, 10, 11, 40, 40, 38]
    lo = [5, 8, 10, 36, 38, 0]
    hi = [13, 14, 15, 44, 41, 60]
    out = b.merge_dates(dates, lo, hi, documented=[12])
    assert out[0]["boundary"] == 12 and out[0]["documented"]
    assert sorted(out[0]["members"]) == [0, 1, 2, 5]           # every interval containing 12, the wide one too
    assert (out[0]["lo"], out[0]["hi"]) == (10, 13)            # the intersection
    assert out[1]["boundary"] == 40 and not out[1]["documented"]
    assert sorted(out[1]["members"]) == [3, 4]
    assert (out[1]["lo"], out[1]["hi"]) == (38, 41)


def test_merge_dates_leaves_a_date_outside_every_interval_alone():
    out = b.merge_dates([10, 10, 50], [8, 9, 49], [12, 11, 51])
    assert [o["boundary"] for o in out] == [10, 50]
    assert [len(o["members"]) for o in out] == [2, 1]
    for o in out:
        assert o["lo"] <= o["boundary"] <= o["hi"]


def test_merge_dates_refuses_a_date_outside_its_own_interval():
    # merge_dates([10], [0], [5]) used to loop forever (review of #107)
    with pytest.raises(ValueError):
        b.merge_dates([10], [0], [5])


def test_merge_dates_spread_shows_what_the_intersection_hides():
    # Federico's example: three breaks at 3 and four at 8, intervals 0-9 and 7-10
    out = b.merge_dates([3, 3, 3, 8, 8, 8, 8], [0, 0, 0, 7, 7, 7, 7], [9, 9, 9, 10, 10, 10, 10])
    assert len(out) == 1 and out[0]["boundary"] == 8
    assert (out[0]["lo"], out[0]["hi"]) == (7, 9)
    assert (out[0]["date_min"], out[0]["date_max"]) == (3, 8)


def test_documented_segment_skips_the_documented_change_itself():
    # a break at 33 whose interval holds the documented split 32 is the same change; a break at 70 bounds it
    assert b.documented_segment(122, 32, [(33, 30, 36), (70, 66, 74)]) == (0, 70)
    assert b.documented_segment(122, 32, [(10, 8, 12), (70, 66, 74)]) == (10, 70)


def test_known_date_t_on_its_segment_ignores_a_later_step():
    # one step at 70 only: on the whole series the test at 32 fires, on the segment up to 70 it should not
    rng = np.random.default_rng(3)
    fired_whole = fired_segment = 0
    for _ in range(100):
        x = 0.22 * b.ar1(122, 0.42, 1, rng)[0]
        x[70:] -= 0.48
        fired_whole += b.known_date_t(x, 32, 0.42)["p"] < 0.05
        a, e = b.documented_segment(122, 32, [(70, 66, 74)])
        fired_segment += b.known_date_t(x[a:e], 32 - a, 0.42)["p"] < 0.05
    assert fired_whole > 80 and fired_segment < 15


def test_known_date_t_needs_nmin_values_on_each_side():
    x = np.arange(20, dtype=float)
    assert np.isnan(b.known_date_t(x, 2, 0.0)["p"])
