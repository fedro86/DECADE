# Sources

Literature behind the choices of the project: one summary per article, report
or dataset paper.

- **Every method choice that rests on a number** (a threshold, a parameter, a
  classification rule) starts with a literature search. `docs/method.md` cites
  the summaries here, so that no number in the method is unexplained.
- **File names:** `YEAR - AUTHOR - TITLE`, with the surname of the first author
  and the title as published, without characters that Windows does not accept
  in file names (`: / \ ? * " < > |`). Example:
  `2013 - Goudenhoofdt - Statistical characteristics of convective storms in Belgium derived from volumetric weather radar observations.md`.
- **The articles are not shared.** Put the PDF next to its summary with the
  same name; git ignores every file in this folder except the `.md` files, so
  each person keeps their own copy.
- **Paywalled articles:** if an article cannot be downloaded automatically,
  download it yourself into this folder under any name; the summary step
  renames it.
- **The summaries are shared.** Write them in your own words, with at most a
  few short quotes, and say whether the full text or only the abstract was read.

## Template

```markdown
# <Title>

- **Authors, year, venue:** <…>
- **Link:** <DOI or URL>
- **Access:** open / paywalled; licence if stated
- **Read:** full text / abstract only (and where the rest comes from)

## What it is

Two or three sentences: data, region, period, method.

## Numbers we use

- <value>: <what it means, where in the paper (section, table, page)>

## Relevance to DECADE

Which ticket or decision it informs, and how.

## Limits

What does not transfer to our data (region, product, resolution, period).
```

## Index

Every person keeps their own PDFs, so the list says where each one comes from.
**Open** articles can be downloaded directly; **to download** ones are
paywalled or blocked for automatic download: get them through your institution
and put them in this folder with the name of their summary.

