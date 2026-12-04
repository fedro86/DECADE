"""Estimation of the level offsets of the ODYSSEY periods against CIRRUS (H3, #20).

The method and its numbers are in docs/method.md, *Level correction (H3)*; the decisions in docs/roadmap.md,
*Decisions taken*. This module holds what notebook 09 (sections 7 and 8) and `scripts/crop_offsets.py` computed,
so that the offsets applied to archive v1 come from code with tests:

- the monthly **intensity** ratio radar / bridge: the mean rain of the wet cell-hours (at least 0.1 mm) of the
  radar over that of ERA5-Land, each over its own wet cell-hours, in log10;
- the **balanced offset** of a period against the target D: per calendar month, the mean of D minus the mean of
  the period, then the mean of the calendar months, with the t interval of (calendar months - 1) degrees of
  freedom;
- the **expanded uncertainty** of independent terms, JCGM 100:2008: combined in quadrature (5.1.2), coverage
  factor from the t distribution at the Welch-Satterthwaite effective degrees of freedom (6.3.3, G.4.1), a type B
  term with known limits counting with infinite degrees of freedom (G.4.2);
- the **bridge term over Europe**, decided on 27/11/2026: the offsets are written around their ERA5-Land value
  and CERRA-Land may lie anywhere up to the gap g, so the term is rectangular with half-width g, u = g/sqrt(3)
  (JCGM 100:2008, 4.3.7);
- the **drift term over Belgium**: the 95% interval of the trend of ERA5-Land against the RMI stations, times the
  years between the middle of the period and the middle of D, as a t interval;
- the **hour of a frame**: each frame closes the hour that ends at or after its label, so the frame at 00:00 of
  the 1st closes the last hour of the month before.
"""
from __future__ import annotations

import calendar
import datetime as dt
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import numpy as np
from scipy import stats

WET_MM = 0.1  # wet cell-hour, ours (docs/method.md, *Volume or intensity*: 0.1 mm is the hour at about 7 dBZ)

# Periods (docs/method.md, *Summary for G1*); months inclusive. D, the target, ends on 17/11/2025.
PERIODS: dict[str, tuple[tuple[int, int], tuple[int, int]]] = {
    "A": ((2013, 4), (2015, 11)),
    "B": ((2015, 12), (2018, 7)),
    "C": ((2018, 8), (2024, 6)),
    "D": ((2024, 7), (2025, 11)),
}
D_END = dt.datetime(2025, 11, 18)  # first time not in D (CIRRUS 1.5.0 from 18/11/2025, period E)

Month = tuple[int, int]


def period_of_month(ym: Month) -> str | None:
    """Period (A, B, C or D) of month `ym`, or None outside them."""
    for p, (a, b) in PERIODS.items():
        if a <= tuple(ym) <= b:
            return p
    return None


def intensity_log_ratio(n_radar, s_radar, n_ref, s_ref):
    """log10 of the wet-hour intensity radar / reference: (s_radar / n_radar) / (s_ref / n_ref), where n are the
    counts of wet cell-hours and s their sums. NaN where a count is zero."""
    n_radar, s_radar, n_ref, s_ref = (np.asarray(x, float) for x in (n_radar, s_radar, n_ref, s_ref))
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.log10((s_radar / n_radar) / (s_ref / n_ref))
    return np.where(np.isfinite(out), out, np.nan)


def wet_counts(radar: np.ndarray, ref: np.ndarray, thr: float = WET_MM, axis=0):
    """Counts and sums of the wet cell-hours of the radar and of the reference, on the cell-hours finite in both.
    Returns (n_radar, s_radar, n_ref, s_ref), reduced along `axis`."""
    radar, ref = np.asarray(radar, float), np.asarray(ref, float)
    good = np.isfinite(radar) & np.isfinite(ref)
    wr, we = good & (radar >= thr), good & (ref >= thr)
    return (wr.sum(axis), np.where(wr, radar, 0.0).sum(axis), we.sum(axis), np.where(we, ref, 0.0).sum(axis))


@dataclass(frozen=True)
class Offset:
    """Offset of a period against the target, log10 of target / period, with its 95% t interval."""

    log10_k: float
    half95: float
    n_months: int          # calendar months with both sides
    by_month: np.ndarray   # 12 values, January first; NaN where a calendar month is missing on one side

    @property
    def factor(self) -> float:
        return 10.0 ** self.log10_k

    @property
    def u(self) -> float:
        """Standard uncertainty of the offset term: half-width / t(0.975, n - 1)."""
        return self.half95 / stats.t.ppf(0.975, self.n_months - 1)

    @property
    def dof(self) -> int:
        return self.n_months - 1


