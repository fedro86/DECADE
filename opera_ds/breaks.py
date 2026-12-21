"""Breaks of the ODYSSEY periods, radar by radar, and whether their dates cluster (H9, #103).

docs/method.md, *Period boundaries: change-point procedure (H9)*. Three parts:

1. **Breaks per radar.** SNHT (Alexandersson 1986, eqs. 1-7; Wang et al. 2007, section 2) on a standardised
   series: T_v = v * mean(z[:v])**2 + (n - v) * mean(z[v:])**2, maximised over v; v is the number of values with
   the old level, so the break falls between index v - 1 and v. Several breaks by the stepwise search of Wang
   2008 (section 3, figure 6): add the most significant break of any segment, one at a time, then re-test each
   break with the others in and remove the least significant, one at a time. Critical values and p-values from
   Monte Carlo AR(1) series with the series' length and lag-1 autocorrelation (WMO 2020, section 5.3.2), the
   autocorrelation estimated from the residuals of the fit with the breaks in (Wang 2008, p. 2430).
2. **Interval of each date** (Menne and Williams 2009, section 3e): the spread of the SNHT date on AR(1) series
   with one step of the observed size and noise at the observed position.
3. **Do the dates cluster across radars?** Event coincidence analysis (Donges et al. 2016): the aggregated
   coincidence rate over pairs of series (section 2.2) with a symmetric window |t_a - t_b| <= dt (section 2), and
   a Monte Carlo null that keeps each series' number of events (section 3), with the dates drawn from where the
   detector puts breaks in series without any (section 2.3.3).

Choices of ours, not in the sources, are marked "ours" in the docstrings and in docs/method.md.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

NMIN = 5            # minimum segment, in values: RHtests (Wang 2008, p. 2425)
ALPHA = 0.05        # nominal level (ticket #103)
REPS = 10_000       # Monte Carlo series per critical value (ours, #107, 15/12/2026)
REPS_DATE = 2_000   # Monte Carlo series per date interval (ours)
PHI_STEP = 0.01     # the null is computed on a grid of the lag-1 autocorrelation (ours: a cache, not a method)


# ---------------------------------------------------------------- SNHT


def snht_profile(x: np.ndarray, nmin: int = NMIN) -> np.ndarray:
    """T_v of SNHT for every split v (values before the break), NaN where a side would have fewer than `nmin`
    values. `x` may be 2-D (one series per row). The series is standardised with its own mean and standard
    deviation (Alexandersson 1986, eqs. 1-7)."""
    x = np.atleast_2d(np.asarray(x, float))
    n = x.shape[1]
    sd = x.std(axis=1, keepdims=True)
    z = (x - x.mean(axis=1, keepdims=True)) / np.where(sd > 0, sd, 1.0)
    c = np.cumsum(z, axis=1)[:, :-1]                  # sum of the first v values, v = 1 .. n-1
    v = np.arange(1, n)
    t = c ** 2 / v + c ** 2 / (n - v)                 # the total of z is 0, so the second sum is -c
    t[:, (v < nmin) | (n - v < nmin)] = np.nan
    return t


def snht(x: np.ndarray, nmin: int = NMIN) -> tuple[float, int]:
    """(T0, v): the maximal statistic and its split; v values have the old level."""
    t = snht_profile(x, nmin)[0]
    if np.all(np.isnan(t)):
        return np.nan, -1
    i = int(np.nanargmax(t))
    return float(t[i]), i + 1


# ---------------------------------------------------------------- AR(1) Monte Carlo


def ar1(n: int, phi: float, size: int, rng: np.random.Generator) -> np.ndarray:
    """`size` stationary AR(1) series of length n with unit marginal variance."""
    e = rng.standard_normal((size, n))
    out = np.empty((size, n))
    out[:, 0] = e[:, 0]
    s = np.sqrt(1.0 - phi ** 2)
    for i in range(1, n):
        out[:, i] = phi * out[:, i - 1] + s * e[:, i]
    return out


def lag1(r: np.ndarray) -> float:
    """Lag-1 autocorrelation of residuals, clipped to [-0.2, 0.95], the range of Wang 2008 (section 2a)."""
    r = np.asarray(r, float) - np.mean(r)
    d = np.sum(r * r)
    phi = float(np.sum(r[1:] * r[:-1]) / d) if d > 0 else 0.0
    return float(np.clip(phi, -0.2, 0.95))


def _grid(phi: float) -> float:
    return round(round(phi / PHI_STEP) * PHI_STEP, 4)


@lru_cache(maxsize=None)
def null_max(n: int, phi: float, nmin: int = NMIN, reps: int = REPS, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """Maximal SNHT statistic and its split on `reps` AR(1) series without a break: (sorted T0, splits v).
    Cached by (n, phi on its grid, nmin, reps, seed)."""
    rng = np.random.default_rng([seed, n, int(round(phi * 1000)) + 1000, nmin, reps])
    t = snht_profile(ar1(n, phi, reps, rng), nmin)
    ok = ~np.all(np.isnan(t), axis=1)
    tm = np.full(reps, np.nan)
    v = np.full(reps, -1)
    tm[ok] = np.nanmax(t[ok], axis=1)
    v[ok] = np.nanargmax(t[ok], axis=1) + 1
    return np.sort(tm[ok]), v[ok]


def p_value(t0: float, n: int, phi: float, nmin: int = NMIN, reps: int = REPS) -> float:
    """Monte Carlo p-value of a maximal statistic t0: (1 + #{null >= t0}) / (reps + 1)."""
    null, _ = null_max(n, _grid(phi), nmin, reps)
    k = len(null) - np.searchsorted(null, t0, side="left")
    return (1 + k) / (len(null) + 1)


def critical(n: int, phi: float, alpha: float = ALPHA, nmin: int = NMIN, reps: int = REPS) -> float:
    """The (1 - alpha) quantile of the maximal statistic on AR(1) series."""
    null, _ = null_max(n, _grid(phi), nmin, reps)
    return float(np.quantile(null, 1 - alpha))


# ---------------------------------------------------------------- several breaks (Wang 2008)


def residuals(x: np.ndarray, breaks: list[int]) -> np.ndarray:
    """x minus the mean of its segment; `breaks` are splits (first index of each new level)."""
    x = np.asarray(x, float)
    r = np.empty_like(x)
    edges = [0, *sorted(breaks), len(x)]
    for a, b in zip(edges[:-1], edges[1:]):
        r[a:b] = x[a:b] - x[a:b].mean()
    return r


def stepwise(x: np.ndarray, alpha: float = ALPHA, nmin: int = NMIN, reps: int = REPS,
             candidate_in_fit: bool = False) -> dict:
    """Breaks of one series by the stepwise search of Wang 2008 (section 3, figure 6), with SNHT as the
    statistic and AR(1) critical values.

    Returns {"breaks": [{"split", "t", "p", "segment"}], "phi": lag-1 autocorrelation of the final residuals}.
    `split` is the first index of the new level. In the add phase the autocorrelation comes from the residuals of
    the fit with the breaks found so far, without the candidate: with the candidate in (Wang 2008, procedure 1)
    the false-alarm rate on AR(1) series of 122 values without breaks is 5.6-12.7% over the observed
    autocorrelations, against 3.2-4.3% without it (1,000 series each, `scripts/period_breaks.py power`,
    21/12/2026; ours, docs/method.md). In the remove phase each break is tested at its own split on
    the segment between its neighbours, against the null of the maximal statistic for that segment length.
    `candidate_in_fit=True` gives the variant of Wang 2008 (procedure 1), kept to reproduce the false alarms above
    (`scripts/period_breaks.py power`)."""
    x = np.asarray(x, float)
    n = len(x)
    breaks: list[int] = []
    while True:                                       # add, one at a time
        phi = lag1(residuals(x, breaks))
        edges = [0, *sorted(breaks), n]
        best = None
        for a, b in zip(edges[:-1], edges[1:]):
            if b - a < 2 * nmin:
                continue
            t0, v = snht(x[a:b], nmin)
            if v < 0:
                continue
            ph = lag1(residuals(x, breaks + [a + v])) if candidate_in_fit else phi
            p = p_value(t0, b - a, ph, nmin, reps)
            if best is None or p < best[0]:
                best = (p, a + v)
        if best is None or best[0] >= alpha:
            break
        breaks.append(best[1])
    while breaks:                                     # re-test each with the others in, remove the weakest
        phi = lag1(residuals(x, breaks))
        bs = sorted(breaks)
        edges = [0, *bs, n]
        tests = []
        for i, s in enumerate(bs):
            a, b = edges[i], edges[i + 2]
            t = snht_profile(x[a:b], 1)[0][s - a - 1]
            tests.append((p_value(float(t), b - a, phi, nmin, reps), s, float(t), (a, b)))
        worst = max(tests)
        if worst[0] < alpha:
            break
        breaks.remove(worst[1])
    phi = lag1(residuals(x, breaks))
    out = []
    bs = sorted(breaks)
    edges = [0, *bs, n]
    for i, s in enumerate(bs):
        a, b = edges[i], edges[i + 2]
        t = float(snht_profile(x[a:b], 1)[0][s - a - 1])
        out.append(dict(split=s, t=t, p=p_value(t, b - a, phi, nmin, reps), segment=(a, b)))
    return dict(breaks=out, phi=phi)


def date_interval(seg_len: int, split: int, step: float, sigma: float, phi: float, nmin: int = NMIN,
                  reps: int = REPS_DATE, level: float = 0.95, seed: int = 0) -> tuple[int, int]:
    """Interval of an SNHT date (Menne and Williams 2009, section 3e): on `reps` AR(1) series of length `seg_len`
    with marginal standard deviation `sigma` and one step of `step` at `split`, the central `level` range of the
    split SNHT finds. Returned as splits relative to the start of the segment."""
    rng = np.random.default_rng([seed, seg_len, split, int(round(phi * 1000)) + 1000])
    x = sigma * ar1(seg_len, phi, reps, rng)
    x[:, split:] += step
    t = snht_profile(x, nmin)
    v = np.nanargmax(t, axis=1) + 1
    lo, hi = np.quantile(v, [(1 - level) / 2, 1 - (1 - level) / 2])
    return int(np.floor(lo)), int(np.ceil(hi))


def known_date_t(x: np.ndarray, split: int, phi: float, nmin: int = NMIN) -> dict:
    """Two-sample t-test at a documented split on the prewhitened series, x_t - phi * x_(t-1) (Wang 2008,
    "type 0" break; WMO 2020, section 3.2.1). `x` should be the segment between the neighbouring breaks, not the
    whole series, or a break elsewhere moves the means as well (`documented_segment`). With fewer than `nmin`
    prewhitened values on a side, t and p are NaN: the date is not tested."""
    from scipy.stats import ttest_ind

    x = np.asarray(x, float)
    w = x[1:] - phi * x[:-1]
    s = split - 1                                     # w[i] belongs to x[i + 1]
    if s < nmin or len(w) - s < nmin:
        return dict(t=np.nan, p=np.nan, n_before=int(max(s, 0)), n_after=int(max(len(w) - s, 0)))
    r = ttest_ind(w[:s], w[s:], equal_var=True)
    return dict(t=float(r.statistic), p=float(r.pvalue), n_before=int(s), n_after=int(len(w) - s))


def documented_segment(n: int, split: int, others: list[tuple[int, int, int]]) -> tuple[int, int]:
    """(a, b): the segment around a documented `split` between the neighbouring detected breaks, as the remove
    phase of `stepwise` tests each break. `others` are the detected breaks as (split, lo, hi), with lo..hi the
    splits of their 95% date interval; a break whose interval contains `split` is the documented change itself
    and does not bound the segment (ours, review of #107, 16/12/2026)."""
    bounds = [s for s, lo, hi in others if not lo <= split <= hi]
    a = max([s for s in bounds if s <= split], default=0)
    b = min([s for s in bounds if s > split], default=n)
    return a, b


# ---------------------------------------------------------------- do the dates cluster? (Donges et al. 2016)


def coincidence_rate(events: list[np.ndarray], dt: float, pairs: list[tuple[int, int]]) -> float:
    """Aggregated coincidence rate over `pairs` (Donges et al. 2016, section 2.2), with a symmetric window
    (section 2): for each pair, the events of each series with at least one event of the other within dt
    (several partners count once), summed over the pairs and both directions, over the total number of events
    counted. Counting both directions of a pair of series of the same type is our extension of the paper,
    which pairs two types."""
    hit = tot = 0
    for i, j in pairs:
        a, b = np.asarray(events[i], float), np.asarray(events[j], float)
        if len(a) == 0 or len(b) == 0:
            tot += len(a) + len(b)
            continue
        d = np.abs(a[:, None] - b[None, :]) <= dt
        hit += int(d.any(axis=1).sum()) + int(d.any(axis=0).sum())
        tot += len(a) + len(b)
    return hit / tot if tot else np.nan


def coincidence_test(events: list[np.ndarray], dt: float, pairs: list[tuple[int, int]],
                     draw, reps: int = 1000, seed: int = 0) -> dict:
    """Monte Carlo test of the aggregated coincidence rate (Donges et al. 2016, section 3): `reps` surrogate
    sets keep each series' number of events, with dates from `draw(i, k, rng)` (k dates for series i, on the
    same time axis as `events`). p = (1 + #{surrogate rate >= observed}) / (reps + 1)."""
    rng = np.random.default_rng(seed)
    obs = coincidence_rate(events, dt, pairs)
    sur = np.empty(reps)
    for r in range(reps):
        sur[r] = coincidence_rate([draw(i, len(e), rng) for i, e in enumerate(events)], dt, pairs)
    return dict(rate=obs, p=(1 + int(np.sum(sur >= obs))) / (reps + 1), null_mean=float(sur.mean()),
                null_q95=float(np.quantile(sur, 0.95)))


def uniform_draw(times: list[np.ndarray]):
    """Dates drawn uniformly, without repeat, among the times of each series (Donges et al. 2016, section 3)."""
    def draw(i, k, rng):
        return rng.choice(times[i], size=k, replace=False) if k else np.array([])
    return draw


def detector_draw(times: list[np.ndarray], phis: list[float], nmin: int = NMIN, reps: int = REPS):
    """Dates drawn where SNHT puts its maximum on AR(1) series without a break, with each series' length and
    lag-1 autocorrelation (Donges et al. 2016, section 2.3.3): keeps SNHT's preference for the ends (Wang et al.
    2007, figure 3). The k dates of a series are drawn without repeat from that distribution of splits; the
    date of a split is the time of the first value of the new level."""
    def draw(i, k, rng):
        if not k:
            return np.array([])
        n = len(times[i])
        _, v = null_max(n, _grid(phis[i]), nmin, reps)
        w = np.bincount(v, minlength=n).astype(float)[:n]
        p = w / w.sum() if (w > 0).sum() >= k else None
        return np.asarray(times[i])[rng.choice(n, size=k, replace=False, p=p)]
    return draw


# ---------------------------------------------------------------- power (ticket #103, WMO 2020, section 2.4)


def power(n: int, phi: float, sigma: float, splits: list[int], steps: list[float], reps: int = 200,
          tol: int = 2, nmin: int = NMIN, crit_reps: int = REPS, seed: int = 0, false_tol: int | None = None,
          candidate_in_fit: bool = False) -> dict:
    """Detection and false alarms of `stepwise` on `reps` AR(1) series of length n, marginal standard deviation
    `sigma`, with a step of steps[i] at splits[i] (none: the false-alarm rate). A break is found when a detected
    split lies within `tol` of it (±2 points: the hit of Wang et al. 2007, tables 5-7). Returns the share of series
    with each break found (`hit`), the share with at least one detected split farther than `false_tol` (default
    `tol`) from every true one (`false`: a true break dated a little off is not counted as an extra break when
    `false_tol` is wider), and the mean number of detected breaks."""
    false_tol = tol if false_tol is None else false_tol
    rng = np.random.default_rng([seed, n, len(splits)])
    x = sigma * ar1(n, phi, reps, rng)
    for s, d in zip(splits, steps):
        x[:, s:] += d
    hit = np.zeros(len(splits))
    false = 0
    count = 0
    for row in x:
        found = [q["split"] for q in stepwise(row, nmin=nmin, reps=crit_reps,
                                               candidate_in_fit=candidate_in_fit)["breaks"]]
        count += len(found)
        for i, s in enumerate(splits):
            hit[i] += any(abs(f - s) <= tol for f in found)
        false += any(all(abs(f - s) > false_tol for s in splits) for f in found)
    return dict(hit=(hit / reps).tolist(), false=false / reps, mean_breaks=count / reps)


# ---------------------------------------------------------------- boundaries (step 3; Menne and Williams 2009, 3e)


def merge_dates(dates, lo, hi, documented=()) -> list[dict]:
    """Merge break dates of different series into boundaries, as Menne and Williams (2009, section 3e) conflate
    the dates that fall within overlapping confidence limits: to the date of a known event within the limits,
    otherwise to the most common date within them.

    `dates`, `lo`, `hi` are integers (months), one per break, with lo <= date <= hi the 95% interval of each date.
    The paper gives the rule in words only; how it is applied here is ours (docs/method.md, step 3):

    1. each documented date, in the order given, takes every break whose interval contains it;
    2. then, among the breaks left, the most common date takes every break whose interval contains it (a tie
       goes to the date that takes more breaks, then to the earlier one); repeated until no break is left.

    So the intervals of a cluster all contain its boundary, and their intersection is never empty. That
    intersection says where the members agree with the boundary, not how well the boundary is known: when the
    members break on different dates it closes in around the winning one (review of #107, 16/12/2026). The spread
    of the member dates is given beside it. Returns one dict per cluster: boundary, documented (bool), members
    (indices into `dates`), lo, hi (the intersection), date_min, date_max (the earliest and latest member)."""
    dates, lo, hi = (np.asarray(a, dtype=int) for a in (dates, lo, hi))
    if not ((lo <= dates) & (dates <= hi)).all():
        raise ValueError("each date must lie within its own interval (lo <= date <= hi)")
    left = np.ones(len(dates), bool)
    out = []

    def take(d, doc):
        m = left & (lo <= d) & (hi >= d)
        if m.any():
            idx = np.flatnonzero(m)
            out.append(dict(boundary=int(d), documented=doc, members=idx.tolist(),
                            lo=int(lo[idx].max()), hi=int(hi[idx].min()),
                            date_min=int(dates[idx].min()), date_max=int(dates[idx].max())))
            left[idx] = False

    for d in documented:
        take(int(d), True)
    while left.any():
        cand = np.unique(dates[left])
        count = np.array([(dates[left] == d).sum() for d in cand])
        size = np.array([(left & (lo <= d) & (hi >= d)).sum() for d in cand])
        best = sorted(zip(-count, -size, cand))[0][2]
        take(int(best), False)
    return out
