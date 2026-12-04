"""How many windows does the sampler choose, and how rainy are they? Window budget (D2, #29).

The sampler (`opera_ds.sampling`, docs/method.md, *Sampling on ODYSSEY at 2 km*) keeps a candidate window with
probability q = min(1, q_min + m * score), where score is the cube mean of 1 - exp(-R/s). The expected number of
windows for any (q_min, m) follows from the number of valid candidates per score, so this script scores every
candidate once and stores the histogram of the scores, instead of drawing windows for each parameter set:

- candidates as in `sample_block`: windows of T = 24 frames at 5 min (9 ODYSSEY frames), 256 x 256 km, every
  ODYSSEY time (step_t = 1) and every 8 pixels at 2 km (step_px = 8); a candidate is dropped if a frame is missing
  or its share of pixels outside coverage exceeds max_nan_frac (IRENE's 0.64%);
- the histogram is kept separately for the parity of the start time and of the row and column of the candidate,
  so that step_t = 2 and step_px = 16 are subsets of the same run;
- a second histogram keeps only the candidates whose motion context (150 km on each side, `windows --context-km`)
  lies inside the crop: `windows` reads that context and drops a window when it falls outside the file
  (`read_odim_composite`, "outside the crop"), so on the crop only these candidates become windows;
- s = 1 mm/h and the dBZ clip at 60 as in IRENE (Camilletti et al. 2026, section 3.3); the score does not depend on
  m and q_min.

Input: the ODYSSEY crops (Belgium + 350 km) in data/odyssey_bel, as `sample` reads them (raw, not cleaned).

  uv run python scripts/window_budget.py --first 2013-04 --last 2024-06 --processes 24

With --clean the frames are first cleaned as in H2 (> 70 dBZ, Gabella, static mask of the period), as the archive
will be, to see how much artefacts raise the score of the raw frames:

  uv run python scripts/window_budget.py --clean --first 2014-01 --last 2014-01 --processes 1

Writes results/d2/score_hist_<YYYY-MM>.npz (one per month, months already written are skipped). With --clean: score_hist_clean_<YYYY-MM>.npz.
"""
from __future__ import annotations

import argparse
import calendar
import datetime as dt
import glob
import re
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np

from opera_ds.paths import DATA_DIR, RESULTS_DIR

OUT = RESULTS_DIR / "d2"
BINS = np.linspace(0.0, 1.0, 1001)   # score in [0, 1]
CONTEXT_PX = 75                      # 150 km of motion context at 2 km (`windows --context-km 150`)
STEP = dt.timedelta(minutes=15)


