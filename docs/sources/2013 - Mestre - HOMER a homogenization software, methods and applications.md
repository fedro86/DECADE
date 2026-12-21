# HOMER: a homogenization software – methods and applications

- **Authors, year, venue:** O. Mestre, P. Domonkos, F. Picard, I. Auer, S. Robin, E. Lebarbier, R. Böhm, E. Aguilar, J. Guijarro, G. Vertachnik, M. Klancar, B. Dubuisson and P. Stepanek, 2013. *Időjárás* (Quarterly Journal of the Hungarian Meteorological Service) 117(1), 47–67.
- **Link:** [AEMET repository, handle 20.500.11765/1494](https://repositorio.aemet.es/handle/20.500.11765/1494)
- **Access:** open, CC BY-NC-ND (AEMET repository).
- **Read:** full text (read on 1/12/2026). The equations did not survive the text extraction; their meaning is taken from the surrounding text.

## What it is

The software that came out of the European COST Action ES0601 (HOME, 2007–2011) for homogenising monthly and annual temperature and precipitation series. It combines PRODIGE (pairwise detection), ACMANT (detection on annual means and seasonal range, monthly dating), CLIMATOL (quality control) and the joint-segmentation method cghseg, which looks for breaks in all the series of a network at once. Applied to 13 temperature series around Vienna.

## Numbers we use

- **One series, unknown number of breaks:** section 2.1 (pp. 49–51). The difference series is modelled as Gaussian with constant variance and a mean that changes from one sub-period to the next. For each number of breaks k, dynamic programming finds the positions that minimise the residual sum of squares, with a cost linear in k and quadratic in the length n (p. 50).
- **How many breaks: modified BIC:** section 2.1.3 (p. 51). The number of breaks is the k that minimises the modified BIC of Zhang and Siegmund (2007), which needs no user-chosen penalty and penalises breaks close to each other more. Simulations "not shown" find it slightly less powerful than the Caussinus–Lyazrhi criterion of PRODIGE but less sensitive to small autocorrelation left in the series (p. 51).
- **Noise and power:** p. 52. The standard deviation of the residuals around the fitted steps is reported for each series, because detection power depends on the ratio of the step to this noise.
- **Network model (ANOVA):** section 2.2.1 (pp. 52–53). Each observation is a common climate effect at that time, plus a station effect that is constant between two breaks of that station, plus white noise. Assumptions: independent errors given the climate signal, similar local variability across stations; both "approximately true" within one climatic region (p. 54). It also fills missing values without bias (p. 55).
- **Joint detection:** section 2.2.2 (p. 54). The same model is used to search breaks in all series together (Picard et al. 2011): a two-stage dynamic programming that first segments each series and then shares the number of breaks among series, with a multivariate modified BIC, alternated with the estimate of the climate effect.
- **Joint detection is not trusted alone:** sections 2.5 and 3.1 (pp. 58, 60). Its power is "sometimes lower than expected"; in the Vienna example it found a break in 1985–1987 that no pairwise comparison supported, missed an obvious one in 1979, and both were fixed by hand. HOMER is semi-automatic and the authors say it must not be run as an automatic method (p. 66).
- **Monthly dating:** section 2.4.2 (p. 57). Breaks are searched on annual values; their month is then refined on the deseasonalised monthly series within ±2 years of the annual date (±12 months in ACMANT), or fixed by metadata.

## Relevance to DECADE

H9 (#103), step "from breaks per radar to common boundaries".

- **Joint segmentation is one of the two options named in the ticket.** Here it is the two-factor model: our relative series (log of near/far echo frequency per radar) would be the "stations", and a common break date across many radars is what the joint search can find. Unlike HOMER, our series are already relative to the same radar, so the common climate term may be weak; whether to keep it is a choice for after the reading.
- **Number of breaks without a tuning parameter:** the modified BIC is a candidate criterion if the procedure allows more than one break per radar.
- **Caution on automatic use:** the paper documents false and missed breaks of the joint method on a real network, so its result needs a check against per-radar tests, as HOMER does with pairwise comparisons.
- **Monthly data:** HOMER detects on annual values and dates the month afterwards; our periods A and B are 32 and 28 months, too short for annual values, so we test the monthly series directly (as in the ticket), and the autocorrelation must be handled another way (AR(1) Monte Carlo).

## Limits

- No false-alarm rate or detection power is given for the modified BIC or for the joint detection; the comparison with other criteria is "not shown".
- Written for station networks over decades (Vienna, 13 series); our radar series are 4–12 years.
- Equations not readable in the extracted text; the formula of the modified BIC must be taken from Zhang and Siegmund (2007) or from the cghseg documentation if we use it.