def balanced_offset(series: Mapping[Month, float], period: str, target: str = "D") -> Offset:
    """Offset of `period` against `target` from a monthly log10 series {(year, month): value}, balanced over the
    calendar months: per calendar month the mean of the target minus the mean of the period, then their mean,
    with the t interval of n - 1 degrees of freedom (n calendar months present on both sides, at least 2).
    Non-finite values are left out."""
    def months_of(p):
        a, b = PERIODS[p]
        return {ym: v for ym, v in series.items() if a <= tuple(ym) <= b and np.isfinite(v)}

    sp, st = months_of(period), months_of(target)
    d = np.full(12, np.nan)
    for m in range(1, 13):
        vp = [v for (y, mm), v in sp.items() if mm == m]
        vt = [v for (y, mm), v in st.items() if mm == m]
        if vp and vt:
            d[m - 1] = np.mean(vt) - np.mean(vp)
    ok = d[np.isfinite(d)]
    if ok.size < 2:
        raise ValueError(f"period {period}: {ok.size} calendar months on both sides, at least 2 needed")
    half = stats.t.ppf(0.975, ok.size - 1) * ok.std(ddof=1) / np.sqrt(ok.size)
    return Offset(float(ok.mean()), float(half), int(ok.size), d)


def expanded_uncertainty(terms: Iterable[tuple[float, float]], p: float = 0.975) -> tuple[float, float, float]:
    """Expanded uncertainty of independent terms given as (u, degrees of freedom), np.inf for a type B term with
    known limits. Returns (U, coverage factor k, effective degrees of freedom)."""
    terms = list(terms)
    u = float(np.sqrt(sum(x ** 2 for x, _ in terms)))
    den = sum(x ** 4 / n for x, n in terms if np.isfinite(n) and x > 0)
    nu = u ** 4 / den if den > 0 else np.inf
    k = float(stats.t.ppf(p, nu))
    return k * u, k, float(nu)


def bridge_term(gap: float) -> float:
    """Bridge term over Europe (decided 27/11/2026): rectangular with half-width the gap between the ERA5-Land
    and CERRA-Land offsets, around the ERA5-Land one, u = g / sqrt(3)."""
    return abs(gap) / np.sqrt(3.0)


def drift_term(trend_half95: float, trend_dof: float, years: float) -> float:
    """Drift term of the bridge over Belgium: the half-width of the 95% interval of the trend of the bridge against
    the stations (log10 a year), times the years between the middle of the period and the middle of D, divided
    by the t quantile of the trend's degrees of freedom."""
    return abs(trend_half95) * abs(years) / stats.t.ppf(0.975, trend_dof)


def period_middle(period: str) -> float:
    """Middle of a period in decimal years, as the mean of its months' middles (notebook 09)."""
    (y0, m0), (y1, m1) = PERIODS[period]
    months = [(y, m) for y in range(y0, y1 + 1) for m in range(1, 13) if (y0, m0) <= (y, m) <= (y1, m1)]
    return float(np.mean([y + (m - 0.5) / 12 for y, m in months]))


def hour_index(t: dt.datetime, start: dt.datetime) -> int:
    """Index of the hour that frame `t` closes, counted from the hour ending at `start` + 1 h: each frame closes the
    hour that ends at or after its label (the frame at 01:00 closes the hour 00:00-01:00, index 0 when `start` is
    00:00 of the 1st)."""
    return int(np.ceil((t - start).total_seconds() / 3600.0)) - 1


def month_hours(year: int, month: int) -> tuple[dt.datetime, int]:
    """Start (00:00 of the 1st) and number of hours of a month."""
    return dt.datetime(year, month, 1), calendar.monthrange(year, month)[1] * 24


def next_month(year: int, month: int) -> Month:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def month_files(folder, year: int, month: int, pattern: str = "*.h5") -> list[str]:
    """The composites of a month under `folder`/YYYY/MM, plus the one at 00:00 of the 1st of the next month, which
    closes the last hour of this month (`hour_index`). File names carry the label as YYYYMMDDTHHMM."""
    import glob
    from pathlib import Path

    folder = Path(folder)
    files = sorted(glob.glob(str(folder / f"{year}" / f"{month:02d}" / pattern)))
    ny, nm = next_month(year, month)
    files += sorted(glob.glob(str(folder / f"{ny}" / f"{nm:02d}" / f"*{ny}{nm:02d}01T0000*")))
    return files


__all__ = ["WET_MM", "PERIODS", "D_END", "period_of_month", "intensity_log_ratio", "wet_counts", "Offset",
           "balanced_offset", "expanded_uncertainty", "bridge_term", "drift_term", "period_middle",
           "hour_index", "month_hours", "next_month", "month_files"]