def index_files() -> dict:
    out = {}
    for p in glob.glob(str(DATA_DIR / "odyssey_bel" / "*" / "*" / "*.h5")):
        m = re.search(r"@(\d{8}T\d{4})@", Path(p).name)
        if m:
            out[dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M")] = p
    return out


PERIODS = (("2013-04", "2015-11"), ("2015-12", "2018-07"), ("2018-08", "2024-07"))  # static masks P1-P3 (H2)


def cleaner(ym: str):
    """With --clean: a function frame -> (NaN sums, score sums) on ODYSSEY cleaned as in H2 (> 70 dBZ, Gabella,
    static mask of the period switched with the radars listed that day), as `odyssey_clean_era5grid.py`."""
    import json

    import pandas as pd

    from opera_ds.clean import StaticMask, clean_composite
    from opera_ds.sampling import _box_sums
    from opera_ds.windows import dbz_to_rr

    h2 = RESULTS_DIR / "h2_artefacts"
    p = next(k for k, (a, b) in enumerate(PERIODS, 1) if a <= ym <= b)
    radars = {k: (v["row"], v["col"]) for k, v in json.loads((h2 / "db_rowcol_odyssey_crop.json").read_text(
        encoding="utf-8")).items()}
    static = StaticMask(np.load(h2 / f"static_mask_proposal_P{p}.npy").astype(bool), radars=radars, pixel_km=2.0)
    nd = pd.read_csv(h2 / "nodes_odyssey.csv")
    listed = nd[nd.steps_listed >= 0.5 * nd.steps_day].groupby("day").node.apply(set).to_dict()

    def sums(fr, t, cfg, rows, cols):
        c = clean_composite(fr.to_field(cfg.dbz_floor), static, listed.get(int(t.strftime("%Y%m%d")), set()))
        cov = np.isfinite(c)
        rr = dbz_to_rr(np.where(cov, c, cfg.dbz_floor), cfg.dbz_floor, cfg.clip_dbz)
        g = np.where(cov, 1 - np.exp(-rr / cfg.s), 0).astype(np.float32)
        return (_box_sums((~cov).astype(np.float32), rows, cols, cfg.hc, cfg.wc),
                _box_sums(g, rows, cols, cfg.hc, cfg.wc))

    return sums


def month(ym: str, files: dict, clean: bool = False) -> str:
    from opera_ds.odim_io import read_odim_composite
    from opera_ds.sampling import SamplerConfig, _frame_sums

    path = OUT / f"score_hist{'_clean' if clean else ''}_{ym}.npz"
    if path.exists():
        return f"{ym}: already written"
    frame_sums = cleaner(ym) if clean else (lambda fr, t, cfg, rows, cols: _frame_sums(fr, cfg, rows, cols))
    cfg = SamplerConfig()
    n = cfg.frames_needed
    y, m = map(int, ym.split("-"))
    t0 = dt.datetime(y, m, 1)
    n_starts = calendar.monthrange(y, m)[1] * 96
    times = [t0 + i * STEP for i in range(n_starts + n - 1)]
    hist = np.zeros((2, 2, 2, len(BINS) - 1), np.int64)    # parity of time, row, col
    hist_ctx = np.zeros_like(hist)                         # only candidates with the full context in the crop
    stats = dict(start_times=0, start_times_with_gap=0, candidates=0, valid=0, unreadable=0)
    win, rows, cols, par = [], None, None, None
    cube_px = n * cfg.hc * cfg.wc
    for k, t in enumerate(times):
        fr = None
        if t in files:
            try:
                fr = read_odim_composite(files[t], "DBZH")
            except Exception:  # noqa: BLE001
                stats["unreadable"] += 1
        if fr is not None and rows is None:
            ny, nx = fr.values.shape
            rows = np.arange(0, ny - cfg.hc + 1, cfg.step_px)
            cols = np.arange(0, nx - cfg.wc + 1, cfg.step_px)
            par = (np.arange(len(rows)) % 2)[:, None], (np.arange(len(cols)) % 2)[None, :]
            inside = (((rows >= CONTEXT_PX) & (rows + cfg.hc + CONTEXT_PX <= ny))[:, None]
                      & ((cols >= CONTEXT_PX) & (cols + cfg.wc + CONTEXT_PX <= nx))[None, :])
        win.append(None if fr is None else frame_sums(fr, t, cfg, rows, cols))
        if len(win) > n:
            win.pop(0)
        if len(win) < n:
            continue
        i_start = k - (n - 1)
        if i_start >= n_starts:
            break
        stats["start_times"] += 1
        if any(w is None for w in win):
            stats["start_times_with_gap"] += 1
            continue
        n_nan = sum(w[0] for w in win)
        score = sum(w[1] for w in win) / np.maximum(cube_px - n_nan, 1)
        ok = n_nan / cube_px <= cfg.max_nan_frac
        stats["candidates"] += ok.size
        stats["valid"] += int(ok.sum())
        tp = int(((times[i_start] - dt.datetime(1970, 1, 1)) / STEP) % 2)
        for a in (0, 1):
            for b in (0, 1):
                sel = ok & (par[0] == a) & (par[1] == b)
                hist[tp, a, b] += np.histogram(score[sel], BINS)[0]
                hist_ctx[tp, a, b] += np.histogram(score[sel & inside], BINS)[0]
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, hist=hist, hist_ctx=hist_ctx, bins=BINS, n_rows=len(rows) if rows is not None else 0,
                        n_cols=len(cols) if cols is not None else 0, **{k: np.int64(v) for k, v in stats.items()})
    return f"{ym}: {stats}"


def months(first: str, last: str) -> list[str]:
    y, m = map(int, first.split("-"))
    out = []
    while f"{y}-{m:02d}" <= last:
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", default="2013-04")
    ap.add_argument("--last", default="2024-06")
    ap.add_argument("--processes", type=int, default=8)
    ap.add_argument("--clean", action="store_true", help="score ODYSSEY cleaned as in H2 (score_hist_clean_*)")
    a = ap.parse_args()
    files = index_files()
    todo = [ym for ym in months(a.first, a.last)
            if not (OUT / f"score_hist{'_clean' if a.clean else ''}_{ym}.npz").exists()]
    print(f"{len(files)} ODYSSEY crops indexed, {len(todo)} months to do", flush=True)
    with ProcessPoolExecutor(a.processes) as ex:
        for fut in as_completed([ex.submit(month, ym, files, a.clean) for ym in todo]):
            print(fut.result(), flush=True)


if __name__ == "__main__":
    main()
