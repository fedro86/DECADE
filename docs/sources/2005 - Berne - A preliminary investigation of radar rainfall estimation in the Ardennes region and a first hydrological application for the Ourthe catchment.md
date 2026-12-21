# A preliminary investigation of radar rainfall estimation in the Ardennes region and a first hydrological application for the Ourthe catchment

- **Authors, year, venue:** Berne, A., ten Heggeler, M., Uijlenhoet, R., Delobbe, L., Dierickx, Ph., de Wit, M., 2005. Natural Hazards and Earth System Sciences 5, 267–274.
- **Link:** [10.5194/nhess-5-267-2005](https://doi.org/10.5194/nhess-5-267-2005)
- **Access:** open access; the document says it is licensed under "a Creative Commons License", version not stated.
- **Read:** full text (8 pages, pp. 267–274), from a text extraction of the PDF. Figures were read only through their captions and the text; values drawn only in the figures are not reported here.

## What it is

A first look at the C-band Doppler radar of the Royal Meteorological Institute
of Belgium at Wideumont (southern Ardennes, operational since October 2001).
Two parts. (1) Mean vertical profiles of reflectivity (VPR) from the 10-elevation
volume scans, by 20 km range band, for one stratiform and one convective event.
(2) Mean areal rainfall over the Ourthe catchment upstream of Tabreux
(1597 km²), from one radar elevation with the standard Marshall–Palmer Z–R
and no gauge adjustment, compared with 10 gauges and fed to a lumped HBV
model. A bootstrap on the radar pixels then measures how well 10 gauges sample
the areal mean. The study covers six events only. It describes no correction
method.

## Numbers we use

- **Radar:** Table 1 (p. 268). C-band, 5.64 GHz (5.32 cm). Antenna at 585 m
  (tower base 535 m plus a 50 m tower). Ten elevations: 0.5, 1.2, 1.9, 2.6,
  3.3, 4.0, 4.9, 6.5, 9.4 and 17.5°. Reflectivity processed to 240 km, Doppler
  to 120 km. Range resolution typically 0.5 km. A 5-elevation scan every 5 min
  feeds the precipitation products; full volume and Doppler scans alternate
  every 15 min (note under Table 1).
- **Bias of raw radar against gauges:** Table 2 (p. 270) and section 3.2.1
  (p. 271). Event totals of catchment-mean rain, radar against the 10 gauges,
  with Marshall–Palmer and no adjustment. The Z–R coefficients are not written
  out in the text.

  | Date | Type | Radar (mm) | Gauges (mm) | Bias |
  |---|---|---|---|---|
  | 4 May 2002 | convective | 19.1 | 32.7 | −42 % |
  | 30 Jul 2002 | convective | 10.2 | 9.8 | +4 % |
  | 19 Aug 2002 | convective | 7.3 | 3.2 | +128 % |
  | 24 Nov 2002 | stratiform | 9.1 | 7.6 | +20 % |
  | 30 Jan 2003 | stratiform | 4.2 | 2.4 | +75 % |
  | 1 Mar 2003 | stratiform | 9.1 | 10.3 | −12 % |

  On 30 July 2002 the radar stopped at 19:20 UTC while it was still raining
  over the catchment (Table 2 caption). The range of biases, +128 % to −42 %,
  is repeated in the abstract and in section 4.
- **Elevation used:** section 3.2.1 (p. 271). The second elevation (1.2°), not
  the first, to limit ground clutter. Whether the −42 % of 4 May 2002 comes
  from the Z–R relation or from attenuation is left open.
- **Distance:** Fig. 1 caption (p. 268). The catchment lies entirely inside the
  80 km range circle. Exact distances of the gauges are not stated; Fig. 4
  shows 20 km range circles. The radar sits near the highest part of the
  catchment, so beam blocking by relief is limited (section 3.2, p. 271).
- **Vertical profiles:** section 3.1 (p. 270), Fig. 3. Mean VPR with 20 % and
  80 % quantiles for four range bands (20–40, 40–60, 60–80 and 80–100 km).
  The stratiform event (1 March 2003) has a clear maximum just below the 0 °C
  isotherm (bright band), which fades with range as the beam gets higher and
  wider. The convective event (19 August 2002) has much more uniform profiles
  but far larger variability. In both, profiles are smoothed at long range and
  information is lost at low levels. Profile values are only in the figure.
- **Bright band and season:** section 2 (p. 269). Because the antenna is close
  to 600 m, appreciable bright-band effects are expected, especially in the
  winter half-year. No seasonal statistics are given.
- **Other error sources named:** section 2 (p. 269). Attenuation by rain is
  expected to matter less than in Mediterranean areas, though C-band is prone
  to it at moderate rates; radome wetting is named as a serious problem;
  ground clutter from relief is a major concern in hilly terrain.
- **Hydrology:** sections 3.2 and 3.2.2 (pp. 270–272). HBV was calibrated on
  1969–1984 and validated on 1985–1998 in an earlier study. Radar input gave a
  clear underestimation of discharge for 4–10 May 2002 (Fig. 7). For 1–7 March
  2003 the same analysis was not possible, as radar data covered only one day
  (p. 272); the abstract still speaks of "a closer match" for a second event.
- **Gauge sampling error:** section 3.2.3 (p. 272), Fig. 8, Table 3. About
  1600 radar pixels of 1 km² cover the catchment. Drawing 10 pixels at random,
  1000 times, gives the spread of a 10-gauge mean around the all-pixel mean.
  Ratios of the 20 % and 80 % quantiles to that mean: 0.66 and 1.31 for 4–5 May
  2002, 0.76 and 1.22 for 1 March 2003 (Table 3). The resulting hourly
  discharge uncertainty is about ±25 % for both events (section 3.2.3; section
  4), of the same order as a ±5 mm change in the initial content of the fast
  runoff reservoir (Figs. 11–12, p. 273).

## Relevance to DECADE

Background for the Belgian validation area and for the size of raw radar
errors with a fixed Marshall–Palmer Z–R.

- **(1) Method type.** None. It is a diagnostic study: VPR analysis from volume
  scans and a raw radar–gauge comparison. It only argues that VPR, attenuation
  and clutter corrections are needed (sections 2 and 4).
- **(2) Composite or volumes.** Single-radar data only. The VPR analysis uses
  the 10-elevation polar volumes; the rainfall estimate uses one elevation
  (1.2°). Nothing is done on a 2D composite.
- **(3) Real time.** No method to apply. Usable only as a reference: it gives
  the order of magnitude of event biases (+128 % to −42 %) of an unadjusted
  Marshall–Palmer estimate in the Ardennes, and the ±25 % uncertainty of a
  10-gauge catchment mean, which bounds how strictly a gauge reference can
  judge a radar product at catchment scale.
- **(4) Maximum composites; season and range.** Nothing on maximum composites.
  Season: six events only, so no seasonal bias can be derived; the three
  stratiform events (November–March) give +20, +75 and −12 %, the three
  convective ones (May–August) −42, +4 and +128 %. A stronger bright band is
  expected in the winter half-year (qualitative). Range: no gauge bias by
  range; the VPR figure shows the bright-band peak within 20–100 km fading
  with range. Our inference, not the paper's: a column maximum over all
  elevations would pick this bright-band peak wherever any beam crosses it.

## Limits

- Six events from the first two years, one catchment within 80 km of one
  radar. The biases are event totals, not climatological statistics.
- One elevation, no adjustment, no clutter or attenuation correction; the
  Z–R coefficients are not printed.
- VPR shown for two events only, as figures; no numerical profile is given.
- The second hydrological event had only one day of radar data, which the
  abstract does not make clear.
- A single national radar, not a composite: nothing transfers directly to a
  pan-European maximum-reflectivity grid.