| summary | topic | DOI or link | PDF |
|---|---|---|---|
| 1986 - Alexandersson | period boundaries (H9): SNHT, the original single-break test on standardised ratios to a reference; statistic, date convention, critical values for n up to 1000 | [10.1002/joc.3370060607](https://doi.org/10.1002/joc.3370060607) | paywalled (Wiley), downloaded by hand; summary from the full text |
| 1993 - Rosenfeld | level correction: probability matching of radar reflectivity to gauge rain, wet fraction matched first | [10.1175/1520-0450(1993)032<0050:GPMRBR>2.0.CO;2](https://doi.org/10.1175/1520-0450(1993)032%3C0050:GPMRBR%3E2.0.CO;2) | to download (AMS, blocked for automatic download); summary from the full text (scanned) |
| 1995 - Steiner | convective / stratiform classification | [10.1175/1520-0450(1995)034<1978:CCOTDS>2.0.CO;2](https://doi.org/10.1175/1520-0450(1995)034%3C1978:CCOTDS%3E2.0.CO;2) | to download (paywall); summary from the full text (sections 1, 4–6) |
| 1999 - Seo | level correction: minimum number of gauge–radar pairs (about 20) for a mean field bias, chosen by validation, with a longer-period fallback (NWS) | [10.1016/S0022-1694(99)00106-7](https://doi.org/10.1016/S0022-1694(99)00106-7) | paywalled; summary from the full text |
| 2002 - Gabella | cleaning: original of the Gabella texture filter | [ERAD 2002, 305–311](https://web.archive.org/web/20170809110607/https://www.copernicus.org/erad/online/erad-305.pdf) | free copy via the Internet Archive (the ERAD address is dead); summary from the full text |
| 2002 - Peura | cleaning: image-processing detectors (speckle, emitters, sun, ships, birds) | [ERAD 2002, 312–317](https://web.archive.org/web/2023/https://www.copernicus.org/erad/online/erad-312.pdf) | free copy via the Internet Archive (the ERAD address is dead); summary from the full text |
| 2005 - Charba | cleaning: discard of reflectivity ≥ 75 dBZ without lightning (NOAA LAMP) | [NOAA VLab](https://vlab.noaa.gov/documents/6609493/36173392/LAMP_radqc_paper_AMS2005_final.pdf) | free copy, no licence stated; summary from the full text |
| 2006 - Bøvith | cleaning: clutter on a radar composite with the NWC SAF precipitating-clouds product (DMI) | [author copy, DTU](https://www2.imm.dtu.dk/pubdb/edoc/imm4661.pdf) | free copy, no licence stated; summary from the full text |
| 2007 - Wang | period boundaries (H9): penalised maximal t test (PMT), one break at an unknown date with an even false-alarm rate; SNHT shown to be the maximal t test | [10.1175/JAM2504.1](https://doi.org/10.1175/JAM2504.1) | to download (AMS, blocked for automatic download); summary from the full text |
| 2008 - JCGM | uncertainty budget of the level correction: Type B terms, combination of uncorrelated and correlated inputs, correction of known systematic effects (GUM) | [JCGM 100:2008](https://www.bipm.org/documents/20126/2071204/JCGM_100_2008_E.pdf) | free from the BIPM, reproduction with acknowledgement; summary from sections 3.2–3.3, 4.3, 5.1–5.2, 6.3 |
| 2008 - Silberstein | calibration: stable ground-clutter targets to monitor radar calibration (relative calibration adjustment) | [10.1175/2008JTECHA1063.1](https://doi.org/10.1175/2008JTECHA1063.1) | submitted manuscript on [NASA NTRS](https://ntrs.nasa.gov/citations/20080045517), public use permitted (the AMS site blocks automatic download); summary from the manuscript, one page missing |
| 2008 - Villarini | level correction: how many points an areal mean needs (variance reduction factor; gauges for 20% accuracy from 15 min to daily) | [10.1029/2007JD009214](https://doi.org/10.1029/2007JD009214) | free access (AGU); summary from the full text |
| 2008 - Wang | period boundaries (H9): PMT and PMF with AR(1) critical values, stepwise search for several breaks, documented and undocumented breaks (RHtests) | [10.1175/2008JAMC1741.1](https://doi.org/10.1175/2008JAMC1741.1) | to download (AMS, blocked for automatic download); summary from the full text, appendix skimmed |
| 2009 - Goudenhoofdt | level correction: radar–gauge merging in Belgium (mean-field bias to kriging with external drift) | [10.5194/hess-13-195-2009](https://doi.org/10.5194/hess-13-195-2009) | open (CC BY 3.0); summary from the full text |
| 2009 - Menne | period boundaries (H9): pairwise homogenisation (NOAA), attribution of a break to the series that causes it, merging of SNHT dates within confidence limits that depend on the step size | [10.1175/2008JCLI2263.1](https://doi.org/10.1175/2008JCLI2263.1) | free copy on the [NCEI server](https://ncei.noaa.gov/pub/data/ushcn/papers/menne-williams2009.pdf); summary from the full text |
| 2010 - Lanza | which bridge drifts: tipping-bucket losses at high rain intensity, WMO field intercomparison of rain intensity gauges | [10.5194/adgeo-25-37-2010](https://doi.org/10.5194/adgeo-25-37-2010) | open, CC BY 3.0; summary from the full text |
| 2011 - Blair | cleaning: physical maximum of reflectivity in giant hail | [EJSSM 6(7)](https://ejssm.org/archives/wp-content/uploads/2021/09/vol6-7.pdf) | open e-journal; summary from the full text |
| 2012 - Gudmundsson | level correction: quantile mapping methods compared, dry days, extrapolation | [10.5194/hess-16-3383-2012](https://doi.org/10.5194/hess-16-3383-2012) | open (CC BY 3.0); summary from the full text |
| 2012 - Killick | period boundaries (H9): PELT, exact search for multiple change points with a penalty per change point | [10.1080/01621459.2012.737745](https://doi.org/10.1080/01621459.2012.737745) | free accepted version on [arXiv:1101.1438](https://arxiv.org/abs/1101.1438); summary from the full text, supplement not read |
| 2012 - Themeßl | level correction: empirical quantile mapping with frequency adaptation, 31-day windows, new extremes | [10.1007/s10584-011-0224-4](https://doi.org/10.1007/s10584-011-0224-4) | free PDF on SpringerLink (no open licence); summary from the full text |
| 2012 - Venema | bridge homogeneity: benchmark of homogenisation methods for monthly series, relative series, size of real breaks | [10.5194/cp-8-89-2012](https://doi.org/10.5194/cp-8-89-2012) | open (CC BY 3.0); summary from the full text |
| 2012 - Wagner | cleaning: fixed clutter and spokes from long-term frequency maps | [10.5194/hess-16-4101-2012](https://doi.org/10.5194/hess-16-4101-2012) | open, CC BY 3.0; summary from the full text |
| 2013 - Goudenhoofdt | convective / stratiform classification | [10.1175/JAMC-D-12-079.1](https://doi.org/10.1175/JAMC-D-12-079.1) | to download (paywall); summary from the full text (sections 1–3, 4c) |
| 2013 - Heistermann | cleaning: wradlib, software of the Gabella and `histo_cut` filters | [10.5194/hess-17-863-2013](https://doi.org/10.5194/hess-17-863-2013) | open, CC BY 3.0; summary from the full text and the wradlib documentation (9/11/2026) |
| 2013 - Maraun | level correction: quantile mapping across a scale gap inflates extremes and changes trends; correct the level or add a stochastic step | [10.1175/JCLI-D-12-00821.1](https://doi.org/10.1175/JCLI-D-12-00821.1) | free PDF on [GEOMAR OceanRep](https://oceanrep.geomar.de/id/eprint/21175) (no open licence); summary from the full text |
| 2013 - Mestre | period boundaries (H9): HOMER, joint segmentation of a network with a two-factor model, modified BIC for the number of breaks | [AEMET repository](https://repositorio.aemet.es/handle/20.500.11765/1494) | open (CC BY-NC-ND); summary from the full text |
| 2013 - Scovell | cleaning: quality control of the OPERA data centre (ODYSSEY) | [AMS poster](https://ams.confex.com/ams/34Radar/webprogram/Manuscript/Paper155995/OPERA_QC_v1.pdf) | free copy, no licence stated; summary from the full text |
| 2014 - Delobbe | sea clutter at Jabbeke, polarimetric filtering at RMI (ERAD 2014 poster) | [RMI](https://meteo.be/uploads/media/60ddc37432cab/poster-delo-goud-erad-2014.pdf) | free copy, no licence stated; summary from the poster and the short abstract |
| 2014 - Ośródka | cleaning: RADVOL-QC algorithms of 2014 (spikes, speckle, beam blockage, quality index) | [10.1002/met.1323](https://doi.org/10.1002/met.1323) | to download (paywall); summary from the full text |
| 2015 - Wolff | calibration: relative calibration adjustment generalised from KPOL to the NPOL S-band radar (Iowa, intense anomalous propagation) | [10.1175/JTECH-D-13-00185.1](https://doi.org/10.1175/JTECH-D-13-00185.1) | to download (blocked for automatic download); summary from the full text |
| 2016 - Donges | period boundaries (H9): event coincidence analysis, whether dates of events in different series fall within a window more often than chance; Monte Carlo null with random dates | [10.1140/epjst/e2015-50233-y](https://doi.org/10.1140/epjst/e2015-50233-y) | free accepted version on [arXiv:1508.03534](https://arxiv.org/abs/1508.03534); summary from the full text |
| 2016 - Foresti | nowcasting verification in the Benelux | [10.5194/hess-20-505-2016](https://doi.org/10.5194/hess-20-505-2016) | open ([PDF](https://hess.copernicus.org/articles/20/505/2016/hess-20-505-2016.pdf)); summary from the full text |
| 2016 - Leijnse | Doppler and statistical clutter removal at KNMI, sea clutter (TR-355) | [KNMI](https://cdn.knmi.nl/knmi/pdf/bibliotheek/knmipubTR/TR355.pdf) | free copy, no licence stated; summary from the full text |
| 2016 - Ribeiro | bridge homogeneity: review of homogenisation tests (t-test, Wilcoxon–Mann–Whitney, SNHT, Pettitt) | [10.1016/j.pce.2015.08.007](https://doi.org/10.1016/j.pce.2015.08.007) | paywalled; accepted manuscript open in the [NOVA University Lisbon repository](https://run.unl.pt/handle/10362/76624) (CC BY-NC-ND 4.0); summary from part of the text |
| 2016 - Saltikoff | cleaning: interference from wireless devices (RLAN) | [10.1175/BAMS-D-15-00048.1](https://doi.org/10.1175/BAMS-D-15-00048.1) | free copy in the [NOAA repository](https://repository.library.noaa.gov/view/noaa/15308); summary from the full text |
| 2016 - Soci | MESCAN, the daily precipitation analysis of CERRA-Land: gauges per point, error settings (H3b) | [10.3402/tellusa.v68.29879](https://doi.org/10.3402/tellusa.v68.29879) | open, CC BY 4.0; downloaded by hand (automatic download blocked); summary from the full text |
| 2016 - Vaccarono | calibration: clutter, Sun and self-consistency monitoring of two operational C-band radars | [10.5194/amt-9-5367-2016](https://doi.org/10.5194/amt-9-5367-2016) | open, CC BY 3.0; summary from the full text |
| 2017 - Goudenhoofdt | test events: 1 h radar extremes in Belgium, separation of events | [10.5194/hess-21-5385-2017](https://doi.org/10.5194/hess-21-5385-2017) | open, CC BY 3.0; summary from the sections read |
| 2017 - Peura | #96: ODYSSEY central QC (beam blocking, satellite filter) in 12/2015; clean-input recommendation of end 2016 | [AMS 38th Radar, paper 168](https://ams.confex.com/ams/38RADAR/webprogram/Manuscript/Paper320437/AMS_OPERA_Peura_etal_2017_extended.pdf) | free conference manuscript, no licence stated; summary from the full text |
| 2017 - Volosciuk | level correction: bias correction at the grid scale, then a separate stochastic step to the point scale | [10.5194/hess-21-1693-2017](https://doi.org/10.5194/hess-21-1693-2017) | open (CC BY 3.0); summary from the abstract, part of the introduction and part of the conclusions |
| 2018 - Haase | #96: OPERA OD12, quality of the ODYSSEY composites 2015–2017; clutter drop at the end of 2015 | [EUMETNET report](https://www.eumetnet.eu/wp-content/uploads/2019/01/Quality_of_composites_OPERA.pdf) | open; summary from the full text (appendix not in the PDF) |
| 2018 - Izmailov | T1, choosing the model: averaging the weights along a constant-rate run (SWA); BatchNorm statistics to recompute | [10.48550/arXiv.1803.05407](https://doi.org/10.48550/arXiv.1803.05407) | open (arXiv); summary from the full text |
| 2018 - Kim | level correction: complete, partial and no pooling of gauge/radar ratios (hierarchical Bayesian, South Korea) | [10.1016/j.jhydrol.2018.07.082](https://doi.org/10.1016/j.jhydrol.2018.07.082) | paywalled; summary from the full text |
| 2018 - Micikevicius | T1: mixed precision (FP16 with FP32 master weights, loss scaling) trains CNNs and GRUs to FP32 accuracy | [10.48550/arXiv.1710.03740](https://doi.org/10.48550/arXiv.1710.03740) | open (arXiv); summary from the full text |
| 2018 - Poelman | convective / stratiform classification | [EUMETNET report](https://www.eumetnet.eu/wp-content/uploads/2019/01/Daily_convective_precipitation_Maps_OPERA.pdf) | open; summary from the full text |
| 2018 - Pollock | which bridge drifts: wind-induced undercatch of rain gauges against a pit gauge, by gauge shape, height and wind speed | [10.1029/2017WR022421](https://doi.org/10.1029/2017WR022421) | open, CC BY, downloaded by hand (automatic download blocked); summary from the full text |
| 2018 - Saltikoff | #96: OPERA history; central QC from late 2015, best-data agreement of 3/2017 (11 members by 5/2018) | [ERAD 2018 abstract 025](http://web.archive.org/web/20200217011001/http://projects.knmi.nl/erad2018/ERAD2018_extended_abstract_025.pdf) | free copy via the Internet Archive (the ERAD address is dead); summary from the full text |
| 2018 - VMM | bridge homogeneity: how VMM adjusted the radar to its gauges in 2018 (amqsf, 43 gauges, every 15 min) | [Flemish Government repository](https://themis-test.vlaanderen.be/files/1c4fe652-d653-11e9-99f3-0242ac1b0003/download) | open; summary from the VMM part in full |
| 2019 - Ayzel | test events: rainymotion benchmark, the 11 events used by RainNet | [10.5194/gmd-12-1387-2019](https://doi.org/10.5194/gmd-12-1387-2019) | open, CC BY 4.0; summary from the sections read |
| 2019 - Chen | level correction: one mean field bias against local bias and a Bayesian correction (Northern California) | [10.1175/JHM-D-19-0136.1](https://doi.org/10.1175/JHM-D-19-0136.1) | NOAA repository (submitted version); summary from parts of the text |
| 2019 - Lenssen | uncertainty budget of the level correction: budget of a homogenised climate record (GISTEMP v4), independent terms added as variances | [10.1029/2018JD029522](https://doi.org/10.1029/2018JD029522) | publisher's PDF posted by Columbia University, licence not stated; summary from sections 1, 4 and 5.1.4 |
| 2019 - Park | #96: ODYSSEY rain against SYNOP gauges, warm seasons 2015–2018; level rising with the 2017–2018 input change | [10.1016/j.jhydrol.2019.03.093](https://doi.org/10.1016/j.jhydrol.2019.03.093) | journal paywalled; accepted version open on [arXiv](https://arxiv.org/abs/1904.02788); summary from the arXiv full text |
| 2019 - Saltikoff | OPERA composites: compositing rule, central quality control and its dates | [10.3390/atmos10060320](https://doi.org/10.3390/atmos10060320) | open, CC BY 4.0 (blocked on MDPI; copy from [Semantic Scholar](https://pdfs.semanticscholar.org/e1f2/9f21fbe6f3cf3a1747d2c228a0ff39876b82.pdf)); summary from the full text |
| 2020 - Ayzel | test events: RainNet, events from the held-out years | [10.5194/gmd-13-2631-2020](https://doi.org/10.5194/gmd-13-2631-2020) | open, CC BY 4.0; summary from the sections read |
| 2020 - Coll | period boundaries (H9): four relative methods on 299 monthly precipitation series; CLIMATOL detects breaks one by one with SNHT; break counts strongly method dependent, large breaks stable | [10.1002/joc.6575](https://doi.org/10.1002/joc.6575) | open (CC BY 4.0), blocked for automatic download, downloaded by hand; summary from the Europe PMC full text ([PMC7687140](https://pmc.ncbi.nlm.nih.gov/articles/PMC7687140/)) |
| 2020 - Franch | test events: extreme-event days from an official list (FBK, the IRENE group) | [10.3390/atmos11030267](https://doi.org/10.3390/atmos11030267) | open, CC BY 4.0 (copy from the University of Trento repository); summary from the sections read |
| 2020 - Hersbach | bridge homogeneity: ERA5 observing system by date (all-sky microwave imagers, US Stage IV), production streams, ERA5T | [10.1002/qj.3803](https://doi.org/10.1002/qj.3803) | open (CC BY), blocked for automatic download, downloaded by hand; summary from sections 1–3, 4.5, 5, 7, 9.2–9.3 and 10 in full, the other sections skimmed |
| 2020 - Imhoff | nowcasting verification in the Benelux | [10.1029/2019WR026723](https://doi.org/10.1029/2019WR026723) | to download (blocked for automatic download; open access, CC BY); summary from the full text (sections 1, 2.2, 3.2) |
| 2020 - RMI | bridge homogeneity: published precipitation trends at Uccle, 1981–2019 | [Klimaatrapport 2020](https://www.meteo.be/resources/misc/climate_report/KlimaatRapport-2020.pdf) | open; summary from chapter 1.1 |
| 2020 - WMO | bridge homogeneity: guidelines; t-test for a break at a known date, ratio series for precipitation | [WMO-No. 1245](https://library.wmo.int/idurl/4/57130) | free; blocked for automatic download, copy from a public mirror; summary from chapters 2, 3 and 5 |
| 2021 - Fluck | cleaning: values above 70 dBZ discarded in French and German composites | [10.5194/nhess-21-683-2021](https://doi.org/10.5194/nhess-21-683-2021) | open, CC BY 4.0; summary from the full text |
| 2021 - Imhoff | level correction: climatological day-of-year radar adjustment factors (CARROTS, Netherlands) | [10.5194/hess-25-4061-2021](https://doi.org/10.5194/hess-25-4061-2021) | open (CC BY 4.0); summary from the full text |
| 2021 - Le Moigne | CERRA-Land: system, rain-gauge sources and their number over time (H3b) | [C3S note D322_Lot1.1.1.12](https://dast.copernicus-climate.eu/documents/reanalysis-cerra/D322_Lot1.1.1.12_Documentation_CERRA-Land.pdf) | open; summary from the full text |
| 2021 - Lengfeld | test events: CatRaRE, objective catalogue of heavy-rain events (DWD) | [10.1127/metz/2021/1088](https://doi.org/10.1127/metz/2021/1088) | free download, licence not stated; summary from the full text and the DWD note on event selection |
| 2021 - Muñoz-Sabater | level correction: ERA5-Land, how its precipitation is made, accumulation convention | [10.5194/essd-13-4349-2021](https://doi.org/10.5194/essd-13-4349-2021) | open (CC BY 4.0); summary from the full text |
| 2021 - Ravuri | test events: DGMR test year and importance sampling | [10.1038/s41586-021-03854-z](https://doi.org/10.1038/s41586-021-03854-z) | open, CC BY 4.0; summary from the main text, Methods and Supplementary Information |
| 2022 - Dixon | convective / stratiform classification; bright band; test on the 2D OPERA mosaic | [10.1175/JTECH-D-22-0018.1](https://doi.org/10.1175/JTECH-D-22-0018.1) | open copy on [OSTI](https://www.osti.gov/pages/servlets/purl/1897074); summary from the full text (sections 1–3c, 3f, 4a, 5c, 6) |
| 2022 - Grosemans | bridge homogeneity: VMM radars and gauges (parliamentary answer, 2022) | [Flemish Parliament](https://docs.vlaamsparlement.be/files/pfile?id=1810499) | open; summary from the full text |
| 2022 - Hänsler | level correction: quantile mapping of radar extremes (RADKLIM) to station statistics | [10.5194/hess-26-5069-2022](https://doi.org/10.5194/hess-26-5069-2022) | open (CC BY 4.0); summary from the full text |
| 2022 - Kaddour | T1, choosing the model: the mean of the latest k checkpoints (LAWA, k up to 16) | [10.48550/arXiv.2209.14981](https://doi.org/10.48550/arXiv.2209.14981) | open (arXiv), no licence stated; summary from the full text |
| 2022 - Lavers | level correction: ERA5 daily precipitation against 5,637 gauges, wet bias, extremes, seasons | [10.1002/qj.4351](https://doi.org/10.1002/qj.4351) | open (CC BY-NC-ND 4.0), blocked for automatic download; summary from the full text |
| 2022 - Ośródka | cleaning: RADVOL-QC algorithms on single-radar volumes (spikes, clutter, non-meteorological echoes) | [10.5194/amt-15-261-2022](https://doi.org/10.5194/amt-15-261-2022) | open, CC BY 4.0; summary from the full text |
| 2022 - VMM | VMM raster service: series, units, radars of the composite | [waterinfo.be manual 02/2022](https://waterinfo.vlaanderen.be/download/9f5ee0c9-dafa-46de-958b-7cac46eb8c23?dl=0) | open; summary from the full text |
| 2023 - Monteiro | which bridge drifts: ERA5, ERA5-Land, MESCAN-SURFEX and CERRA-Land winter precipitation trends against homogenised gauges in the Alps; spurious trends of the MESCAN products | [10.5194/tc-17-3617-2023](https://doi.org/10.5194/tc-17-3617-2023) | open, CC BY 4.0; summary from the precipitation and trend sections |
| 2023 - Overeem | cleaning of the OPERA composite (EURADCLIM): Gabella, satellite mask, static clutter | [10.5194/essd-15-1441-2023](https://doi.org/10.5194/essd-15-1441-2023) | open, CC BY 4.0; summary from the full text |
| 2023 - Perschke | convective / stratiform classification | [10.5194/egusphere-2023-1907](https://doi.org/10.5194/egusphere-2023-1907) | open, CC BY 4.0; summary from the full text |
| 2023 - RMI | RADCLIM product: radars, gauges, compositing, time convention, grid | [user guide, version 2](https://opendata.meteo.be/cases/202107/radclim_userguide.pdf) | open; summary from the full text |
| 2023 - van Dorland | bridge homogeneity: observed precipitation change in the Netherlands (KNMI'23) | [KNMI report WR23-02](https://www.knmi.nl/research/publications/knmi-national-climate-scenarios-2023-for-the-netherlands) | open; summary from section 3.2.2 only |
| 2023 - von Lerber | #105: OPERA phase 5; preliminary SAL comparison of CIRRUS and ODYSSEY (CIRRUS slightly more intense) | [AMS 40th Radar, paper 426102](https://ams.confex.com/ams/40RADAR/webprogram/Paper426102.html) | free conference abstract; summary from the abstract |
| 2024 - Bouilloud | #96: NIMBUS vs ODYSSEY; ODYSSEY filters (hac, bropo, beamb, satfilter) per radar, configuration frozen 12/2022 | [OPERA note 1.0](https://www.eumetnet.eu/wp-content/uploads/2024/06/NIMBUS_composite_vs_ODYSSEY_1.0_19062024.pdf) | open; summary from the full text |
| 2024 - EUMETNET | OPERA CIRRUS product: compositing rule, time window | [product sheet 2.0](https://eumetnet.eu/wp-content/uploads/2024/06/OPERA_Max-Reflectivity_Product-Sheet_Ed-2.0.pdf) | open; summary from the full text |
| 2024 - Hägele | T1: constant learning rate with a cooldown against a cosine schedule (#112: no cooldown on A) | [10.48550/arXiv.2405.18392](https://doi.org/10.48550/arXiv.2405.18392) | open (arXiv); summary from the full text |
| 2024 - Lussana | bridge homogeneity: drift of ERA5 annual precipitation against homogenised gauge grids (Alps, Italy) | [10.1002/asl.1239](https://doi.org/10.1002/asl.1239) | open (CC BY), blocked for automatic download, copy from the [University of Milan repository](https://hdl.handle.net/2434/1048648); summary from the full text |
| 2024 - OPERA | #96, #88: release 2024b, CIRRUS 1.3.5 (Wideumont best volume 18/12/2024, satellite filter back for Finland) | [opera-releases](https://github.com/opera-radar/opera-releases/tree/main/release-notes) | public GitHub repository, no licence stated; summary from the full text |
| 2024 - Radojevic | OPERA CIRRUS and ODYSSEY: time windows, configuration | [OPERA note, ed. 2.0](https://eumetnet.eu/wp-content/uploads/2024/06/OPERA5_Report_Cirrus-vs-Odyssey_Ed-2.0.pdf) | open; summary from the full text |
| 2024 - Ridal | CERRA: system, observations over time, precipitation against gauges in France (H3b) | [10.1002/qj.4764](https://doi.org/10.1002/qj.4764) | open, CC BY-NC-ND 4.0; downloaded by hand (automatic download blocked); summary from the full text |
| 2024 - Schimanke | CERRA and CERRA-Land: known weaknesses, gauges east of 50° E, homogeneity (H3b) | [Copernicus Knowledge Base](https://confluence.ecmwf.int/x/h6QaHQ) | open web page, no PDF; summary from the full page |
| 2024 - Soci | bridge homogeneity: ERA5 observing system over time, production streams, precipitation | [10.1002/qj.4803](https://doi.org/10.1002/qj.4803) | open (CC BY), blocked for automatic download, copy from the [NOAA repository](https://repository.library.noaa.gov/view/noaa/68132); summary from the parts on observations and precipitation |
| 2024 - WMO | which bridge drifts: errors of precipitation gauges (wind, wetting, evaporation, splash) and of tipping buckets at high intensity (WMO-No. 8, Volume I, chapter 6) | [WMO e-Library](https://library.wmo.int/idurl/4/68695) | free, downloaded by hand (the library asks for a human check); summary from chapter 6 only |
| 2025 - OPERA | #88: release 2025b of 18/11/2025, CIRRUS 1.5.0 (compositing search distance, satellite filter) | [opera-releases](https://github.com/opera-radar/opera-releases/tree/main/release-notes) | public GitHub repository, no licence stated; summary from the full text |
| 2025 - Overeem | bridge homogeneity: KNMI gauge-adjusted radar product and its use of the Belgian radars (dated changes) | [10.5194/essd-17-4715-2025](https://doi.org/10.5194/essd-17-4715-2025) | open, CC BY 4.0; summary from the full text |
| 2025 - Wood | level correction and H3b: ERA5, ERA5-Land, CERRA-Land and CHELSA precipitation against gauges in Switzerland, trends | [10.5194/hess-29-4153-2025](https://doi.org/10.5194/hess-29-4153-2025) | open (CC BY 4.0); summary from the full text |
| 2026 - BALTRAD | #96: BALTRAD QC modules (ropo, hac, beamb) and their status at Odyssey | [BALTRAD cookbook](https://baltrad.github.io/cookbook/cookbook_QCOMP) | open web page, no PDF, read on 17/11/2026; summary from the full page |
| 2026 - C3S | CERRA-Land data user guide: 06–06 UTC day, 12-bit packing of 5/2021–7/2025 (H3b) | [Copernicus Knowledge Base](https://confluence.ecmwf.int/spaces/CKB/pages/278548151/CERRA-Land+surface+reanalysis+Data+User+Guide) | open web page, no PDF; summary from the full page |
| 2026 - Camilletti | IRENE: training cubes, normalisation, model, afCRPS loss, verification | [10.48550/arXiv.2609.17175](https://doi.org/10.48550/arXiv.2609.17175) | open, CC BY-SA 4.0; summary from the full text |
| 2026 - ECMWF | bridge homogeneity: ERA5 and ERA5-Land production experiments and known issues, 2012–2026 | [ERA5 data documentation](https://confluence.ecmwf.int/display/CKB/ERA5%3A+data+documentation) and pages listed in the summary | open web pages, read on 11/11/2026 |
| 2026 - Marti | CERRA-Land after 6/2021: continuation production, gauges a day (H3b) | [EMS2026-139](https://meetingorganizer.copernicus.org/EMS2026/EMS2026-139.html) | open; abstract only |
| 2026 - OPERA | #88, review of #96: release 2026a (notes of 16/6/2026), CIRRUS 1.6.0 metadata only, nothing for Belgium | [opera-releases](https://github.com/opera-radar/opera-releases/tree/main/release-notes) | public GitHub repository, no licence stated; summary from the full text |
| 2026 - OPERA | #88: release 2026b of 2/11/2026, Belgian Doppler-filtered DBZH no longer delivered | [opera-releases](https://github.com/opera-radar/opera-releases/tree/main/release-notes) | public GitHub repository, no licence stated; summary from the full text |
| 2026 - RMI | bridge homogeneity: Uccle and Belgian precipitation, yearly 2012–2025 and summer months 2023–2026 | [RMI climatological overviews](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht) | open; summary from the overviews listed in it |
| 2026 - RMI | test events: RMI warning thresholds for rain and thunderstorms | [meteo.be](https://www.meteo.be/nl/weer/waarschuwingen/uitleg) | free web page, no licence stated; read on 10/11/2026 |
| 2026 - RMI and VMM | bridge homogeneity: dated changes of the Belgian radars and of the VMM series, 2016–2026 | URLs per row in the summary | open web pages and PDFs; read on 11/11/2026 |
| 2026 - wradlib | clutter from satellite cloud type (`classify.filter_cloudtype`) | [wradlib documentation](https://docs.wradlib.org/en/latest/notebooks/classify/clutter/clutter_cloud.html) | open, CC BY-SA 4.0 (code MIT); summary from the notebook and the code |

When a PDF marked "to download" is added, rewrite its summary from the full
text and update its row.
