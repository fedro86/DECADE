# Application of homogenization methods for Ireland's monthly precipitation records: Comparison of break detection results

- **Authors, year, venue:** J. Coll, P. Domonkos, J. Guijarro, M. Curley, E. Rustemeier, E. Aguilar, S. Walsh and J. Sweeney, 2020. *International Journal of Climatology* 40(14), 6169–6188.
- **Link:** [10.1002/joc.6575](https://doi.org/10.1002/joc.6575); [PMC7687140](https://pmc.ncbi.nlm.nih.gov/articles/PMC7687140/).
- **Access:** open access, CC BY 4.0. The PDF is blocked for automatic download on Wiley and PMC; read from the full-text XML of Europe PMC.
- **Read:** full text (read on 2/12/2026), sections 1–5 and table 1. Figures known only from their captions and the text; references not read.

## What it is

A comparison of break detection by four relative homogenisation methods (HOMER, ACMANT, CLIMATOL, AHOPS) on 299 monthly precipitation series of Ireland and Northern Ireland, 1941–2010, with 31 to 70 years of contiguous data each. Station histories (metadata) are available for about two thirds of the stations and are used as a fifth "method". A second run with ACMANT and CLIMATOL uses all 910 series of the island as references, to see how stable the breaks are when the reference network changes. The true breaks are not known, so the paper compares methods with each other and with the metadata, not with a truth.

## Numbers we use

- **SNHT in CLIMATOL:** sections 2.4 and 2.4.4. CLIMATOL compares each series with a reference built from the nearest stations (ratios, in this study), applies SNHT (cited as Alexandersson and Moberg 1997) to the anomalies, splits the series at the break found and searches each part again, until no SNHT value exceeds a set threshold. This binary search is "often considered theoretically inferior" to multiple-break methods, but tests show CLIMATOL competitive in the accuracy of the homogenised series. The formulas and the threshold of SNHT are not given.
- **Number of breaks depends on the method:** section 3.1.1, figure 2. Series found homogeneous: HOMER 85%, CLIMATOL 60%, AHOPS 31%, ACMANT 22%. Breaks found: HOMER 60, CLIMATOL 172, AHOPS 483, ACMANT 499. HOMER was run interactively and 32 candidate breaks were removed by the operator after checking metadata and reference series.
- **Concordant breaks:** section 3.1.1, table 1. 116 cases with a break found by at least three methods (metadata counted as one) within 24 months. 98 of them have a station history, and 69 of those (70%) match a recorded event (gauge replaced, station moved, new observer).
- **Stability when the reference network changes:** section 3.2. With 910 instead of 299 series, the number of breaks changes for 21% of the series with CLIMATOL and 59% with ACMANT. Of the 83 concordant breaks found by both ACMANT and CLIMATOL, 87% (CLIMATOL) and 86% (ACMANT) stay at the same position or within the same 24-month window. Of the 73 ACMANT breaks of at least 15%, 57 (78%) stay.
- **Break sizes:** section 3.1.2, figure 5. The most frequent ACMANT break size is 6–9%; the share of ACMANT breaks also found by CLIMATOL grows with break size.
- **Penalised criterion for the number of breaks:** section 4, equation (2). HOMER, ACMANT and AHOPS choose the number of breaks K with the Caussinus–Lyazrhi criterion: the log of the share of variance left inside the segments plus a penalty of 2K/(n−1)·ln n. For small breaks the score for K = 0 and for K > 0 can be close, so a small change in the references changes the result.
- **Autocorrelation:** sections 2.3 and 4. HOMER, AHOPS and CLIMATOL assume white noise. A Europe-wide study (Rustemeier et al. 2017) found low, non-significant lag-1 autocorrelation in monthly precipitation once the annual cycle is removed. The authors note that the empirical autocorrelation of the relative series can differ a lot from that of the noise, a weakness of methods that estimate it from the data (citing Wang 2008).
- **Recommendation:** section 5. CLIMATOL's break frequency "seem[s] to be the closest to the reality" of the four. The authors recommend its detections when the aim includes analysing station histories.

## Relevance to DECADE

H9 (#103), "Breaks with no date, radar by radar".

- **SNHT with a binary search is a published, current choice for dating breaks.** It is the detection of CLIMATOL, which the authors recommend when the breaks must be explained, not only corrected. Our aim is similar: dating the period boundaries of each radar.
- **The count depends on the method and its settings.** An eightfold spread on the same data supports the ticket's plan: declare the procedure before the result and measure its false-alarm rate on synthetic series.
- **Large breaks are stable.** 78–87% of the large or concordant breaks keep their position when the references change. The falls we look for are strong (×0.6 or more in the echo frequency), well above the 6–9% typical here, so their dates should be robust.
- **A window for "the same break".** The paper calls breaks concordant within 24 months; Wang 2008 uses ±18 months. Either can serve as a tolerance when the dates of different radars are compared.
- **Autocorrelation is an open point, not a settled one.** The paper argues that lag-1 autocorrelation estimated from the series may not be the right one, while the ticket plans AR(1) critical values with each series' lag-1 correlation. Worth stating in `docs/method.md` that the lag-1 correlation is estimated after removing the calendar-month means, as the paper does for precipitation.

## Limits

- Rain-gauge networks with neighbour stations as references; our series compares the near and far ranges of the same radar. The statistics carry over, the reference construction does not.
- No truth: the comparison is between methods and with metadata, not a measured false-alarm rate or detection probability.
- SNHT is described, but no formula or critical value is given.
- PDF to download by hand (blocked for automatic download); the summary rests on the Europe PMC full text.
