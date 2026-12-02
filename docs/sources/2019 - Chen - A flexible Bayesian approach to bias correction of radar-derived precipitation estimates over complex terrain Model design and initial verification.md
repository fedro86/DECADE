# A flexible Bayesian approach to bias correction of radar-derived precipitation estimates over complex terrain: Model design and initial verification

- **Authors, year, venue:** Chen, H., Cifelli, R., Chandrasekar, V., Ma, Y., 2019. Journal of Hydrometeorology 20, 2367–2382.
- **Link:** [10.1175/JHM-D-19-0136.1](https://doi.org/10.1175/JHM-D-19-0136.1)
- **Access:** submitted version in the NOAA Institutional Repository ([noaa/28155](https://repository.library.noaa.gov/view/noaa/28155)); PDF downloaded by Marìca on 30/11/2026.
- **Read:** abstract, section 3 (the mean field bias and local bias corrections) and the conclusions in full; the Bayesian model (section 2) only in outline.

## What it is

A Bayesian correction of hourly WSR-88D/MRMS rainfall against gauges over the Russian River basin (Northern California), with terrain elevation as an extra predictor, compared with a mean field bias (one ratio per event over the domain) and a local bias (gauge differences interpolated by inverse distance, with radius and exponent set by cross-validation every hour).

## Numbers we use

- **One factor against local factors:** section 3 and conclusions 2–3. Both corrections improve the radar; the local one does better than the single factor on independent gauges (RMSE 2.48 against 2.99 mm, correlation 0.53 against 0.11). The single factor captures the overall system bias, the local one the spatial differences.
- **The Bayesian correction does better than both** (RMSE 1.71 mm, 1.59 mm with terrain; radar alone 4.2 mm), on one event.
- **No minimum count** is discussed: the mean field bias uses all valid pairs of the event.

## Relevance to DECADE

H3 (#20, #100), background only. It confirms that where the bias varies in space, local factors beat a single one, which is the reason for offsets per country. It gives no rule for how many cells a local factor needs.

## Limits

- One event, one basin in complex terrain, hourly scale.
- Gauge differences, additive, not monthly ratios against a reanalysis.
