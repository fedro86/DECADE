"""Boundaries of the ODYSSEY periods by a declared change-point procedure (H9, #103).

docs/method.md, *Period boundaries: change-point procedure (H9)*; the tests are in `opera_ds/breaks.py`.

- **Series** (as notebook 05, section 7, and notebook 11): for each radar of the crop and each month from 4/2013,
  the echo frequency (share of valid times with at least 7 dBZ, from the monthly catalogues
  `results/h2_artefacts/monthly/catalogue_odyssey_<YYYY-MM>.npz`) in a disc of 20 km around the radar and in a
  ring at 60-100 km. Only months in which the radar is listed on at least 80% of the days (listed on a day: in at
  least half of its time steps, `results/h2_artefacts/nodes_odyssey.csv`). Three rings: `current` (every pixel),
  `drop20` (without the pixels within 20 km of another radar active that month) and `nearest` (only the pixels
  whose nearest active radar is this one), review of #107, 3/12/2026.
- **Tested quantity:** the natural log of near / far, minus its calendar-month means (Wang 2008, section 5). A
  month with no echo in the disc or in the ring has no log and is left out (ours, as Alexandersson 1986, p. 672,
  for very dry months).
- **Step 1:** the breaks of each radar and ring by `breaks.stepwise`; the date of a break is the first month of
  the new level. 12/2015 also by the t test at a documented date (`breaks.known_date_t`). Each break gets its
  interval (`breaks.date_interval`).
- **Step 2:** whether the dates cluster across radars (`breaks.coincidence_test`), over all pairs and over the
  pairs more than 200 km apart, with dt the median half-width of the intervals of step 1 (ours, 3/12/2026).
- **Step 3:** the break dates of each ring merged into boundaries (`breaks.merge_dates`: the documented 12/2015
  first, then the most common date, each taking the breaks whose interval contains it; Menne and Williams 2009,
  section 3e); the interval of a boundary is the intersection of the intervals of its breaks. Also per country.

  uv run python scripts/period_breaks.py series            # the monthly series, results/h9_periods/series.csv
  uv run python scripts/period_breaks.py step1             # breaks per radar and ring, breaks.csv
  uv run python scripts/period_breaks.py step1 --leave-out 2018-02:2018-07 --rings current
                                                           # check: months left out, breaks_leaveout.csv
  uv run python scripts/period_breaks.py step2             # coincidence tests, coincidence.csv
  uv run python scripts/period_breaks.py step3             # boundaries, boundaries.csv, boundaries_by_country.csv
  uv run python scripts/period_breaks.py --summary         # prints the tables
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from opera_ds import breaks  # noqa: E402
from opera_ds.paths import RESULTS_DIR  # noqa: E402

NEAR_KM, FAR_KM = 20.0, (60.0, 100.0)      # docs/method.md, *Radars over time*
CLEAN_KM = 20.0                            # drop20 ring (review of #107, 3/12/2026)
PIXEL_KM = 2.0                             # ODYSSEY grid
ACTIVE_DAYS = 0.8                          # docs/method.md, *Radars over time*
FIRST = "2013-04"                          # first month of period A
LAST = "2024-06"                           # last month of ODYSSEY in DECADE
KNOWN = "2015-12"                          # Saltikoff et al. 2019: first month of the new processing
FAR_PAIR_KM = 200.0                        # no shared pixel between two 100 km rings (review of #107)
RINGS = ("current", "drop20", "nearest")


def out_dir(results) -> str:
    d = os.path.join(results, "h9_periods")
    os.makedirs(d, exist_ok=True)
    return d


def positions(results) -> dict:
    db = json.load(open(os.path.join(results, "h2_artefacts", "db_rowcol_odyssey_crop.json"), encoding="utf-8"))
    return {k: (v["row"], v["col"]) for k, v in db.items()}


def active_months(results) -> dict:
    """{month: set of radars listed on at least 80% of its days}."""
    nd = pd.read_csv(os.path.join(results, "h2_artefacts", "nodes_odyssey.csv"))
    nd["t"] = pd.to_datetime(nd.day.astype(str)).dt.to_period("M").astype(str)
    days_on = nd[nd.steps_listed >= 0.5 * nd.steps_day].groupby(["t", "node"]).day.nunique()
    days_month = nd.groupby("t").day.nunique()
    out: dict = {}
    for (t, n), k in days_on.items():
        if k >= ACTIVE_DAYS * days_month[t]:
            out.setdefault(t, set()).add(n)
    return out


def build_series(results) -> pd.DataFrame:
    pos = positions(results)
    act = active_months(results)
    rows = []
    dist = None
    for f in sorted(glob.glob(os.path.join(results, "h2_artefacts", "monthly", "catalogue_odyssey_*.npz"))):
        t = re.search(r"(\d{4}-\d{2})\.npz$", f).group(1)
        if not FIRST <= t <= LAST:
            continue
        z = np.load(f)
        echo = z["freq"].sum(0) / np.maximum(z["valid"], 1)
        if dist is None:
            ny, nx = echo.shape
            yy, xx = np.mgrid[0:ny, 0:nx]
            dist = {n: np.hypot(yy - r, xx - c) * PIXEL_KM for n, (r, c) in pos.items()}
        on = sorted(n for n in act.get(t, ()) if n in pos)
        for n in on:
            near = dist[n] <= NEAR_KM
            far = (dist[n] >= FAR_KM[0]) & (dist[n] <= FAR_KM[1])
            if not (near.any() and far.any()):
                continue
            others = [o for o in on if o != n]
            do = np.min([dist[o] for o in others], axis=0) if others else np.full(echo.shape, np.inf)
            rings = {"current": far, "drop20": far & (do > CLEAN_KM), "nearest": far & (dist[n] <= do)}
            rec = dict(month=t, radar=n, near=float(echo[near].mean()))
            for k, r in rings.items():
                rec[k] = float(echo[r].mean()) if r.any() else np.nan
                rec[k + "_px"] = int(r.sum())
            rows.append(rec)
    return pd.DataFrame(rows)


def tested(g: pd.DataFrame, ring: str) -> pd.DataFrame:
    """Months of one radar with a finite log ratio, the log ratio minus its calendar-month means."""
    g = g[(g.near > 0) & (g[ring] > 0)].sort_values("month").copy()
    g["lr"] = np.log(g.near / g[ring])
    cal = g.month.str[5:7]
    g["x"] = g.lr - g.groupby(cal).lr.transform("mean")
    return g


def step1(series: pd.DataFrame, min_months: int, reps: int, rings=RINGS) -> pd.DataFrame:
    rows = []
    for ring in rings:
        for radar, g in series.groupby("radar"):
            g = tested(g, ring)
            if len(g) < min_months:
                continue
            x, months = g.x.values, g.month.values
            r = breaks.stepwise(x, reps=reps)
            bs = [q["split"] for q in r["breaks"]]
            res = breaks.residuals(x, bs)
            sigma = float(res.std(ddof=1))
            known = None
            if months[0] < KNOWN <= months[-1]:
                k = int(np.searchsorted(months, KNOWN))
                known = breaks.known_date_t(x, k, r["phi"])
            base = dict(ring=ring, radar=radar, months=len(x), first=months[0], last=months[-1], phi=r["phi"],
                        sigma=sigma, known_t=known and known["t"], known_p=known and known["p"])
            if not bs:
                rows.append(dict(base, n_breaks=0))
            for q in r["breaks"]:
                a, b = q["segment"]
                s = q["split"]
                step = float(x[s:b].mean() - x[a:s].mean())
                lo, hi = breaks.date_interval(b - a, s - a, step, sigma, r["phi"])
                rows.append(dict(base, n_breaks=len(bs), date=months[s], index=s, t=q["t"], p=q["p"],
                                 step=step, factor=float(np.exp(step)), date_lo=months[a + lo],
                                 date_hi=months[min(a + hi, len(months) - 1)], half_width=(hi - lo) / 2))
    return pd.DataFrame(rows)


def month_index(m) -> int:
    y, mo = str(m).split("-")
    return int(y) * 12 + int(mo) - 1


def month_str(i: int) -> str:
    return f"{i // 12}-{i % 12 + 1:02d}"


def step3(found: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Boundaries per ring (`breaks.merge_dates`, documented date 12/2015), and per cluster and country the most
    common date and the intersection of the intervals. Country: the first two letters of the ODIM code."""
    rows, by_country = [], []
    for ring in RINGS:
        f = found[(found.ring == ring) & (found.n_breaks > 0)].reset_index(drop=True)
        d = np.array([month_index(m) for m in f.date])
        lo = np.array([month_index(m) for m in f.date_lo])
        hi = np.array([month_index(m) for m in f.date_hi])
        for k, c in enumerate(breaks.merge_dates(d, lo, hi, documented=[month_index(KNOWN)])):
            g = f.loc[c["members"]].assign(country=lambda x: x.radar.str[:2])
            rows.append(dict(ring=ring, cluster=k, boundary=month_str(c["boundary"]), documented=c["documented"],
                             lo=month_str(c["lo"]), hi=month_str(c["hi"]), n_breaks=len(g),
                             n_radars=g.radar.nunique(), median_factor=float(g.factor.median()),
                             breaks=" ".join(f"{r}:{m}" for r, m in zip(g.radar, g.date))))
            for cc, h in g.groupby("country"):
                dd = [month_index(m) for m in h.date]
                vals, cnt = np.unique(dd, return_counts=True)
                by_country.append(dict(ring=ring, cluster=k, boundary=month_str(c["boundary"]), country=cc,
                                       n_breaks=len(h), most_common=month_str(int(vals[np.argmax(cnt)])),
                                       lo=month_str(max(month_index(m) for m in h.date_lo)),
                                       hi=month_str(min(month_index(m) for m in h.date_hi)),
                                       median_factor=float(h.factor.median())))
    return pd.DataFrame(rows), pd.DataFrame(by_country)


