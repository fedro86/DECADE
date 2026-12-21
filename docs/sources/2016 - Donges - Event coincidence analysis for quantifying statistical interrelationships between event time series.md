# Event coincidence analysis for quantifying statistical interrelationships between event time series

- **Authors, year, venue:** J. F. Donges, C.-F. Schleussner, J. F. Siegmund and R. V. Donner, 2016. *European Physical Journal Special Topics* 225, 471–487.
- **Link:** [10.1140/epjst/e2015-50233-y](https://doi.org/10.1140/epjst/e2015-50233-y)
- **Access:** free accepted version on [arXiv:1508.03534](https://arxiv.org/abs/1508.03534) (v2, 6/4/2016).
- **Read:** full text of the arXiv version, 18 pages (read on 3/12/2026). The figures were read from their captions; the equations from the text, whose symbols are partly lost in the PDF layout.

## What it is

A method to test whether events in two series of dates happen close together more often than chance would give. The events are dates only, without sizes. A coincidence is an event of one series that falls within a tolerance window ΔT of an event of the other series. The coincidence rate is the fraction of events that have such a partner. The significance comes from a null model: the same number of events, placed at random. The method is built for series with few events. The paper applies it to floods and epidemic outbreaks, country by country, 1950–2009, at monthly resolution.

## Numbers and rules we use

- **Coincidence rate:** equations (3)–(4), section 2.1. For each event of series A, check whether at least one event of series B lies within the window; several partners count once. The rate is the number of A-events with a partner divided by the number of A-events. The paper defines a one-sided window (B before A) with an optional lag τ.
- **Symmetric window for uncertain dates:** section 2, p. 4. When dates are uncertain, the window can be centred on the event, |t_A − t_B| ≤ ΔT, without a direction. The authors suggest it for poorly dated series (palaeoclimate, archaeology).
- **Aggregated rate over many pairs:** equations (5)–(6), section 2.2. Coincidences are counted within each pair of series and summed over all pairs, then divided by the total number of events. It is meant for data split by region, and for pairs with too few events to test alone.
- **Analytical null (Poisson):** equations (8)–(16), section 2.3.1. With events placed uniformly and independently in a span T, one B-event falls in the window with probability p = ΔT/(T − τ). On a discrete time axis with ΔT = 0, p = 1/(T − τ), with T and τ in time steps. The number of coincidences is then binomial, and the p-value is its upper tail. This holds only with many events and with events spaced much more widely than the window (ΔT ≪ T/N, conditions (7), (10), (17)). Otherwise the analytical formula overestimates the expected rate and its spread (figure 2), and a Monte Carlo test is needed.
- **Monte Carlo null used in practice:** section 3. For each country, 1,000 surrogate pairs keep the observed number of events of each type, with dates drawn uniformly and independently over the whole period. The observed rate is compared with the 95% and 99% quantiles of the surrogates. Window widths from 0 to 24 months are tried.
- **Other nulls:** sections 2.3.2–2.3.3. Dates drawn with a prescribed distribution of waiting times, which needs many events. Or, when events come from thresholding a time series, the same rule applied to surrogate time series with the same autocorrelation (iAAFT), so that the null keeps the clustering caused by the series itself.
- **Several windows:** section 3. Testing many windows is a multiple test. The authors do not use a Bonferroni correction; they check by Monte Carlo the chance of as many false rejections as they observe (below 0.001 for 4 rejections at 99%).
- **Software:** the R package CoinCalc (Siegmund et al., arXiv:1603.05038).

## Relevance to DECADE

H9 (#103), "From breaks per radar to common boundaries". The ticket leaves the choice between a permutation test on the dates and a joint segmentation of all series.

- **Our question fits this method.** After the search radar by radar, each radar has a short list of break dates. The question is whether these dates fall close together across radars more often than chance. That is a coincidence of events between series, with dates only.
- **The window is the interval of the boundary.** A symmetric window suits us: break dates are uncertain by some months, and no radar is the cause of another. The chosen ΔT is also the width of the interval reported around each common boundary. Coll et al. 2020 counted breaks within 24 months as the same break across methods; that is a precedent for the size of the window, not a value for us.
- **Our network has many series of one type.** The paper treats pairs of series of two different types. For N radars, the aggregated rate over all pairs of radars is the direct reading of section 2.2. This extension is ours, not the paper's.
- **The null should keep how our detector places dates.** The paper's null is uniform dates. Our dates do not come uniformly: SNHT puts false breaks near the ends of the series (Alexandersson 1986; Wang et al. 2007, figure 3). Section 2.3.3 gives the principle for this case: build the surrogates by applying the same procedure to surrogate series. For us that would mean AR(1) series with each radar's lag-1 correlation and no break, run through the same detector, as the ticket already plans for the critical values. This is an observation, not a decision.
- **Permutation inside each radar is the same idea.** Keeping each radar's number of breaks and drawing their dates at random is the Monte Carlo test of section 3. Shuffling the dates between radars would keep the overall date distribution instead.
- **The analytical formula is not enough here.** With about 140 months and one to three breaks per radar, condition (7) (many events) fails, so the p-value must come from Monte Carlo, as the authors do.

## Limits

- Pairs of series of two different types; the case of many series of the same type, and the search for the common dates themselves, are not treated.
- The tested null is mostly the Poisson one; nulls with structure are described but not applied.
- The application (floods and epidemics) is illustrative and unrelated to homogenisation; its numbers are not used.
- It says whether dates cluster, not where the common boundary is. The boundary dates and their interval need a separate step (for example the window around the dates that coincide).
