# Weather Radar in Complex Orography

- **Authors, year, venue:** Germann, U., Boscacci, M., Clementi, L., Gabella,
  M., Hering, A., Sartori, M., Sideris, I. V., Calpini, B., 2022. Remote
  Sensing 14, 503 (review article, MeteoSwiss).
- **Link:** [10.3390/rs14030503](https://doi.org/10.3390/rs14030503)
- **Access:** open access, CC BY 4.0.
- **Read:** full text (40 pages). Sections 1–5 (pp. 1–34) read in full,
  including 3.3 (shielding and VPR), 4.1 (design of the QPE processing), 4.6
  (scan strategy), 4.9 (timeliness), 4.10 (QPE products and verification,
  Table 3, Fig. 19), 4.11 (radar–gauge merging) and 4.12 (uncertainty). The
  reference list was skimmed. Table 3 was checked column by column on the
  page layout.

## What it is

A review of the problems of operational weather radar in mountains and of
the solutions in use at MeteoSwiss (five C-band dual-polarisation radars).
It covers siting, hardware, scan strategy, calibration, availability,
clutter, shielding, QPE, radar–gauge merging, nowcasting and hail. It is a
review of experience, not a methods paper: the VPR and shielding
corrections are not described, only cited ([2,3,116,123,155,156], section
4.10, p. 27). The QPE part gives verification scores of the real-time
Swiss products against gauges.

## Numbers we use

- **How the Swiss composite is built:** section 4.1 (p. 15). Polar moments
  are sent to a central server at 83 m radial resolution. For each ground
  pixel, QPE combines raw polar data from all radars and all elevations that
  see the column above it. Each measurement gets a weight that depends on
  its height above sea level, its degree of shielding and its distance from
  the radar. This is a weighted combination, not a maximum. The authors
  call it a major improvement over the previous radar generation; the
  conclusions (p. 33) say it beats single-sweep and single-radar approaches.
  No weights or formula are given.
- **What it needs at run time:** the full polar volumes of every radar
  (section 4.1). Volume: 20 sweeps in 5 min, two interleaved half-volumes,
  up to 246 km range and 18 km height (section 4.6, Fig. 14, p. 21).
  Cartesian products at 1 km every 2.5 min, each combining the two latest
  half-volumes (section 4.1, p. 16; section 4.6, p. 21).
- **VPR:** section 3.3 (pp. 13–14). Reflectivity drops quickly with height.
  Over mountains the lowest beams are often blocked, so the radar may see
  precipitation only from several kilometres up, and may overshoot it. This
  is worse in stratiform rain and in winter. With clutter removed,
  shielding plus VPR are named as the likely dominant QPE errors in
  mountains. How the Swiss VPR correction works, whether it is per radar,
  and how it is estimated: not stated (only cited).
- **Range:** Fig. 10 caption (p. 14). QPE value drops with range because the
  beam widens; a 1° beam is 2 km wide at 115 km. Fig. 12 (p. 18): 2016
  annual totals from each radar, with one fixed Z–R, differ along the same
  cross-section because of shielding, clutter cancellation and beam
  broadening. No bias values by range are given.
- **Real-time products:** section 4.10 (p. 28) and Table 3 (p. 30). PRECIP
  is radar-only, single-polarisation [4]. CPC merges PRECIP with automatic
  gauges in real time by space-time cokriging with external drift [90];
  it was later extended to 5 min disaggregation [92] (section 4.11, p. 30).
  RainForest, a machine-learning QPE with dual-polarisation inputs [108],
  was still being tested (p. 28–29, Fig. 19).
- **Accuracy (Table 3, p. 30):** "scatter" in dB, a robust measure of the
  standard deviation of the radar–gauge ratio (Fig. 19 caption, p. 29),
  hourly totals, summer (JJA) only, all Swiss automatic gauges, tested
  gauge left out of the cokriging. Radar-only
  4.0 dB (1997), 2.9 dB (2005–2015), 2.7 (2016–17), 2.8 (2018–19), 2.5
  (2020–21); radar–gauge 2.5 (2005–06) falling to 1.9 (2016–19) and 1.7 dB
  (2020–21). The gains are credited to the two inner-Alpine radars (2014,
  2016), better quality control and QPE changes (p. 28). Mean bias by season
  or range: not stated. Other seasons: not stated.
- **Gauges as reference:** section 4.10 (p. 29). Gauge verification
  understates radar accuracy because of gauge errors (wind, snow) and the
  point-versus-pixel mismatch. It is safer for comparing methods than for
  absolute scores.
- **Timeliness:** section 4.9 and Table 1 (pp. 25–26). Base products,
  including QPE, are ready within 8 s of the end of the volume scan 90 % of
  the time and within 60 s 99.95 % of the time (2019–2021, 1000 days).
- **Stability:** section 2.3 (p. 10): 1 dB is the commonly cited stability
  target for reflectivity. Section 4.8 (p. 24): a 0.3 dB reflectivity bias
  is not critical for single-polarisation algorithms.

## Relevance to DECADE

- **(1) Method type.** Operational QPE by weighted vertical-column
  combination with VPR and shielding corrections (radar-only, PRECIP), plus
  real-time geostatistical radar–gauge merging (CPC, cokriging with external
  drift), plus a machine-learning QPE under test (RainForest). Ensembles of
  several QPE types are recommended (section 5, p. 33).
- **(2) 2D composite or polar volumes.** All three need the polar volumes:
  the weights use the height, shielding and range of each measurement
  (section 4.1). None of this can be redone on a CIRRUS column-maximum
  pixel, which keeps neither height nor radar.
- **(3) Real time with fixed tables.** Not usable as such. PRECIP needs
  volumes at run time; CPC needs gauges at run time; RainForest needs
  dual-polarisation volumes. The Swiss products can serve only as a
  reference for calibration or validation over Switzerland, and they are
  national, not pan-European. The paper's own scores (2.5 and 1.7 dB
  scatter, summer, hourly) are a benchmark of what volume-based and
  gauge-merged QPE reach in the Alps.
- **(4) Maximum composites; bias by season or range.** Nothing on maximum
  composites; the Swiss method is explicitly a weighted combination. No
  bias numbers by season or by range. Only qualitative statements: errors
  grow with range (beam widening, Fig. 10, Fig. 12) and overshooting is
  worse in winter and in stratiform rain (section 3.3). Scores are given
  for summer only.

## Limits

- A review: the VPR, shielding and compositing algorithms are cited, not
  described. No weights, profiles or formulas.
- Switzerland only, five radars with dense overlap and 20-sweep volumes;
  far better sampled than most of the OPERA domain.
- Verification is in scatter (dB), not in mean bias, and for summer hourly
  totals only.