def step2(series: pd.DataFrame, found: pd.DataFrame, reps: int) -> pd.DataFrame:
    pos = positions(os.environ.get("OPERA_RESULTS_DIR", str(RESULTS_DIR)))
    rows = []
    for ring in RINGS:
        f = found[found.ring == ring]
        radars = sorted(f.radar.unique())
        times, phis, events = [], [], []
        for radar in radars:
            g = tested(series[series.radar == radar], ring)
            times.append(np.array([month_index(m) for m in g.month]))
            fr = f[f.radar == radar]
            phis.append(float(fr.phi.iloc[0]))
            events.append(np.array([month_index(m) for m in fr.date.dropna()]))
        dt = float(f.half_width.median())
        km = lambda a, b: PIXEL_KM * np.hypot(pos[a][0] - pos[b][0], pos[a][1] - pos[b][1])  # noqa: E731
        allp = [(i, j) for i in range(len(radars)) for j in range(i + 1, len(radars))]
        farp = [(i, j) for i, j in allp if km(radars[i], radars[j]) > FAR_PAIR_KM]
        for pairs_name, pairs in (("all", allp), (f"> {FAR_PAIR_KM:.0f} km", farp)):
            for null_name, draw in (("detector", breaks.detector_draw(times, phis)),
                                    ("uniform", breaks.uniform_draw(times))):
                r = breaks.coincidence_test(events, dt, pairs, draw, reps=reps)
                rows.append(dict(ring=ring, pairs=pairs_name, n_pairs=len(pairs), null=null_name, dt_months=dt,
                                 **r))
    return pd.DataFrame(rows)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", nargs="?", choices=["series", "step1", "step2", "step3"])
    p.add_argument("--results", default=os.environ.get("OPERA_RESULTS_DIR", str(RESULTS_DIR)))
    p.add_argument("--min-months", type=int, default=2 * breaks.NMIN,
                   help="radars with fewer tested months are left out (default: the fewest SNHT can split, 2 NMIN)")
    p.add_argument("--reps", type=int, default=breaks.REPS)
    p.add_argument("--reps-coincidence", type=int, default=1000, help="Donges et al. 2016, section 3: 1,000")
    p.add_argument("--leave-out", metavar="FROM:TO",
                   help="step1 only: leave these months (YYYY-MM, both included) out of every series, as outliers "
                        "(WMO 2020, section 5.3, remark 2); writes breaks_leaveout.csv")
    p.add_argument("--rings", default=",".join(RINGS), help="step1 only: rings to run, comma-separated")
    p.add_argument("--summary", action="store_true")
    a = p.parse_args()
    os.environ["OPERA_RESULTS_DIR"] = a.results
    d = out_dir(a.results)
    if a.what == "series":
        s = build_series(a.results)
        s.to_csv(os.path.join(d, "series.csv"), index=False)
        print(f"{len(s)} radar-months, {s.radar.nunique()} radars, {s.month.nunique()} months")
    elif a.what == "step1":
        s = pd.read_csv(os.path.join(d, "series.csv"))
        name = "breaks.csv"
        if a.leave_out:
            lo, hi = a.leave_out.split(":")
            s = s[(s.month.astype(str) < lo) | (s.month.astype(str) > hi)]
            name = "breaks_leaveout.csv"
        b = step1(s, a.min_months, a.reps, tuple(a.rings.split(",")))
        b.to_csv(os.path.join(d, name), index=False)
    elif a.what == "step2":
        s = pd.read_csv(os.path.join(d, "series.csv"))
        b = pd.read_csv(os.path.join(d, "breaks.csv"))
        c = step2(s, b, a.reps_coincidence)
        c.to_csv(os.path.join(d, "coincidence.csv"), index=False)
    elif a.what == "step3":
        b = pd.read_csv(os.path.join(d, "breaks.csv"))
        c, k = step3(b)
        c.to_csv(os.path.join(d, "boundaries.csv"), index=False)
        k.to_csv(os.path.join(d, "boundaries_by_country.csv"), index=False)
    if a.summary:
        pd.set_option("display.width", 200)
        for name in ("breaks.csv", "breaks_leaveout.csv", "coincidence.csv", "boundaries.csv",
                     "boundaries_by_country.csv"):
            path = os.path.join(d, name)
            if os.path.exists(path):
                print(f"\n{name}\n", pd.read_csv(path).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
