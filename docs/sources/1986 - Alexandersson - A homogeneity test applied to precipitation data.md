# A homogeneity test applied to precipitation data

- **Authors, year, venue:** H. Alexandersson, 1986. *Journal of Climatology* 6, 661–675.
- **Link:** [10.1002/joc.3370060607](https://doi.org/10.1002/joc.3370060607)
- **Access:** paywalled (Wiley); downloaded by hand.
- **Read:** full text, 15 pages (read on 2/12/2026), including the equations, figure 1 (critical values), tables I–IV and the appendix.

## What it is

The original paper of the Standard Normal Homogeneity Test (SNHT), here called "the ratio test". A precipitation series is divided by a reference built from the surrounding stations. The ratios are standardised, and a likelihood-ratio test looks for one shift of the mean at an unknown date. The test gives three things: whether the series is inhomogeneous, the most probable date, and the size of the shift in per cent. It is applied to annual precipitation at 44 stations in south-western Sweden, 1912–1981, with three ways of building the reference.

## Numbers we use

- **The statistic:** equations (1)–(7), pp. 662–663. Standardise the ratios: z_i = (q_i − q̄)/s_q. For each candidate position v, T_v = v·z̄₁² + (n − v)·z̄₂², where z̄₁ and z̄₂ are the means of z before and after v. The test statistic is T₀ = max over 1 ≤ v < n of T_v. It assumes normal ratios with unit variance on both sides and a single shift in the mean.
- **The date convention:** p. 663. The v that gives T₀ is the **last** time step with the old level; the break falls between v and v + 1.
- **The size of the shift:** p. 663. q̄₂/q̄₁, the ratio of the mean ratios after and before; 1.10 means +10%.
- **Critical values:** figure 1, p. 664. They come from simulations of standardised independent normal numbers. With standardisation they are about 2% below Hawkins (1977) for n ≈ 50.

  | n | T₉₀ | T₉₅ |
  |---|---|---|
  | 25 | 6.55 | 7.75 |
  | 50 | 7.25 | 8.55 |
  | 75 | 7.65 | 8.95 |
  | 100 | 7.80 | 9.15 |
  | 150 | 8.05 | 9.35 |
  | 200 | 8.20 | 9.55 |
  | 300 | 8.50 | 9.80 |
  | 500 | 8.85 | 10.20 |
  | 1000 | 9.10 | 10.50 |

  The author prefers the 90% level, so that real breaks are not missed (p. 663). Wang et al. 2007 (table 1) give 9.166 (N = 100) and 9.518 (N = 150) at 5%, slightly higher than the values read here from figure 1.
- **Dates bunch at the ends:** p. 663, citing Hawkins (1977). Under the null hypothesis the most probable break falls near the start or the end of the series. The suggested remedies are a statistic that damps the ends or simply dropping the ends. This is the flaw that the penalised maximal t test of Wang et al. 2007 corrects.
- **Only one break:** p. 671. Several peaks of T_v above the critical level hint at several breaks, but the mathematics holds for one. Trends and dips are not handled.
- **Monthly data:** p. 672. All months joined in one series of 12n values. The results agree with the annual test, with somewhat more significant breaks. Very dry months give unstable ratios and can create false breaks: the author suggests dropping such a month or merging it with the next.
- **The reference reduces noise:** pp. 666–671. The mean coefficient of variation drops from 14.72% (raw annual totals) to 7.28%, 7.08% and 6.86% with the three references. The best reference uses all homogeneous stations, each normalised by its own mean and weighted by ρ² with ρ = e^(−d·l), d = 0.005 km⁻¹. Significant breaks in this network range from 5 to 25%.
- **Use with station history:** abstract and summary. The test should be read together with records of changes in instruments and sites.

## Relevance to DECADE

H9 (#103), "Breaks with no date, radar by radar".

- **Our series has the same shape.** It is a ratio of a candidate (echo frequency near the radar) to a reference (60–100 km), taken as a log ratio, which also makes it closer to normal. SNHT applies as written: standardise, compute T_v, take the maximum.
- **The date convention matters for the boundaries.** The month that gives T₀ is the last month of the old period. A break found at v = 11/2015 means period B starts in 12/2015.
- **Critical values from the paper are a check, not the values to use.** They assume independent data. The ticket calibrates them by Monte Carlo on AR(1) series. Without autocorrelation, our Monte Carlo should reproduce figure 1 (for example T₉₅ ≈ 9.15–9.35 for n = 100–150). That is a useful unit test.
- **Breaks near the ends.** Period C ends in 6/2024, and the first months of 2013 start the series. Dates found in the first or last months need care. The PMT of Wang et al. 2007 is the published correction.
- **Months with few echoes.** Like dry months in the paper, months with few echoes give noisy ratios. The ticket's filter (radar listed on at least 80% of the days) handles missing data, not low counts. A minimum echo count could also be needed: this is an observation, not a decision.

## Limits

- Annual gauge data, 1912–1981; the monthly test is only described in words, without numbers.
- Critical values read from a figure (printed table inside it). They assume independent, normal data with equal variance.
- One break per series; the search for several breaks and for trends is left to the analyst.
