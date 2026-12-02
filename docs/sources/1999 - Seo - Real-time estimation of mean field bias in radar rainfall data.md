# Real-time estimation of mean field bias in radar rainfall data

- **Authors, year, venue:** Seo, D.-J., Breidenbach, J. P., Johnson, E. R., 1999. Journal of Hydrology 223, 131–147.
- **Link:** [10.1016/S0022-1694(99)00106-7](https://doi.org/10.1016/S0022-1694(99)00106-7)
- **Access:** paywalled (Elsevier); PDF downloaded by Marìca through her institution on 30/11/2026.
- **Read:** full text; sections 1–5, Table 1. Figures 4–6 read through their description in the text.

## What it is

The procedure of the US National Weather Service for the mean field bias of WSR-88D hourly rainfall: one multiplicative factor per radar umbrella, the ratio of gauge to radar sums over the positive gauge–radar pairs, estimated recursively by exponential smoothing at several memory spans at once (hourly to seasonal). Validated on two Oklahoma radars with gauge networks thinned to 1/2, 1/4 and 1/8.

## Numbers we use

- **What makes a bias estimate reliable:** section 3.2. Its coefficient of variation falls as the number of positive pairs grows, as the mean rain grows, as the gauge and radar means correlate better and as the memory span grows. So the reliability of a ratio depends on the amount and the agreement of the data, not on a count alone.
- **A minimum number of pairs, chosen from the data:** sections 3.3 and 4.1. A bias estimate is accepted only if its (age-weighted) number of positive pairs reaches a cutoff, Ncutoff; among the accepted ones the shortest memory span is used, otherwise the next longer one. A cutoff on the coefficient of variation performs about the same; the count was preferred because forecasters can relate to it and adjust it by hand.
- **The value: about 20 pairs.** Section 4.2, Figs. 4–5. Long-term validation over a range of cutoffs (10 and 22 months, 3,600–7,700 hours per network) gives a reasonable Ncutoff of about 20 at both radars and for every network density. The sum ratio of adjusted radar to gauges is the main criterion.
- **Long periods are a fallback when data are few:** section 4.2. With a well-calibrated radar a long-term (monthly) bias is a reasonable substitute for the real-time one; with a poorly calibrated radar it is not.
- **One factor cannot represent a whole umbrella:** section 2. Range effects, storm structure and the Z–R relation vary in space; the single factor is kept because many sites have too few gauges for anything local.

## Relevance to DECADE

H3 (#20, #100): the minimum number of ERA5-Land cells below which a country takes the offset of the whole crop.

- **A precedent for a minimum count with a fallback.** The NWS rule has the same shape as ours: an estimate is used only above a minimum amount of data, otherwise a broader estimate takes its place (there a longer period, for us the whole crop).
- **How the minimum was set:** by testing a range of cutoffs against an independent check and taking the value where the result stops improving. This is a method we can follow; the value of 20 pairs does not transfer.
- **The count stands for precision.** The paper shows that a cutoff on the count and a cutoff on the uncertainty of the estimate perform the same; for our offsets the 95% interval of each country is already computed, so a rule on it is the direct form.

## Limits

- Hourly gauge–radar pairs at points, not ERA5-Land cells over months; the pairs are near-independent in time, our cells are strongly correlated in space.
- One radar umbrella at a time, with real-time constraints we do not have.
- Two radars in Oklahoma; the authors do not claim that 20 holds elsewhere.
