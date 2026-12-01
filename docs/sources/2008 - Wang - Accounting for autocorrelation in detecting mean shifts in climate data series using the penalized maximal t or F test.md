# Accounting for autocorrelation in detecting mean shifts in climate data series using the penalized maximal t or F test

- **Authors, year, venue:** X. L. Wang, 2008. *Journal of Applied Meteorology and Climatology* 47(9), 2423–2444.
- **Link:** [10.1175/2008JAMC1741.1](https://doi.org/10.1175/2008JAMC1741.1)
- **Access:** free on the AMS site, © AMS; blocked for automatic download, downloaded by hand.
- **Read:** sections 1–5 in full and the concluding remarks (read on 1/12/2026); the appendix (multiphase regression for the step sizes) skimmed. Table values read from the extracted columns.

## What it is

The extension of the penalised maximal t test (PMT, Wang et al. 2007) and of the penalised maximal F test (PMF, with a linear trend) to series with lag-1 autocorrelation (AR(1), "red noise"), and to several breaks. Critical values come from AR(1) simulations as a function of the series length and of the autocorrelation; a stepwise algorithm adds and removes breaks. It is the method of the RHtests software (R and FORTRAN, free). Tested on simulated series and on monthly pressure and wind speed in Canada.

## Numbers we use

- **Ignoring autocorrelation gives many false alarms:** table 1b (p. 2436). For homogeneous AR(1) series with lag-1 autocorrelation 0.19 and N = 600, PMT with independent-error critical values flags a break in 25.8 % of series instead of 5 %; with the AR(1) critical values (PMTred) 5.85 %, between 2.7 % and 12.0 % when the uncertainty of the estimated autocorrelation is included.
- **Critical values from AR(1) simulations:** section 2a (pp. 2424–2425). 10 million homogeneous AR(1) series per pair of N (26 values, 10 to 1200) and autocorrelation (43 values, −0.20 to 0.95); the 95th percentile of the maximal statistic rises steeply with the autocorrelation, and fast for short series (figures 2–3). Linear interpolation between neighbouring values.
- **Minimum segment length:** section 2a (p. 2425). The percentiles depend on the minimum number of values allowed between breaks (Nmin = 5 in RHtests); the same Nmin must be used for the simulations and for the test.
- **Autocorrelation estimated with the breaks in:** section 3 (p. 2430). The lag-1 autocorrelation is estimated from the residuals of the fit with the candidate breaks, because a missed break inflates it; its 95 % interval gives an interval of critical values, and a statistic inside that interval is "to be scrutinised", not declared significant (p. 2433).
- **Several breaks, stepwise:** section 3 and figure 6 (pp. 2430–2432). First break from the whole series (with a re-estimate between its two neighbours), then the most probable break in each segment, the most significant added one at a time; then each break re-tested with all the others in and the least significant removed, one at a time.
- **Documented and undocumented breaks:** sections 1 and 3 (pp. 2423, 2430, 2433). "Type 1" breaks are significant without metadata (maximal-statistic critical value); "type 0" breaks are significant only with metadata support (ordinary p value on the prewhitened series). Undocumented breaks are searched first, then documented dates are added and all re-tested.
- **Correct position for monthly series:** section 4a (p. 2435). A hit is a significant break within ±18 months of the true date (as ±1 year for annual series).
- **Power:** table 1e (p. 2436). One break, N = 600, autocorrelation 0.19: hit rate 53 % for a shift of 0.5 noise standard deviation, 91 % for 1.0, 99 % for 1.5. With several breaks the hit rate grows with the mean segment length (tables 1f–j).
- **Seasonality and transformation:** section 5 (pp. 2437–2438). Base and reference are deseasonalised with their calendar-month means before the difference; a logarithm can bring precipitation closer to Gaussian. Assumptions: AR(1) Gaussian errors, no trend (PMT) or one linear trend (PMF), shift not varying with season.

## Relevance to DECADE

H9 (#103), "Breaks with no date, radar by radar" and "Known date".

- **This is the per-radar test the ticket describes.** Our series is the monthly log ratio of near to far echo frequency, deseasonalised with calendar-month means (as in section 5), autocorrelated: PMT with AR(1) critical values is what this paper does. We can compute the critical values ourselves by Monte Carlo with each series' lag-1 autocorrelation and our N (about 135 months), as the ticket says, instead of the RHtests table.
- **12/2015 is a type-0 break:** documented (Saltikoff et al. 2019), so it can be tested with the ordinary t test on the prewhitened series, after the undocumented search; 8/2018 must come out as a type-1 break.
- **Two boundaries per radar:** the stepwise algorithm (add, then remove one at a time) is a declared way to get more than one break, with Nmin fixed in advance and used in the simulations.
- **Matching tolerance:** ±18 months is the paper's tolerance for a "correct" date on monthly data; for our clustering of break dates across radars it is too wide (A and B are 32 and 28 months), so our tolerance will be our own choice.

## Limits

- Long series in the power study (N = 600, 1200); our series are about 135 months, where the percentiles change fast with N (figure 3).
- AR(1) only; no seasonal variation of the shift.
- The penalty and the stepwise algorithm are empirical; the false-alarm rate with the uncertainty of the autocorrelation is slightly above nominal (about 6 %, p. 2435).
