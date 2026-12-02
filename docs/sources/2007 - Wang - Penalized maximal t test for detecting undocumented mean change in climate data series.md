# Penalized maximal t test for detecting undocumented mean change in climate data series

- **Authors, year, venue:** X. L. Wang, Q. H. Wen and Y. Wu, 2007. *Journal of Applied Meteorology and Climatology* 46(6), 916–931.
- **Link:** [10.1175/JAM2504.1](https://doi.org/10.1175/JAM2504.1)
- **Access:** free on the AMS site, © AMS; blocked for automatic download, downloaded by hand.
- **Read:** full text (read on 1/12/2026). Equations partly lost in the text extraction; table values read from the extracted columns.

## What it is

A test for one mean shift at an unknown date in a series with no trend and independent Gaussian errors. It starts from the maximal two-sample t test, which the authors show to be equivalent to SNHT (Alexandersson 1986), and multiplies the t statistic of each candidate date by an empirical penalty, so that the false-alarm rate is the same at every position of the series. Compared with SNHT on simulated series (N from 6 to 500) and on a Canadian pressure series with a known shift.

## Numbers we use

- **SNHT is the maximal t test:** section 2 (p. 918). The maximum over all candidate dates k of the two-sample t statistic is the test; SNHT, written for a standardised series with unit variance, gives the same false-alarm curves. So SNHT can be implemented from this section alone; the original paper (Alexandersson 1986) is summarised in its own file.
- **SNHT does not treat all dates alike:** section 2 and figure 3 (pp. 918–922). Under no break, the false-alarm rate as a function of the position is U-shaped: near the ends of the series it can be up to 10 times the nominal 5 %, in the middle it is much lower. So an SNHT break near the start or end is weak evidence.
- **Penalised maximal t (PMT):** equations (7)–(14), section 2 (pp. 920–923). A penalty P(k), a function of k/N and N fitted by trial and error, flattens the false-alarm curve. The authors call it "purely empirical" (p. 923).
- **Critical values at 5 %, independent errors:** table 1 (p. 924), from 10 million simulations per N. PMT: 3.161 for N = 100 and 3.178 for N = 150. SNHT: 9.166 for N = 100 and 9.518 for N = 150. For other N, linear interpolation (p. 923).
- **Power:** section 3 and tables 5–7. Averaged over all positions, the hit rate (significant and within ±2 points of the true date) of PMT is higher than that of SNHT by 14–25 % for small shifts (below one noise standard deviation), up to 5 % for medium shifts in series of N ≤ 100; for large shifts in long series SNHT is 1–2 % better. Example for N = 100 and a shift of 1 standard deviation: hit rate 50 % (PMT) and 50 % (SNHT) (table 5).
- **Autocorrelation is not handled:** sections 4 and 5 (pp. 928–930). Both tests assume independent errors. In the example the monthly series are tested one calendar month at a time to limit autocorrelation; citing Lund et al. (2007), positive autocorrelation that is ignored raises the false-alarm rate, negative autocorrelation hides real breaks. A reference series removes trend and seasonality but not autocorrelation (p. 930).

## Relevance to DECADE

H9 (#103), "Breaks with no date, radar by radar" (SNHT or penalised maximal t, to be chosen).

- **Choose PMT over SNHT** if the per-radar test is a maximal t test: with about 135 monthly values per radar (4/2013–6/2024), SNHT would flag breaks near the ends of the archive far more often than 5 %, and our boundaries (12/2015, 8/2018) are not in the middle; PMT keeps the same false-alarm rate at every month.
- **But not with these critical values:** monthly log-ratios are autocorrelated, which this paper does not handle. The critical values must come from AR(1) series (Wang 2008, and the ticket's Monte Carlo), not from table 1.
- **SNHT from this paper:** the equivalence in section 2 lets us implement and cite SNHT without the original article.

## Limits

- One shift at most; multiple shifts need a recursive algorithm (Wang 2008).
- Independent Gaussian errors; no trend.
- The penalty is a fit to simulations for N from 6 to 500, not a theoretical result.
