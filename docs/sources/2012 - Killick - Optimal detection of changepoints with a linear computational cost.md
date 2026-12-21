# Optimal detection of changepoints with a linear computational cost

- **Authors, year, venue:** R. Killick, P. Fearnhead and I. A. Eckley, 2012. *Journal of the American Statistical Association* 107(500), 1590–1598.
- **Link:** [10.1080/01621459.2012.737745](https://doi.org/10.1080/01621459.2012.737745); accepted version [arXiv:1101.1438](https://arxiv.org/abs/1101.1438) (v3, 9/10/2012).
- **Access:** journal version paywalled; the arXiv version is free (arXiv licence). Read from arXiv.
- **Read:** full text of the arXiv version (read on 1/12/2026), without the supplementary material. Equations partly lost in the text extraction; section numbers below refer to the arXiv version.

## What it is

A search algorithm for multiple change points: PELT (Pruned Exact Linear Time). It finds the exact minimum of a segment cost (for example twice the negative log-likelihood) plus a penalty for each change point, like optimal partitioning (dynamic programming), but drops candidate positions that can never be optimal, so its cost grows linearly with the series length when the number of change points grows with it. Simulations on changes in variance and in autoregressive models; examples on wave heights and on the Dow Jones (supplement). It is the method of the R package `changepoint`.

## Numbers we use

- **The criterion:** section 2, equation (1). Minimise the sum of the segment costs plus a penalty f(m) for m change points; the usual choice is linear, β·m, with β = 2p (AIC) or p·log n (SIC/BIC), p being the parameters added by each change point. PELT is built for the linear penalty; section 3.2 gives an iteration for concave penalties.
- **Exact against approximate search:** sections 2.1 and 4.1. Binary segmentation (one change point at a time, then each half again) is quicker, O(n log n), but not guaranteed to find the minimum; in the simulations PELT finds lower costs and more true change points for the same false ones (figures 2 and 3). The gap is small with few change points (supplement, as stated in section 4.1).
- **Minimum segment length:** section 2. The algorithms allow a minimum length; it is set by the user (two observations for a change in variance, 30 or 50 between change points in the simulations, section 4.1 and 4.3).
- **Cost when changes are few:** section 4.1. With a fixed number of change points the cost of PELT is no longer linear, but it is still below optimal partitioning, O(n²).
- **Autocorrelation:** section 4.3. Change points in autoregressive data are handled by changing the cost (minimum description length of AR models up to a chosen order), not by the search; with that cost PELT is no longer exact.

## Relevance to DECADE

H9 (#103), "Breaks with no date, radar by radar".

- **If more than one break per radar is allowed**, PELT is the exact way to search all segmentations of a series and the reference named in the ticket for multiple change points. With our series (about 140 months per radar) speed does not matter: optimal partitioning or even a full search would also run in seconds, so the choice is about the criterion, not the algorithm.
- **The penalty is the open number.** PELT does not say how strict to be: the false-alarm rate depends on β, AIC or BIC or another. For our purpose (a test with a declared false-alarm rate, WMO 2020) β would have to be calibrated by Monte Carlo on AR(1) series without breaks, as the ticket asks for the single-break test.
- **Autocorrelation is not in the default cost.** With the Gaussian cost on means, positive autocorrelation of monthly values would give extra breaks; the AR cost of section 4.3 or a calibration of β on AR(1) series are the two ways out.

## Limits

- A search algorithm, not a test: no critical values, no p-values, no false-alarm rate for a given penalty.
- Simulations are on changes in variance and in AR structure, on long series (hundreds to tens of thousands of points); none on a change in mean in short monthly climate series.
- Supplementary material (change in mean, comparison with PDPA) not read.
