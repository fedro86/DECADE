# Large-sample evaluation of radar rainfall nowcasting for flood early warning

- **Authors, year, venue:** R. O. Imhoff, C. C. Brauer, K. J. van Heeringen,
  R. Uijlenhoet, A. H. Weerts, 2022, *Water Resources Research* 58,
  e2021WR031591
- **Link:** https://doi.org/10.1029/2021WR031591 (copy in the TU Delft
  repository)
- **Access:** open, Creative Commons Attribution licence (version not given in
  the PDF)
- **Read:** full main text (pp. 1–25), tables and figure captions; the
  supporting information was not available.

## What it is

The step after Imhoff et al. (2020): the same four open nowcasting algorithms
(two from rainymotion, deterministic and probabilistic pysteps) and Eulerian
persistence drive discharge forecasts in 12 Dutch lowland catchments, on 659
events of 2008–2018. Nowcasts of 6 h at 5 min; discharge forecasts of 12 h.

## Numbers we use

- **Catchments** (p. 3, Table 1 p. 5): 12, of 6.5, 10, 40, 63, 71, 83, 88, 150,
  176, 379, 836 and 957 km², chosen to be spread over the country with the
  water authorities. Rain is averaged over each catchment for the lumped model.
- **Events** (pp. 5–6): durations of 1, 3, 6 and 24 h, the 8 largest sums per
  catchment, season and duration, then overlaps removed; no intensity
  threshold in the selection.
- **Intensity classes** (p. 9): below 2, 2–5 and at least 5 mm/h
  (event-mean rain over the catchment).
- **Skill against intensity** (p. 15): the discharge forecast stays skilful
  (NSE of 1 h sums above 0.9) for 153 min below 2 mm/h, 110 min at 2–5 mm/h and
  75 min at 5 mm/h or more, averaged over methods; above 5 mm/h the nowcasts
  gain only 6–23 min over no rain forecast at all (p. 16).
- **Skill against catchment size** (p. 18): the slope of rainfall MAE against
  the spatial variability of the event falls from 0.27 in the smallest
  catchment (6.5 km²) to 0.06 in the largest: small catchments are more
  sensitive to where the rain falls.
- From the literature it cites (p. 2): skilful lead times below 30 min for
  convective storms, about 2 h for larger-scale rain.
- **Thresholds** (pp. 10–11): the water authorities' warning thresholds were
  not used, because many events never reach them or start above them; each
  event's own peak discharge (±10%) is the threshold instead.

## Relevance to DECADE (V5)

The closest large-sample design to research question 3: rain averaged over
catchments of a few to a few hundred km², intensity classes in mm/h, and the
result that intense convective rain is where nowcasts help least. Its
experience with fixed warning thresholds (events that never reach them) is a
reason to report scores at more than one threshold.

## Limits

Dutch lowland catchments and gauge-adjusted KNMI radar; discharge, not only
rainfall, is verified; no CSI, FSS or CRPS on rainfall.
