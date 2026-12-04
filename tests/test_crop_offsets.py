"""Table of offsets per country written by scripts/crop_offsets.py (write_table), read by CountryOffsets.

The countries come from the OPERA radar database by name ("Belgium", not "BE"): with codes in the check, Belgium
took its own crop offset instead of the one decided on 17/11/2026 (#100, fixed in d87e02d).
"""
import csv
import importlib.util
from pathlib import Path

import numpy as np
import pytest

from opera_ds.correct import V1, CountryOffsets

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "crop_offsets.py"


@pytest.fixture(scope="module")
def co():
    spec = importlib.util.spec_from_file_location("crop_offsets", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def months():
    return [(y, m) for y in range(2013, 2026) for m in range(1, 13) if (2013, 4) <= (y, m) <= (2025, 11)]


def table(co, tmp_path, monkeypatch, min_cells):
    """Six cells: Belgium 2, France 3, Denmark 1. The radar intensity over the ERA5-Land one is 10^-0.2 in A and
    10^0 in D for every cell, so each own offset of A is +0.2, Belgium's too, before the rule of 17/11/2026."""
    ms = months()
    country = np.array(["Belgium", "Belgium", "France", "France", "France", "Denmark"])
    counts = np.zeros((len(ms), len(country), 4))
    rng = np.random.default_rng(0)
    for i, ym in enumerate(ms):
        lr = -0.2 if ym <= (2015, 11) else 0.0
        counts[i, :, 0] = counts[i, :, 2] = 10.0
        counts[i, :, 1] = 10.0 * 10 ** (lr + rng.normal(0, 0.001, len(country)))
        counts[i, :, 3] = 10.0
    groups = {"Belgium, the 186 cells (check)": np.zeros((len(ms), len(country)), bool),
              "whole crop": np.ones((len(ms), len(country)), bool)}
    for c in ("Belgium", "France", "Denmark"):
        groups[f"country of the nearest radar: {c}"] = np.repeat((country == c)[None], len(ms), 0)
    path = tmp_path / "level_offsets_by_country.csv"
    monkeypatch.setattr(co, "TABLE", path)
    co.write_table(groups, counts, ms, min_cells)
    with open(path, encoding="utf-8", newline="") as f:
        rows = {(r["country"], r["period"]): r for r in csv.DictReader(f)}
    return path, rows


def test_belgium_keeps_the_decided_offsets(co, tmp_path, monkeypatch):
    _, rows = table(co, tmp_path, monkeypatch, min_cells=2)
    for p, k in zip("ABC", V1.log10_k):
        assert float(rows[("Belgium", p)]["log10_k"]) == pytest.approx(k)
        assert rows[("Belgium", p)]["note"].startswith("decided 17/11/2026")
    assert float(rows[("France", "A")]["log10_k"]) == pytest.approx(0.2, abs=0.01)


def test_few_cells_take_the_whole_crop(co, tmp_path, monkeypatch):
    path, rows = table(co, tmp_path, monkeypatch, min_cells=2)
    assert not any(c == "Denmark" for c, _ in rows)            # 1 cell < 2: no row
    assert not any(c.startswith("Belgium, the 186") for c, _ in rows)
    off = CountryOffsets.from_csv(path, name="test")
    assert off.by_country["Belgium"] == pytest.approx(V1.log10_k)
    assert "Denmark" not in off.by_country
    assert off.crop[0] == pytest.approx(0.2, abs=0.01)
