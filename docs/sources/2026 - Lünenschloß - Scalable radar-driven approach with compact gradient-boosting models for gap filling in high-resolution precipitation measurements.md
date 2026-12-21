# Scalable radar-driven approach with compact gradient-boosting models for gap filling in high-resolution precipitation measurements

- **Authors, year, venue:** Lünenschloß, P., Claussnitzer, A., Schartner, T.,
  Brunner, M., Houben, T., Schäfer, D., Bumberger, J., 2026. EGUsphere
  preprint egusphere-2025-6349, discussion started 26 January 2026. Not peer
  reviewed.
- **Link:** [10.5194/egusphere-2025-6349](https://doi.org/10.5194/egusphere-2025-6349)
- **Access:** open access, CC BY 4.0.
- **Read:** full text (29 pages, references included).

## What it is

A method to fill gaps in 10 min rain-gauge records of the DWD network, using
only a radar rain-rate composite as predictor. For each gauge, a small
ensemble of XGBoost models is trained: nine quantile regressors (quantiles
0.1 to 0.9) whose outputs feed a final regressor, which also gives
uncertainty bands. Separate "heads" are trained for each gap size, plus one
head for gaps of any length that uses no gauge values around the gap. The
work is a gauge quality-control tool, not a gridded QPE.

## Numbers we use

- **Radar predictor:** section 2.2 (pp. 6–7). DWD "QPECommon", an
  intermediate rain-rate (intensity) composite at 1 km, *not* adjusted with
  gauges. It comes from the DWD precipitation (PCP) scan of 17 dual-pol
  radars: a PPI whose elevation varies with azimuth so that the beam just
  clears the horizon. Rain rates use a multi-stage Z = aR^b whose a and b
  depend on the hydrometeor class. The Hymec classification locates the
  melting layer, and Z–R is adjusted there to reduce overestimation. Radars
  are merged with "curated weighting" of overlapping beams. It is not a
  maximum composite. The time step of QPECommon is not stated.
- **Why not RADOLAN:** sections 1 and 3.4 (pp. 3–4, 10–11). RADOLAN is
  adjusted hourly with about 1300 gauges of the same network, so using it
  would leak target information into the predictor.
- **Gauges and period:** section 2.1 (p. 5). About 1100 DWD stations with
  1 min data, used at 10 min. Analysis period 2021–2024; neighbour distances
  10–20 km, about 15 km on average. The reference pixel is found with the
  training period 2022–2023 (section 4.2, p. 12); all of 2024 is held out for
  testing (section 4.4, p. 14). How 2021 is used is not stated.
- **Features:** section 4.2 and Table 1 (pp. 12–13). The reference pixel is
  the QPECommon pixel with the highest temporal correlation with the gauge,
  so it absorbs small displacements. All pixels within r = 3 km are taken,
  with time lags; wider aggregates (mean, standard deviation, centre of mass
  by axis and quadrant) within R = 6 km are lagged forward and backward.
  Hour-of-day, day-of-week (sine–cosine) and month (binary) are added. The
  set is compressed with partial least squares.
- **Settings:** section 4.3 (pp. 13–14). Ten sequential (unshuffled) CV folds;
  default XGBoost settings, early stopping after 20 rounds; temporal horizon
  w = 70 min with lag step l = 2. About 15 min per station on one CPU core
  with 30 GB RAM. The introduction speaks of a horizon of ±30 min (p. 4).
- **Scores on 2024:** section 5.1, Table 2 (p. 15), mean ± spread over
  stations (the spread is not defined). For 10 min / 30 min / 50 min /
  arbitrary gaps: Pearson 0.81 / 0.78 / 0.76 / 0.75; R² 0.66 / 0.6 / 0.57 /
  0.55; RMSE 0.07 / 0.08 / 0.07 / 0.08 (units not stated); F1 0.88 / 0.84 /
  0.8 / 0.75; F2 0.89 / 0.85 / 0.82 / 0.75; HSS 0.81 / 0.76 / 0.7 / 0.61. The
  row labels are garbled in the extracted text; this reading matches the text
  (F1 and F2 above 0.8 up to 50 min, HSS 0.6–0.8). Partner stations make the
  scores about 10 % worse (Table 2 caption).
- **Range:** section 5.2, Figs. 5–6 (pp. 15–16). Most stations have R² > 0.6;
  some fall below 0.5. Skill drops with distance from the nearest radar, but
  distance does not explain all the spread. The authors name beam height,
  attenuation, shielding and displacement as causes. Peripheral stations keep
  R² of about 0.5. No values per range class are given in the text.
- **Uncertainty bands:** section 5.3 (p. 17) and Fig. 7 (p. 19). They cover
  low to moderate rain well and miss the upper tail of short intense events.
  The text says 95 % intervals, the Fig. 7 caption says 90 %.
- **Season:** nothing. Seasonal features are inputs, but no score by season
  is reported. The authors expect longer archives to improve seasonal and
  convective cases (sections 5.4 and 6, pp. 19, 22).

## Relevance to DECADE

Literature review on rain at the ground from a column-maximum composite
(#119).

- **(1) Method type.** Machine-learning (gradient boosting) mapping from a
  radar rain-rate composite to gauge values, trained per gauge on past data.
  Purpose: gap filling and quality control of gauge series.
- **(2) 2D composite or polar volumes.** The model itself uses only the 2D
  composite grid. The composite, however, is built by DWD from polar data
  with hydrometeor classification and a melting-layer Z–R adjustment, which
  CIRRUS does not provide per pixel.
- **(3) Real time.** The "arbitrary gap" head needs radar only at run time:
  once trained, it predicts the gauge value from QPECommon alone, with fixed
  models. But the mapping is station-specific. It exists only at gauges with
  an overlap record, and the authors say a local gauge record is still needed
  for training (section 5.5, p. 20). It gives point series, not a field, and
  nothing in the paper tests it at pixels without a gauge. The features also
  use forward time lags of radar, so strict real-time use would need a delay
  or a lag-free retraining (the forward reach of the arbitrary head is not
  stated). For DECADE it is therefore a reference for calibration and
  validation, not a correction for the CIRRUS field. Its point on leakage —
  never validate against gauges that went into the radar adjustment — applies
  to our use of EURADCLIM or RADCLIM as references.
- **(4) Maximum composites; season and range.** Nothing on maximum
  composites. Skill decreases with distance from the radar (Fig. 5), without
  numbers per range class in the text. Nothing by season. No bias values
  against gauges are reported; only correlation, R², RMSE and detection
  scores.

## Limits

- Preprint in open discussion, not peer reviewed; some inconsistencies
  (horizon ±30 min against w = 70 min; 95 % against 90 % bands).
- German national product with dual-pol and hydrometeor classification; not
  a pan-European maximum-reflectivity composite.
- Point predictions at about 1100 trained stations only; no transfer to
  ungauged pixels.
- Three to four years of data; one test year (2024).
- Table 2 rows are hard to read in the extracted text, and RMSE has no unit.
- No bias, seasonal or range-binned results; extremes are underestimated.
