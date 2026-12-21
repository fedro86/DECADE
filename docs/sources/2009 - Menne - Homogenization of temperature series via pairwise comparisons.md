# Homogenization of temperature series via pairwise comparisons

- **Authors, year, venue:** M. J. Menne and C. N. Williams Jr., 2009. *Journal of Climate* 22, 1700–1717.
- **Link:** [10.1175/2008JCLI2263.1](https://doi.org/10.1175/2008JCLI2263.1)
- **Access:** free copy of the published PDF on the [NCEI server](https://ncei.noaa.gov/pub/data/ushcn/papers/menne-williams2009.pdf) (the authors are NOAA staff).
- **Read:** full text, 18 pages (read on 3/12/2026). Figure 2 (spread of SNHT dates) was read from its caption and the text; its values are not printed.

## What it is

The pairwise homogenisation algorithm of NOAA (used for the U.S. Historical Climatology Network). Each station is compared with each of its neighbours through a difference series, and SNHT looks for breaks in every difference series. A break in a difference series can come from either station, so the algorithm then decides which station caused it ("attribution"), groups the dates that belong to the same break, and gives the group one date. Tested on simulated monthly series and applied to U.S. monthly temperatures.

## Numbers and rules we use

- **Breaks in each pair:** section 3b. SNHT at 5%, with recursive splitting and merging (semi-hierarchical binary segmentation) for several breaks.
- **Which series caused a break (attribution):** section 3d. Every date found in a difference series is first counted for both stations of the pair. The station and date with the highest count is declared the culprit; the count on that date is then removed from its neighbours, and the step repeats until no station has a count above one on any date. A break of one station thus shows up in many of its pairs, and is assigned to the station that is common to them.
- **The date of a break is uncertain, and more so for small breaks:** section 3e, figure 2. On 10,000 simulated series of n = 100 with one step at position 50, the SNHT date spreads around the true date, less as the step grows (steps from 0.2 to 4.0 standard deviations). The authors use these simulations to set confidence limits on a date as a function of the step size.
- **From a cluster of dates to one date:** section 3e. A first estimate of the step size gives the confidence limits of each date. The dates that fall within overlapping limits are merged into one date: the date of a known event within the limits if there is one, otherwise the most common date within the limits.
- **A date counts as correct within ±2 time steps** in the skill score of section 4b (the CRC statistic of Reeves et al. 2007).
- **Neighbours:** about seven neighbours at every time give a hit rate equal to or above that of a single reference series (section 4b, figure 8). Two difference series with the same target are correlated at about 0.5, so the tests on them are not independent (section 4b).
- **Skill on simulations:** hit rate about 67% and false-alarm rate 6.8% with steps only, 19.7% with steps and trends (table 2). Breaks above 0.5 standard deviation are readily detected.
- **Network-wide changes:** section 6. A change made at nearly the same time at many stations shows up as many stations implicated around the same date. A change made on exactly the same date everywhere cannot be seen by relative tests.

## Relevance to DECADE

H9 (#103), "From breaks per radar to common boundaries". The review of 3/12/2026 chose event coincidence analysis (Donges et al. 2016) to test whether the dates cluster, and asked to state, before running it, the step that gives the boundary dates and their interval. This paper is the published form of that step.

- **Dates to boundary:** section 3e merges the dates found in several difference series of **one target station** into one date at that station. Applying it to the breaks of **different radars**, as H9 does, is our extension, not the paper's use (review of #107, 16/12/2026). The rule then reads: each date gets confidence limits from simulations with the same detector (our AR(1) Monte Carlo can give the spread of the SNHT date for a step of the observed size and noise); dates with overlapping limits form one cluster; the cluster gets one date, the documented one if any (12/2015, Saltikoff et al. 2019), otherwise the most common date. The interval of the boundary would follow from the limits of the dates in the cluster. This is an observation, not a decision.
- **The spread depends on the step size.** Large steps (such as the falls of ×0.6 or more seen in the radar series) should be dated within a few months; small ones much less precisely. A fixed window for all breaks would be too narrow for small breaks and too wide for large ones.
- **Neighbouring radars (point 2 of the review).** The attribution of section 3d answers the same problem as the far ring that mixes a radar with its neighbours: a break of one radar appearing in a neighbour's series. Counting implicated radars by date, and removing the count of the culprit from its neighbours, is a published way to assign such a break to one radar. The correlation of about 0.5 between pairs that share a series is a reminder that coincidences between neighbours are not independent.
- **A change at the same date everywhere.** If the OPERA central processing changed all radars on the same day, the near/far ratio of each radar sees it only if the change acts differently near and far from the radar.

## Limits

- Monthly temperature, differences between stations; our series is a ratio within one radar's coverage, not a station pair.
- The confidence limits of section 3e come from simulations whose values are shown only as a histogram; we would need our own simulations.
- The merging of dates is described in words, without the exact rule for overlapping limits.
