# A Deep Learning Multimodal Method for Precipitation Estimation

- **Authors, year, venue:** Moraux, A., Dewitte, S., Cornelis, B., Munteanu,
  A., 2021. Remote Sensing 13, 3278.
- **Link:** [10.3390/rs13163278](https://doi.org/10.3390/rs13163278)
- **Access:** open access, CC BY 4.0.
- **Read:** full text (21 pages).

## What it is

A convolutional neural network (encoder–decoder, two output heads) from the
Royal Meteorological Institute of Belgium. One head gives the probability of
rain, the other the rain rate, on a 2 km grid every 15 min. The inputs are
up to three modalities: automatic rain gauges, the OPERA radar composite and
three SEVIRI thermal infrared channels. The study area is Belgium, the
Netherlands, Germany and the North Sea, 2015–2019. All seven combinations of
the modalities are trained and compared (ablation study), and the results are
set against raw OPERA and against the DWD RADOLAN YW product.

## Numbers we use

- **OPERA input:** section 2.1 (p. 4). The model takes the OPERA
  *precipitation rate* composite, not reflectivity, together with the OPERA
  *quality index* composite (the paper says quality depends on distance from
  the radar). Both are at 2 km and 15 min, on the OPERA Lambert equal-area
  grid. Missing radar pixels are set to 0 and a separate 0/1 availability
  mask is added. The paper does not say whether the rate composite is a
  maximum-reflectivity or a constant-altitude product, nor which OPERA
  generation it is. It does say the composite uses no dual-polarisation data,
  and that its processing includes beam-blockage correction, hit-accumulation
  clutter filtering, an anomaly-removal module and a satellite cloud filter.
- **Z–R:** not stated for OPERA. The discussion (section 4, p. 18) only says
  that machine learning can go beyond the simple Marshall–Palmer relation.
- **Full input stack:** section 2.1 (p. 4). 11 channels: gauge values and a
  gauge mask; radar rate, quality index and radar mask; three SEVIRI channels
  (8.7, 10.8, 12.0 µm, regridded to 4 km); topography; time of day and time of
  year as periodic variables.
- **Training target:** sections 2.1 (p. 4) and 2.3 (pp. 6–7). Automatic gauge
  rain rates, from 5 or 10 min accumulations, linearly interpolated to the
  15 min steps. 1161 gauges from five networks (RMIB, VMM, SPW, KNMI, DWD).
  Gauges are split 80/10/10 into training, validation and test, and time is
  split the same way, keeping whole days in the test set. Each sample is a
  48 × 48 pixel window (96 × 96 km) centred on the target gauge; that gauge is
  removed from the input. Rain and no-rain samples are balanced. Loss: binary
  cross-entropy plus mean squared error (only for target r > 0), weighted by
  learned uncertainties (Eq. 1). About 12 epochs of about 4 h each on two
  RTX 2080 Ti cards.
- **Gauges at inference:** sections 2.1 (p. 4) and 3.2 (p. 11). Only the models
  with "G" in their name (DL-G, DL-SG, DL-GR, DL-SGR) take gauges as an input
  channel and so need gauges at run time. DL-R uses only the OPERA channels
  plus topography and time; DL-SR adds SEVIRI. Neither needs gauges at run
  time.
- **Gauge network bias:** section 2.4, Tables 1–4 (pp. 7–9). The networks
  disagree. Rescaling factors from a satellite-only model trained on DWD
  gauges (Table 3): RMIB 0.809, SPW 0.641, VMM 0.861, KNMI land 1.372,
  KNMI sea 1.819, DWD 0.941; they are then divided by the DWD value. The sea
  factor after that step is 1.932 (section 3.5, p. 14). All later scores use
  the rescaled gauges.
- **Raw OPERA against gauges, instantaneous:** section 3.3, Tables 10–11
  (pp. 12–13). OPERA rates below 0.12 mm/h are set to 0 first (threshold
  tuned on training and validation data for best F1). Raw OPERA: ME
  −0.428 mm/h, MAE 0.721, RMSE 1.872, PCORR 0.505, F1 0.590, POD 0.604,
  FAR 0.407. The mean wet-gauge rate is 0.988 mm/h (Table 1 caption, p. 7),
  so by our arithmetic OPERA is about 43 % low on wet gauge samples; the paper
  does not express it as a percentage.
- **OPERA-only network (DL-R):** Tables 10–11. ME +0.109 mm/h, RMSE 1.611,
  PCORR 0.637, F1 0.701, POD 0.700, FAR 0.286. The authors call this residual
  learning, a post-processing layer on top of OPERA (section 3.3, p. 12;
  section 4, p. 18).
- **All modalities (DL-SGR):** Tables 10–11. ME −0.082 mm/h, RMSE 1.488,
  PCORR 0.688, F1 0.771. Adding satellite to radar alone helps little
  (DL-SR RMSE 1.589, F1 0.716; Tables 8–9, pp. 11–12).
- **Against RADOLAN YW (DWD test gauges only):** section 3.4, Tables 12–13
  (p. 13). DL-SGR F1 0.897 and RMSE 1.140 mm/h; RADOLAN YW F1 0.598 and
  RMSE 1.788 mm/h, ME −0.207 mm/h.
- **Daily sums:** section 3.7, Tables 16–17 (pp. 15–17). Checked on 272 manual
  RMIB climatological gauges in Belgium (mean 2.141 mm/day). Before correction,
  OPERA has ME −0.614 mm/day and RMSE 2.893 mm (by our arithmetic about 29 %
  low); DL-R has ME −0.411 and RMSE 2.232. All models underestimate by about
  0.5 mm/day except DL-S. A single multiplicative factor computed from the
  training and validation dates (same formula as Eq. 2–3) then brings OPERA to
  ME −0.012 and DL-R to ME −0.154 mm/day (Table 17); RMSE barely changes
  (OPERA 2.872, DL-R 2.211).
- **Spatial spread:** section 3.5, Table 14 (pp. 13–14). Standard deviation of
  per-gauge RMSE divided by its mean: DL-R 0.130, DL-SGR 0.146, DL-S 0.125.
  No breakdown by distance from the radar is given.

## Relevance to DECADE

Literature review on rain at the ground from a column-maximum composite
(#119).

- **(1) Method type.** Machine-learning mapping (CNN) from a radar rate
  composite to gauge rain rates, with gauges as the training target. The
  OPERA-only variant (DL-R) is a learned statistical post-processing of the
  composite. The paper also uses one fixed multiplicative factor for daily
  sums, derived from past gauges.
- **(2) 2D composite or polar volumes.** 2D composite only. The network sees
  the OPERA rate grid and its quality index; it has no height or radar of
  origin per pixel. The quality index is the only range-related input.
- **(3) Real time.** DL-R (and DL-SR) need no gauges at run time: weights are
  fixed after training on past gauges, and inputs are the current OPERA frame
  plus static or time fields. So the scheme fits our constraint in principle.
  It is not a table of factors but a trained network. It would have to be
  retrained for CIRRUS: the paper used 2 km / 15 min rain rates, not 1 km /
  5 min maximum reflectivity, and the authors say a new area needs retraining
  (section 5, p. 19). DL-SGR and the other gauge-input models need gauges in
  real time, so for us they are only a benchmark.
- **(4) Maximum composites; season and range.** Nothing on maximum composites:
  the type of OPERA composite is not stated. Raw OPERA underestimates gauges
  (ME −0.428 mm/h instantaneous, −0.614 mm/day daily; Tables 11 and 16). No
  results by season or by distance from the radar, although time of year and
  the distance-dependent quality index are inputs.

## Limits

- OPERA rain rate at 2 km / 15 min from 2015–2019; the composite type and
  generation are not stated, so the bias values may not transfer to CIRRUS.
- Three countries with dense gauge networks; the training target needs
  automatic gauges, and the gauge networks themselves needed rescaling.
- The OPERA threshold of 0.12 mm/h and the daily factor are tuned on the
  training and validation data of the same gauge networks used for testing.
- The daily evaluation is on Belgian gauges only.
- No seasonal or range-dependent evaluation; no study of extremes.
- A deep model with about 48 h of GPU training; not a simple lookup.
