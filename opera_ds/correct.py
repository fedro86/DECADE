"""Level correction of ODYSSEY towards CIRRUS, one offset per period (H3, #20).

The method and its numbers are in docs/method.md, *Level correction (H3)*: the offsets are on the intensity of
the wet hours (the mean rain of the ERA5-Land cell-hours of at least 0.1 mm), radar against the bridge
ERA5-Land, each ODYSSEY period against CIRRUS 7/2024-17/11/2025 (period D, the target). They were decided for
G1 and archive v1 on 17/11/2026 (#96). The wet frequency is not corrected: its gap is documented as a difference
of quality control.

An intensity offset k is applied to each composite as one shift in dBZ. With Marshall-Palmer (Z = 200 R^1.6) a
rain rate scales by k when the reflectivity moves by 10 * 1.6 * log10(k) = 16 * log10(k) dB. The shift moves
every echo, so the radar keeps its own structure. It multiplies the volume by about k, but part of it goes into the
wet frequency, because echoes below the rain threshold (7 dBZ) and hours below 0.1 mm become wet: on A, +0.085 of
the +0.127 reaches the intensity and +0.043 the frequency (closure test, docs/method.md, *Level on the
intensity*). k is kept as estimated (decided 30/11/2026).

Offsets per country (decided 30/11/2026, docs/roadmap.md, *Decisions taken*): each pixel takes the offset of the
country of its nearest radar, among the radars active that month; Belgium takes the offsets of `V2`; a country
with too few cells for its own offset takes that of the whole crop; a pixel with no bridge (the sea) takes the
offset of its nearest radar's country and is labelled as extrapolated. `CountryOffsets` holds such a table,
written by `scripts/crop_offsets.py`; `offset_map` gives the offset and its label per pixel.

Target D with the fixed clutter of CIRRUS filled (decided 4/12/2026 with Vito, #106; offsets of 7/12/2026, H10,
#108): CIRRUS is filtered at its fixed points of regular clutter (the static mask of `scripts/cirrus_static_mask.py`,
#111), so the offsets were estimated again. `V2` holds the Belgian ones and is the default; `V1`, against CIRRUS as
it is, is kept for traceability. The country table of archive v1 is `ARCHIVE_V1_COUNTRY_TABLE`.

Order in the chain: after the cleaning of H2 (``opera_ds.clean.clean_composite``), whose static mask is counted
on uncorrected composites, and before the interpolation.

Fields are in dBZ as returned by ``Frame.to_field(0.0)``: NaN outside the coverage, 0 for ``undetect`` and for
echoes at or below 0 dBZ. Only echoes above 0 dBZ are shifted, and a negative shift never takes an echo below 0.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .clean import ODYSSEY_PERIOD_STARTS, odyssey_period

MP_B = 1.6                       # Marshall-Palmer exponent, Z = 200 R^1.6 (method.md, as NIMBUS and IRENE)
# The archive becomes regular only in April 2013 (data.md, *Known problems*); period A starts there.
ODYSSEY_FIRST = dt.datetime(2013, 4, 1)
PERIOD_NAMES = ("A", "B", "C")


@dataclass(frozen=True)
class LevelOffsets:
    """Intensity offsets of the ODYSSEY periods A, B and C against a CIRRUS target, as log10 of the ratio
    (target / period), with where they come from."""

    name: str
    target: str
    log10_k: tuple[float, float, float]
    source: str

    def shift_db(self, period: int) -> float:
        """Shift in dBZ of period index `period` (0 = A, 1 = B, 2 = C)."""
        return 10.0 * MP_B * self.log10_k[period]


# Decided on 17/11/2026 on #96 for G1 and archive v1: docs/method.md, *Level on the intensity*, table 1
# (A x1.34, B x1.06, C x1.01; 95% over Belgium about +-0.8 to 0.9 dB). E is assessed again in May 2027 (H8, #24).
V1 = LevelOffsets(
    name="h3-intensity-v1",
    target="CIRRUS 2024-07-01/2025-11-17 (period D)",
    log10_k=(0.127, 0.023, 0.006),
    source="docs/method.md, Level on the intensity; decided 2026-11-17 on fedro86/DECADE#96",
)

# Against target D with the fixed clutter of CIRRUS filled, recomputed on the same 186 Belgian cells on 7/12/2026
# (H10, #108; `scripts/crop_offsets.py --cirrus-mask`): A x1.28, B x1.00, C x0.96 (95% about +-0.05 in log10).
# They replace V1 for archive v1 (Federico, 7/12/2026, on #113); to be reported to Vito at G2.
V2 = LevelOffsets(
    name="h3-intensity-v2",
    target="CIRRUS 2024-07-01/2025-11-17 (period D), fixed clutter filled (static mask of fedro86/DECADE#111)",
    log10_k=(0.106, 0.002, -0.016),
    source="docs/method.md, Applying the correction (archive v1); decided 2026-12-07 on fedro86/DECADE#113",
)

# Offsets per country of archive v1 (`CountryOffsets.from_csv`), against the same target as V2, with Belgium as V2:
# written by `scripts/crop_offsets.py --cirrus-mask --write-table --min-cells 30` in results/h3_level/ and kept in
# git in configs/ (docs/usage.md); the path is relative to the repository root, as the other files of configs/.
ARCHIVE_V1_COUNTRY_TABLE = "configs/level_offsets_by_country_cirrusmask.csv"


def period_index(t: dt.datetime) -> int:
    """ODYSSEY period of time `t`: 0 = A (4/2013-11/2015), 1 = B (12/2015-7/2018), 2 = C (from 8/2018).
    Times before April 2013 have no offset and raise ValueError."""
    if t < ODYSSEY_FIRST:
        raise ValueError(f"{t:%Y-%m-%d %H:%M} is before {ODYSSEY_FIRST:%m/%Y}: no level offset (period A starts "
                         "when the archive becomes regular)")
    return odyssey_period(t)


def shift_dbz(dbz: np.ndarray, shift_db: float, floor: float = 0.0) -> np.ndarray:
    """Add `shift_db` to the echoes above `floor`; `floor` (no echo) and NaN (no coverage) are kept, and no
    echo goes below `floor`. Returns a new array of the same dtype."""
    dbz = np.asarray(dbz)
    echo = dbz > floor                              # False for NaN
    out = np.where(echo, np.maximum(dbz + shift_db, floor), dbz)
    return out.astype(dbz.dtype, copy=False)


# Labels of `offset_map`, stored with each corrected frame
OWN, CROP, EXTRAPOLATED = 0, 1, 2
LABELS = {OWN: "offset of the country of the nearest radar",
          CROP: "country without its own offset: offset of the whole crop",
          EXTRAPOLATED: "no bridge (sea): offset of the country of the nearest radar, extrapolated"}


@dataclass(frozen=True)
class CountryOffsets:
    """Intensity offsets per country of the nearest radar (log10 of target / period, for A, B and C; NaN where the
    country has too few cells in that period), and the offset of the whole crop for the others."""

    name: str
    target: str
    by_country: Mapping[str, tuple[float, float, float]]
    crop: tuple[float, float, float]
    source: str

    @classmethod
    def from_csv(cls, path, name: str, target: str = V2.target, source: str = "") -> "CountryOffsets":
        """Read the table of `scripts/crop_offsets.py --write-table`: columns country, period, log10_k; the
        country `crop` is the whole crop."""
        rows: dict[str, dict[str, float]] = {}
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                rows.setdefault(r["country"], {})[r["period"]] = float(r["log10_k"])
        crop = rows.pop("crop")
        by = {c: tuple(v.get(p, np.nan) for p in PERIOD_NAMES) for c, v in rows.items()}
        return cls(name, target, by, tuple(crop[p] for p in PERIOD_NAMES), source or str(Path(path).name))


def nearest_radar_country(lon: np.ndarray, lat: np.ndarray, radars: Mapping[str, tuple[float, float, str]]):
    """Country of the nearest radar of each point, among `radars` {odim code: (lon, lat, country)}: the radars
    active that month (docs/method.md, *Whole crop*). Returns an array of country codes of the shape of `lon`."""
    from scipy.spatial import cKDTree

    def xyz(la, lo):
        la, lo = np.radians(np.ravel(la)), np.radians(np.ravel(lo))
        return np.column_stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])

    codes = sorted(radars)
    if not codes:
        raise ValueError("no active radar")
    tree = cKDTree(xyz([radars[c][1] for c in codes], [radars[c][0] for c in codes]))
    _, k = tree.query(xyz(lat, lon))
    return np.array([radars[c][2] for c in codes], dtype=object)[k].reshape(np.shape(lon))


def offset_map(t: dt.datetime, offsets: CountryOffsets, country: np.ndarray, land: np.ndarray | None = None):
    """log10 k and its label (`OWN`, `CROP`, `EXTRAPOLATED`) per pixel at time `t`. `country` is the country of
    each pixel's nearest radar (`nearest_radar_country`); `land` is True where the pixel has a bridge cell (an
    ERA5-Land land cell), None for all land."""
    p = period_index(t)
    country = np.asarray(country, dtype=object)
    log10_k = np.full(country.shape, offsets.crop[p], dtype=np.float32)
    label = np.full(country.shape, CROP, dtype=np.uint8)
    for c, v in offsets.by_country.items():
        if not np.isfinite(v[p]):
            continue
        here = country == c
        log10_k[here] = v[p]
        label[here] = OWN
    if land is not None:
        label[~np.asarray(land, bool)] = EXTRAPOLATED
    return log10_k, label


def correct_composite(dbz: np.ndarray, t: dt.datetime, offsets: LevelOffsets | CountryOffsets = V2,
                      country: np.ndarray | None = None, land: np.ndarray | None = None) -> np.ndarray:
    """Level correction of one cleaned ODYSSEY composite at time `t` (dBZ field from `Frame.to_field(0.0)`).
    With `LevelOffsets` one shift for the whole field; with `CountryOffsets` one shift per pixel, from the
    country of its nearest radar (`country`, required)."""
    if isinstance(offsets, LevelOffsets):
        return shift_dbz(dbz, offsets.shift_db(period_index(t)))
    if country is None:
        raise ValueError("offsets per country need the country of each pixel's nearest radar")
    log10_k, _ = offset_map(t, offsets, country, land)
    return shift_dbz(dbz, 10.0 * MP_B * log10_k)


def correction_attrs(t: dt.datetime, offsets: LevelOffsets | CountryOffsets = V2) -> dict:
    """Attributes to store with a corrected frame, so that the correction can be traced and undone. With offsets
    per country the per-pixel label of `offset_map` is stored beside the frame."""
    p = period_index(t)
    out = {"level_correction": offsets.name, "level_target": offsets.target, "level_period": PERIOD_NAMES[p],
           "level_source": offsets.source}
    if isinstance(offsets, LevelOffsets):
        out.update(level_log10_k=float(offsets.log10_k[p]), level_shift_db=float(offsets.shift_db(p)))
    else:
        out.update(level_log10_k_by_country=json.dumps({c: v[p] for c, v in sorted(offsets.by_country.items())
                                                        if np.isfinite(v[p])}),
                   level_log10_k_crop=float(offsets.crop[p]),
                   level_labels=json.dumps({str(k): v for k, v in LABELS.items()}))
    return out


__all__ = ["LevelOffsets", "CountryOffsets", "V1", "V2", "ARCHIVE_V1_COUNTRY_TABLE", "MP_B", "ODYSSEY_FIRST", "ODYSSEY_PERIOD_STARTS", "PERIOD_NAMES",
           "OWN", "CROP", "EXTRAPOLATED", "LABELS", "period_index", "shift_dbz", "nearest_radar_country",
           "offset_map", "correct_composite", "correction_attrs"]
