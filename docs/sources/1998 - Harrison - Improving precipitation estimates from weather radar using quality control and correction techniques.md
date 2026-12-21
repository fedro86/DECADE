# Improving precipitation estimates from weather radar using quality control and correction techniques

- **Authors, year, venue:** Harrison, D. L., Driscoll, S. J., Kitchen, M., 1998 (October). Met Office, Forecasting Systems, Observation Based Products Technical Report No. 13, Bracknell.
- **Link:** [nimrod_radar_processing.pdf (CEDA)](https://dap.ceda.ac.uk/badc/ukmo-nimrod/doc/nimrod_radar_processing.pdf); no doi.
- **Access:** freely downloadable from CEDA; no licence stated. The cover calls it an unpublished document and says permission to quote must be obtained from the issuing Met Office branch, so this summary paraphrases only.
- **Read:** full text (10 pages: cover plus pp. 2–10), from a text extraction of the PDF. Figures were read only through their captions and the text; values drawn only in the figures are not reported here.

## What it is

A description and verification of the radar processing in the Met Office
Nimrod system (15 C-band radars over the British Isles). The chain is:
rejection of corrupt images, removal of anomalous-propagation echoes with
satellite and synoptic data, a physically based VPR correction at each radar
pixel (Kitchen et al. 1994), and a weekly gauge adjustment factor for radar
calibration. Verification uses hourly gauges by range band, monthly maps
against the daily gauge network, conditional mean rain rate against range,
and six case studies.

## Numbers we use

- **Input data:** section 2 (p. 3). Images at 5 km every 15 min and at 2 km
  every 5 min. At the radar sites: fixed clutter map, constant Z = 200R^1.6,
  spatial averaging and polar-to-Cartesian conversion.
- **Size of VPR errors:** section 2.3 (p. 3). Bright band, range and
  orographic growth are all treated as effects of the vertical profile.
  Uncorrected, they can reach a factor of five (citing Joss and Waldvogel
  1990).
- **VPR scheme:** section 2.3 (pp. 3–4), Fig. 2.3. An idealised profile is
  diagnosed at each pixel, with simple parametrisations of the bright band
  and of orographic growth, plus explicit occultation corrections from a
  radar-horizon map. Inputs: background reflectivity; freezing level from the
  mesoscale NWP model; cloud-top height from Meteosat IR and NWP; expected
  orographic enhancement; ground height; and radar parameters (beam elevation,
  occultation angle, range). The profile is weighted by the beam power profile
  and the surface rate is found by iteration. The values printed in Fig. 2.3
  are not explained in the text.
- **Effect on an image:** section 2.3 (p. 4), Fig. 2.4 (Crug-y-Gorllwyn; the
  text calls it Fig. 2.5). A ring of enhanced rates from the bright band is
  largely removed; rates over high ground and at long range go up.
- **Gauge adjustment:** section 2.4 (pp. 4–5). Meant for radar calibration
  errors, since the VPR scheme assumes correct sensitivity. Factor = gauge
  total / radar total over all valid hourly pairs. Pairs are valid only if the
  gauge is within 100 km of the radar, the radar saw rain in the gauge pixel
  for most of the hour, both recorded more than 0.2 mm in the hour, and the
  site is not prone to clutter or anaprop. The factor is reviewed once a week
  and applied only if it departs significantly from 1 and passes a
  significance test. No spatially varying gauge correction is made, because
  single-gauge representativeness errors are as large as the needed
  adjustment.
- **Overall gain:** abstract and section 3.1 (p. 5). Over 12 months the
  root-mean-square radar–gauge difference fell by about 30 % on average; the
  gain depends on the weather type.
- **Errors by range:** section 3.1 (pp. 5–6), Fig. 3.1. Hourly bias and RMS
  factor difference for Crug-y-Gorllwyn, February 1997, in range bands 0–50,
  50–100, 100–150 and 150–200 km, before and after correction. The values are
  only in the histogram. The gain came mainly from the sensitivity adjustment
  and the orographic correction (up to several mm h⁻¹ over the South Wales
  hills in winter frontal rain). An RMS factor of about 2 is typical of
  corrected 5 km data at all but the longest ranges (p. 6). The conclusions
  put the RMS fractional error within a factor of two (section 4, p. 9).
- **Seasonal contrast, monthly maps:** section 3.1 (p. 7), Figs. 3.2–3.3.
  February 1997 was dominated by frontal rain from the south-west, with
  strong orographic effects. In June 1997 the bright band was the main error
  in the raw data: in south-east England monthly totals differed from gauges
  by up to a factor of 5. A calibration problem at Hameldon Hill in both
  months was reduced by the gauge factor. The 5000+ daily gauges used here
  are not available in real time (p. 7).
- **Bias against range, long integrations:** section 3.2 (p. 7), Fig. 3.4
  (Chenies, conditional mean rain rate against range). February 1996: the
  bright band inflates rates out to about 70 km; the correction largely
  removes it, and beyond that it raises rates above the site range correction.
  Some rise of the conditional mean with range is expected, because at long
  range only deeper clouds are detected (citing Kitchen and Jackson 1993).
  August 1996: the bright band appears at longer range, clearly around
  100–150 km in the raw data, and is largely removed; case studies show
  overcorrection in some situations. In hourly gauge comparisons at 100–150 km
  the mean gauge-minus-radar difference was −1.1 mm before and 0.4 mm after
  correction (p. 7); the period is not stated exactly.
- **Case studies:** section 3.3 (pp. 8–9), Table 3.1. Six events, 1996–1998.
  Positive: 7 June 1996 (hail, raw data overestimated; a single Z–R
  overestimates in hail), 26–27 June 1997 Exmoor (over 100 mm in 24 h; gauge
  factor plus orographic correction), 8–10 April 1998 (raw data
  underestimated; gain mostly from the gauge factor). Slightly positive:
  8 July 1997 (over 50 mm in one hour; storms where the bright-band correction
  had little effect). Negative: 12 August 1996 Folkestone (about 100 mm in
  4 h; corrected data low by more than a factor of 2) and 26 June 1997 Bognor
  Regis (corrected data clearly low). In both negative cases the raw data had
  matched the gauges.
- **Why convection fails:** section 3.3 (p. 9). The scheme always applies a
  bright-band correction where the beam meets the melting layer, but in
  convection a clear bright band is sometimes absent. A fix after Smyth and
  Illingworth (1998) uses a 30 dBZ threshold about 1500 m above the freezing
  level to tell graupel (no bright band) from snow. It needs higher-elevation
  scans in real time and was not yet operational.

## Relevance to DECADE

Reference for the classic operational VPR correction and for a gauge factor
built as a ratio of sums.

- **(1) Method type.** VPR correction (physically based, idealised profile per
  pixel) combined with a single gauge adjustment factor for radar
  calibration errors, plus quality control. Not probability matching, not a
  climatological or statistical mapping.
- **(2) Composite or volumes.** It needs single-radar data with known beam
  geometry: beam elevation, range, occultation and beam power profile at each
  pixel, plus the freezing level and cloud top. It works on per-radar images
  before compositing. It cannot run on a 2D maximum composite, where neither
  the height nor the radar of a pixel is known. The convective fix needs
  higher-elevation scans as well.
- **(3) Real time.** Real time in Nimrod, but only as a reference for us. At
  run time it needs NWP freezing level, satellite cloud top, per-radar
  geometry and, for the weekly factor, recent hourly gauges. None of this can
  be applied to a CIRRUS frame with fixed tables. What transfers to offline
  calibration is the design of the gauge factor: a ratio of accumulated sums,
  valid pairs only (within 100 km, more than 0.2 mm in both, no clutter), and
  applied only when significantly different from 1.
- **(4) Maximum composites; season and range.** Nothing on maximum
  composites. By range: bright-band excess to about 70 km in winter and around
  100–150 km in summer (Fig. 3.4); at 100–150 km a mean hourly gauge-minus-radar
  difference of −1.1 mm before correction; errors grow at the longest range
  (p. 6); detection failures at long range bias the conditional mean.
  By season: in June 1997 the bright band gave monthly errors up to a factor
  of 5, and summer convection is where the VPR correction can fail by more
  than a factor of 2. Our inference, not the report's: a column maximum over
  all elevations will tend to keep the bright-band peak wherever a beam
  crosses the melting layer, at ranges that move with the season.

## Limits

- UK network of the 1990s, 5 km and 2 km single-radar images with a fixed
  Z–R; not a pan-European maximum-reflectivity composite.
- An unpublished technical report; the details of the VPR scheme are in
  Kitchen et al. (1994), which is cited but not summarised here.
- Most range and bias numbers are only in figures; the text gives few values.
- The text does not say whether the gauges used for verification are
  independent of those used for the adjustment factor.
- Results per radar and per month, often one radar only (Crug-y-Gorllwyn,
  Chenies); no seasonal statistics over the whole network.
