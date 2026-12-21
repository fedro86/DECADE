# Merging with crowdsourced rain gauge data improves pan-European radar precipitation estimates

- **Authors, year, venue:** Overeem, A., Leijnse, H., van der Schrier, G., van
  den Besselaar, E., Garcia-Marti, I., de Vos, L. W., 2024. Hydrology and Earth
  System Sciences 28, 649–668.
- **Link:** [10.5194/hess-28-649-2024](https://doi.org/10.5194/hess-28-649-2024)
- **Access:** open access, CC BY 4.0.
- **Read:** full text (20 pages).

## What it is

One year (1 September 2019 – 31 August 2020) of hourly OPERA radar
accumulations over Europe is merged with hourly rain from Netatmo personal
weather stations (PWS, crowdsourced tipping-bucket gauges). The PWS data are
quality controlled with neighbouring stations and with the unadjusted radar.
The merge is a spatial adjustment (Barnes objective analysis): one factor per
2 km grid cell and per hour. The result ("OPERA + Netatmo") is checked against
ECA&D gauges, daily and disaggregated to 1 h, and compared with the unadjusted
OPERA dataset and with EURADCLIM.

## Numbers we use

- **Input product:** section 2.1 (p. 651). The OPERA composite "instantaneous
  surface rain rate", downloaded from the OPERA Data Centre (Odyssey). Grid
  2 km × 2 km, every 15 min; each 15 min composite uses the most recent radar
  data (radars scan every 5 or 10 min). Median and mean number of contributing
  radars: 154. Rain rate from Marshall–Palmer, Zh = 200R^1.6. Clutter
  filtering (including Doppler) and beam-blockage correction are done by the
  national services and/or OPERA. The compositing rule (maximum, nearest
  radar, other) is not stated.
- **Extra cleaning:** section 2.1 (p. 651). Both radar datasets also go
  through two statistical clutter filters (Gabella; a wradlib histogram cut)
  and a satellite cloud-type mask that sets rain to zero for cloud-free or
  semitransparent pixels. The authors say not all of these steps can run in
  real time. The unadjusted dataset is the "Gabella + CTM + static filter"
  variant of Overeem et al. (2023b).
- **Accumulation rules:** section 2.1 (p. 651). An hourly sum is made only if
  all 15 min fields of that hour exist. Daily (24 h) and annual sums need at
  least 83.3 % availability.
- **Unadjusted OPERA against daily ECA&D gauges:** Table 1 (p. 655). Relative
  bias −28.4 % for all pairs (r = 0.78, MAE 1.43 mm, CV 1.55,
  2 258 828 pairs). It grows with intensity: −34.7 % for gauge ≥ 1 mm
  (r = 0.69), −45.3 % for ≥ 10 mm (r = 0.53), −51.7 % for ≥ 20 mm (r = 0.46).
- **Unadjusted OPERA against hourly gauges:** Table 2 (p. 655). −35.7 % for
  gauge ≥ 0.25 mm (r = 0.71, 4 361 375 pairs), −44.3 % for ≥ 5 mm
  (r = 0.56), −42.9 % for ≥ 10 mm (r = 0.48).
- **After merging (with QC):** Tables 1–2. Daily −3.4 % for all pairs,
  −10.3 % (≥ 1 mm), −18.6 % (≥ 10 mm), −23.5 % (≥ 20 mm). Hourly −11.6 %
  (≥ 0.25 mm), −22.9 % (≥ 5 mm), −26.9 % (≥ 10 mm). Without PWS QC the
  results are only slightly worse (daily −4.8 %, hourly −13.7 %).
- **Cold against warm days:** section 4.1 (p. 656), Fig. 6; section 6
  (p. 664). Days are split by E-OBS daily mean temperature at 5 °C. OPERA
  underestimates much more on cold days; the paper gives this only as a
  scatter plot, with no number in the text. For the merged dataset the hourly
  underestimation is 27 % below 5 °C and 7 % at or above 5 °C (gauge
  > 0.25 mm). The authors link the cold-day loss to the vertical profile of
  reflectivity, to rain Z–R relations used for snow, and to PWS undercatch of
  snow (unheated gauges).
- **Spatial pattern:** section 4.1 (p. 656), Fig. 5. The relative bias of
  unadjusted OPERA varies strongly from place to place; severe
  underestimation remains in Scandinavia, and poorer merged results in
  Poland and Romania (lower PWS density). No per-country numbers are given.
- **Annual sums:** section 4.1 (p. 656), Fig. 7. The ratio of merged to
  EURADCLIM annual sums is mostly 0.8–1.1. Underestimation remains far from
  radars and gauges (sea around the Iberian Peninsula, Scotland), which the
  authors tie to the short reach of the adjustment.
- **Merging settings:** sections 3.1–3.2 (pp. 653–654). Pairs are kept only if
  radar and PWS both exceed 0.25 mm in the hour, PWS ≤ 150 mm, PWS / radar
  < 12, and PWS at most 80 mm above radar. All PWS values are multiplied by a
  single Europe-wide, one-year factor of 1.063, derived against EURADCLIM.
  The search radius is the range of a spherical variogram from 30 years of
  Dutch gauges (1979–2009), varying with day of year. The local mean-field
  bias step used in EURADCLIM is dropped. Median and mean pairs per hour:
  about 2400 and 3300; maximum 22 866; about 6 times more than EURADCLIM.
- **Gauge density:** sections 2.2–2.3 (pp. 651–652), Fig. 1. 6678 ECA&D
  gauges; median and mean distance from a radar cell to the nearest gauge 42
  and 92 km. For Netatmo (more than 10 times as many stations) 28 and 61 km.
  Most UK ECA&D data stop on 31 December 2019.
- **Merged against EURADCLIM:** section 6 (p. 665). Against daily ECA&D
  gauges the merged dataset shows more scatter and about 10 % underestimation,
  where EURADCLIM overestimates by 1 % (EURADCLIM uses the same gauges, so
  that check is not independent; section 4.1, p. 656).
- **Reference limits:** section 5.1 (pp. 658–659). The hourly reference is
  disaggregated with the 1 h and 24 h OPERA sums, so it is not fully
  independent. Gauge area is a few dm² against 4 km² for an OPERA cell.
- **Real-time latency:** section 5.5 (p. 664). Official automatic gauges are
  sparse in real time and often arrive 5–30 min late; some PWS networks may
  be as fast or faster.

## Relevance to DECADE

Ticket #119, literature review: from a column-maximum composite to rain at the
ground.

- **(1) Method type.** Gauge adjustment: hourly spatial merging (Barnes) of a
  radar composite with crowdsourced gauges. The discussion (section 5.3,
  p. 663) also proposes, but does not test, seasonally and regionally varying
  climatological factors in the style of Imhoff et al. (2021), derived
  against EURADCLIM from previous years. The introduction (p. 650) mentions
  the same idea from Park et al. (2019): a factor field from recent past radar
  and gauge data, applied to current radar.
- **(2) 2D composite or polar volumes.** 2D composite only. It works on hourly
  sums on the OPERA 2 km grid and needs no height and no radar of origin.
- **(3) Real time.** Not usable as a fixed table. The adjustment needs PWS
  gauge sums for the same hour at run time, a commercial dataset (purchased
  from Netatmo, not public; p. 665), and part of the radar cleaning cannot run
  in real time. It serves as a reference: it gives the size of the bias of an
  unadjusted pan-European OPERA rain-rate composite against gauges, which a
  fixed correction would have to remove. The authors call the Imhoff-type
  climatological option "challenging" because OPERA changes over time and
  factors must then be recomputed (section 5.3).
- **(4) Maximum composites; season and range.** Nothing on maximum
  composites: the product is the OPERA surface rain-rate composite and its
  compositing rule is not stated. No split by season; only a cold/warm split
  at 5 °C daily mean, with numbers for the merged dataset only (27 % against
  7 %). No bias by distance from the radar; only the qualitative remark that
  underestimation remains far from radars and gauges (Fig. 7), and that local
  Catalan radars, closer and sampling lower, give more rain than OPERA in the
  October 2019 case (section 4.2, p. 657).

## Limits

- One year only (9/2019–8/2020), and an older OPERA product (Odyssey surface
  rain rate, 2 km, 15 min), not CIRRUS (1 km, 5 min, column maximum).
  The bias numbers describe that product, not ours.
- The unadjusted bias mixes all error sources (Z–R, vertical profile, range,
  clutter, gauge undercatch); the paper does not separate them.
- No bias by distance from the radar and no bias by season or by country in
  numbers; spatial results are maps (Figs. 5 and 7).
- The hourly reference depends on OPERA through disaggregation; the EURADCLIM
  comparison of daily sums is not independent.
- QC thresholds and the variogram range come from Dutch data and are applied
  to all of Europe (sections 3.2 and 5.2).
- The merged product depends on a private PWS network whose quality and
  density can change (section 5.5).
