# HydroBASINS: technical documentation version 1.c

- **Authors, year, venue:** B. Lehner, 2014, HydroSHEDS technical
  documentation (data paper to cite: Lehner and Grill 2013, *Hydrological
  Processes* 27(15), 2171–2186)
- **Link:** https://data.hydrosheds.org/file/technical-documentation/HydroBASINS_TechDoc_v1c.pdf ·
  data: https://www.hydrosheds.org/products/hydrobasins
- **Access:** open; the data are free for non-commercial and commercial use
  under the HydroSHEDS licence agreement, with the citation above (section
  4.1)
- **Read:** full text (section 1–4). The paper of Lehner and Grill (2013) was
  not read.

## What it is

Global sub-basin polygons derived from the HydroSHEDS 15 arc-second
(about 500 m) hydrography (SRTM), nested on 12 Pfafstetter levels, with a
next-downstream identifier, sub-basin and upstream area.

## Numbers we use

- **Breakdown** (section 2.1): a basin is split where two branches meet that
  each drain at least 100 km²; sub-basins above 250 km² are split again along
  the main stem. Inter-basins can be smaller.
- **Levels** (sections 2.2–2.3): levels 1–3 assigned by hand, then 9 nested
  units per level; small units may skip a split (digit 0). Small coastal
  basins are lumped into coastal units of up to 500 km².
- **Files** (section 3): one shapefile per region and level,
  `hybas_eu_levNN_v1c`; fields `HYBAS_ID`, `NEXT_DOWN`, `SUB_AREA`, `UP_AREA`
  (km²), `PFAF_ID`.
- Average area at the finest level: 130.6 km² worldwide (HydroSHEDS product
  page).

## Relevance to DECADE (V5)

A pan-European (global) basin source, downloadable without an account, with
one consistent rule over the whole OPERA domain, as the ticket asks. Over
Belgium, levels 8–10 give basins with a median of 580, 223 and 150 km² (those of at least 50 km²)
(`scripts/v5_basins.py`).

## Limits

Derived from a 500 m DEM: in flat areas (the Flemish polders, the coast) the
boundaries follow the DEM, not the drainage network managed by the water
authorities. Sub-basins of one level are not whole river catchments.
