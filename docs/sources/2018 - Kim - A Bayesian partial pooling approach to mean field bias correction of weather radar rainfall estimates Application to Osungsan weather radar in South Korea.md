# A Bayesian partial pooling approach to mean field bias correction of weather radar rainfall estimates: Application to Osungsan weather radar in South Korea

- **Authors, year, venue:** Kim, T.-J., Kwon, H.-H., Lima, C., 2018. Journal of Hydrology 565, 14–26.
- **Link:** [10.1016/j.jhydrol.2018.07.082](https://doi.org/10.1016/j.jhydrol.2018.07.082)
- **Access:** paywalled (Elsevier); PDF downloaded by Marìca through her institution on 30/11/2026.
- **Read:** full text, from the extracted text; sections 1–3 and 5 in full, section 4 for the comparison of the models. Figures not seen.

## What it is

The gauge/radar ratio of the Osungsan S-band radar (1.5 km CAPPI, Marshall–Palmer) against 15 hourly gauges within 100 km, 2008–2016, estimated with a hierarchical Bayesian model in three forms:
- **complete pooling:** one ratio for all stations, the classical mean field bias;
- **no pooling:** one ratio per station, estimated independently;
- **partial pooling:** one ratio per station, drawn from a common distribution, so each station's estimate is pulled towards the common mean, more so where its own data are few or noisy.

## Numbers we use

- **The two extremes both fail:** abstract and sections 1 and 3.2. Complete pooling ignores real differences between stations and raises the RMSE; no pooling over-fits, gives implausible values where the data are few and raises both the RMSE and the uncertainty of the ratios.
- **Partial pooling:** section 3.2.1. The station parameters share a multivariate normal prior with a common mean and covariance (hyper-parameters), and the residuals are correlated between stations through a 15 × 15 covariance matrix. The uncertainty of the ratios falls clearly against no pooling, and the bias of the corrected rain falls too (section 4).
- **No minimum count:** the method needs no threshold; how far a station is pulled towards the common mean follows from its own uncertainty against the spread between stations.

## Relevance to DECADE

H3 (#20, #100): the minimum number of ERA5-Land cells below which a country takes the offset of the whole crop.

- **Our rule is a hard switch between the two extremes.** Above N cells a country keeps its own offset (no pooling); below N it takes the whole crop (complete pooling). The paper names this choice and shows the middle way.
- **Partial pooling as the alternative to a fixed N.** Each country's offset would be pulled towards the whole crop in proportion to its uncertainty: Denmark and Switzerland in A, with wide intervals, would move most; France and Germany, with narrow ones, hardly at all. This would remove the need to choose N, but it is a change of method, not a parameter; left aside for now, with N = 30 agreed in #100 on 1/12/2026.

## Limits

- One radar, 15 gauges, hourly rain rates, a regression with intercept; our case is countries of a composite against a reanalysis, monthly ratios balanced over the year.
- A full Bayesian model fitted by sampling; much heavier than our t intervals.
- Korean monsoon climate and mountains.
