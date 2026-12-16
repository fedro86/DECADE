# Nowcasting of high-intensity rainfall for urban applications in the Netherlands

- **Authors, year, venue:** G.-S. Lin, R. Imhoff, M. Schleiss, R. Uijlenhoet,
  2024, *Journal of Hydrometeorology* 25(5), 653–672
- **Link:** https://doi.org/10.1175/JHM-D-23-0194.1 (copy in the TU Delft
  repository)
- **Access:** open, CC BY 4.0 (© American Meteorological Society)
- **Read:** full text, pp. 653–668; references scanned.

## What it is

STEPS (pysteps, 20 members, 4 h at 5 min) against Eulerian persistence on 80
intense events over five Dutch cities of 67–213 km², 2008–2021, on the
gauge-adjusted KNMI radar.

## Numbers we use

- **Areas** (p. 655, Table 1): five municipalities, 67, 96, 96, 211 and 213
  km² (1 km² radar cells), from the Statistics Netherlands district map; plus
  nested squares of 900, 400, 100, 64, 16 and 4 km² per city (p. 658).
- **Events** (pp. 655–656): above 15 mm in 1 h or 30 mm in 24 h in at least
  one 1 km² cell; the 8 highest per duration and city; 70 of the 80 in
  May–September.
- **Reference values** (p. 656): a half-year return period for about 100 km²
  is 10 mm in 1 h and 29 mm in 24 h (Beersma et al. 2019, cited), to be
  adjusted for area and duration.
- **Scores** (pp. 656–658): CRPS and CRPS divided by the standard deviation of
  the observed rain; relative bias; FSS at 1 mm/h on 1, 5, 10 and 15 km;
  Pearson correlation; ROC area at 0.1, 1 and 5 mm/h at 30 min lead time.
- **Findings:**
  - skilful lead time about 20 min for 67–213 km² (abstract; FSS 12–26 min,
    p. 660);
  - normalised CRPS grows nonlinearly as the area shrinks from 900 to 4 km²,
    clearly below 100 km² (p. 664);
  - ROC area close to that of a random forecast above 5 mm/h (pp. 663–664);
  - 1 h events lose more than half their volume within 30 min of lead time
    (pp. 662–663).
- Urban response times of 11.5–57 min for 0.38–104 km² (Berne et al. 2004,
  cited, p. 667).

## Relevance to DECADE (V5)

A direct reference for the area of the basins (skill drops below about
100 km²), for the thresholds (1 and 5 mm/h for rates; 10 mm in 1 h as a
hydrologically meaningful amount near 100 km²) and for the scores (CRPS, FSS,
ROC), all with STEPS on intense summer rain, as in V1–V2.

## Limits

Dutch cities, flat terrain, gauge-adjusted radar; STEPS only, no learned
model; the thresholds of Beersma et al. (2019) are Dutch return levels.
