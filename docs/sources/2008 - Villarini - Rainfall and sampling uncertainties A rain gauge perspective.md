# Rainfall and sampling uncertainties: A rain gauge perspective

- **Authors, year, venue:** Villarini, G., Mandapaka, P. V., Krajewski, W. F., Moore, R. J., 2008. Journal of Geophysical Research 113, D11102.
- **Link:** [10.1029/2007JD009214](https://doi.org/10.1029/2007JD009214)
- **Access:** free access on the AGU site (read in the browser on 30/11/2026); the PDF is not saved here yet.
- **Read:** full text; sections 1–4, Table 1. Figures read through their description in the text only.

## What it is

Six and a half years (9/1993–4/2000) of 50 tipping-bucket gauges in the Brue catchment (135 km², south-west England, HYREX), 1 min data. The study measures two sampling errors: the temporal one (gaps between scans) and the spatial one (an areal mean approximated by point gauges), and gives a rule of thumb for the number of gauges needed for an areal mean of a given accuracy.

## Numbers we use

- **Minimum gauges per areal mean:** section 2 (p. 3). An areal mean of a 2, 4 or 6 km pixel is computed only if at least 6, 10 or 13 gauges work at the same time (out of 8, 12–13 and 17–18). A practical precedent for a minimum count, set by the authors without a formal derivation.
- **Variance reduction factor (VRF):** section 2.2, Eqs. 4–6, after Rodríguez-Iturbe and Mejía (1974). The error variance of the mean of n points is VRF times the point variance; VRF depends on the spatial correlation, the density and the layout of the points, not on n alone. With the dense network VRF is below 5% for every pixel and accumulation (Figure 4).
- **Spatial correlation grows with accumulation time:** section 2.1. The correlation distance goes from about 5 km at 1 min to about 150 km at the daily scale (Figure 3).
- **Number of gauges for 20% accuracy:** section 3, Figure 9, and conclusion 5. For the whole basin (12 × 16 km), the areal mean is within 20% (NRMSE) with over 25 gauges at 15 min and 1 h, 15 at 3 h and 4 at the daily scale. The error and its spread shrink as the number of points grows.
- **Earlier rules at coarse scales:** section 3 (p. 8). For monthly 2.5° × 2.5° means, 5 gauges for 10% (Xie and Arkin 1995) and at least 25 gauges over the whole period to limit systematic and random errors (Krajewski et al. 2000); one gauge per 200 km² for daily means within about 20% in Florida (Seed and Austin 1990).
- **Spatial sampling error falls with accumulation time:** section 3, Figure 7. From about 1000% of the areal value at 1 min to about 20% at the daily scale.

## Relevance to DECADE

H3 (#20, #100): the minimum number of ERA5-Land cells below which a country takes the offset of the whole crop.

- **The unit that matters is not the number of cells alone.** By the VRF, how well a mean is known depends on how correlated the points are. ERA5-Land cells of about 9 km are strongly correlated at the monthly scale (correlation distance of the order of 100 km or more at daily and longer scales), so 60 adjacent Danish cells hold far fewer independent values than 60.
- **The accuracy needed falls fast with accumulation time.** Our offsets are built on monthly sums and balanced over 12 months, a much longer scale than the 15 min to daily of this study; fewer points are needed for the same accuracy.
- **A precedent for a minimum count:** the 6, 10 and 13 gauges per pixel show that studies set a working minimum without a formal derivation; a minimum of our own would be of the same kind and has to be stated as a choice.
- **An alternative to a fixed count:** a rule on the precision of the country offset itself (its interval, which already reflects the number and the correlation of the cells) follows the VRF logic more closely than a count.

## Limits

- Gauges against a gauge-based areal truth, not radar against a reanalysis; the numbers do not transfer, only the reasoning on sampling.
- One small catchment (135 km²) in a midlatitude climate; the authors say the results transfer to midlatitudes, not to the tropics.
- Scales from 1 min to daily and pixels up to 192 km²; our groups are countries over months.
- The 6, 10 and 13 gauge minimums are not justified in the text.
