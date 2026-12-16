# How to derive skill from the Fractions Skill Score

- **Authors, year, venue:** B. Antonio, L. Aitchison, 2025, *Monthly Weather
  Review* 153, 1021–1033
- **Link:** https://doi.org/10.1175/MWR-D-24-0120.1 · preprint
  https://doi.org/10.48550/arXiv.2311.11985 (v3, 8/1/2025, the version read)
- **Access:** arXiv preprint, arXiv non-exclusive distribution licence; the
  journal version was not read
- **Read:** sections 1–3 in full; the appendix skimmed.

## What it is

A decomposition of the Fractions Skill Score (FSS; Roberts and Lean 2008)
into simple statistics, and a reference score for a random forecast that
replaces the usual "useful skill" level.

## Numbers we use

- **The usual reference** (section 1): a forecast is called useful when the
  FSS exceeds (1 + f0)/2, f0 being how often the event occurs in the
  observations at the grid scale (Roberts 2008). The authors show that
  forecasts below this level can still have skill, and that the level does
  not scale with the neighbourhood size.
- **Percentile thresholds** (section 3, examples): the examples use the 90th
  percentile of each field as the threshold, "to remove frequency biases",
  which the paper calls the recommended way to compute the FSS in Roberts and
  Lean (2008) and Skok and Roberts (2018).
- **Padding** (section 2): with percentile thresholds and zero padding at the
  edges, the neighbourhood frequencies of forecast and observation can still
  differ. The authors use reflective padding.

## Relevance to DECADE (V5, V2)

A source for percentile thresholds next to the fixed ones (V5), and for how
to read the FSS in V2 (the random-forecast reference instead of
(1 + f0)/2). Roberts and Lean (2008) was not read: it is cited here through
this paper.

## Limits

The examples are model forecasts at large scales, not radar nowcasts. The
paper is about reading the FSS, not about choosing thresholds.
