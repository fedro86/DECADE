# Method

How the processing works and why it is designed this way, with the evidence
behind each choice. Facts about the input data are in [data.md](data.md);
commands and output files are in [usage.md](usage.md); what is planned but not
built yet is in [roadmap.md](roadmap.md).

## Conventions

- Reflectivity in dBZ, rain rate R in mm/h.
- Z–R: Marshall-Palmer, Z = 200 R^1.6, the same as NIMBUS and IRENE.
- Every conversion to R caps dBZ at 55 (about 100 mm/h), as in Imhoff et al.
  (2020, section 2.2.1; [summary](sources/2020%20-%20Imhoff%20-%20Spatial%20and%20temporal%20evaluation%20of%20radar%20rainfall%20nowcasting%20techniques%20on%201,533%20events.md)),
  because of the outliers in ODYSSEY (see [data.md](data.md), *Known problems*).
  The cap limits the rain rate; it does not say which values are artefacts
  (H2, #19).

## Temporal super-resolution of ODYSSEY (2 km / 15 min → 1 km / 5 min)

### Grids

The fine pixel `j` lies at coordinate `(j+0.5)/2 − 0.5` of the coarse grid
(aligned centres). Crops are expressed in metres from the upper-left corner and
aligned to 2000 m, so the 2 km and 1 km grids stay 2:1. Validation checks the
alignment from the `where` metadata and writes it to `grid_check.txt`.

### Motion (Lucas-Kanade, at 2 km)

Same scheme as `pysteps.motion.lucaskanade`: Shi-Tomasi features → pyramidal LK
→ forward-backward check → local outlier removal → declustering → IDW
interpolation and smoothing. The sparse vectors of each pair are reused for the
adjacent pairs (context of ±1 pair). Two differences from the pysteps defaults,
both found in testing:

- LK runs on a **high-pass** field (σ = 15 px), so that growth and decay of
  cells are not mistaken for motion. On the synthetic case the mean motion error
  drops from 5.1 to 2.0 px / 15 min.
- 5000 features instead of 1000, meant for the whole European domain.

The `pysteps` backend remains available (`"lk": {"backend": "pysteps"}`).

### Interpolation

For a fraction `a` (`alpha`) of the 15 min interval:

```
F(x, t0 + a·15') = (1−a) · F0(x − a·V) + a · F1(x + (1−a)·V)
```

Trajectories are integrated with the midpoint method in the stationary field V
at 2 km. Values are sampled **once** from the 2 km field at the departure
points of the 1 km pixels, so upscaling and advection are a single bilinear
interpolation. At `a = 0` the method reduces to plain upscaling.

Radar coverage is not advected. Where an echo enters from outside coverage, the
only valid source is used, or, if neither is valid, the Eulerian interpolation.

### Mass conservation (default)

- **Conservative upscaling** (`mass_correction=True`). Interpolating in dBZ
  loses rain, because R is convex in dBZ (Jensen's inequality). For each 2 km
  pixel a correction in dB makes the mean R of its 4 sub-pixels equal to the R
  of the ODYSSEY pixel; the correction follows the values along the
  trajectories.
- **Blending in R** (`blend_space="R"`). The average of the advected F0 and F1
  is taken in R. A dry pixel weighs 0, so cell edges do not drop below threshold
  as they do when averaging in dB. Averaging in Z instead adds rain where the
  advected F0 and F1 do not coincide, because R is concave in Z.

Evidence on the 4 real days (Belgium, 380 pairs): volume of the output relative
to (1−a)·V(F0) + a·V(F1).

| | α = 0 | α = 1/3 |
|---|---|---|
| bilinear, blending in Z (previous default) | 0.918 | 0.959 |
| correction + blending in Z | 0.999 | 1.065 |
| **correction + blending in R (default)** | **0.999** | **1.011** |

Against CIRRUS the correction doubles the small-scale energy (from 0.17 to
0.33 of CIRRUS) and lowers the RMSE of hourly accumulations at 25 km (from 1.12
to 1.07 mm), with a slightly higher RMSE in dBZ (12.90 against 12.79
mid-interval). On the synthetic case blending in R has a higher dBZ RMSE than
blending in Z mid-interval (3.7 against 2.9) but a better CSI. The variants
remain available as methods `lk:Z` and `lk:dB`, or with `mass_correction=false`.

### Output labels and `alpha`

Every produced frame carries `alpha`: 0 is a real ODYSSEY frame, 1/3 and 2/3
are interpolated. The output labels are the ODYSSEY times (shift 0, decided in
H6, [roadmap.md](roadmap.md), *Decisions taken*). A time shift of −2.5 min
would move them to the CIRRUS convention (see [data.md](data.md), *Time
windows*), but then every frame is interpolated (α = 1/6, 1/2, 5/6). Each frame
stores its `alpha` and `time_shift_min`.

### Choice of the time shift (H6)

For the same label, the windows declared in the files put the ODYSSEY content
about 2.5 min after the CIRRUS one ([data.md](data.md), *Time windows*). Which
radar volumes enter a window is not documented
([#71](https://github.com/fedro86/DECADE/issues/71)), so the real offset can
differ from 2.5 min. Three options were compared:

| shift | ODYSSEY frame at T labelled | real frames | distance from the nearest real frame |
|---|---|---|---|
| 0 | T | one in three (α = 0) | 0, 5, 5 min |
| −2.5 min | between two CIRRUS labels | none | 2.5, 7.5, 2.5 min |
| −5 min | T+5, the CIRRUS window inside the ODYSSEY one | one in three | 0, 5, 5 min |

**Error against CIRRUS** on 1–5/7/2024, Belgium, `lk`, 380 times per row
(`docs/figures/summary.csv`, from `opera_ds_cli.py validate`):

| shift | α | distance | RMSE [dBZ] | MAE [dBZ] | CSI 20 dBZ |
|---|---|---:|---:|---:|---:|
| 0 | 1/3 | 5 min | 12.76 | 8.58 | 0.562 |
| 0 | 2/3 | 5 min | 12.88 | 8.70 | 0.558 |
| −2.5 | 1/6 | 2.5 min | 12.60 | 8.37 | 0.570 |
| −2.5 | 1/2 | 7.5 min | 12.90 | 8.72 | 0.557 |
| −5 | 0 | real frame | 12.93 | 8.89 | 0.545 |
| −5 | 1/3 | 5 min | 13.15 | 9.20 | 0.530 |
| +2.5 | 1/2 | 7.5 min | 13.15 | 9.28 | 0.526 |
| +2.5 | 5/6 | 2.5 min | 13.16 | 9.28 | 0.529 |

- −2.5 is better than 0 by 0.07 dB of RMSE and 0.1 dB of MAE on average over
  its frames, under 1%.
- +2.5 is clearly worse, which confirms the sign of the offset.
- The level difference between the products dominates every row: bias −5.4 to
  −6.2 dB in the same file.
- CIRRUS has almost no frames at the quarter hours on those days, so α = 0 of
  shift 0 is not scored.
- H1 cannot score 2.5 or 7.5 min, since CIRRUS has a frame every 5 min
  (*Interpolation error on degraded CIRRUS (H1)*).

**Lag test** (`scripts/h6_lag_test.py`, 27/11/2026): each ODYSSEY frame of
1–5/7/2024 against CIRRUS at T−10 … T+10 min, degraded to 2 km by `zmean`, on
the whole crop (Belgium + 350 km), 381 times. Lag 0 is missing for the same
reason as above.

| CIRRUS at | T−10 | T−5 | T+5 | T+10 |
|---|---:|---:|---:|---:|
| CSI 20 dBZ | 0.484 | 0.579 | 0.691 | 0.553 |
| CSI 30 dBZ | 0.339 | 0.446 | 0.597 | 0.418 |
| r (pixels ≥ 10 dBZ) | 0.335 | 0.489 | 0.634 | 0.454 |

- **ODYSSEY at T is later than CIRRUS at T.** T+5 beats T−5 by 0.11 in CSI 20
  (95% 0.108–0.117, block bootstrap over 97 hours), on each of the five days.
- **It is nearer T than T+5.** T−5 and T+10 are both 7.5 min from T+2.5, and
  T−5 is the better one by 0.026 in CSI 20 (95% 0.023–0.028), on each day. So the
  offset lies between 0 and 5 min, below the middle, as the declared windows
  give. This reading assumes the scores fall off the same way on both sides.
- **Relabelling to T+5 does not help.** It moves the offset to the other side
  without making it smaller. T+5 scores best only because its CIRRUS window
  lies inside the ODYSSEY one; so does the window of T, which cannot be scored
  here.

**Decision (H6, 27/11/2026): shift 0.**
- The archive keeps the ODYSSEY labels and one real frame in three.
- The offset is a fraction of the 5 min step, not known exactly, and changes the
  scores by less than 1%.
- IRENE reads sequences without time stamps, so the offset does not reach
  training.
- Shift 0 is the simplest: it is already the default of the code, and every
  frame keeps its `alpha`.
- To compare the archive with time-stamped data (CIRRUS, VMM, RADCLIM), the
  ODYSSEY frame at T lies between the CIRRUS labels T and T+5. H1 pairs it with
  T+5, the CIRRUS window inside the ODYSSEY one (*Degraded CIRRUS as a stand-in
  for ODYSSEY*).

## Validation against CIRRUS

Compared methods:

| method | what it does |
|---|---|
| `nearest` | nearest ODYSSEY frame, upscaled (persistence) |
| `linear` | Eulerian average of F0 and F1 |
| `lk` | advection-based interpolation above (variants `lk:Z`, `lk:dB`) |

Metrics are stratified by `alpha`. **The error at `alpha = 0` is the floor**:
there is no temporal interpolation there, so it measures upscaling and the
differences between products. What matters for temporal interpolation is the
*extra* error at the other times. Scores: bias, MAE, RMSE and correlation in
dBZ on wet pixels; POD/FAR/CSI/frequency bias at 10/20/30/40 dBZ; FSS at
20/30 dBZ; small-scale energy ratio; volumes and R errors at 1–25 km; hourly
accumulations; internal conservation against ODYSSEY itself. Several time
shifts are tried to find the one that minimises the error.

### Results on 1–5/7/2024, Belgium (current defaults)

- With the current defaults the volume stays within 1% of ODYSSEY at every
  `alpha` (bilinear upscaling in dBZ lost about 8%).
- Hourly accumulations: the methods are almost equivalent.
- Instantaneous fields mid-interval: LK beats `nearest` (RMSE 12.9 against
  13.8 dBZ).
- The interpolated field has about a third of the small-scale energy of CIRRUS.
- The ODYSSEY/CIRRUS level difference (see [data.md](data.md)) dominates the
  floor error; it is a product difference, not an interpolation error.

![Validation overview, 1–5/7/2024, Belgium](figures/validation_overview.png)

### Degraded CIRRUS as a stand-in for ODYSSEY

To measure the interpolation error over months with a known truth (H1),
CIRRUS is degraded to the ODYSSEY grid (`opera_ds.validate.degrade_frame`) and
kept every 15 min; the degraded frames are interpolated back to 5 min and scored
against the real CIRRUS (`notebooks/02-mr-degraded-cirrus.ipynb`). The
degradation should look like real ODYSSEY, otherwise it measures the error on an
input that is easier or harder to interpolate.

Three degradations of each 2 × 2 block were compared with real ODYSSEY on
1–5/7/2024: mean in linear Z (`zmean`), maximum (`max`) and the upper-left pixel
(`sample`). ODYSSEY at NT is paired with CIRRUS at NT+5, the closest window
([data.md](data.md), *Time windows*); 382 pairs, values capped at 55 dBZ against
the ODYSSEY outliers ([data.md](data.md), *Known problems*). Distributions of wet pixels (≥ 10 dBZ) are compared by
shape, after removing the median offset, since the products differ in level;
small-scale energy is the high-pass energy (Gaussian, σ = 2 px) relative to
ODYSSEY.

| area | variant | median offset to ODYSSEY [dB] | QQ shape RMS [dB] | small-scale energy / ODYSSEY |
|---|---|---:|---:|---:|
| Belgium + 200 km | `zmean` | −0.04 | 0.39 | 1.39 |
| | `max` | 0.70 | 0.78 | 1.63 |
| | `sample` | −0.20 | 0.43 | 1.53 |
| Belgium | `zmean` | 1.30 | 0.67 | 2.13 |
| | `max` | 2.61 | 1.21 | 2.50 |
| | `sample` | 0.86 | 0.63 | 2.25 |

- `zmean` is the closest to ODYSSEY: lowest small-scale energy everywhere, best
  or tied distribution shape. It is the degradation used in H1.
- No degradation is smoother than ODYSSEY: real ODYSSEY has 1.4–2.1 times less
  small-scale energy than CIRRUS degraded by `zmean`. Degraded CIRRUS is
  therefore a rougher, not an easier, input than ODYSSEY.
- The OPERA product sheet describes the composite value as the maximum of all
  contributing single-scan pixels
  ([summary](sources/2024%20-%20EUMETNET%20-%20OPERA%20CIRRUS%20maximum%20reflectivity%20composite%20user%20product%20sheet.md)),
  which is closer to the `max` degradation; yet `zmean` matches real ODYSSEY
  better. This is measured, not explained.

### Convective and stratiform pixels

Scores can be split by precipitation type on each pixel of the truth, so no
label per time is needed (`opera_ds/classify.py`, option `classifier` of
`run_validation`). The rule is Steiner et al. (1995)
([summary](sources/1995%20-%20Steiner%20-%20Climatological%20characterization%20of%20three-dimensional%20storm%20structure%20from%20operational%20radar%20and%20rain%20gauge%20data.md)),
with its published parameters:

| parameter | value | source |
|---|---|---|
| convective centre by intensity | ≥ 40 dBZ | Steiner 1995, section 6c; also the RMI storm threshold in Belgium, Goudenhoofdt and Delobbe 2013 ([summary](sources/2013%20-%20Goudenhoofdt%20-%20Statistical%20characteristics%20of%20convective%20storms%20in%20Belgium%20derived%20from%20volumetric%20weather%20radar%20observations.md)) |
| background | mean in linear Z of the echo pixels within 11 km | Steiner 1995, section 6c |
| convective centre by peakedness | above the background by ΔZ = 10 dB below 0 dBZ, 10 − Z_bg²/180 up to 42.43 dBZ, 0 above | Steiner 1995, Eq. 2 |
| convective radius around a centre | 1 km below 25 dBZ of background, then 2, 3, 4 km every 5 dBZ, 5 km from 40 dBZ | Steiner 1995, Fig. 6b, "medium" |
| grid | 2 km: the 1 km truth is degraded by `zmean`, classified, and each 2 km class copied to its 2 × 2 block | the parameters were tuned on 2 km, and a finer grid gives too much convective area (Steiner 1995, section 6d) |

Echo pixels are those above the floor of the validation fields; everything with
echo that is not convective is stratiform. 2 km is also the ODYSSEY grid, so the
same classification can run on the archive.

Convective share of the echo area over Belgium on the H1 test week
(8–14/9/2025, 2,016 wet CIRRUS times), against Steiner 1995, Table 3 (Darwin,
February 1988, 2 km):

| grid | convective area | this week | Steiner 1995 |
|---|---|---:|---:|
| 1 km | medium radius | 25.4% | — |
| 2 km | medium radius | 21.3% | 12% (case 2d) |
| 2 km | centres only | 9.0% | 3% (case 2b) |

- The 1 km grid gives a larger convective share than 2 km, as section 6d
  reports; this is the reason for the 2 km grid.
- The radius takes the convective share from 9.0% to 21.3% (×2.4), while in
  the paper it goes from 3% to 12% (×4). The excess over Steiner is in the
  centres (×3), not in the radius. A Darwin month and a Belgian September week
  are not directly comparable.

Known limits: the method was tuned on a tropical radar at a fixed 3 km height.
OPERA `DBZH` is a maximum-reflectivity composite, so a bright band above
40 dBZ can be labelled convective, mostly in the cold season. Check over
Belgium, Steiner at 2 km, all CIRRUS frames of each period, convective centres
counted on the 2 km grid (`steiner_centres`):

| period | convective share of the echo area | centres by intensity (≥ 40 dBZ) | centres by peakedness only |
|---|---:|---:|---:|
| 8–14/9/2025 | 21.3% | 373,440 (79.5%) | 96,386 (20.5%) |
| January 2025 | 14.5% | 621,204 (67.1%) | 305,013 (32.9%) |

As a second opinion, the intensity centres were classified with ECCO
(Dixon and Romatschke 2022,
[summary](sources/2022%20-%20Dixon%20-%20Three-dimensional%20convective-stratiform%20echo-type%20classification%20and%20convectivity%20retrieval%20from%20radar%20reflectivity.md)),
which separates echo types by horizontal texture, not intensity, with its OPERA
2 km parameters (`ecco_convectivity`, `notebooks/03-mr-cirrus-analysis.ipynb`).
ECCO has no winter validation and its authors report bright band classified as
convective (section 6), so it is not a referee. Belgium, all CIRRUS frames:

| month | Steiner intensity centres | ECCO stratiform (< 0.4) | ECCO mixed (0.4–0.5) |
|---|---:|---:|---:|
| January 2025 | 621,204 | 6.4% | 14.3% |
| September 2025 | 756,918 | 13.9% | 22.6% |

The question is real: OPERA applies no vertical-profile correction, so a bright
band can reach the composite (Saltikoff et al. 2019, section 4,
[summary](sources/2019%20-%20Saltikoff%20-%20OPERA%20the%20Radar%20Project.md)).
But over the month ECCO does not point to more bright band in January than in
September.

Maps of the 15 January times with most disagreements (intensity centres that
ECCO calls stratiform; that they all fall on one evening is a consequence of
this selection rule, not a finding, and one episode cannot tell how common it
is), all on the evening of 22/1/2025 (21:35–22:45, frames
15 min before and after, radar positions from the single-radar files of that
day): over Belgium, a wide patch of Steiner convective pixels centred near the
radars behel and bewid hardly moves between 21:20 and 23:00, while ECCO calls
it stratiform; it is a patch, not a ring around a radar. Over France, elongated cells
move north-east from frame to frame and both methods call them convective. The
stationary area looks like a bright band rather than convection; this is a
single episode, not a conclusion.

![Steiner and ECCO on 22/1/2025 at 21:55, 22:10 and 22:25](figures/cirrus-qc/steiner-ecco-20250122T2210.png)

Where the January `lk` deficit on convective pixels comes from
(`notebooks/03-mr-cirrus-analysis.ipynb`, section 4): `lk` is worse than
`linear` on 22 of 28 days, but five days carry 70% of the monthly deficit (24,
5, 25, 22 and 30 January; the first three 51%). One time per day, the one where
`lk` loses most against `linear`, was mapped for these five days. On all of
them, patches (not rings) of Steiner convective pixels stay centred on or near
radars (behel, bewid, bejab, nldhl, nlhrw; not every radar on every day)
through the three frames while the surrounding rain moves; around nldhl ECCO
also draws a convective ring. The `lk` deficit is concentrated on days with
stationary features centred on radars, consistent with `lk` moving stationary
features that `linear` leaves in place; not tested. Described without a
threshold; these maps show where the deficit comes from, not how the features
are produced. On 24/1 the top panels also show a straight line east of nldhl,
which looks like a radial spike from interference. What these features are is
left to H2 (#19), which catalogues radar artefacts.

![Steiner and ECCO on 24/1/2025 at 19:25, 19:40 and 19:55](figures/cirrus-qc/steiner-ecco-20250124T1940.png)

Season (December–February against June–August) is kept as a
second, coarse split, as in Imhoff et al. (2020)
([summary](sources/2020%20-%20Imhoff%20-%20Spatial%20and%20temporal%20evaluation%20of%20radar%20rainfall%20nowcasting%20techniques%20on%201,533%20events.md)),
where summer nowcast errors are about three times the winter ones.

### Interpolation error on degraded CIRRUS (H1)

Set-up (`notebooks/02-mr-degraded-cirrus.ipynb`): CIRRUS degraded by `zmean`
at :00, :15, :30, :45, interpolated back to 5 min by `nearest`, `linear` and
`lk`, and scored against the real CIRRUS over Belgium, with the scores of
`run_validation` and the Steiner classes at 2 km. No time shift: input and
truth come from the same product, so there is no offset to imitate (the
ODYSSEY–CIRRUS offset belongs to H6). Months: January, June, July, September
and October 2025.

RMSEs are on wet pixels, in dBZ. The interpolation error is the extra error over
the floor at `alpha` = 0, in quadrature: √(RMSE_α² − RMSE_0²) at the mean of
α = 1/3 and 2/3, with the ratio RMSE_α / RMSE_0.

| month | pixels | method | α = 0 | α = 1/3 | α = 2/3 | extra | ratio |
|---|---|---|---:|---:|---:|---:|---:|
| January 2025 | all | `nearest` | 2.93 | 6.96 | 7.18 | 6.44 | 2.42 |
| | | `linear` | 2.93 | 6.79 | 6.90 | 6.19 | 2.34 |
| | | `lk` | 2.93 | 6.28 | 6.33 | 5.58 | 2.15 |
| | convective | `nearest` | 4.57 | 7.94 | 8.19 | 6.65 | 1.76 |
| | | `linear` | 4.57 | 7.15 | 7.20 | 5.53 | 1.57 |
| | | `lk` | 4.57 | 8.36 | 8.48 | 7.07 | 1.84 |
| | stratiform | `nearest` | 1.93 | 6.03 | 6.16 | 5.78 | 3.16 |
| | | `linear` | 1.93 | 5.66 | 5.73 | 5.36 | 2.95 |
| | | `lk` | 1.93 | 4.81 | 4.82 | 4.41 | 2.50 |
| June 2025 | all | `nearest` | 3.69 | 8.94 | 9.02 | 8.19 | 2.44 |
| | | `linear` | 3.69 | 8.77 | 8.95 | 8.06 | 2.40 |
| | | `lk` | 3.69 | 7.65 | 7.61 | 6.68 | 2.07 |
| | convective | `nearest` | 4.53 | 9.27 | 9.41 | 8.17 | 2.06 |
| | | `linear` | 4.53 | 8.22 | 8.30 | 6.90 | 1.82 |
| | | `lk` | 4.53 | 7.97 | 8.03 | 6.60 | 1.77 |
| | stratiform | `nearest` | 2.73 | 7.66 | 7.76 | 7.21 | 2.83 |
| | | `linear` | 2.73 | 7.20 | 7.28 | 6.70 | 2.65 |
| | | `lk` | 2.73 | 6.22 | 6.20 | 5.58 | 2.28 |
| July 2025 | all | `nearest` | 4.01 | 8.97 | 9.14 | 8.12 | 2.26 |
| | | `linear` | 4.01 | 9.02 | 9.08 | 8.11 | 2.25 |
| | | `lk` | 4.01 | 7.70 | 7.65 | 6.54 | 1.91 |
| | convective | `nearest` | 4.27 | 9.09 | 9.09 | 8.02 | 2.13 |
| | | `linear` | 4.27 | 8.15 | 8.22 | 6.98 | 1.92 |
| | | `lk` | 4.27 | 7.28 | 7.27 | 5.89 | 1.70 |
| | stratiform | `nearest` | 2.98 | 7.62 | 7.71 | 7.06 | 2.57 |
| | | `linear` | 2.98 | 7.26 | 7.32 | 6.65 | 2.45 |
| | | `lk` | 2.98 | 6.22 | 6.19 | 5.45 | 2.08 |
| September 2025 | all | `nearest` | 3.75 | 8.60 | 8.67 | 7.78 | 2.30 |
| | | `linear` | 3.75 | 8.45 | 8.55 | 7.62 | 2.26 |
| | | `lk` | 3.75 | 7.41 | 7.41 | 6.39 | 1.97 |
| | convective | `nearest` | 4.55 | 9.10 | 9.31 | 8.01 | 2.03 |
| | | `linear` | 4.55 | 8.08 | 8.09 | 6.69 | 1.78 |
| | | `lk` | 4.55 | 7.77 | 7.77 | 6.31 | 1.71 |
| | stratiform | `nearest` | 2.81 | 7.25 | 7.30 | 6.71 | 2.59 |
| | | `linear` | 2.81 | 6.78 | 6.81 | 6.19 | 2.42 |
| | | `lk` | 2.81 | 5.98 | 5.97 | 5.27 | 2.13 |
| October 2025 | all | `nearest` | 3.55 | 8.78 | 8.86 | 8.08 | 2.49 |
| | | `linear` | 3.55 | 8.58 | 8.66 | 7.86 | 2.43 |
| | | `lk` | 3.55 | 7.45 | 7.40 | 6.52 | 2.09 |
| | convective | `nearest` | 4.65 | 9.19 | 9.28 | 7.98 | 1.99 |
| | | `linear` | 4.65 | 8.03 | 8.04 | 6.55 | 1.73 |
| | | `lk` | 4.65 | 8.30 | 8.28 | 6.87 | 1.78 |
| | stratiform | `nearest` | 2.61 | 7.57 | 7.65 | 7.15 | 2.91 |
| | | `linear` | 2.61 | 7.08 | 7.11 | 6.59 | 2.71 |
| | | `lk` | 2.61 | 5.98 | 5.93 | 5.35 | 2.28 |

Days in the by-day counts (28 in January, 30 in October): no CIRRUS file is
missing on the left-out days (288 a day). On 17/1 no time is wet by the
criterion of `run_validation` (≥ 10 dBZ on at least 0.2% of the covered
area), and on 16/1, 18/1 and 14/10 no interpolated time has convective pixels.

By season (seasons as in Imhoff et al. 2020; RMSEs pooled over the months of
the season, weighted by the number of wet pixels; DJF is January alone):

| season | pixels | `nearest` | `linear` | `lk` |
|---|---|---:|---:|---:|
| DJF (January) | all | 6.44 | 6.19 | 5.58 |
| | convective | 6.65 | 5.53 | 7.07 |
| | stratiform | 5.78 | 5.36 | 4.41 |
| JJA (June, July) | all | 8.15 | 8.09 | 6.60 |
| | convective | 8.08 | 6.95 | 6.16 |
| | stratiform | 7.13 | 6.68 | 5.51 |
| SON (September, October) | all | 7.93 | 7.74 | 6.46 |
| | convective | 7.99 | 6.62 | 6.59 |
| | stratiform | 6.94 | 6.40 | 5.31 |
| all five months | all | 7.61 | 7.46 | 6.28 |
| | convective | 7.72 | 6.50 | 6.56 |
| | stratiform | 6.67 | 6.19 | 5.12 |

(extra error in dBZ, as defined above.)

- January and October: `lk` has the lowest extra error over all pixels and on
  stratiform pixels; on convective pixels its extra error is higher than
  `linear`'s.
- June, July and September: `lk` has the lowest extra error over all pixels
  and in both classes.
- October `lk` deficit on convective pixels, counted by day as for January:
  `lk` is worse than `linear` on 22 of 30 days, and the deficit is
  concentrated on a few days (28/10 alone carries 63% of the monthly deficit,
  28/10 and 3/10 more than all of it, because `lk` is better than `linear`
  on 8 of the 30 days). The October days were not mapped, so nothing is said about the
  features on them.
- Against the 4 days of real ODYSSEY (1–5/7/2024, shift 0, *Results on
  1–5/7/2024*), compared with the same season, July 2025: the interpolated
  times there have RMSEs of 12.6–13.8 dBZ, against 7.7–9.1 dBZ for degraded
  CIRRUS. The gap is not only interpolation: real ODYSSEY also adds the
  differences between the products and the time offset (with the same label,
  ODYSSEY covers [NT−10, NT+5] and CIRRUS (NT−10, NT], [data.md](data.md),
  *Time windows for the label NT*), which belong to H6. The real ODYSSEY run
  has no `alpha` = 0, because CIRRUS is missing at the quarter hours on those
  days.

Scores by scale (same runs; `alpha` = 0, the floor, is the same for all
methods; `alpha` = 2/3 differs from 1/3 by at most 0.005 in FSS and 0.052 mm/h
in the R errors, so only 1/3 is shown). FSS by window size, the window being
the side of the square in km:

FSS at 20 dBZ

| month | method, `alpha` | 1 km | 5 km | 11 km | 21 km | 41 km | 81 km |
|---|---|---:|---:|---:|---:|---:|---:|
| January 2025 | all, 0 | 0.963 | 0.996 | 0.999 | 0.999 | 1.000 | 1.000 |
| | `nearest`, 1/3 | 0.875 | 0.945 | 0.973 | 0.988 | 0.995 | 0.998 |
| | `linear`, 1/3 | 0.882 | 0.947 | 0.973 | 0.987 | 0.993 | 0.995 |
| | `lk`, 1/3 | 0.912 | 0.973 | 0.989 | 0.994 | 0.997 | 0.998 |
| June 2025 | all, 0 | 0.943 | 0.994 | 0.998 | 0.999 | 0.999 | 1.000 |
| | `nearest`, 1/3 | 0.807 | 0.913 | 0.958 | 0.980 | 0.992 | 0.996 |
| | `linear`, 1/3 | 0.813 | 0.914 | 0.957 | 0.978 | 0.987 | 0.991 |
| | `lk`, 1/3 | 0.861 | 0.957 | 0.982 | 0.991 | 0.995 | 0.997 |
| July 2025 | all, 0 | 0.939 | 0.994 | 0.998 | 0.999 | 0.999 | 0.999 |
| | `nearest`, 1/3 | 0.824 | 0.934 | 0.971 | 0.986 | 0.994 | 0.997 |
| | `linear`, 1/3 | 0.829 | 0.933 | 0.968 | 0.982 | 0.987 | 0.990 |
| | `lk`, 1/3 | 0.868 | 0.963 | 0.984 | 0.991 | 0.995 | 0.996 |
| September 2025 | all, 0 | 0.930 | 0.992 | 0.997 | 0.999 | 0.999 | 1.000 |
| | `nearest`, 1/3 | 0.797 | 0.914 | 0.958 | 0.980 | 0.991 | 0.996 |
| | `linear`, 1/3 | 0.806 | 0.917 | 0.959 | 0.979 | 0.988 | 0.991 |
| | `lk`, 1/3 | 0.842 | 0.953 | 0.980 | 0.990 | 0.995 | 0.996 |
| October 2025 | all, 0 | 0.941 | 0.994 | 0.998 | 0.999 | 0.999 | 1.000 |
| | `nearest`, 1/3 | 0.806 | 0.912 | 0.958 | 0.980 | 0.992 | 0.996 |
| | `linear`, 1/3 | 0.814 | 0.913 | 0.956 | 0.978 | 0.987 | 0.990 |
| | `lk`, 1/3 | 0.859 | 0.954 | 0.980 | 0.990 | 0.994 | 0.996 |

FSS at 30 dBZ

| month | method, `alpha` | 1 km | 5 km | 11 km | 21 km | 41 km | 81 km |
|---|---|---:|---:|---:|---:|---:|---:|
| January 2025 | all, 0 | 0.914 | 0.990 | 0.996 | 0.998 | 0.999 | 0.999 |
| | `nearest`, 1/3 | 0.735 | 0.872 | 0.934 | 0.969 | 0.987 | 0.994 |
| | `linear`, 1/3 | 0.750 | 0.882 | 0.941 | 0.974 | 0.988 | 0.993 |
| | `lk`, 1/3 | 0.793 | 0.931 | 0.971 | 0.986 | 0.992 | 0.995 |
| June 2025 | all, 0 | 0.928 | 0.992 | 0.997 | 0.999 | 0.999 | 1.000 |
| | `nearest`, 1/3 | 0.744 | 0.878 | 0.940 | 0.972 | 0.988 | 0.995 |
| | `linear`, 1/3 | 0.758 | 0.887 | 0.947 | 0.976 | 0.987 | 0.992 |
| | `lk`, 1/3 | 0.821 | 0.945 | 0.978 | 0.990 | 0.995 | 0.997 |
| July 2025 | all, 0 | 0.926 | 0.993 | 0.997 | 0.999 | 0.999 | 0.999 |
| | `nearest`, 1/3 | 0.771 | 0.910 | 0.959 | 0.981 | 0.992 | 0.996 |
| | `linear`, 1/3 | 0.783 | 0.915 | 0.961 | 0.979 | 0.986 | 0.989 |
| | `lk`, 1/3 | 0.838 | 0.955 | 0.981 | 0.989 | 0.994 | 0.995 |
| September 2025 | all, 0 | 0.924 | 0.992 | 0.997 | 0.999 | 0.999 | 1.000 |
| | `nearest`, 1/3 | 0.753 | 0.887 | 0.945 | 0.974 | 0.989 | 0.995 |
| | `linear`, 1/3 | 0.766 | 0.895 | 0.950 | 0.977 | 0.987 | 0.991 |
| | `lk`, 1/3 | 0.822 | 0.947 | 0.979 | 0.990 | 0.995 | 0.997 |
| October 2025 | all, 0 | 0.906 | 0.990 | 0.996 | 0.998 | 0.999 | 0.999 |
| | `nearest`, 1/3 | 0.686 | 0.841 | 0.919 | 0.962 | 0.983 | 0.992 |
| | `linear`, 1/3 | 0.699 | 0.851 | 0.926 | 0.966 | 0.982 | 0.988 |
| | `lk`, 1/3 | 0.769 | 0.920 | 0.966 | 0.983 | 0.990 | 0.993 |

RMSE of R (mm/h) on blocks of the given size:

| month | method, `alpha` | 1 km | 2 km | 5 km | 10 km | 25 km |
|---|---|---:|---:|---:|---:|---:|
| January 2025 | all, 0 | 1.65 | 0.76 | 0.48 | 0.32 | 0.22 |
| | `nearest`, 1/3 | 2.67 | 2.14 | 1.46 | 0.99 | 0.53 |
| | `linear`, 1/3 | 2.47 | 1.91 | 1.30 | 0.87 | 0.43 |
| | `lk`, 1/3 | 3.19 | 2.57 | 1.65 | 0.93 | 0.45 |
| June 2025 | all, 0 | 0.99 | 0.44 | 0.30 | 0.19 | 0.13 |
| | `nearest`, 1/3 | 2.36 | 2.10 | 1.60 | 1.09 | 0.56 |
| | `linear`, 1/3 | 2.19 | 1.91 | 1.43 | 0.92 | 0.42 |
| | `lk`, 1/3 | 2.03 | 1.66 | 1.15 | 0.67 | 0.35 |
| July 2025 | all, 0 | 1.20 | 0.51 | 0.33 | 0.22 | 0.15 |
| | `nearest`, 1/3 | 2.92 | 2.59 | 1.90 | 1.24 | 0.60 |
| | `linear`, 1/3 | 2.68 | 2.33 | 1.66 | 1.02 | 0.46 |
| | `lk`, 1/3 | 2.46 | 1.99 | 1.33 | 0.82 | 0.41 |
| September 2025 | all, 0 | 1.18 | 0.53 | 0.34 | 0.22 | 0.14 |
| | `nearest`, 1/3 | 2.65 | 2.34 | 1.76 | 1.20 | 0.58 |
| | `linear`, 1/3 | 2.44 | 2.11 | 1.57 | 1.02 | 0.43 |
| | `lk`, 1/3 | 2.30 | 1.84 | 1.22 | 0.72 | 0.36 |
| October 2025 | all, 0 | 1.17 | 0.52 | 0.33 | 0.21 | 0.14 |
| | `nearest`, 1/3 | 2.21 | 1.86 | 1.34 | 0.92 | 0.47 |
| | `linear`, 1/3 | 2.02 | 1.66 | 1.18 | 0.79 | 0.36 |
| | `lk`, 1/3 | 2.35 | 1.90 | 1.26 | 0.72 | 0.34 |

- FSS: `lk` has the highest FSS at every window up to 41 km, at both
  thresholds and in all five months. At 81 km the three methods differ by at
  most 0.007 and `nearest` equals `lk` or exceeds it by 0.001 in some months.
- R errors: `lk` has the lowest RMSE at every block size in June, July and
  September. In January it is higher than `linear` at every block size; in
  October it is higher at 1, 2 and 5 km and lower at 10 and 25 km.

**Conclusion.** Over the five months, `lk` has the lowest extra error in dBZ
over all pixels and on stratiform pixels in every month, and on convective
pixels in June, July and September. On convective pixels in January and
October `linear` is lower; in both months the deficit is concentrated on a few
days. In January the maps of those days show stationary features centred on
or near radars, consistent with `lk` moving stationary features that `linear`
leaves in place (not tested; what the features are is left to H2, #19); the
October days were not mapped. The same two months are the ones where `lk`
loses against `linear` in the R errors: in January at every block size up to
25 km, in October at 1, 2 and 5 km.

### Synthetic test

`tests/test_synthetic.py` builds a multiscale field with known motion
(translation and rotation, about 60 km/h) and growth/decay, degrades it to
"ODYSSEY" (2 km, 15 min, shifted by +2.5 min) and uses it as "CIRRUS" at
1 km / 5 min. It requires that the estimated shift is −2.5 min, that LK beats
`nearest` and `linear` in RMSE at every interpolated time and `linear` in CSI at
30 dBZ, that the volume stays within 2% of "ODYSSEY" at every `alpha` and the
2 × 2 block error at `alpha = 0` is below 1%, and that the sampler and the
window store behave as specified below.

## Cleaning of ODYSSEY (H2)

### Methods in the literature

Collected before any map or threshold, as asked in the review of #73: the
methods most used to clean radar data of the artefact types of H2 (#19), with
EURADCLIM as the model. Each row gives the artefact, the input and whether it
can run on our data, the 2 km / 15 min ODYSSEY `DBZH` composite with `QIND`
(no single-radar volumes). The choice of methods comes after this table.

| method | source | artefact | input | on the ODYSSEY composite |
|---|---|---|---|---|
| cap or discard values above a threshold; or flag whole composites with extreme radar–gauge ratios | Overeem et al. 2023, section 4.3 | impossible values | one composite; gauges for the second option | yes; the authors call the threshold "a bit arbitrary" |
| Gabella filter: in a 5 × 5 window, fewer than 6 neighbours less than 6 dB below the centre; or echo area / perimeter below 1.3 | Gabella and Notarpietro 2002, section 2; Overeem et al. 2023, section 3.1; wradlib `classify.filter_gabella` (Heistermann et al. 2013) | residual clutter, anaprop, isolated echoes, sea clutter, thin spokes and rings | one composite | yes (EURADCLIM ran it on the ODYSSEY rain-rate composite); developed on single-radar 1 km maps, so at 2 km the window is 10 km and the smallest kept echo about 44 km² |
| satellite cloud-type mask: zero where the whole 7 × 7 window is cloud-free or thin high cloud | Overeem et al. 2023, sections 2.3, 3.2 | echoes without rain; also lowers interference | composite + MSG cloud type (CLAAS-2) | yes, with satellite data |
| satellite filter of the OPERA data centre (NWC SAF precipitating clouds) | Saltikoff et al. 2019, section 2.2 | echoes without rain | — | already in ODYSSEY since late 2015 |
| `histo_cut` on the annual sum: tails of the histogram below 5% of the most frequent class; hourly values interpolated where lower | Overeem et al. 2023, section 3.3; wradlib `classify.histo_cut` | fixed clutter (high tail), shading or blockage (low tail) | one year of composites | yes |
| per-pixel frequency of reflectivity classes over years; flagged pixels plus a 2 km buffer interpolated from clean pixels 10–20 km away | Wagner et al. 2012, sections 3, 5.2 | fixed clutter (excess and filter holes) | long series | yes |
| spokes from the median frequency per 1° azimuth (edge: jump above 10%), scaled by the neighbouring 20–30 azimuths (factors 1.1–1.5) | Wagner et al. 2012, sections 3, 5.2 | blocked sectors; aircraft spokes | long series + radar position | possible with radar positions; one radar only in the paper, overlap of radars not treated |
| beam-blockage correction (blockage above 70% set to nodata) and monthly hit-accumulation clutter filter of the OPERA data centre | Saltikoff et al. 2019, section 2.2 | blocked sectors, fixed clutter | — | already in ODYSSEY (blockage since late 2015) |
| monthly count of exceedances of 1 mm in 10 min per pixel; more than 200 a month marks permanent clutter | Ośródka and Szturc 2022, section 5 | fixed clutter (diagnostic) | long series | yes, as a diagnostic; the rate threshold is for 10 min data |
| TURBINE: static mask from accumulations of dry time steps, checked by hand | Ośródka and Szturc 2022, section 3.4 | fixed clutter (wind farms, buildings) | long series | the idea yes; no threshold given |
| SPECK: a pixel with fewer than 3 echo pixels in its 3 × 3 window is removed, an empty pixel with fewer than 3 empty ones is filled; run twice | Ośródka et al. 2014, section 2.4.2 | isolated echoes (and isolated holes) | one image | yes as an operation; set on 1° × 1 km polar gates, not 2 km cells |
| SPIKE ("wide": variance across ±3° above 1000 and along ±15 km below 5 on more than 45% of a ray; "narrow": up to 7° wide, neighbours 10 dB lower on more than 25% of a ray; three more tests added in 2022) | Ośródka et al. 2014, section 2.4.1; Ośródka and Szturc 2022, section 3.5 | interference spikes; the "inverse" test, blocked sectors | single-radar polar volume | no |
| DP.TURBINE, DP.NMET (fuzzy logic and decision tree on ρHV, ZDR, ΦDP) | Ośródka and Szturc 2022, sections 3.2–3.3 | fixed clutter, echoes without rain | polarimetric single-radar volume | no |
| SPECK: segment size by flood fill, 50% anomaly probability at 12 pixels | Peura 2002, section 3.2 | isolated echoes | one image | yes as an operation; the 12 pixels are polar bins, not 2 km cells |
| EMITTER, SUN, SHIP, BIOMET (line segments along the beam, sidelobes, beam height) | Peura 2002, sections 3.1–3.4 | interference spikes, sun, ships, birds and insects | single-radar polar scan | no; EMITTER thresholds not given |
| radial image processing with interpolation from neighbouring radials; dual-polarisation identification; receiver filters | Saltikoff et al. 2016 (citing Peura 2002 and others) | interference spikes | single-radar polar data or raw signal | no |

What the collection shows:

- **Five of the six artefact types have a method that runs on a composite:**
  isolated echoes (Gabella, SPECK), fixed clutter and blocked sectors (long-series
  statistics: `histo_cut`, Wagner et al.), echoes without rain (satellite
  mask), and impossible values, but for these only a threshold whose value the
  literature leaves open.
- **Interference spikes have no composite method in these sources.** The
  dedicated methods need single-radar rays, and the interference changes from
  scan to scan, so a fixed mask does not catch it (Saltikoff et al. 2016).
  In EURADCLIM the Gabella filter, the satellite mask and the static mask
  together reduce it.
- **Part of the cleaning is already in ODYSSEY** (Saltikoff et al. 2019): the
  satellite filter, beam-blockage correction and a clutter filter, since late
  2015. The archive before and after that date is therefore cleaned
  differently. `QIND` is the minimum of the three quality indices of these
  steps, weighted by distance and beam height; this bears on whether `QIND` is
  needed (#19).
- **The Gabella defaults** of wradlib (5 × 5 window, 6 dB, 1.3) are those of
  the original paper, except `n_p` = 6, which the paper leaves within 6–10.
- **No method in these sources removes echoes without rain on a composite
  without satellite data**; RADVOL-QC lists them but treats them only with
  polarimetric variables (2022).
- Gabella and Notarpietro (2002) and Peura (2002) are no longer online at the
  ERAD address; the copies read are Internet Archive snapshots.

### Choice (review of #74)

- **Rule for all of H2** ([roadmap.md](roadmap.md), *Constraints*): every step
  that CIRRUS goes through uses only real-time data, that is the composite and
  masks or statistics computed beforehand from past composites. Satellite
  data, gauges and national products only validate, or make ODYSSEY look like
  CIRRUS. The aim is to match CIRRUS, not to be cleaner than it.
- **Methods:** EURADCLIM: Gabella on each composite, `histo_cut` on annual
  sums; Wagner-style frequency maps for the catalogue. `histo_cut` and the
  frequency maps fit the rule when the mask is computed on past composites and
  applied to new ones.
- **Static mask of the first version** (review of #74, 10/11/2026). On our
  maximum composite, `histo_cut` on the annual sum flags discs that sit on the
  radars: they are the excess near each radar, not clutter (*Catalogue:
  ODYSSEY 2013–2024*). So the static mask is based on the frequency maps
  (Wagner et al. 2012) and on the points above 70 dBZ.
  - **Rule:** ≥ 55 dBZ in at least 1% of the valid times, or > 70 dBZ in at
    least 0.1%. The thresholds are ours (*Static mask: rules in the
    literature*).
  - **Periods:** the mask is computed per period, split at December 2015 and
    August 2018.
  - **Per radar:** each pixel is attached to its nearest radar within 20 km
    and switched on or off with `how/nodes`. The 20 km are ours, not from the
    literature: 31 of the 44 discs of *Catalogue: ODYSSEY 2013–2024* are
    centred within 20 km of a radar.
  - **Fill:** masked pixels are filled as in EURADCLIM.
  - **CIRRUS:** the mask comes from past CIRRUS composites, not from
    ODYSSEY.
  - **CIRRUS: the fixed points of regular clutter** (decided 4/12/2026, with
    Vito; #105, #106). CIRRUS is otherwise used as it is, but its static mask
    is filled: the H2 rule on CIRRUS of July–December 2024, 1,453 pixels
    (1,439 with ≥ 55 dBZ in at least 1% of the times, 254 with > 70 dBZ in at
    least 0.1%), the same as notebook 05, section 10. 1,228 of them lie near
    the Dutch radars, mostly 17–43 km away, and reach 55 dBZ in a median of
    1.7–2.7% of the times in every month of 7–12/2024 and 2.6% in 2025, out of
    sample, against 0.00–0.04% for the other Dutch pixels at a similar distance
    (#106, *Step 3*). On 1–5/7/2024 they hold most of the Dutch excess of CIRRUS
    over ODYSSEY. `scripts/cirrus_static_mask.py` writes the mask to
    `configs/cirrus_static_mask.npz`; `opera_ds.archive.fill_static` fills it
    as `opera_ds.clean.static_fill`. Every masked pixel is always in use: the
    switch by `how/nodes` is left out for CIRRUS, whose radars over these
    pixels are listed throughout. The same mask must be applied to CIRRUS
    before IRENE in operation.
- **Satellite mask:** not in the operational chain, and left out of the
  first version (review of #74: first a result on the composite alone, then
  improvements). A possible later improvement for ODYSSEY 2012–2015 only, to
  judge once the first version shows whether there is a gap before and after
  late 2015 (when the OPERA satellite filter started; Saltikoff et al. 2019).
  It would need the CLAAS-2.1 cloud type, which is available only through
  the CM SAF help desk (`data.md`, CLAAS-3 row).
- **Rolling-window mask** (first refinement after the first version, review
  of #74). The static mask is recomputed on a rolling window of past
  composites, which fits the real-time rule.
  - On CIRRUS 2025, 132 pixels (297 without Gabella) still have ≥ 55 dBZ in
    more than 1% of the times: they are fixed points that the 2024 mask does
    not know (*CIRRUS 2025, out of sample*).
  - A rolling mask would also cover the 57% of the CIRRUS mask pixels that
    are more than 20 km from any radar. These stay on even when the radar
    that sees them is off.
- **Wind turbines** (possible improvement after the first version): if fixed
  points above 70 dBZ remain, turbine positions could check them or give a
  static mask, which the real-time rule allows. Open pan-European sources:
  OpenStreetMap (`generator:source=wind`, ODbL) and the EMODnet offshore wind
  farms; construction dates would be needed for 2012–2024.
- **Calibration drift** (possible improvement after the first version,
  review of #74). Radar hardware ages, and a radar can lose sensitivity for
  months before it is switched off.
  - The monthly statistics would show such a drift where a radar covers the
    area alone.
  - The fixed points above 70 dBZ could serve as stable targets to follow the
    radar's calibration. This is the relative calibration adjustment
    (Silberstein et al. 2008): the 95th percentile of the reflectivity of
    clutter targets is tracked day by day, and it stays within about ±1 dB.
  - Wolff et al. (2015) turn it into a general recipe. The clutter map has
    the cells above 55 dBZ in at least 50% of the scans of one dry day, at
    1–5 km from the radar. Their daily value varies by 0.13 dB (standard
    deviation), and a change of 0.05° in elevation shows as about 0.5 dB.
  - Vaccarono et al. (2016) apply the same idea to two operational C-band
    radars and detect changes of about 2 dB.
  - Both work on single-radar data, not on a composite.
- **Priority:** first a working cleaning on the composite alone (impossible
  values, Gabella, `histo_cut`, frequency maps for the catalogue) on ODYSSEY
  and CIRRUS, with numbers before and after; improvements come after.
- **Interference spikes:** only reduced, but the residual after cleaning is to
  be measured.
- **Gabella:** fits the rule. Its loss of convective rain is to be weighed
  against what it removes of the stationary features of January 2025, with
  the position of the removed pixels, at 2 km and at 1 km on CIRRUS.
  Kept in the first version (review of #74, 10/11/2026). It is most of
  what the first version removes, while it mostly trims the peaks of real
  cells and reduces the spoke edges by only 11%. So every before/after is
  reported with and without Gabella. The final choice is made later, against
  a reference (RADCLIM or VMM, H5).
- **Impossible values:** a threshold fits the rule; 70 dBZ as a cited
  convention (Fluck et al. 2021), separate from the 55 dBZ cap (*Conventions*),
  after counting the pixels between 55 and 70 dBZ and above 70 on ODYSSEY and
  CIRRUS.
- **`QIND`: left out** (review of #74, 10/11/2026). The crops are not redone
  with the quality bands. CIRRUS has no equivalent: its `quality1` is almost
  binary and its meaning is unclear (`data.md`, *Quality fields*). So a mask
  built on `QIND` could not run in the operational chain, and it would make
  ODYSSEY less like CIRRUS, not more.
- **Sea clutter and anomalous propagation:** a seventh type, only for what the
  single-radar processing upstream leaves; the speckle filter on the
  composite, the satellite mask only for ODYSSEY before late 2015.

### Summary: each artefact type, its method and its example

The H2 ticket (#19) asks, for each type of artefact, for a method or a
written reason to leave it. This table collects the answers. The details
and the numbers are in the sections below.

| artefact type | first version | example in the catalogue (notebook 05) | what is left, or why it is left |
|---|---|---|---|
| impossible values | > 70 dBZ set to no rain (Fluck et al. 2021) | values ≥ 100 dBZ at fixed points (sections 3, 4) | 0.2% of the values above 70 dBZ stay, all exactly 70.0 dBZ |
| fixed clutter | static mask: ≥ 55 dBZ in ≥ 1% or > 70 dBZ in ≥ 0.1% of the times, per period and per radar, EURADCLIM fill | fixed points and discs (sections 4, 5) | discs with no radar, probably wind farms: later option |
| interference spikes | Gabella (EURADCLIM) | radial lines in the south-east (sections 4, 8) | spoke edges −11% with Gabella; the rest stays (*Choice*: only reduced) |
| blocked sectors | none | none with sharp edges (section 8) | the maximum composite fills them, and OPERA corrects blockage since late 2015 |
| isolated echoes | Gabella (shape test) | 1.2% of the echo pixel-times of 2023 (section 8) | measured, not yet compared before and after |
| echoes without rain | none in the first version; OPERA's satellite filter upstream since December 2015 | summer excess near the radars until 2015 (section 7) | satellite mask for 2013–2015 as a later option |
| sea clutter, anomalous propagation | Gabella and the static mask | lines over the North Sea (sections 4, 9) | most lines go with Gabella; without it, 30 pixels stay in 2023 |

`QIND` is left out (*Choice*): CIRRUS has no equivalent field, so it could not
run in the operational chain.

### Impossible values: discard threshold in the literature

Asked in the review of #74: an upper limit to discard reflectivity, separate
from the 55 dBZ cap.

| threshold | source | product | condition |
|---|---|---|---|
| above 70 dBZ set to missing | Fluck et al. 2021, section 3.1 | Météo-France and DWD 2D composites, 1 km / 5 min, 2005–2014 (the French mosaic covers much of Belgium) | none; with a neighbour-difference test, a single-scan spike test and a lightning filter; the value is not justified |
| at least 75 dBZ set to missing | Charba and Liang 2005, sections 3–4 | US 2 km national mosaic of maxima | only without lightning; 75 dBZ is the top category of that product |
| median storm maximum 69 dBZ; 26 of 568 storms reached 75 dBZ | Blair et al. 2011 | WSR-88D (S band), giant-hail storms | physical extreme, not a QC rule |
| only lower thresholds | Scovell et al. 2013; OPERA product sheet 2024 | ODYSSEY quality control | none of the OPERA documents gives an upper valid limit |

There is no standard: one unconditional precedent at 70 dBZ, on composites
that cover Belgium, and a conditional one at 75 dBZ. Both lie well above the
55 dBZ cap and well below the values seen in ODYSSEY (100 dBZ and more,
128 dBZ). Any choice is a cited convention, not an established limit (#19).

### Impossible values: counts on ODYSSEY and CIRRUS

Asked in the review of #74 before fixing 70 dBZ. Echo pixels (covered, not
`undetect`) of the Belgian crops on the project PC: ODYSSEY 2023 (2 km,
15 min, 34,408 files) and CIRRUS 2025 (1 km, 5 min, 103,791 files).

| product | echo pixels | 55–70 dBZ | above 70 dBZ | of which ≥ 100 dBZ | files with any pixel above 70 |
|---|---:|---:|---:|---:|---:|
| ODYSSEY 2023 | 1.87 × 10⁹ | 1,415,933 (7.6 × 10⁻⁴) | 47,310 (2.5 × 10⁻⁵) | 28,876 | 10,112 (29.4%) |
| CIRRUS 2025 | 1.98 × 10¹⁰ | 17,806,147 (9.0 × 10⁻⁴) | 488,997 (2.5 × 10⁻⁵) | 27 | 24,287 (23.4%) |

- **Same share above 70 dBZ.** The share above 70 dBZ is the same in both
  products, 2.5 × 10⁻⁵.
- **ODYSSEY's extremes are impossible values; CIRRUS's are not.** In ODYSSEY,
  61% of the pixels above 70 dBZ are at 100 dBZ or more. In CIRRUS almost none
  are (27 pixels).
- **Above 70 dBZ is frequent.** About a quarter of the files of both products
  have at least one pixel above 70 dBZ. Where these pixels lie (hail cores or
  fixed points) is not checked; a frequency map would show it.

### Where the values above 70 dBZ lie

Per-pixel count of the times above 70 dBZ over the same files as the counts
above (exploration script; the arrays are in `results/h2_artefacts/`).

| product | crop pixels ever above 70 dBZ | pixels above 70 dBZ at least 100 times | their share of all the counts |
|---|---:|---:|---:|
| ODYSSEY 2023 (2 km) | 4,465 of 238,522 | 15 (4 of them at least 1,000 times) | 64% |
| CIRRUS 2025 (1 km) | 54,794 of 954,088 | 899 (25 of them at least 1,000 times) | 58% |

![Times above 70 dBZ per pixel, ODYSSEY 2023 and CIRRUS 2025](figures/h2-artefacts/count-gt70-odyssey2023-cirrus2025.png)

- **Fixed points.** In both products most values above 70 dBZ come from a few
  fixed points, which the persistent-point mask of H2 (`histo_cut`) should
  catch. In CIRRUS the darkest points are on and off the Dutch coast. What
  they are is not checked.
- **Lines over the North Sea**, from the Thames estuary and the Channel
  towards the Netherlands, in both products and stronger in CIRRUS. Their
  shape fits shipping lanes, which the RMI poster shows as lines in the
  Jabbeke accumulations (Delobbe and Goudenhoofdt 2014). This is sea clutter
  that reaches the composite, so it belongs to H2. It is an interpretation of
  the map, not checked against ship tracks.
- **Radial lines** in the south-east corner of ODYSSEY, and a radial pattern
  at the east edge of CIRRUS: these look like interference spikes, not
  checked.

### Catalogue: first run on ODYSSEY 2023 and CIRRUS 2025

`notebooks/05-mr-artefacts.ipynb`, section 4, run on the years on the PC
before the 2012–2024 crops. One pass per product and year gives, per pixel:
- the frequency of the reflectivity classes of Wagner et al. (2012, Table 1):
  7–19, 19–28, 28–37, 37–46, 46–55 and ≥ 55 dBZ;
- the annual sum of the Marshall–Palmer rate capped at 55 dBZ;
- the times above 70 dBZ.

`histo_cut` runs on the annual sum with the 5% tails of EURADCLIM.

![Catalogue, ODYSSEY 2023 and CIRRUS 2025](figures/h2-artefacts/catalogue-odyssey2023-cirrus2025.png)

| product | files | annual sum, median (max) | `histo_cut` static clutter | shading |
|---|---:|---:|---:|---:|
| ODYSSEY 2023 | 34,408 | 2,831 mm (231,460 mm) | 8,148 px (3.4%) | 0 |
| CIRRUS 2025 | 103,791 | 2,204 mm (243,028 mm) | 31,851 px (3.3%) | 0 |

- **The annual sums are an index, not rain.** A column-maximum reflectivity
  converted with Marshall–Palmer gives sums far above the rain that falls in
  the region. They serve only as the statistic for `histo_cut`.
- **What `histo_cut` flags.** With 5% tails it flags mostly discs centred on
  the brightest spots of the annual sum, plus the patches on and off the Dutch
  coast. The discs may be the effect of distance from the radar on a maximum
  composite rather than clutter; this is not checked. So the 5% of EURADCLIM,
  set on a rain-rate composite, may be too wide for a maximum-reflectivity
  composite. This is a point for the first version.
- **What the frequency of ≥ 55 dBZ shows:** the lines over the North Sea in
  both products, and radial lines in the south-east of ODYSSEY.

### Catalogue: ODYSSEY 2013–2024

`notebooks/05-mr-artefacts.ipynb`, sections 4–5, on the 2012–2024 crops.
2012 is left out because only 576 of its frames can be read (`data.md`,
*Known problems*).

Under the real-time rule, the `histo_cut` mask of one year is applied to the
next year. So the mask must be stable from year to year.

![histo_cut across years](figures/h2-artefacts/histo-cut-years-odyssey2013-2024.png)

- **How much is flagged.** With 5% tails, `histo_cut` flags 6,042–12,172
  pixels a year as static clutter. It never flags shading.
- **The mask is not stable:**
  - 631 pixels are flagged in all 12 years, and 1,949 in 10 or more;
  - 15,748 pixels are flagged in only 1 to 3 years;
  - of each year's mask, 59–83% was already flagged the year before.
- **What the stable pixels are:** the centres of the discs and the fixed
  points. The outer rings of the discs change from year to year, as rain
  would.
- **The discs sit on the radars** (review of #74). The positions of all the
  radars of `how/nodes` come from the OPERA radar database (`data.md`,
  *Radars in the ODYSSEY composites*). The database adds the UK radars and the
  stopped ones that are missing from the 2025 single-radar files.
  - Of the 44 discs flagged in at least 6 years (at least 20 pixels each), 29
    have their centre within 10 km of a radar and 31 within 20 km.
  - Of the pixels flagged in at least 10 years, 80% lie within 20 km of a
    radar, against 5.5% of the crop.
  - So these discs are the excess of a maximum composite near each radar,
    where the beam is low, and not clutter. With 5% tails, `histo_cut` on the
    annual sum removes rain there.
  - For the first version, the static mask is to be based on the frequency
    maps (Wagner et al. 2012) and on the points above 70 dBZ instead.
- **Discs with no radar** (white squares). 13 discs have their centre more
  than 20 km from any radar of the database, so they come from another
  source: a wind farm, a transmitter or strong clutter. These are the ones
  the static mask must catch.
  - **At sea or on the coast:**
    - north of the Wadden islands, at 54.0 N, 6.5 E and 54.0 N, 6.9 E;
    - off North Holland, at 53.1 N, 4.3 E;
    - off the Belgian coast, at 51.6 N, 2.9 E.
  - **Inland, Netherlands:** 53.0 N, 5.4 E and 52.3 N, 4.9 E.
  - **Ardennes and Luxembourg:** 50.2 N, 5.7 E; 50.0 N, 6.1 E; 49.8 N, 5.1 E.
  - **Alps:** 47.5 N, 10.3 E; 46.7 N, 7.8 E; 46.8 N, 10.4 E; 46.4 N, 9.3 E.
  - What each one is was not checked. Wind-farm positions (*Choice*,
    later improvements) would check the ones at sea and in the Netherlands
    and the Ardennes. The Alpine ones are consistent with mountain clutter.
- **Bug in wradlib 2.9.8.** `histo_cut` fails when its input has NaN: it
  starts from `max()`, not `nanmax()`. In 2013 there are 337 crop pixels that
  are never covered. The notebook therefore passes only the pixels with at
  least one valid time.

### Radars over time: monthly catalogue, ODYSSEY 2012–2024

`notebooks/05-mr-artefacts.ipynb`, section 7 (review of #74). Two sources are
used:
- the same per-pixel statistics as the catalogue, one month at a time (140
  months);
- the radars listed in `how/nodes` (`data.md`, *Radars in the ODYSSEY
  composites*).

For each radar of the OPERA database whose areas lie in the crop (45 radars),
two areas are compared month by month:
- *near*: a disc of 20 km around the radar;
- *far*: a ring at 60–100 km.

The quantity compared is the echo frequency, that is the share of valid
times with at least 7 dBZ. Rain changes from month to month in both areas,
so the near/far ratio follows the radar and its processing more than the
weather. Only months in which the radar is listed on at least 80% of the days
are used.

![Monthly radar statistics](figures/h2-artefacts/radar-monthly-odyssey2013-2024.png)

- **Two steps shared by almost all radars.**
  - **December 2015.** The median near-radar echo frequency over the radars
    falls from 0.42 in November 2015 to 0.22 in December 2015. The far one
    does not fall. Over 12 months before and after, the ratio falls by a
    factor of 0.57. The step matches the change of OPERA's central
    processing in December 2015: satellite filter and beam-blockage
    correction (Saltikoff et al. 2019).
  - **August 2018.** The near frequency falls again, from 0.23 in July to
    0.10 in August 2018. Its cause is not documented. The "2018 satellite
    filter" of ODYSSEY (Radojevic 2024, Table 3; Bouilloud et al. 2024,
    Table 1) is a software version label, not a start date: the satellite
    filter entered production in December 2015 (Saltikoff et al. 2019,
    section 3; Peura et al. 2017), and no central change is reported at
    8/2018 (review of #96, 17/11/2026). The nearest documented changes are
    the members' "best data" input, agreed in 3/2017 and in place for 11
    members by 5/2018 (Saltikoff et al. 2018), and Helchteren entering on
    21/3/2018. Seen from H3, what ODYSSEY lost at 8/2018 are echoes in hours
    that ERA5-Land calls dry (*Are the extra echoes of CIRRUS rain?*).
  - For each radar, the largest change of the ratio was taken (median of 6
    months after against 6 months before). For 25 of the 42 radars with
    enough months, it is a fall that starts in November 2015–April 2016 or in
    July 2018–August 2019.
  - All 21 falls stronger than a factor of 0.6 start in these two windows.
  - The UK and Swiss radars, at the edges of the crop, change less (falls
    of 0.76–0.87) or rise. Rises are also found in 2014 for `frabb`, `frtro`
    and `frtre`, and in January 2015 for `defld`.
- **Summer echoes near the radars until 2015.** In 2014 and 2015 the
  near-radar echo frequency reaches about 0.45 in summer, against 0.14–0.16
  far away. This summer excess almost disappears after December 2015. It
  fits echoes without rain near the radars that the satellite filter
  removes. It is the example of this artefact type for the catalogue.
- **Since 2019 the near/far ratio is about 1.2 all year** (median of the
  radars, summer and winter). In 2014–2018 it was 1.4–3.1, with 2.8–3.1 in
  the summers of 2014, 2015 and 2018.
  So the near-radar discs of the yearly catalogue belong mostly to
  2013–2018.
- **Consequence.** ODYSSEY is three products in a row: before December
  2015, from December 2015 to July 2018, and from August 2018. A mask or
  correction computed over one period does not apply to another. This
  supports a per-period catalogue, and the later satellite-mask option for
  the years before late 2015 (*Choice*).

### Period boundaries: change-point procedure (H9, plan of 3/12/2026)

The boundaries above are an exploratory reading. H9 (#103) replaces them with
a declared procedure on the same near/far series. Planned in review of #107
(3/12/2026) and run on 15–16/12/2026 (results below, after the checks);
summaries of the sources in `docs/sources/`.

1. **Breaks per radar.** A maximal test (SNHT, Alexandersson 1986, or the
   penalised maximal t of Wang et al. 2007), with critical values from Monte
   Carlo AR(1) series with each series' lag-1 correlation. SNHT dates the last
   month of the old level (Alexandersson 1986, p. 663), so the new period
   starts the month after.
2. **Do the dates cluster across radars?** Event coincidence analysis
   (Donges et al. 2016): the aggregated coincidence rate over pairs of radars
   (section 2.2), with a symmetric window ±ΔT, against a Monte Carlo null that
   keeps each radar's number of breaks (section 3). Where possible the
   surrogate dates come from AR(1) series without breaks run through the same
   detector (section 2.3.3), so that the null keeps the preference of SNHT
   for the ends of the series (Wang et al. 2007, figure 3). Joint
   segmentation was set aside: its authors do not run it automatically
   (Mestre et al. 2013, sections 2.5 and 3.1).
3. **Boundary dates and their interval.** Following Menne and Williams 2009,
   section 3e:
   - each detected date gets a 95% interval from the spread of the SNHT date
     in the AR(1) Monte Carlo of step 1, with one step of the size and noise
     observed at that radar (the spread is narrower for larger steps, their
     figure 2);
   - dates of different radars are merged: the documented date (12/2015,
     Saltikoff et al. 2019) takes every break whose interval contains it,
     then the most common date of the breaks left, and so on (as run, step 3
     below; plain overlap, planned here first, would chain everything).

   Three choices are **ours, not in the sources read**:
   - applying the merge of section 3e, made for the difference series of one
     station, to the breaks of different radars, and the reading of its
     words above, with the tie rule;
   - the intersection of the intervals of a cluster says where its members
     agree with the boundary; the spread of the member dates goes beside it
     (step 3 below);
   - ΔT of step 2 is the median half-width of the date intervals of step 1,
     so that the window of the test matches the dating uncertainty (Donges et
     al. 2016 suggest a symmetric window for uncertain dates, without a rule
     for its width).

**Checks against the data (far ring).** The far ring takes every pixel at
60–100 km, with no exclusion near other radars, and ODYSSEY keeps the maximum
of the contributing bins (Radojevic 2024), so where another radar is 40–120 km
away the ring also holds part of that radar's near disc (23 of the 43 radars
of the crop, review of #107). Step 1 is run with the current ring and with a
cleaned one (pixels within 20 km of any other radar active that month
dropped, or only pixels whose nearest radar is this one); step 2 is reported
over all pairs and over the pairs more than about 200 km apart.

First checks (4/12/2026, `notebooks/11-mr-far-ring.ipynb`):
- ODYSSEY does not record which radar gives each pixel: the 408 whole files of
  1–5/7/2024 hold only `DBZH`, `QIND` and `how/nodes`. The ring can be cleaned
  only by distance.
- 23 of the 43 radars of the crop have a neighbour 40–120 km away, 21 of them
  active in the same months. Dropping the pixels within 20 km of another active
  radar keeps 90–100% of the far ring (median over the active months); keeping
  only the pixels whose nearest active radar is this one keeps a median of 56%,
  down to 7% (`chppm`).
- 807 of the 903 pairs of radars of the crop are more than 200 km apart.
- A first look with the exploratory rule of notebook 05 (largest change of the
  6-month medians, not the H9 test): the date of the largest change moves by
  more than 2 months for 2 of 42 radars with the first cleaned ring and 7 with
  the second; among the falls stronger than ×0.6 only `nldhl` moves (with the
  second ring). So the choice of ring matters for a few radars, which the run
  of step 1 with both rings will show.

A break seen in several neighbours could be assigned to one radar by the
attribution of Menne and Williams 2009 (section 3d), if the checks show that
the mix matters.

**Choices for the run (#107, 15/12/2026).** Proposed on #107 and run after the
meeting of 15/12/2026; to be run again if the review changes any of them.
- SNHT as the per-radar test (Alexandersson 1986; Wang et al. 2007, section 2),
  not the penalised maximal t: steps 2 and 3 are built on the SNHT date.
- Several breaks by the stepwise search of Wang 2008 (section 3, figure 6),
  with a minimum segment of 5 months, as RHtests (Wang 2008, p. 2425).
- Critical values and p-values: the maximal statistic on 10,000 AR(1) series
  with the segment's length and lag-1 autocorrelation, nominal level 5%. The
  number of series is ours.
- The autocorrelation comes from the residuals of the fit with the breaks
  found so far. **Ours:** Wang 2008 (procedure 1) also puts the candidate in
  the fit, but on AR(1) series of 122 values without breaks this gives a
  false-alarm rate of 5.6–12.7% over the observed autocorrelations, against
  3.2–4.3% without the candidate (*Power* below; `period_breaks.py power`,
  1,000 series each; a first run on 15/12/2026, 500 series, gave 7.0–14.4%
  against 4.4–7.4%).
- 12/2015 is also tested as a documented break: t test on the prewhitened
  series (Wang 2008, type 0; WMO 2020, section 3.2.1), **on the segment
  between the neighbouring detected breaks**, as the remove phase tests each
  break (review of #107, 16/12/2026). On the whole series a later step also
  moves the mean after the split: with one step of −0.48 at month 70 only,
  the test at month 32 fired in 94% of 200 AR(1) series (Federico's check).
  **Ours:** a detected break whose 95% interval contains 12/2015 is the
  documented change itself and does not bound the segment
  (`breaks.documented_segment`); with fewer than 5 months on a side the date
  is not tested.
- The tested series is the natural log of near/far minus its calendar-month
  means (Wang 2008, section 5). Months with no echo in the disc or in the ring
  are left out (ours; none in the run).
- Interval of a date: 2,000 AR(1) series with one step of the observed size,
  noise and autocorrelation at the detected position; the 2.5–97.5%
  percentiles of the SNHT date (number of series ours).
- Step 2: 1,000 surrogate sets (Donges et al. 2016, section 3), dates either
  uniform or where the detector puts breaks in AR(1) series without any.

Code: `opera_ds/breaks.py`, `scripts/period_breaks.py`; output in
`results/h9_periods/` (`series.csv`, `breaks.csv`, `breaks_leaveout.csv`,
`power.json`, `coincidence.csv`, `boundaries.csv`, `boundaries_by_country.csv`,
`boundary_members.csv`), all written by `period_breaks.py`.

**Series.** 45 radars, 135 months (4/2013–6/2024), 4,676 radar-months; 42
radars with at least 10 months (twice the minimum segment) are tested. The
median near-radar frequency falls from 0.42 to 0.22 at 12/2015 and from 0.23
to 0.10 at 8/2018, as in *Radars over time*.

**Step 1, breaks per radar (current ring).**
- 45 breaks in 34 of the 42 radars; 8 radars have none (`behel`, `chalb`,
  `chppm`, `deasb`, `defbg`, `nldbl`, `uking`, `ukthu`). Median lag-1
  autocorrelation 0.42, median residual standard deviation 0.22.
- **First window:** 12 radars have a break between 6/2015 and 6/2016 (8 of
  them German), median factor 0.67. This is what confirms 12/2015.
- **The t test at 12/2015, on its segment** (21/12/2026): significant
  (p < 0.05) in 17 of the 33 radars tested.
  - Not tested: 8 radars whose series start after 12/2015, and `denhb`, whose
    break at 1/2016 has an interval of that month only and leaves one month
    after the split.
  - Significant: 7 of the 8 German radars of the first window (all but
    `denhb`), `bewid`, `frniz`, `ukche`, `ukcle`, `ukjer`, and 5 French radars
    with p between 0.02 and 0.05.
  - Not significant: 6 of the 11 French radars, 4 British, `bejab`, `defld`,
    `dehnr`, `deumd`, `nldbl` and `nldhl`. Most of them have no break near
    12/2015.
  - On the whole series the count was 29 of 34, inflated by the later step.
- **Second window: the dates are in 2019, not at 8/2018.** 26 radars have a
  break between 6/2018 and 12/2019, median factor 0.62. Their dates: German
  radars 8/2019 (9 of 10, one 12/2018); French 2/2019–3/2019 (9 of 11, two
  8–9/2018); Dutch 12/2018 and 2/2019; Belgian 7/2018 and 2/2019; one British
  radar 8/2019.
- **Why not 8/2018:** in several radars the near/far log ratio rises over
  2/2018–7/2018 (a summer excess, +0.5 to +1.2 after removing the
  calendar-month means for `frtra` and `nldhl`), drops back at 8/2018 and
  falls again in early 2019. This is a reading of three series, not a test;
  the summer excess of 2018 is the one noted in *Radars over time*.
- **The bump does not move the dates (check of 16/12/2026).** The literature
  calls a short shift that soon returns a "platform": two breaks of opposite
  sign close together (Venema et al. 2012, p. 91). An outlier left in a
  series gives the same pair, which is why quality control comes before
  homogenisation (WMO 2020, section 1.4, p. 6, and section 5.3, remark 2,
  p. 44). So step 1 was run again on the current ring with 2/2018–7/2018 left
  out of every series, as outliers
  (`period_breaks.py step1 --leave-out 2018-02:2018-07 --rings current`,
  `breaks_leaveout.csv`).
  - Result: 49 breaks in 32 radars, 16 of them in 6/2015–6/2016 and 23 in
    6/2018–12/2019, median factor 0.72.
  - The second window is still in 2019: German radars 8/2019 (10), French
    2/2019–4/2019 (10), one Dutch 2/2019, one British 8/2019. One radar
    breaks at 8/2018 (Belgian). With 2/2018–7/2018 left out, a fall inside
    that gap can only be dated 8/2018, the first month after it, so that
    date says nothing about the month of the change.
  - So the bump is not why SNHT dates the second step in 2019: once it is
    left out, the lasting fall still starts in 2019, with one date per
    country. The cause of these dates is outside this ticket (#103, *Out of
    scope*).
- Seven breaks fall outside both windows: `chdol` 7/2020 and `chwei` 10/2020
  (factors 0.92 and 0.89), `ukche` 12/2013, `ukham` 10/2013, `ukjer` 12/2014
  and two rises or falls in 2014 (`denhb` ×1.70 at 5/2014, `deumd` ×0.52 at
  12/2014).
- **The far ring changes few dates.** With `drop20`, 45 breaks in 34 radars,
  all at the same radar and month but two: `denhb` loses 5/2014 and `nldhl`
  gains 6/2015 (13 breaks in the first window, 26 in the second). With
  `nearest`, 40 breaks in 29 radars (12 and 25 in the windows); the counts per
  month in the two windows move by at most 2.
- Median half-width of the date intervals, in calendar months (since
  21/12/2026; before, in positions of the series, which differ where months
  are missing): 11.5 months (`current`), 12.0 (`drop20`), 10.5 (`nearest`).

**Power** (`period_breaks.py power`, `power.json`, 21/12/2026): AR(1) series
with the median length (122 months), autocorrelation (0.42) and residual
noise (0.22) of the tested radars (current ring); the steps are the median
step and position of the breaks in each window (log −0.40 at month 27 and
−0.48 at month 65). 1,000 series per case.
- **False alarms over the observed range of the autocorrelation** (its
  minimum, quartiles and maximum), against the binomial 95% band around 5%,
  3.65–6.35%:

  | autocorrelation | −0.04 | 0.28 | 0.42 | 0.55 | 0.72 |
  |---|---|---|---|---|---|
  | as run | 3.2% | 3.6% | 3.5% | 3.7% | 4.3% |
  | candidate in the fit (Wang 2008, procedure 1) | 5.6% | 7.5% | 7.9% | 8.6% | 12.7% |

  As run, the test is slightly conservative: three of the five rates are
  just below the band, none above it. With the candidate in the fit, four
  are above it.
- **With the two median steps:** each is found within ±2 months in 66% and
  81% of the series, within ±6 months in 84% and 93%; 2.1 breaks are found on
  average. 28% of the series also get a break more than 6 months from both
  true ones (a true break dated far off, or an extra one).
- **With half these steps:** 15% and 36% within ±2 months, 24% and 52%
  within ±6.

**Step 2, do the dates cluster?** ΔT is the median half-width of step 1.

| ring | ΔT (months) | pairs | rate | null mean (detector) | null 95% | p |
|---|---|---|---|---|---|---|
| current | 11.5 | all 861 | 0.43 | 0.18 | 0.20 | 0.001 |
| current | 11.5 | > 200 km, 771 | 0.42 | 0.18 | 0.21 | 0.001 |
| drop20 | 12.0 | all 861 | 0.45 | 0.19 | 0.22 | 0.001 |
| drop20 | 12.0 | > 200 km, 771 | 0.44 | 0.19 | 0.22 | 0.001 |
| nearest | 10.5 | all 861 | 0.43 | 0.14 | 0.17 | 0.001 |
| nearest | 10.5 | > 200 km, 771 | 0.41 | 0.14 | 0.17 | 0.001 |

With uniform dates the null is slightly lower (0.14–0.18) and p is the same.
Run again on 21/12/2026 with ΔT in calendar months (16/12/2026: ΔT 10.0, 10.5
and 9.75, rates 0.39–0.43, the same p).
p = 0.001 is the smallest value 1,000 surrogates can give: no surrogate set
reached the observed rate. So the break dates cluster across radars, also
between radars that share no pixel.

**Step 3, the boundaries (16/12/2026; Federico on #107).** Run as agreed on
3/12/2026 (`period_breaks.py step3`, `boundaries.csv`,
`boundaries_by_country.csv`, `boundary_members.csv`; run again after the
review of #107 on 21/12/2026, same boundaries).
- **How the dates are merged** (`breaks.merge_dates`). Menne and Williams
  (2009, section 3e) merge the dates found in several difference series of
  one target station into one date at that station, and give the rule in
  words only. **Ours:** applying it to the breaks of different radars, and
  this reading of it:
  - the documented 12/2015 first takes every break whose 95% interval
    contains it;
  - then, among the breaks left, the most common date takes every break
    whose interval contains it, and so on until no break is left;
  - a tie between two dates goes to the one whose interval takes more
    breaks, then to the earlier one.
- **Why not plain overlap.** Joining every pair of overlapping intervals,
  one after the other, would make a single cluster from 10/2013 to 10/2020.
  The interval of `ukham` (9/2013–7/2022) overlaps all the others.
- **What the intersection of the intervals says.** The intervals of a
  cluster all contain its boundary, so their intersection is never empty
  (the union, flagged, of the plan of 3/12/2026 is not needed). But it says
  where the members **agree** with the boundary, not how well the boundary
  is known. When the radars break on different dates, it closes in around
  the winning month: the B/C intersection 8/2019–9/2019 holds the French
  breaks of 3/2019 (review of #107). So the spread of the member dates is
  given beside it. The uncertainty of the boundaries per country is for
  #120.

| ring | boundary | members agree | member dates | breaks | radars | median factor |
|---|---|---|---|---|---|---|
| current | **12/2015** (documented) | 10/2015–4/2016 | 10/2013–3/2016 | 13 | 13 | 0.71 |
| current | **8/2019** | 8/2019–9/2019 | 8/2018–10/2020 | 25 | 25 | 0.69 |
| drop20 | **12/2015** (documented) | 11/2015–4/2016 | 10/2013–3/2016 | 15 | 15 | 0.69 |
| drop20 | **8/2019** | 1/2019–9/2019 | 8/2018–7/2020 | 24 | 24 | 0.67 |
| nearest | **12/2015** (documented) | 11/2015–3/2016 | 12/2013–3/2016 | 13 | 13 | 0.67 |
| nearest | **3/2019** | 1/2019–8/2019 | 8/2018–8/2019 | 24 | 24 | 0.63 |

The date is the first month of the new level. There is no p-value per
boundary: the p = 0.001 of step 2 is for the clustering of all the break
dates of a ring.

**Members of the A/B cluster** (current ring, months from 12/2015,
`boundary_members.csv`):
- 11 of the 13 are within ±3 months: `deboo`, `deoft`, `deneu` −1, `ukcle` −2,
  `demem`, `bewid`, `deess`, `detur` +1, `deemd` +2, `frniz`, `ukjer` +3.
- Two are far: `ukham` 10/2013 (−26) and `ukche` 12/2013 (−24). Their
  intervals are wide (9/2013–7/2022 and 9/2013–12/2018), so they contain
  12/2015.
- `denhb` 1/2016 stays out: its interval is 1/2016 only, which does not hold
  12/2015, so it forms a cluster of its own.
- The median factor is 0.71 with all 13, 0.69 with the 11 near ones.
- `drop20`: 13 of 15 within ±6 months; `nearest`: 12 of 13.

Small clusters left over in the current ring:
- 12/2014 (2 radars);
- 7/2018 (`bejab` 7/2018 and `dehnr` 12/2018);
- single breaks: `denhb` 5/2014 and 1/2016, `nldhl` 2/2019.

- **The boundary between A and B is 12/2015**, as documented (Saltikoff et
  al. 2019), with every ring.
- **The boundary between B and C is not 8/2018. It falls in 2019**, at
  8/2019 or 3/2019 depending on the ring, and its interval ends at 8–9/2019
  with every ring.
  - The two candidate months come from two countries. In the 2019 cluster
    of the current ring, the most common date per country (with the
    intersection of their intervals) is:
    - France 3/2019 (11 radars, 9/2018–9/2019, median factor 0.52);
    - Germany 8/2019 (9 radars, 12/2018–5/2020, median factor 0.74);
    - one radar each for Belgium (2/2019), the Netherlands (12/2018) and the
      United Kingdom (8/2019); two Swiss radars, 7/2020.
  - The rule picks the single most common month. The German radars all break
    at 8/2019, while the French ones spread over 8/2018–4/2019 (7 at 3/2019,
    3 at 2/2019). So 8/2019 wins in the current and `drop20` rings (10
    breaks against 7). In the `nearest` ring the two months tie at 8 breaks
    each, and 3/2019 wins because its interval takes more breaks (the
    tie-break of `merge_dates`). **So on the `nearest` ring one break moving
    by one month flips B/C between 3/2019 and 8/2019.**
  - Per country, `boundaries_by_country.csv` lists every month with the top
    count, so a tie is shown, not broken. Ties: Germany at A/B (11/2015 and
    1/2016, 3 radars each), the United Kingdom at A/B (four months, one each),
    Switzerland at B/C (7/2020 and 10/2020), the Netherlands at B/C on the
    `nearest` ring (12/2018 and 2/2019).
- As the ticket says (*Out of scope*), the boundary moving is a *Problem*
  issue on H3 (#20) with the dates per country, not a change to the H3
  offsets here: [#120](https://github.com/fedro86/DECADE/issues/120).

### Catalogue: isolated echoes, blocked sectors, spokes

`notebooks/05-mr-artefacts.ipynb`, section 8. These complete the catalogue with
one example per artefact type.

**Isolated echoes, ODYSSEY 2023.**
- **Definition.** An echo pixel is isolated when its echo region has at most
  11 pixels (echoes above 0 dBZ, 8-connected). This is the size below which
  Gabella's shape test removes a region, as in section 1 of the notebook.
- **How common.** 1.2% of the echo pixel-times are isolated. The share is
  1.9% within 20 km of a radar, 1.5% at 20–60 km, and 0.9% beyond 60 km.
- **Where they lie:**
  - in rings and radial lines around the radars;
  - along the edge of a radar's coverage (an arc in the north-west);
  - rarely next to the two Dutch radars, where the centre stays empty.

![Isolated echoes, ODYSSEY 2023](figures/h2-artefacts/isolated-echoes-odyssey2023.png)

**Blocked sectors and spokes.** These follow the azimuth test of Wagner et al.
(2012, section 3).
- **Data.** The echo frequency (≥ 7 dBZ) of the last period, September 2018 –
  June 2024. For each radar, the median of each 1° azimuth is taken in a ring
  at 20–80 km.
- **No blocked sector.** The profiles of the 39 radars on in that period
  show no wedge with fewer echoes and sharp edges. The azimuths below 90%
  of a radar's median form broad, smooth dips. The deepest is that of
  `chwei` (Weissfluhgipfel), whose frequency falls to about half over the
  eastern and southern azimuths, towards the inner Alps. This fits shielding
  by the terrain, but it cannot be told apart from the climate there.
- **Why.** The maximum composite fills a blocked sector of one radar with
  the echoes of its neighbours. OPERA has also corrected beam blockage
  centrally since late 2015 (Saltikoff et al. 2019). `histo_cut` found no
  shading either. So for blocked sectors the reason to leave them is written
  here.
- **Spoke residual.** On the 2023 annual sum, I counted the edges where two
  adjacent azimuths differ by more than 10% (Wagner's spoke-edge rule) over
  the 39 radars of the crop listed on at least half of the days of 2023. The
  numbers before and after cleaning are in *First version on ODYSSEY 2023
  (prototype)*. One year of rain also makes such edges, so the count after
  cleaning is an upper bound of the spokes left (interference included).

### Static mask: rules in the literature

For the static mask of the first version (*Choice*), our sources give these
rules on long series of echo frequency:
- **OPERA central quality control** (Scovell 2013; Saltikoff et al. 2019). A
  bin is rejected when its normalised monthly echo count exceeds a
  threshold: 60% as the network's first guess, 90% at the start. In a UK
  gauge trial the Peirce skill scores were 0.60 at 60% and 0.59 at 90%. It
  runs on single-radar data before compositing, and month by month.
- **RADVOL-QC TURBINE** (Ośródka et al. 2022). Echoes are accumulated over
  dry time steps for a few months, then a radar-specific threshold is
  applied, followed by editing by hand. No threshold values are given.
- **Wagner et al. (2012).** An area is drawn by hand around each clutter
  source, and the obvious pixels inside it are flagged by threshold. A 2 km
  buffer is added, and pixels inside the 95% interval of the frequency
  distribution are kept as clean. No threshold values are given.
- **EURADCLIM `histo_cut`.** Ruled out for our composite (*Catalogue: ODYSSEY
  2013–2024*).

I applied the OPERA rule (monthly echo frequency ≥ 7 dBZ above 60%) to the
monthly catalogue:

| period | months | pixels above 60% per month, median (max) | of them within 20 km of a radar | pixels above 90%, median |
|---|---:|---:|---:|---:|
| 4/2013–11/2015 | 32 | 2,040 (5,120) | 69% | 465 |
| 12/2015–7/2018 | 32 | 16 (3,327) | 70% | 0 |
| 8/2018–6/2024 | 72 | 0 (1,374) | 89% | 0 |

The rule finds almost nothing after 2015. So on our composite most of what
it targets was already removed upstream, and what it flags before December
2015 is mostly the near-radar excess.

**Rule of the first version** (proposed and agreed in the review of #74,
10/11/2026). Per period, a pixel is static clutter when either condition
holds:
- ≥ 55 dBZ in at least 1% of its valid times (the top class of Wagner et al.
  2012, above the 55 dBZ cap of Imhoff et al. 2020);
- \> 70 dBZ in at least 0.1% of its valid times (Fluck et al. 2021).

**The two thresholds, 1% and 0.1%, are ours.** They do not come from the
literature; they are set on our data:
- **Rain far from the radars.** More than 60 km from any radar, rain makes
  ≥ 55 dBZ in at most 0.12–0.22% of the times (99.9th percentile of those
  pixels in each period). 1% is 4.5 to 8 times higher.
- **Wolff's rule as published** (≥ 55 dBZ in ≥ 50% of the scans of a dry
  day) flags 1, 0 and 0 pixels in the three periods. OPERA already removes
  this kind of permanent clutter.
- **Fill rule.** A masked pixel is not set to no rain. Its value is
  replaced by the inverse-distance interpolation (power 2) of at most 4
  nearest clean neighbours, and only where that value is lower than the
  original (EURADCLIM, Overeem et al. 2023, section 3.3). EURADCLIM does
  this on hourly sums; the first version does it on each composite. The
  prototypes apply it in their before/after numbers.

| period | pixels flagged | ≥ 55 dBZ in ≥ 1% | > 70 dBZ in ≥ 0.1% | within 20 km of a radar | discs with no radar touched |
|---|---:|---:|---:|---:|---:|
| 4/2013–11/2015 | 763 | 560 | 221 | 58% | 6 of 13 |
| 12/2015–7/2018 | 664 | 631 | 78 | 72% | 5 of 13 |
| 8/2018–6/2024 | 231 | 205 | 109 | 52% | 5 of 13 |

- **Near the radars.** The pixels close to the radars are close-range ground
  clutter at high reflectivity. They are not the weak-echo excess that makes
  the discs.
- **Discs with no radar.** The rule touches only 5 or 6 of the 13. Their
  echoes are frequent but weaker, which points to wind farms. A second rule
  (a pixel far above its neighbours in a frequency map, as Wagner et al. 2012
  do by hand) or the wind-farm positions of *Choice* would catch them. Both
  are left for after the first version.
- **Per radar** (review of #74). Each masked pixel is attached to the
  nearest radar of `how/nodes` within 20 km, and is on only when that radar
  is listed. The other masked pixels stay on, including those of the discs
  with no radar.
  - The 20 km are ours, like the 1% and the 0.1%: 31 of the 44 discs of
    *Catalogue: ODYSSEY 2013–2024* are centred within 20 km of a radar.

### Cleaning code (`opera_ds/clean.py`)

The first version is coded in `opera_ds/clean.py`, as the prototypes of notebook 05 describe it, with Gabella as a switch (review of #74):
- `clean_composite(dbz, static, listed, gabella=True)`:
  1. > 70 dBZ to no rain;
  2. Gabella, when `gabella` is true;
  3. the static mask, with the radars `listed` in `how/nodes` for that time.
- `StaticCounts`: per-pixel counts on past composites (valid times, ≥ 55 dBZ, > 70 dBZ) and the mask rule.
- `StaticMask`: the fill tables and the radar each masked pixel belongs to (within 20 km).
- `static_fill`: the EURADCLIM fill.
- `odyssey_period`: the three periods of ODYSSEY.

`tests/test_clean.py` checks the steps on synthetic fields:
- an impossible value is removed;
- the Gabella switch removes an isolated spike only when on;
- the coverage is kept;
- the mask rule flags the right pixels;
- the fill only lowers;
- a masked pixel is switched with its radar;
- in the full chain, the core of a smooth rain cell is kept.

On ODYSSEY 2023, with the mask of 8/2018–12/2022, the code gives the shares of the prototype:
- with Gabella: 5.60% of the rain index removed, 8.12% of the convective part, 1.39% of the stratiform part (prototype 1.38%);
- without Gabella: 0.73%, 1.14% and 0.03%.

### First version on ODYSSEY 2023 (prototype)

`notebooks/05-mr-artefacts.ipynb`, section 9. This is an exploration of the
*Priority* above, before the code in `opera_ds`. Each 15 min composite of
2023 goes through three steps, in this order:

1. **Impossible values:** echoes above 70 dBZ are set to no rain.
2. **Gabella:** the cells it flags are set to no rain, as in EURADCLIM.
3. **Static mask:** the proposal of *Static mask: rules in the literature*,
   computed on 8/2018–12/2022. That is the third period, before 2023, as the
   real-time rule requires.
   - It has 250 pixels, 25 of them in Belgium.
   - Each pixel belongs to its nearest radar within 20 km, and is on only on
     the days that radar is listed in `how/nodes`.
   - The rain of a masked cell is replaced by the inverse-distance mean of its
     4 nearest unmasked cells, but only when that mean is lower. EURADCLIM
     does this on hourly sums; here it is done on each composite.

Settings:
- **Rain:** Marshall–Palmer, capped at 55 dBZ, from 7 dBZ (Imhoff et al.
  2020).
- **Classes:** Steiner on the original field at 2 km.
- **Belgium:** cells at least half inside the Natural Earth mask.

![First version, ODYSSEY 2023](figures/h2-artefacts/first-version-odyssey2023.png)

Every before/after is given with and without Gabella (review of #74).

| Gabella | pixels | > 70 dBZ | Gabella | static mask | total |
|---|---|---:|---:|---:|---:|
| with | all | 0.16% | 5.12% | 0.32% | 5.60% |
| with | convective | 0.25% | 7.36% | 0.51% | 8.12% |
| with | stratiform | 0.00% | 1.37% | 0.02% | 1.38% |
| without | all | 0.16% | — | 0.57% | 0.73% |
| without | convective | 0.25% | — | 0.89% | 1.14% |
| without | stratiform | 0.00% | — | 0.03% | 0.03% |

The table gives the share of the 2023 rain, as an index, that each step
removes. Without Gabella the static mask removes more (0.57% against 0.32%),
because with Gabella part of the same pixels is already gone.

| | with Gabella | without Gabella |
|---|---:|---:|
| Belgium, annual sum removed | 8.4% | 0.5% |
| pixels with ≥ 55 dBZ in > 1% of the times (166 before) | 2 | 30 |
| pixels with ≥ 55 dBZ in > 0.1% of the times (1,984 before) | 577 | 1,730 |
| spoke edges (1,839 before) | 1,629 | 1,836 |

- **Belgium, with Gabella.** 8.4% of the annual sum is removed: from 3,765
  to 3,447 mm, as an index.
- **Which echoes are kept (with Gabella):**
  - above 70 dBZ, 0.2% are kept; the 101 left are exactly 70.0 dBZ;
  - 55–70 dBZ: 72% kept;
  - 40–55 dBZ: 94% kept;
  - 20–40 dBZ: 98% kept;
  - 0–20 dBZ: 94% kept.
- **Strong echoes that repeat** (≥ 55 dBZ):
  - pixels with them in more than 0.1% of the times: from 1,984 to 577;
  - pixels with them in more than 1% of the times: from 166 to 2;
  - the North Sea lines and most fixed points go;
  - part of the radial lines in the south-east stays.
- **No holes around the radars.** The annual sum after cleaning keeps the
  discs: they are the near-radar excess, a matter of harmonisation with
  CIRRUS, not of cleaning.
- **What stays:**
  - some of the discs with no radar, as expected (*Static mask: rules in the
    literature*);
  - the radial lines.
- **Spoke residual** (39 radars, as in *Catalogue: isolated echoes, blocked
  sectors, spokes*): 1,839 edges before, 1,632 after Gabella and 1,629 after
  the static mask; 1,836 without Gabella. Gabella removes 11% of the edges;
  the static mask almost none.
- **Without Gabella** the first version removes only the values above 70 dBZ
  and the masked fixed points. Most of the North Sea lines stay: 30 pixels
  remain with ≥ 55 dBZ in more than 1% of the times. The choice between the
  two is made later, against a reference (RADCLIM or VMM, H5; *Choice*).
- **Gabella and real rain.** Over the year, Gabella removes 7.36% of the
  convective rain. That is more than the 4.9% on the five summer days of
  *Gabella filter at 2 km and 1 km*, because here the share also includes the
  fixed points that Steiner classes as convective. This number is to be read
  together with the trimming of real cells noted there.
- **The same on the two earlier periods** (section 9). One year of each
  period is cleaned with a mask computed on the months of that period
  before the year, as the real-time rule requires:
  - 2015 uses a mask from 4/2013–12/2014 (490 pixels);
  - 2017 uses a mask from 12/2015–12/2016 (782 pixels).

  | year | Gabella | > 70 dBZ | Gabella | static mask | total (index) | Belgium | median pixel | pixels ≥ 55 dBZ in > 1% |
  |---|---|---:|---:|---:|---:|---:|---:|---:|
  | 2015 | with | 0.22% | 24.11% | 2.36% | 26.69% | 25.1% | 5.0% | 543 → 22 |
  | 2015 | without | 0.22% | — | 11.21% | 11.43% | 4.2% | 0.1% | 543 → 191 |
  | 2017 | with | 0.46% | 15.30% | 1.83% | 17.59% | 26.2% | 4.4% | 516 → 18 |
  | 2017 | without | 0.46% | — | 6.43% | 6.89% | 11.4% | 0.3% | 516 → 143 |
  | 2023 | with | 0.16% | 5.12% | 0.32% | 5.60% | 8.4% | 3.4% | 166 → 2 |
  | 2023 | without | 0.16% | — | 0.57% | 0.73% | 0.5% | 0.0% | 166 → 30 |

  - **Earlier periods need more cleaning.** In 2015 and 2017 the total
    removed is 3 to 5 times that of 2023, with and without Gabella. This
    matches the three products of *Radars over time*.
  - **The total is dominated by a few pixels.** The median pixel loses only
    3–5% of its annual sum with Gabella, and 0.0–0.3% without. So most of
    what is removed comes from a few strong fixed points: in 2015 and 2017
    there are over 500 pixels with ≥ 55 dBZ in more than 1% of the times.
    So the large shares of 2015 and 2017 do not mean that a quarter of the
    rain is lost; how much real rain is lost is to be measured against a
    reference (H5).
  - **Without Gabella, the static mask leaves many fixed points:** 191 such
    pixels in 2015 and 143 in 2017. With Gabella, 22 and 18 are left.
- **The earlier prototype with `histo_cut` of 2022** (section 6, ruled out)
  removed 9.15% of the rain (12.86% of the convective rain). It left dark
  rings and holes around several radars, where real strong echoes of 2023
  were lowered together with the clutter.

### First version on CIRRUS, July–December 2024 (prototype)

`notebooks/05-mr-artefacts.ipynb`, section 10 (review of #74). These are the
same steps as on ODYSSEY, with the static mask computed on CIRRUS itself, as
the operational chain would do. CIRRUS starts on 1/7/2024, so here the mask
comes from the same six months: the test is in-sample. Applied to later
months, as the real-time rule requires, it would be out of sample.

- **Data.** 48,939 crops at 1 km and 5 min. The radars come from `how/nodes`
  of the CIRRUS crops, placed with the OPERA radar database. Steiner classes
  are computed on the 2 km grid, as in section 1.
- **Mask.** 1,453 pixels at 1 km, 269 of them in Belgium.
  - 1,439 pixels have ≥ 55 dBZ in at least 1% of the times, and 254 have
    > 70 dBZ in at least 0.1%.
  - 43% of the mask pixels lie within 20 km of a radar.
  - Far from the radars, rain makes ≥ 55 dBZ in at most 0.20% of the times
    (99.9th percentile), as on ODYSSEY. So the threshold of 1% transfers
    to CIRRUS.

![First version, CIRRUS 7-12/2024](figures/h2-artefacts/first-version-cirrus2024.png)

| Gabella | pixels | > 70 dBZ | Gabella | static mask | total (index) |
|---|---|---:|---:|---:|---:|
| with | all | 0.06% | 3.24% | 2.49% | 5.80% |
| with | convective | 0.10% | 4.43% | 3.80% | 8.33% |
| with | stratiform | 0.00% | 1.00% | 0.02% | 1.02% |
| without | all | 0.06% | — | 3.21% | 3.27% |
| without | convective | 0.10% | — | 4.89% | 4.99% |
| without | stratiform | 0.00% | — | 0.03% | 0.03% |

| | with Gabella | without Gabella |
|---|---:|---:|
| Belgium, sum removed | 13.9% | 7.2% |
| median pixel, sum removed | 0.9% | 0.0% |
| pixels with ≥ 55 dBZ in > 1% of the times (1,439 before) | 0 | 0 |
| pixels with ≥ 55 dBZ in > 0.1% of the times (11,614 before) | 5,822 | 9,959 |
| echoes of 55–70 dBZ kept | 71% | 78% |
| echoes of 40–55 dBZ kept | 93% | 96% |

- **Gabella removes less on CIRRUS than on ODYSSEY:** 3.2% against 5.1% in
  2023. This fits the smaller loss at 1 km in *Gabella filter at 2 km and
  1 km*.
- **The static mask matters more on CIRRUS.** It removes 2.5–3.2% of the
  index, against 0.3–0.6% on ODYSSEY 2023. Belgium has 269 mask pixels at
  1 km; where exactly they lie was not mapped.
- **What stays:**
  - large bright patches in the Netherlands and near the Belgian coast, with
    frequent echoes below 55 dBZ;
  - part of the North Sea lines.

  These match the discs with no radar of *Catalogue: ODYSSEY 2013–2024*:
  the second rule or the wind-farm option would be needed for them.
- **In-sample.** The fact that no pixel stays above 1% at ≥ 55 dBZ is
  expected, because the mask was built on the same months.

### CIRRUS 2025, out of sample

`notebooks/05-mr-artefacts.ipynb`, section 11 (review of #74). The mask of 7–12/2024 is applied to all of 2025, as
the operational chain would apply a mask from past composites only. The radars come from `how/nodes` of the
2025 crops. 103,791 composites.

| share of the index removed | > 70 dBZ | Gabella | static mask | total | in-sample 7–12/2024 |
|---|---:|---:|---:|---:|---:|
| with Gabella | 0.17% | 3.15% | 2.40% | 5.72% | 5.80% |
| without Gabella | 0.17% | — | 3.00% | 3.17% | 3.27% |

- **The in-sample numbers hold out of sample.**
- **Repeated strong echoes** (pixels with ≥ 55 dBZ in more than 1% of the times):
  - from 1,406 to 132 with Gabella;
  - from 1,406 to 297 without Gabella.

  Some fixed points of 2025 were not in the mask of 2024.

**Where Belgium loses rain** (review of #74).

![Belgium, CIRRUS 2025](figures/h2-artefacts/belgium-removed-cirrus2025.png)

| | with Gabella | without Gabella |
|---|---:|---:|
| Belgium, sum removed | 8.2% (Gabella 6.4%, static mask 1.8%) | 3.3% (static mask) |
| the whole domain | 5.7% | 3.2% |
| median pixel | 1.1% | 0.1% |
| share of the Belgian loss within 20 km of a Belgian radar (11% of the area) | 47% | 69% |
| share of the Belgian loss on mask pixels | 46% | 100% |

- **Out of sample, Belgium loses 1.4 times the domain with Gabella and about the same without.** In-sample in
  2024 it lost 13.9% and 7.2%.
- **The losses are fixed points, not the near-radar excess:**
  - without Gabella, everything lost is on mask pixels, two thirds of it within 20 km of Jabbeke, Wideumont and
    Helchteren;
  - the mask pixels sit in compact patches around the radars and in a few isolated patches;
  - the weak-echo excess near the radars, which made the discs of *Catalogue: ODYSSEY 2013–2024*, is not
    touched: the mask needs ≥ 55 dBZ.
- **With Gabella, the rest of the Belgian loss** is spread over many small spots and short lines across the
  country, and is largest near Jabbeke and Helchteren.

### Sea clutter and anomalous propagation: literature

Leads given in the review of #74. The "DMI paper at ERAD" is Bøvith et al.
(2006); the link given with it (erad-312) is Peura (2002), already read.

| source | what it says | input |
|---|---|---|
| Delobbe and Goudenhoofdt 2014 (RMI poster) | raw Jabbeke reflectivity is strongly contaminated over the North Sea; offshore wind farms (one about 40 km offshore) and ship traffic give clutter even without anaprop; by 2014 a polarimetric fuzzy-logic filter (Selex Rainbow 5) was used operationally; its start date is not given (radar installed in 2012) | polarimetric single-radar data |
| Leijnse et al. 2016 (KNMI TR-355) | the older statistical filter removed only about 40% of sea clutter and the Doppler filter fails over waves; a speckle filter gave a large gain with little loss of rain; the satellite cloud mask was used to verify the filters | single-radar data; cloud mask for verification |
| Bøvith et al. 2006 (DMI, ERAD) | a classifier on a 1 km radar composite plus the NWC SAF precipitating-clouds product: 0.00% error in clear-sky anaprop sea clutter, 8.01% with rain nearby | composite + satellite product |
| wradlib notebook, `classify.filter_cloudtype` | a ready rule that flags echoes under cloud-free or non-precipitating cloud types | composite or polar + satellite cloud type |

On the composite, the literature points to the satellite mask (already
chosen) and a speckle filter. The polarimetric filters stay upstream, and
the comparison of `TH` with `DBZH` in the single-radar files asked in #74
measures what they leave.

### Gabella filter at 2 km and 1 km

`notebooks/05-mr-artefacts.ipynb`, sections 1–2. The filter was set on
single-radar 1 km maps (Gabella and Notarpietro 2002). On the 2 km grid its
5 × 5 window covers 10 km and the smallest kept echo is about 44 km², so it was
checked on rain, and on the January features it should remove (review of #74).

- **Data:** CIRRUS over the Belgian crop at the quarter hours: degraded to 2 km
  by `zmean` (the H1 stand-in for ODYSSEY), and at 1 km.
- **Filter:** wradlib defaults (5 × 5, 6 dB, `n_p` = 6, 1.3), `cartesian=True`,
  on dBZ with no echo at 0 dBZ.
- **Classes:** Steiner on the 2 km grid, as in H1.
- **Rain:** Marshall–Palmer capped at 55 dBZ, on echoes of at least 10 dBZ.
- **Summer days:** the 5 days of June–July 2025 with most Steiner convective
  pixels in H1: 7/6, 26/6, 6/7, 7/7 and 31/7.
- **January days:** the 5 days that carry 70% of the January `lk` deficit, with
  stationary features centred on radars: 5/1, 22/1, 24/1, 25/1 and 30/1.

| days | grid | convective rain removed (range per day) | stratiform rain removed |
|---|---|---:|---:|
| summer | 2 km | 4.9% (4.0–6.3%) | 0.9% |
| summer | 1 km | 2.3% (1.3–3.0%) | 0.6% |
| January, stationary features | 2 km | 11.2% (9.2–16.4%) | 0.4% |
| January, stationary features | 1 km | 7.1% (6.1–10.3%) | 0.4% |

- **Summer:** the echoes are rain, so what is removed is real rain lost.
- **January:** the filter removes more than twice the summer share at 2 km
  and three times at 1 km. The convective pixels of those days are mostly the
  stationary features, but not only them, so 11.2% is an upper bound of the
  gain on the features, not a measure of it.
- **Where the removed convective rain lies:** 92–93% inside echo regions,
  5–7% on edges and 1–3% in small echoes (at most 11 pixels, the size the
  area/perimeter test removes). So the filter acts mostly through its gradient
  test, on pixels much stronger than their neighbours, not by removing small
  cells.
- **For the first version** (review of #74): the filter mostly trims the
  peaks of real cells, which is the rain that matters for intense-rain
  thresholds (research question 3). This is reported next to the
  before/after numbers.

## Bridge data on the OPERA grid (S7)

The pan-European bridge candidates for the level correction (H3) are coarser
than OPERA: ERA5-Land about 9 km, CERRA-Land 5.5 km, against 2 km for ODYSSEY
([data.md](data.md), *Inventory of sources and licences*). Code in
`opera_ds/bridge.py`, first read in `notebooks/06-fc-bridge-data.ipynb`.

- **Coarse cells, never pixels.** Each OPERA pixel takes the bridge cell with
  the nearest centre, and OPERA is averaged over the pixels of each cell before
  any comparison. The bridge is not interpolated to pixels, because it holds no
  information at that scale. Over Belgium an ERA5-Land cell holds about 17
  pixels at 2 km and a CERRA-Land cell about 7.
- **Common window.** A CERRA-Land day runs from 06 UTC of the previous day to
  06 UTC, so every comparison with it sums ERA5-Land (hourly) and OPERA on the
  same 06–06 UTC days. ODYSSEY frames labelled 06:15 … 06:00 cover 06:05 →
  06:05 ([data.md](data.md), *Time windows*), 5 min later than the bridge.

### First read: July 2013

ODYSSEY with the first-version cleaning (static mask counted on the same month,
always in use), Marshall-Palmer from 7 dBZ capped at 55 dBZ; 2,969 of 2,976
frames; Belgian cells of each grid.

| bridge | cells | bridge median | ODYSSEY median on the same cells | ratio of medians | Spearman, cell by cell |
|---|---:|---:|---:|---:|---:|
| ERA5-Land | 446 | 45.3 mm | 152.4 mm | 3.36 | 0.54 |
| CERRA-Land | 1,087 | 56.9 mm | 151.7 mm | 2.67 | −0.26 |

![July 2013: ODYSSEY, ERA5-Land and CERRA-Land on the OPERA grid](figures/bridge/bridge-2013-07.png)

- The ODYSSEY level is about three times the bridges. This agrees with the
  sums of a maximum-reflectivity composite being an index rather than rain
  (*Catalogue: first run on ODYSSEY 2023 and CIRRUS 2025*); it is one month,
  before the H3 correction.
- The bright ODYSSEY spots around the radars and in the south-east of Belgium
  survive a static mask counted on one month, and they dominate the cell
  means. Over Belgium ODYSSEY ranks the cells like ERA5-Land but not like
  CERRA-Land; whether this comes from those spots or from CERRA-Land is not
  checked.

## Level correction (H3)

### Summary for G1

The sections below are in the order the work was done (#20, #79, #96, 11–19/11/2026); this summary gives where
it stands and links to them.

**Decided on 17/11/2026** (*Level on the intensity*):
- **Periods.** ODYSSEY is corrected period by period, A 4/2013–11/2015, B 12/2015–7/2018, C 8/2018–6/2024,
  towards D, CIRRUS 7/2024–17/11/2025 (*Radars over time*).
- **Quantity.** One offset per period on the mean rain of the wet cell-hours (the intensity), bridged by
  ERA5-Land over the 186 Belgian cells, balanced over the 12 calendar months, and applied to the pixels as a shift
  of 16·log10 k dB (Marshall–Palmer).
- **Offsets, with their 95% interval over Belgium:** A ×1.34 (×1.18–1.53), B ×1.06 (×0.94–1.18), C ×1.01
  (×0.91–1.13), about ±0.8–0.9 dB. The interval over Europe is in *Level on the intensity*, table 1.
- **Not corrected:** the frequency gap. CIRRUS has about 26% more wet cell-hours than C, almost all in hours that
  ERA5-Land and the RMI stations call dry: a difference of quality control, not of level (*Are the extra echoes of
  CIRRUS rain?*).
- **Superseded:** the offsets on the volume (×1.43, ×1.13, ×1.26) of *Level only* and *Level offsets of periods
  A and B*, kept as the record of how the decision was reached.

**Decided on 27/11/2026:** the bridge term of U over Europe is kept, u = g/√3 around ERA5-Land (*Uncertainty
budget of the level correction*).

**Checked (19/11/2026):**
- **Bridge:** ERA5-Land has no drift against the RMI stations, CERRA-Land does (*Check against the RMI automatic
  stations*), so the offsets use ERA5-Land.
- **Continuity:** the jumps at 8/2018 and 7/2024 are within the yardstick; A→B at 12/2015 is just above it, within
  its interval. No jump with no date is significant inside A, B or C (*Continuity and jumps on the intensity*).
- **Seasons and rings:** no seasonal or ring residual calls for its own offset (*Level on the intensity*, table 2).
- **Whole crop:** the Belgian offsets against the rest of the crop, per country and ring (*Whole crop*).

**Decided on 30/11/2026, confirmed by Vito at G1 on 3/12/2026** (reasons in [roadmap.md](roadmap.md), *Decisions
taken*):
- A keeps one offset; the drop of its last year (12/2014, SNHT p 0.09) is a known limit (*Continuity and jumps on
  the intensity*);
- k is kept: ×1.34 leaves A 0.042 below D on the pixels, inside U over Belgium (*Level on the intensity*);
- offsets per country of the nearest radar, the Netherlands included, with a country's own offset from 30 ERA5-Land
  cells (1/12/2026, #100); the sea takes the offset of the country of its nearest radar, labelled as extrapolated
  (*Whole crop*, *Applying the correction (archive v1)*);
- CIRRUS from 18/11/2025 (period E) stays in archive v1 as a separate, labelled period.

**Still open:**
- the residual beyond U on the whole crop, the Netherlands in A and C and Switzerland in A, tested with and without
  a further correction before archive v1 (H10, #108; *Applying the correction (archive v1)*);
- the target of v1.1, with E assessed again in May 2027 (H8, #24).

### Bridge candidates: coverage and known biases

A bridge must cover both sides of the change: ODYSSEY until 7/2024 and CIRRUS
from 7/2024 (`data/cirrus_bel/` reaches 10/2026). It must also be independent of
the OPERA processing, otherwise it carries the same jump. Periods and products
are those of [data.md](data.md), *Inventory of sources and licences*, and of S7
(#77) for the pan-European sources.

| bridge | quantity and resolution | period | both sides of 7/2024 | independent of OPERA |
|---|---|---|---|---|
| ERA5-Land | hourly, 0.1° grid; the precipitation is ERA5's (about 31 km), linearly interpolated with no correction | 1950 → now | yes | yes |
| CERRA-Land | daily, 06–06 UTC, 5.5 km; CERRA forecast corrected with daily gauges | 1984 → 12/2025 | yes, 18 months after the change | yes |
| EMO-1 | daily and 6-hourly gauge interpolation, about 1.8 km | v3.0.0 to 2023; 2024 only in a preprint | not yet | yes |
| EURADCLIM 3.0 (4 announced) | 1 h and 24 h, 2 km, OPERA adjusted with gauges | 2013–2023 (2024 announced) | no | no: built on the OPERA composites |
| RADCLIM, project's copy (kriging with external drift) and MLCast version (mean-field bias) | 5 min, 1 km, radar merged with gauges | 1/2017 → 11/2023 | no | yes |
| VMM | 5 min intensity, radar only, 1 km CAPPI; 15 min, 1 h and 24 h sums adjusted with VMM gauges | API: last six months only; project's copy: from 17/5/2022, 80–100% of the 5 min steps in June–December 2022, almost continuous from 2023 | yes, from 2023 | partly: own compositing, but Jabbeke and Helchteren are also OPERA radars |

What the literature says about the two pan-European candidates:

- **ERA5-Land does not add resolution to precipitation.** The field is ERA5's,
  interpolated from about 31 km to 9 km; only temperature, humidity and
  pressure get a height correction
  ([Muñoz-Sabater et al. 2021](sources/2021%20-%20Muñoz-Sabater%20-%20ERA5-Land%20a%20state-of-the-art%20global%20reanalysis%20dataset%20for%20land%20applications.md),
  section 2). The paper does not evaluate precipitation.
- **ERA5 and ERA5-Land rain too often and too little at the top.** Over Swiss
  catchments, 1986–2020: about 45 wet days (≥ 1 mm) too many per year, the
  wettest day of the year about 22% too low and daily variability about 20% too
  low; CERRA-Land is close to the gauges on all three
  ([Wood et al. 2025](sources/2025%20-%20Wood%20-%20Comparison%20of%20high-resolution%20climate%20reanalysis%20datasets%20for%20hydro-climatic%20impact%20studies.md),
  Figs. 3 and 5, values read from the figures). Against 5,637 gauges in
  2001–2020, ERA5 is wetter than the gauges by 0.14–0.26 mm/day, mostly from
  rain on days that are dry at the gauge. In the extratropics its mean annual
  maximum is 36.5 mm/day against 52.3 at the gauges, and in Europe its skill
  is highest in winter and drops in summer
  ([Lavers et al. 2022](sources/2022%20-%20Lavers%20-%20An%20evaluation%20of%20ERA5%20precipitation%20for%20climate%20monitoring.md),
  section 3, Figs. 2, 6–8). This is why the wet frequency has to be matched
  before the quantiles
  ([Themeßl et al. 2012](sources/2012%20-%20Themeßl%20-%20Empirical-statistical%20downscaling%20and%20error%20correction%20of%20regional%20climate%20models%20and%20its%20impact%20on%20the%20climate%20change%20signal.md),
  section 2.2.2). For radar, the same order is the probability matching
  method: first the reflectivity whose exceedance frequency equals the
  reference wet fraction, then the distributions above it, matched rank by
  rank and with no time pairing
  ([Rosenfeld et al. 1993](sources/1993%20-%20Rosenfeld%20-%20General%20probability-matched%20relations%20between%20radar%20reflectivity%20and%20rain%20rate.md),
  section 5a, Eqs. 4–5).
- **CERRA-Land depends on its gauge network.** A changing number of stations
  can create spurious trends (Wood et al. 2025, section 7). The part after
  6/2021 comes from a new production contract, and its homogeneity with the
  earlier part is not documented (S7, #77).
- **Neither paper evaluates hourly precipitation or the diurnal cycle.**

### Homogeneity of the bridge

A bridge links ODYSSEY and CIRRUS only if it has no break of its own near
7/2024 (#20, *In scope*, decided 11/11/2026). A change over time counts as
climate only with a published source. This section collects what the
literature says, then the tests in the data: ERA5-Land against VMM here, and
against CERRA-Land and the RMI stations in *ERA5-Land against CERRA-Land
(H3b)*.

**ERA5-Land.** Its precipitation is ERA5's, only interpolated
([Muñoz-Sabater et al. 2021](sources/2021%20-%20Muñoz-Sabater%20-%20ERA5-Land%20a%20state-of-the-art%20global%20reanalysis%20dataset%20for%20land%20applications.md),
section 2.3), so its homogeneity is ERA5's.

- **Fixed system, changing inputs.** ERA5 keeps one model and assimilation
  system (IFS Cy41r2) but ingests every available observation, so the amount
  of data changes over time and "modulates the biases"; no rain gauge is
  assimilated, and radar rain rates only over the United States
  ([Soci et al. 2024](sources/2024%20-%20Soci%20-%20The%20ERA5%20global%20reanalysis%20from%201940%20to%202022.md),
  section 1, p. 4015). Over Europe rain enters only through all-sky
  microwave radiances, from at most three imagers at a time; AMSR2 starts in
  2012 and GMI replaces TMI in 2015, and the record of dated inputs ends about
  2019
  ([Hersbach et al. 2020](sources/2020%20-%20Hersbach%20-%20The%20ERA5%20global%20reanalysis.md),
  section 5, p. 2018, Table 4). No source dates the inputs of 2020–2026.
- **Production seams.** ERA5 is spliced from parallel production runs, and a
  jump can occur at each joint. Joints in 2012–2026: 1/1/2015, 1/3/2019,
  1/9/2021, 1/1/2022 and 23/10/2022; the last run is still going, so there is
  none in 2023–2026
  ([ECMWF documentation](sources/2026%20-%20ECMWF%20-%20ERA5%20data%20documentation%20and%20known%20issues.md),
  *Production experiments*, read 11/11/2026). At the 2015 joint soil moisture
  jumps; the effect on precipitation is not shown (Soci et al. 2024, p. 4028).
- **Events near the switch.** The final ERA5 was rerun from 7/2024 for wrong
  snow observations in the Alps; it differs from the preliminary version from
  1/7 to 17/11/2024, mainly in snow and 2 m temperature, and ECMWF states that
  ERA5-Land is not affected. Sea-surface temperature was frozen on
  24–29/6/2024 and sea ice on 11–18/9/2024; no effect on precipitation is
  documented (ECMWF documentation, *Known issues*). The last 2–3 months of a
  download are preliminary data, so they are downloaded again before a fit.
- **Slow drift.** Against homogenised gauge grids, ERA5 annual precipitation
  drifts by +1.4 % (Italy) and +1.6 % (Alps) per 10 years over 1940–2010, and
  rises again from 1995 to 2020; it is a drift, not a step
  ([Lussana et al. 2024](sources/2024%20-%20Lussana%20-%20Evaluating%20long-term%20trends%20in%20annual%20precipitation%20A%20temporal%20consistency%20analysis%20of%20ERA5%20data%20in%20the%20Alps%20and%20Italy.md),
  Tables 1–2, section 4). At that rate it would be about 2 % over 2012–2026
  (computed here); comparing months close to 7/2024 limits it.

**VMM.** The radar-only intensity `SRI_1km_cappi` is a composite of Helchteren
(VMM, since 23/10/2016) and Jabbeke (RMI, since 2012), with Herwijnen (KNMI)
in the 02/2022 service manual but not in a parliamentary answer of the same
year ([radar network changes](sources/2026%20-%20RMI%20and%20VMM%20-%20Belgian%20radar%20network%20changes%202016–2026.md)).

- **No documented change in 7/2024.** No public source gives a hardware,
  calibration or processing change of these radars or of the VMM composite in
  2023–2026, nor the Z–R relation or clutter filter of `SRI_1km_cappi` in any
  year. Absence of records is not evidence of homogeneity: Helchteren is
  serviced twice a year
  ([Grosemans 2022](sources/2022%20-%20Grosemans%20-%20Overstromingen%20juli%202021%20Limburg%20-%20Netwerk%20pluviometers%20-%20Dossiers.md)).
- **Jabbeke, September 2024.** VMM serves `*_BEJAB0924issue` series from
  1/10/2024 ([data.md](data.md), VMM row), and KNMI changed the Jabbeke scans
  it ingests on 9/9/2024
  ([Overeem et al. 2025](sources/2025%20-%20Overeem%20-%20The%20Dutch%20real-time%20gauge-adjusted%20radar%20precipitation%20product.md),
  section 7.2). Neither source says what changed. The date is two months after
  the ODYSSEY → CIRRUS switch, so a VMM comparison is tested at both 7/2024 and
  9/2024.

**Climate around the switch.** At Uccle, 2024 was the wettest year since 1833
(1,170.7 mm) and 2025 the driest since 1991 (620.6 mm), against a 1991–2020
normal of 837.3 mm; every month from 10/2023 to 9/2024 was wetter than normal,
and 2025 was drier than normal everywhere in Belgium
([RMI overviews](sources/2026%20-%20RMI%20-%20Climatological%20overviews%20of%20Belgium%202012–2026.md),
overviews 2024 and 2025). On the overlap days the rain was small: of the
87.0 mm of 1–12/7/2024, 78.8 mm fell on 9 and 12 July (monthly overview
2024-07). No published trend reaches 2024: at Uccle, 1981–2019, annual and
summer totals have no significant trend, spring falls by about 9 mm per decade
and the 1 h maximum rises by about 3 mm per decade
([RMI 2020](sources/2020%20-%20RMI%20-%20Klimaatrapport%202020.%20Van%20klimaatinformatie%20tot%20klimaatdiensten.md),
pp. 13–15).

- **Consequence.** A drop of the absolute level from 2024 to 2025 is expected
  from the weather. A step in the ratio between a radar product and the bridge
  is not: the weather is in both. The same months are therefore compared on
  both sides, and a wet ODYSSEY year (2021, 2023) is set against the wet 2024.

**Test in the data.** ERA5-Land and VMM,
monthly on the Belgian ERA5-Land cells, from 2023, as the ratio of the two
sums; a break is looked for at 7/2024 and 9/2024, with the days of the ERA5
events above left out. VMM pixels (500 m) take the ERA5-Land cell with the
nearest centre and are averaged over it (`opera_ds/bridge.py`,
`opera_ds/vmm.py`, per hour); each month sums only the hours in which VMM has all 12
rasters, on both sides; `opera_ds/homog.py` gives the monthly ratio and its step
at a date, in log10, beside the month-to-month spread before it.

- **Ratio in log, dates from the metadata.** Precipitation is homogenised
  through the ratio to a reference, treated as multiplicative
  ([Venema et al. 2012](sources/2012%20-%20Venema%20-%20Benchmarking%20homogenization%20algorithms%20for%20monthly%20data.md),
  section 4, p. 94); in log10 the step becomes additive
  ([WMO 2020](sources/2020%20-%20WMO%20-%20Guidelines%20on%20homogenization.md),
  section 5.1, p. 41). 7/2024 and 9/2024 come from the dated changes above,
  so they are known in advance.
- **Test at a known date.** The regular two-sample t-test of the mean before
  against after, not SNHT or Pettitt, which search for an unknown date and
  have larger critical values (WMO 2020, section 3.2.1, p. 33, and section
  2.3.1, p. 14); the Wilcoxon–Mann–Whitney test beside it, for non-normal
  values
  ([Ribeiro et al. 2016](sources/2016%20-%20Ribeiro%20-%20Review%20and%20discussion%20of%20homogenisation%20methods%20for%20climate%20data.md),
  p. 12). Both assume independent months; consecutive months may be
  autocorrelated, which makes the p-values too small (WMO 2020, p. 12), so a
  p-value near the threshold is not read as a break.
- **Window.** 12 months on each side, so that every calendar month is on both
  sides; 18 months (all of the VMM copy before 7/2024) as a check. With 12
  months, a step of about 1.2 standard deviations of the monthly log ratio is
  found with 80% probability at the 5% level; 0.96 with 18 (computed for
  independent months; larger with autocorrelation).
- **What a result means.** Real precipitation breaks in station networks are
  of the order of 10% (Venema et al. 2012, p. 108), about 0.04 in log10. A
  step smaller than the detectable one is not proof of homogeneity; it only
  bounds the size of a break.

The ERA5-Land / CERRA-Land comparison over 2012–2025 is in H3b (#82).

**Result (11/11/2026, corrected 12/11/2026): no break in the bridge at 7/2024
or 9/2024.** `notebooks/07-mr-level-correction.ipynb`, section 8. VMM on 466
Belgian ERA5-Land cells, 17/5/2022 → 8/2026 (50 months with at least half of
their hours complete, 7/2022 → 8/2026; 36,195 of 37,865 hours with all 12
rasters; 2022 added on 12/11/2026), against final ERA5-Land on the same hours
and cells.
A VMM cell not fully covered in an hour is NaN (`scripts/vmm_hourly.py`):
2–21% of the cell-hours per month, 21% in 7/2024. Those cell-hours are left
out on both sides of every ratio; the first version of 11/11 left them out of
VMM only, which lowered VMM in the months with many gaps (7/2024: 0.70
instead of 0.88). The conclusions did not change; the numbers below are the
corrected ones.

![Monthly ratios of VMM to ERA5-Land, and of the radar index to both, over Belgium, 2022–2026](figures/h3-level/vmm-era5-monthly.png)

| ratio (log10 step, `opera_ds.homog.step`) | 7/2024, 12 months | 7/2024, 18 months | 7/2024, 24 months | 9/2024, 12 months |
|---|---|---|---|---|
| VMM / ERA5-Land | +0.022 (×1.05), t-test p 0.50, Mann–Whitney p 0.31 | +0.018 (×1.04), p 0.51 and 0.46 | +0.011 (×1.03), p 0.70 and 0.63 | +0.013 (×1.03), p 0.69 and 0.54 |
| radar index / VMM | +0.060 (×1.15), p 0.11 and 0.14 | +0.062 (×1.15), p 0.024 and 0.028 | +0.006 (×1.01), p 0.83 and 0.59 | +0.034 (×1.08), p 0.38 and 0.51 |
| radar index / ERA5-Land, same hours and cells | +0.091 (×1.23), p 0.012 and 0.019 | +0.088 (×1.22), p 0.002 and 0.003 | +0.027 (×1.07), p 0.40 and 0.18 | +0.048 (×1.12), p 0.20 and 0.19 |

- **The two bridges agree across the switch.** VMM / ERA5-Land has no step at
  7/2024 or 9/2024; its monthly spread is 0.06–0.08 in log10, so a break of
  about 0.07 (about 18%) would have been found with 80% probability
  (1.2 standard deviations with 12 months, 0.96 with 18; *Window* above).
  With 24 months each side, possible since 2022 was added, the step is
  +0.011 (p 0.70). A change common to both is unlikely: they share no input
  (ERA5 assimilates no European radar or gauge rain; *ERA5-Land* above). The
  Jabbeke problem of 9/2024 does not show in the VMM monthly totals.
- **ODYSSEY → CIRRUS: about +15% in amounts against VMM, +22–23% against
  ERA5-Land** (raw ODYSSEY; cleaned: below). The difference between the two
  is the small, not significant VMM / ERA5-Land step. The step against
  ERA5-Land is significant with 12 and 18 months, against VMM with 18. Both
  are much smaller than the factor of about 2 of the overlap days, which were
  almost dry (*Climate around the switch*).
- **CIRRUS drops again in 2026.** From 1/2026 the radar index falls against
  both bridges while VMM / ERA5-Land does not: with 8 months each side the step
  at 1/2026 is −0.204 (×0.63) against VMM and −0.163 (×0.69) against ERA5-Land,
  and +0.044 (×1.11, p 0.48) for VMM / ERA5-Land. 1/2026 was read from the data,
  not from metadata, so these p-values (below 0.03) are optimistic (WMO 2020,
  section 2.3.1, p. 14); no radar is missing from CIRRUS in 2026 (*Radars in
  the CIRRUS composites*, data.md). The cause is not known (#88).

**CIRRUS in 2026: what changes and where** (#88; notebook, section 11,
12/11/2026). On the 186 common cells, with 8 months on each side of 1/2026:

| ratio, step at 1/2026 (log10) | wet share (cell-hours ≥ 0.1 mm) | mean of the wet cell-hours | total |
|---|---|---|---|
| CIRRUS / ERA5-Land | −0.103 (×0.79), p 0.049 | −0.053 (×0.89), p 0.37 | −0.155 (×0.70), p 0.021 |
| CIRRUS / VMM | −0.075 (×0.84), p 0.09 | −0.134 (×0.73), p 0.001 | −0.204 (×0.63), p < 0.001 |
| VMM / ERA5-Land (control) | −0.039 (×0.91), p 0.53 | +0.083 (×1.21), p 0.21 | +0.041 (×1.10), p 0.52 |

p: two-sample t-test (Mann–Whitney in the notebook), optimistic since the
date was read from the data.

![Change of the ratios per cell from 5–12/2025 to 1–8/2026, with the radars](figures/h3-level/cirrus-2026-change-by-cell.png)

- **Against ERA5-Land, CIRRUS mostly sees fewer wet hours** (−21%); its wet
  hours are weaker by 11%, not significant.
- **The drop is local.** Per cell, CIRRUS / ERA5-Land falls by a median of
  −0.21 within 50 km of Helchteren and −0.18 near Wideumont, against −0.02
  near Jabbeke and −0.05 near Zaventem. VMM / ERA5-Land, the control, does
  not fall anywhere (2% of the cells below −0.1), but rises near Helchteren
  (median +0.23, up to +0.36), so near Helchteren the two radar products
  move in opposite directions; near Wideumont it does not move (−0.01). One period of 8 months against another also carries
  weather: the control spreads from −0.04 to +0.21 (10th to 90th
  percentile of the cells).
- **Not the source of our crops.** On 12 rainy times the GeoTIFF and the
  HDF5 crops are identical ([data.md](data.md), *Derived datasets on the
  project machine*). A change of format would also have touched the whole
  crop, not two radars.
- **A candidate date: 18/11/2025.** OPERA put CIRRUS 1.5.0 into production
  on 18/11/2025 (release 2025b): the search distance for contributing radar
  pixels now varies with the distance from the radar, and the satellite
  filter was updated (OPERA 2025b release notes). The `how/comment` of our
  crops changes on that day, between 09:15 and 09:25 UTC. Over 12 weeks on
  each side (weeks with at least 3 mm of ERA5-Land; our choice, no source, so
  that almost dry weeks do not enter as ratios), CIRRUS / ERA5-Land falls
  by −0.308 (×0.49, p < 0.001) at 18/11/2025, against −0.124 (×0.75, p 0.08)
  at the same date of 2024; CIRRUS / VMM falls by −0.230 in both years, so
  against VMM the step is the season, not the release.
- **So the likely cause is in CIRRUS, near Helchteren and Wideumont, with
  CIRRUS 1.5.0 as the best candidate** (it changes how far each radar's
  pixels reach, and the drop is near two radars). Not proven: against VMM
  the release step does not stand out from the season, and the notes do not
  give the new search distances. No RMI, VMM or OPERA notice about these two
  radars in 2025–2026 was found (searched 12/11/2026). The next check would
  be a question to OPERA support.
- **What the radars deliver changed too** (listing of the ORD bucket,
  12/11/2026): Wideumont stops delivering the DBZH volume of its Doppler
  scan (`0.5_1.2_…@DBZH`) from 1/1/2026 (none of its files are in the
  bucket on 11–15/12/2025; on 31/12/2025 it delivers 5,472 files, on
  1/1/2026 864; 1/1/2026 is also when the bucket turns from archive to real
  time, but Jabbeke keeps that volume); Helchteren adds the velocities
  (`VRADH`) between 6 and 7/1/2026; Jabbeke, where CIRRUS does not fall,
  changes nothing. Release 2026b (2/11/2026) names Belgian delivery
  changes, the Doppler-filtered DBZH among them (OPERA 2026b release
  notes). Weekly CIRRUS / ERA5-Land near each radar, relative to the
  Jabbeke area, shows no step at those dates (Wideumont at 1/1/2026 +0.05,
  Helchteren at 7/1/2026 −0.05, not significant), but a step near Helchteren at
  18/11/2025 (−0.27, p 0.008), whose seasonal control at 18/11/2024 is
  similar in size but not significant (−0.22, p 0.26).
- **Single radar against CIRRUS** (lowest elevation and column maximum,
  5–50 km from the radar, 10–15 rainy hours before and after 18/11/2025,
  73 MB of volumes). The excess of CIRRUS over the radar in mean wet dBZ
  falls by 3.3 dB near Helchteren (+5.9 → +2.6 dB, p < 0.001) and 3.7 dB
  near Wideumont (+7.7 → +4.0, p 0.003), but also by 2.4 dB near Jabbeke
  (+5.0 → +2.6, p 0.03), where CIRRUS / ERA5-Land does not fall. So that
  part is seasonal or common to the whole composite and does not explain
  the local drop; the wet-share ratios do not change significantly. The
  cause near Helchteren and Wideumont stays open.
- **Wet and dry hours** (review of #96, 17/11/2026; `scripts/qc_dry_wet_hours.py`, period E = CIRRUS from
  18/11/2025 against D, balanced over the calendar months; method in *Are the extra echoes of CIRRUS rain?*).
  With final ERA5-Land, to 8/2026 (10 calendar months):
  - **Frequency:** the wet frequency falls by −0.248 ± 0.227. About three quarters of the fall are in hours
    that ERA5-Land calls dry (−0.183 ± 0.273), and a quarter in wet hours (−0.066 ± 0.115); neither part alone
    is significant.
  - **Intensity:** in the hours that both call wet, CIRRUS / ERA5-Land falls by −0.144 ± 0.068 (×0.72). This is
    a real-rain deficit. It grows towards the radars: −0.257 within 30 km, −0.128 at 30–60 km, −0.069 beyond.
  - **Against C:** the wet frequency of E is back at the level of C (+0.004 ± 0.197), but its intensity is
    lower (−0.094 ± 0.042, ×0.81).
  - With the preliminary ERA5-Land hours, to 10/2026 (12 calendar months), the numbers stay within 0.02:
    frequency −0.268 ± 0.185, of which −0.200 in dry hours; intensity −0.157 ± 0.060.
  - The RMI stations have data only to 12/2025, so there is no station check of E.
  - OPERA release 2026a (notes of 16/6/2026) changes only metadata in CIRRUS (1.6.0) and nothing in the Belgian
    data ([summary](sources/2026%20-%20OPERA%20-%20Production%20data%20and%20software%20release%202026a.md)).

### ODYSSEY and CIRRUS alone: the gap and the year-to-year spread

`notebooks/07-mr-level-correction.ipynb`: distributions of reflectivity over Belgium (Natural Earth mask) per
month and hour of day, ODYSSEY at 2 km and CIRRUS degraded to 2 km by `zmean` (H1), with no cleaning other than
the split at 70 dBZ (#20 starts with the cap only).

**Overlap days.** On the 382 paired times of 1–5/7/2024 (ODYSSEY at NT, CIRRUS at NT+5, cells covered by
both):

| | share of pixels with echoes ≥ 10 dBZ | q10 | q25 | q50 | q75 | q90 | q99 |
|---|---:|---:|---:|---:|---:|---:|---:|
| ODYSSEY, all echoes [dBZ] | 15.6% | −3.75 | 2.75 | 10.75 | 21.75 | 31.25 | 41.75 |
| CIRRUS 2 km, all echoes [dBZ] | 22.6% | −2.75 | 4.75 | 14.75 | 25.25 | 33.75 | 46.75 |
| CIRRUS − ODYSSEY, all echoes [dB] | | 1.0 | 2.0 | 4.0 | 3.5 | 2.5 | 5.0 |
| CIRRUS − ODYSSEY, echoes ≥ 10 dBZ [dB] | | 0.5 | 1.5 | 1.0 | 1.0 | 1.5 | 5.5 |

- Most of the gap is in **how often** ODYSSEY has an echo, not in how strong: among echoes of at least 10 dBZ
  the shift is 0.5–1.5 dB up to the 90th percentile, close to the 1.30 dB median offset of the `zmean`
  degradation over Belgium (*Degraded CIRRUS as a stand-in for ODYSSEY*). It is 5.5 dB only at the 99th
  percentile.
- These days were almost dry at Uccle, so they overstate the gap in amounts (*Radar against ERA5-Land, month by
  month*); the level correction rests on months, not on these days.

**Calendar months.** ODYSSEY 8/2018–6/2024 (its last period, *Radars over time*) against CIRRUS 8/2024–11/2026
on the ODYSSEY times, July 2024 left out:

- Each month changes much more from year to year than the products differ on the overlap days. In June, the
  ODYSSEY share of pixels with echoes ≥ 10 dBZ goes from 7.5% (2023) to 25% (2020), and its median echo from 7
  to 15 dBZ.
- The CIRRUS months fall inside the ODYSSEY spread, often at its low end; spring 2025 and July 2026 are dry.
- July 2026 has echoes on 5% of the Belgian pixel-times, against 17–26% in the other summer months, while the
  Belgian radars are listed in `how/nodes`. It is a dry month, not a data problem: 10.6 mm at Uccle against a
  normal of 76.9 mm
  ([RMI overviews](sources/2026%20-%20RMI%20-%20Climatological%20overviews%20of%20Belgium%202012–2026.md))
  and 13.8 mm in ERA5-Land over the 186 Belgian cells (*Radar against ERA5-Land, month by month*).

![ODYSSEY and CIRRUS per month, 2018–2026](figures/h3-level/months-odyssey-cirrus.png)

**Consequence for the plain seasonal quantile mapping.** With two years of CIRRUS, a mapping fitted month by
month between the products would carry the weather of 2024–2026 into the ODYSSEY years instead of the product
difference. A bridge is needed to separate the two (#20, *Goal*). The plain mapping stays as the reference that
the bridges must beat on the overlap days.

### Radar rain on the ERA5-Land grid

Ready for the pan-European bridge: hourly radar rain over Belgium on the ERA5-Land grid of `fetch_cds.py`
(0.1°), for all ODYSSEY and CIRRUS months (`notebooks/07-mr-level-correction.ipynb`, section 4;
`results/h3_level/era5grid_*.npz`). Each pixel takes the cell with the nearest centre (`opera_ds/bridge.py`, as S7).

- **Rain rate:** Marshall–Palmer from 7 dBZ, capped at 55 dBZ, with no rain above 70 dBZ.
- **Hours:** each frame stands for the step that ends at its label, so the hour ending at H sums 12 CIRRUS or
  4 ODYSSEY frames, as the ERA5-Land hourly amounts end at their time stamp.
- **Index, not ground rain:** with no cleaning, the Belgian mean of July 2023 is about 370 mm. The bridge
  comparison therefore matches distributions, not amounts.
- **Produced by a script:** the cleaned ODYSSEY sums and the Belgian CIRRUS sums used from *Level only* on are
  written by `scripts/odyssey_clean_era5grid.py` (`docs/usage.md`); its CIRRUS files equal those of the notebook.
- **Cell-hours with no coverage count as dry.** The mean of a cell-hour is its sum times the frames over the
  covered pixels, so a complete hour with no covered pixel (a radar outage, the edge of the crop) is 0 mm, not
  NaN, and the selections by complete frames do not see it. Counted on 27/11/2026, these are 186, 6, 186 and 22
  of the 4.3, 4.3, 9.6 and 2.1 million complete cell-hours of A, B, C and D on the 186 Belgian cells (about 1 in
  25,000 or fewer), and 0.03–0.26% of the complete cell-hours of the 8,896 cells of *Whole crop*. That is
  negligible for the offsets and for the wet and dry counts, so they are left as they are.

![Monthly radar rain index and wet cell-hours over Belgium on the ERA5-Land grid, 2013–2026](figures/h3-level/monthly-radar-era5grid.png)

### Bridge mapping on synthetic data

`notebooks/07-mr-level-correction.ipynb`, section 5. Each ODYSSEY value goes to the bridge value with the
same cumulative probability over the ODYSSEY years, then to the CIRRUS value with the same cumulative
probability as that bridge value over the CIRRUS years. Dry stays dry: the wet frequency is set by the
threshold pair, as in the probability matching method (Rosenfeld et al. 1993, section 5a), and not by adding
rain at random as in frequency adaptation (Themeßl et al. 2012, section 2.2.2). This keeps the correction
deterministic.

The synthetic test uses one weather series per period for both the bridge and the product. ODYSSEY reads
half as strong as CIRRUS and misses weak rain. Scores are taken above the level that ODYSSEY still detects.

| weather of the CIRRUS years | share above that level: truth / plain / bridge | q50, q90, q99 over truth: plain | bridge |
|---|---|---|---|
| as the ODYSSEY years | 0.101 / 0.101 / 0.101 | 1.00, 1.01, 1.01 | 1.00, 1.00, 1.00 |
| drier | 0.100 / 0.047 / 0.100 | 0.81, 0.73, 0.70 | 1.00, 1.00, 1.00 |
| wetter | 0.101 / 0.101 / 0.101 | 1.74, 1.52, 1.44 | 1.00, 1.00, 1.00 |

- The plain mapping is right only when the two periods have the same weather. With a drier or a wetter
  CIRRUS period it is off by 30% to 74%.
- The bridge mapping recovers the truth in all three cases, provided the product-to-bridge relation is the
  same in both periods. That is the assumption the real bridges must satisfy.
- Rain that ODYSSEY never detects cannot be restored without inventing it. Below that level the corrected
  ODYSSEY stays drier than CIRRUS.

### Evaluation criteria, the same for the three variants

The two tests of #20, *In scope*, made concrete with measures the project already uses. Each variant is fitted
without the overlap days.

1. **Overlap days, 1–5/7/2024.** These are the 382 paired times over Belgium at 2 km: ODYSSEY at NT, corrected,
   and CIRRUS at NT+5, `zmean` (*ODYSSEY and CIRRUS alone*). The measures are:
   - the share of pixels at or above 10, 20 and 30 dBZ, the thresholds of *Validation against CIRRUS*;
   - the difference CIRRUS − corrected ODYSSEY at the 25th, 50th, 75th, 90th and 99th percentiles of all
     echoes and of echoes ≥ 10 dBZ.

   The same measures are taken on the hourly sums on the bridge grid, in mm.
2. **Continuity across 7/2024.** For each month, the ratio of the radar to the bridge is computed at the same
   percentiles of the wet cell-hours on the bridge grid. The jump is the mean ratio of the 12 CIRRUS months after
   7/2024 against the mean of the 12 ODYSSEY months before. It is compared with the spread of the same ratio
   from year to year within ODYSSEY 8/2018–6/2024, the last period. Proposed yardstick, ours, to be agreed at
   G1: a jump no larger than that spread.

The plain mapping is scored the same way. On the second test it has no bridge, so there it is scored only
on the overlap days.

### Plain seasonal quantile mapping on the overlap days

`notebooks/07-mr-level-correction.ipynb`, section 6. The fit maps ODYSSEY of the fitting months
(8/2018–6/2024, all pixels, dry included) onto CIRRUS of the same calendar months (2 km, ODYSSEY times). Dry
stays dry, and July 2024 is left out. The fit is applied to ODYSSEY on the 382 paired times:

| | share ≥ 10 / 20 / 30 dBZ | CIRRUS minus row at q25 / q50 / q75 / q90 / q99 [dB] |
|---|---|---|
| CIRRUS (target) | 0.226 / 0.134 / 0.058 | 0 |
| ODYSSEY, uncorrected | 0.156 / 0.084 / 0.036 | +2.0 / +4.0 / +3.5 / +2.5 / +5.0 |
| plain mapping, July, CIRRUS 2025 and 2026 | 0.090 / 0.048 / 0.021 | +4.0 / +5.5 / +4.5 / +3.0 / +5.5 |
| plain mapping, July, CIRRUS 2025 only | 0.174 / 0.097 / 0.044 | +0.5 / +2.0 / +1.5 / 0.0 / +3.0 |
| plain mapping, June–August, all CIRRUS | 0.131 / 0.065 / 0.026 | +1.0 / +3.5 / +4.5 / +3.5 / +6.0 |

- With all CIRRUS Julys, the plain mapping moves ODYSSEY **away** from CIRRUS. July 2026 is dry, so the
  mapping lowers ODYSSEY.
- With July 2025 alone it gets closer, but it is still lower than CIRRUS. The result depends on which CIRRUS
  year is in the fit, which is the year-to-year spread of *ODYSSEY and CIRRUS alone*.
- This is the baseline the bridges must beat.

### Radar against ERA5-Land, month by month

`notebooks/07-mr-level-correction.ipynb`, section 7; first use of the
ERA5-Land store of S9 (#83). The radar rain index of *Radar rain on the
ERA5-Land grid* and ERA5-Land are summed over the same hours and cells each
month: the 186 ERA5-Land cells full for both products, complete radar hours,
final ERA5-Land hours only (to 8/2026). 163 months, 2/2013 → 8/2026.

![Monthly ratio of the radar index to ERA5-Land and of their wet shares over Belgium, 2013–2026](figures/h3-level/radar-era5-monthly.png)

| step (log10 of the monthly ratio, `opera_ds.homog.step`) | 12 months each side | 24 months each side |
|---|---|---|
| amounts, 7/2024 | +0.090 (×1.23), t-test p 0.006, Mann–Whitney p 0.007 | +0.030 (×1.07), p 0.34 and 0.12 |
| amounts, 9/2024 | +0.049 (×1.12), p 0.16 and 0.11 | — |
| wet share (≥ 0.1 mm per cell-hour), 7/2024 | +0.084 (×1.21), p 0.0002 and 0.0007 | +0.057 (×1.14), p 0.0007 and 0.001 |
| amounts, 8/2018 (known OPERA change, check) | −0.197 (×0.64), p 0.002 and 0.004 | — |

- **Against ERA5-Land the change is small in amounts and clear in frequency.**
  CIRRUS has about 14–21% more wet cell-hours per ERA5-Land wet cell-hour
  than ODYSSEY, with either window. The amount ratio rises by 23% with 12
  months and 7% with 24, and only the first is significant. This is far less
  than the factor of about 2 on the overlap days 1–5/7/2024, which were
  almost dry at Uccle (*Homogeneity of the bridge*): the overlap days alone
  overstate the gap in amounts.
- **The ratio is not stable within each product.** ODYSSEY, with no cleaning,
  has artefact periods (spring 2018 and May 2020, when its wet share reaches
  3–4 times ERA5-Land's) and a slow decline from 4.1–4.3 in 2019–2022 to 3.5
  in 2023. CIRRUS falls from 5.0 (median of 7–12/2024) to 4.0 (2025) and 2.5
  (1–8/2026); 1–4/2026 are at 1.9–2.6, against 3.5–4.7 in the same months of
  2025. The radar/ERA5-Land ratio also has a seasonal cycle, higher in summer.
- **Not explained by radars missing from CIRRUS.** The Belgian, Dutch and
  nearby French and German radars are in at least 77% of the CIRRUS hours of
  every month of 2026 ([data.md](data.md), *Radars in the CIRRUS
  composites*). Against VMM the drop is also there
  and VMM / ERA5-Land is stable, so it is in CIRRUS (*Homogeneity of the
  bridge*, result).
- **Next.** Repeat on ODYSSEY cleaned as in H2, which #20 requires: below.

### ODYSSEY cleaned as in H2, against ERA5-Land and VMM

`notebooks/07-mr-level-correction.ipynb`, section 9 (12/11/2026). #20 asks
for ODYSSEY cleaned as in H2; CIRRUS stays as it is. `scripts/odyssey_clean_era5grid.py`
redoes the hourly sums of *Radar rain on the ERA5-Land grid* on the ODYSSEY
crops cleaned with `opera_ds.clean.clean_composite`, 4/2013 → 6/2024 (135
months, no unreadable file; 30 min with 16 processes):

- values above 70 dBZ removed, then Gabella on the whole crop;
- the static mask of the period (4/2013–11/2015, 12/2015–7/2018,
  8/2018–6/2024), the H2 rule on the monthly catalogue
  (`static_mask_proposal_P1–P3`, checked equal to the rule), each masked
  pixel switched with its radar within 20 km and the radars listed that day,
  filled as in EURADCLIM (*Static mask: rules in the literature*).

The same run keeps the raw sums, which match section 4 to 2e-5 mm. Cells,
hours and steps as in the two sections above.

![Radar / ERA5-Land per month, ODYSSEY raw and cleaned, and CIRRUS, over Belgium](figures/h3-level/radar-era5-monthly-clean.png)

| step in log10 (`opera_ds.homog.step`) | raw | cleaned |
|---|---|---|
| amounts / ERA5-Land at 7/2024, 12 months | +0.090 (×1.23), p 0.006 | +0.132 (×1.36), p < 0.001 |
| amounts / ERA5-Land at 7/2024, 24 months | +0.030 (×1.07), p 0.34 | +0.078 (×1.20), p 0.020 |
| wet share / ERA5-Land at 7/2024, 12 months | +0.084 (×1.21), p < 0.001 | +0.112 (×1.29), p < 0.001 |
| wet share / ERA5-Land at 7/2024, 24 months | +0.057 (×1.14), p 0.001 | +0.092 (×1.24), p < 0.001 |
| amounts / VMM at 7/2024, 12 and 18 months, same hours | +0.060 and +0.062 (×1.15, ×1.15) | +0.104 and +0.111 (×1.27, ×1.29) |
| amounts / ERA5-Land at 7/2024, 12 and 18 months, same hours as VMM | +0.091 and +0.088 (×1.23, ×1.22) | +0.135 and +0.137 (×1.36, ×1.37) |
| amounts / ERA5-Land at 8/2018, 12 months | −0.197 (×0.64), p 0.002 | −0.132 (×0.74), p 0.022 |
| amounts / ERA5-Land at 12/2015, 12 months | +0.071 (×1.18), p 0.37 | +0.093 (×1.24), p 0.18 |

p: two-sample t-test; the Wilcoxon–Mann–Whitney p-values give the same
reading (notebook).

- **The cleaning lowers ODYSSEY** by 21–33% of the yearly median ratio to
  ERA5-Land before 2019 and by 7–17% from 2019 (25% in 2020, with the May
  2020 artefact). In 2023 the ratio falls by 9%, close to the 8.4% of the
  Belgian annual sum that H2 removes in 2023 (*First version on ODYSSEY 2023*).
- **So the ODYSSEY → CIRRUS gap grows: about +36–37% in amounts against
  ERA5-Land and +27–29% against VMM** with 12 or 18 months, and **+24–29% in
  the wet share** against ERA5-Land. With 24 months the amount step against
  ERA5-Land is now significant (+20%).
- **The cleaned ratio is more even across years**: yearly medians 2.8–3.9
  over 2013–2024, against 3.5–5.6 raw; 3.1–3.7 in 2019–2023.
- **Artefact months shrink but stay.** The wet share relative to ERA5-Land
  peaks at 2.7 in spring 2018 (3.9 raw) and 2.4 in May 2020 (4.1 raw). The
  break at 8/2018 is still found, smaller (−0.132 against −0.197).

### The three variants on the ERA5-Land grid (first comparison)

`notebooks/07-mr-level-correction.ipynb`, section 10 (12/11/2026). The
criteria of *Evaluation criteria* on the hourly sums of the 186 common
ERA5-Land cells (mm per cell and hour), where the bridges live. How a mapping
fitted on this grid is applied to the 2 km / 15 min ODYSSEY pixels is not
decided yet, so the dBZ measures of test 1 are not computed here.

- **Data.** ODYSSEY cleaned as in H2 (above), CIRRUS as it is, final
  ERA5-Land, VMM with its uncovered cell-hours left out. Complete radar
  hours, except on the overlap days: CIRRUS has no frames at the quarter
  hours there, so an hour with at least 8 of 12 frames (our choice, no
  source) is scaled by 12 / frames (94 hours, 1/7 08:00 → 5/7 05:00).
- **Fit.** ODYSSEY 8/2018–6/2024, its last period (*Radars over time*), for
  ERA5-Land and the plain mapping; 2022–6/2024 for VMM, where our copy
  starts (from 17/5/2022, months of 2022 at 44–100%; 2021 has 1.9% of its
  files and was not downloaded). CIRRUS 7/2024–12/2025, and 7/2024–8/2026 as a check because of the
  2026 drop (#88). The overlap days are out of every fit.
- **Mapping.** Empirical quantile mapping (QUANT of Gudmundsson et al. 2012,
  section 2.3.1), pooled over the cells, with a 31-day window around each day of the
  year pooled over the fit years (Themeßl et al. 2012, section 2.2.1).
  Bridge variants as in section 5 of the notebook:
  ODYSSEY → bridge at the same probability in the ODYSSEY years, bridge →
  CIRRUS at the same probability in the CIRRUS years; plain: ODYSSEY →
  CIRRUS. Dry stays dry, so the wet frequency can only be lowered. A value
  above the fit range gets the largest target value, not the constant
  correction of QUANT (section 2.3.1); to be aligned if this variant is kept.

**Test 1, overlap days** (hourly sums, mm; ratio CIRRUS / row at the
percentiles of the wet cell-hours, ≥ 0.1 mm):

| | wet share | q25 | q50 | q75 | q90 | q99 | mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| CIRRUS (target) | 0.338 | 1 | 1 | 1 | 1 | 1 | 1 |
| ODYSSEY cleaned, uncorrected | 0.221 | 1.33 | 1.52 | 1.60 | 1.46 | 1.54 | 2.29 |
| ERA5-Land, CIRRUS to 12/2025 | 0.245 | 1.18 | 1.14 | 1.13 | 1.14 | 1.45 | 1.68 |
| ERA5-Land, CIRRUS to 8/2026 | 0.250 | 1.21 | 1.14 | 1.09 | 1.06 | 1.29 | 1.55 |
| VMM, CIRRUS to 12/2025 | 0.292 | 1.21 | 1.25 | 1.38 | 1.37 | 1.54 | 1.60 |
| VMM, CIRRUS to 8/2026 | 0.284 | 1.21 | 1.20 | 1.33 | 1.34 | 1.50 | 1.61 |
| plain, CIRRUS to 12/2025 | 0.197 | 1.23 | 1.47 | 1.50 | 1.33 | 1.63 | 2.47 |
| plain, CIRRUS to 8/2026 | 0.146 | 1.62 | 1.80 | 1.87 | 1.58 | 1.78 | 3.93 |

**Test 2, continuity across 7/2024** (log10 jump of radar / bridge, 12
CIRRUS months 7/2024–6/2025 against 12 corrected ODYSSEY months
7/2023–6/2024; against ERA5-Land with, after the slash, the standard
deviation of the yearly means of corrected ODYSSEY in 2019–2023, and * where
the jump is larger):

| against ERA5-Land | q25 | q50 | q75 | q90 | q99 | total |
|---|---|---|---|---|---|---|
| ODYSSEY cleaned, uncorrected | −0.005/0.020 | −0.013/0.029 | +0.011/0.032 | +0.033/0.041 | +0.074/0.038 * | +0.132/0.028 * |
| ERA5-Land, CIRRUS to 12/2025 | −0.004/0.022 | +0.003/0.029 | +0.013/0.032 | +0.010/0.039 | +0.009/0.045 | +0.026/0.030 |
| ERA5-Land, CIRRUS to 8/2026 | +0.013/0.023 | +0.015/0.033 | +0.031/0.034 | +0.048/0.040 * | +0.066/0.047 * | +0.079/0.035 * |
| VMM, CIRRUS to 12/2025 | −0.033/0.021 * | −0.031/0.030 * | −0.017/0.030 | −0.003/0.036 | +0.046/0.032 * | +0.039/0.031 * |
| VMM, CIRRUS to 8/2026 | −0.003/0.020 | −0.004/0.032 | +0.026/0.032 | +0.050/0.041 * | +0.086/0.041 * | +0.089/0.030 * |
| plain, CIRRUS to 12/2025 | −0.000/0.022 | +0.019/0.032 | +0.053/0.040 * | +0.065/0.046 * | +0.080/0.041 * | +0.183/0.042 * |
| plain, CIRRUS to 8/2026 | +0.011/0.021 | +0.032/0.032 * | +0.066/0.038 * | +0.080/0.047 * | +0.105/0.043 * | +0.191/0.038 * |

| against VMM (from 7/2023; no yardstick) | q25 | q50 | q75 | q90 | q99 | total |
|---|---:|---:|---:|---:|---:|---:|
| ODYSSEY cleaned, uncorrected | +0.000 | −0.013 | −0.021 | −0.021 | −0.009 | +0.104 |
| ERA5-Land, CIRRUS to 12/2025 | +0.002 | +0.004 | −0.016 | −0.040 | −0.073 | −0.001 |
| ERA5-Land, CIRRUS to 8/2026 | +0.018 | +0.016 | +0.001 | −0.005 | −0.017 | +0.051 |
| VMM, CIRRUS to 12/2025 | −0.026 | −0.029 | −0.048 | −0.055 | −0.039 | +0.010 |
| VMM, CIRRUS to 8/2026 | +0.004 | −0.001 | −0.005 | −0.001 | +0.001 | +0.061 |
| plain, CIRRUS to 12/2025 | +0.009 | +0.021 | +0.022 | +0.013 | +0.001 | +0.156 |
| plain, CIRRUS to 8/2026 | +0.020 | +0.035 | +0.035 | +0.029 | +0.023 | +0.163 |

- **The plain mapping is worse than no correction.** On the overlap days it
  lowers the wet share and the mean; across 7/2024 it leaves the largest
  jumps. It copies the weather of the CIRRUS years (*Consequence for the
  plain seasonal quantile mapping*).
- **Both bridges about halve the gap on the overlap days**, but none
  reaches CIRRUS: the mean stays 1.55–1.68 times lower. ERA5-Land brings
  the percentiles closest (1.06–1.21 up to q90); VMM the wet share (0.28–0.29
  against 0.34). With 2022 in the VMM fit its percentiles come closer (1.20–1.38
  against 1.23–1.47) and the conclusions do not change. The overlap days are 94 hours of one almost dry spell
  (*Climate around the switch*), so this test weighs little.
- **ERA5-Land with CIRRUS to 12/2025 is the only variant with every jump
  within the yardstick against ERA5-Land.** That test is partly in-sample,
  since the fit is on ERA5-Land and CIRRUS 7/2024–6/2025. Against VMM, an
  independent check, its total jump is −0.001 and its percentile jumps are
  within ±0.04 up to q90; q99 is −0.073, so its corrected ODYSSEY is higher
  than CIRRUS at the top end, relative to VMM.
- **The CIRRUS period changes the result** (#88): with 2026 in the fit the
  target is lower, and ERA5-Land fails the yardstick at q90, q99 and the
  total.
- **The artefact month May 2020 does not matter here.** Left out of the
  ODYSSEY fit, the overlap days are unchanged (the 31-day windows of early
  July do not reach May) and every jump of test 2 moves by less than 0.005
  (notebook, check after section 10). It matters for the cleaning (H2, the
  rolling mask) and for H4, not for the fit.
- **First reading, not a choice.** ERA5-Land ≥ VMM, both far ahead of the
  plain mapping, which #20 prefers when results are similar because it is
  pan-European. Left open then, settled since (*Summary for G1*): how a mapping on the bridge grid is applied to
  the ODYSSEY pixels; the CIRRUS period, after #88; the yardstick, ours (a
  jump within the year-to-year spread).
- **From the bridge grid to the pixels: what the literature says.** Fitting on
  the bridge grid compares like with like. Applying the same deterministic
  mapping to 2 km / 15 min pixel values, as if they were cell-hour sums, is
  quantile mapping across a scale gap, which Maraun (2013, sections 1 and 3)
  shows is not feasible for precipitation: area extremes overestimated by
  about 30%, drizzle overcorrected, trends changed. The remedies he names
  (section 4) are to correct only the level (the mean) or to add a
  stochastic step; Volosciuk et al. (2017) correct at the grid scale and
  handle the finer scale with a separate stochastic model. For DECADE the
  small-scale structure is already in the radar, so a level correction per
  cell and hour (the ratio of corrected to raw cell-hour sum, applied to the
  pixels inside) would keep it; neither paper tests this on radar data, so
  the choice was left for G1. Settled since: one offset per period, applied as
  a shift in dBZ, which corrects the level only (*Summary for G1*).

### Level only: one offset for period C (choices of 13/11/2026)

**Superseded on 17/11/2026 by *Level on the intensity*: the offsets applied are on the intensity.** This
section, on the volume, is kept as the record of how the decision was reached.

`notebooks/07-mr-level-correction.ipynb`, section 12 (16/11/2026). The choices of 13/11/2026 for G1 (#20 and
the comments of 13/11 on #79):
- **level only**: one offset per period, radar / bridge against the target D, with its 95% interval, applied to
  the pixels as one shift in dBZ (rain × k is +16·log10 k dB, Marshall–Palmer);
- **seasonal offsets** only if the seasonal difference exceeds the year-to-year spread;
- **a check by rings** of distance from the nearest radar;
- **target D**: CIRRUS 7/2024–17/11/2025, before CIRRUS 1.5.0 (#88);
- **continuity yardstick**: the year-to-year spread of the corrected ratio, with years left out in turn, and its
  interval.

Here period C, 8/2018–6/2024 (*Radars over time*); A and B are in the next section.

**Data.** As in *ODYSSEY cleaned as in H2*: ODYSSEY cleaned, CIRRUS as it is, the 186 common ERA5-Land cells,
complete radar hours, final ERA5-Land. Months with less than half of their hours are left out (our choice, no
source: the offset is balanced over the calendar months, so a month left out only drops from its calendar month);
11/2025 counts its 17 days. That gives 71 months in C and 17 in D.

**Offset.** For each month, log10 of radar / ERA5-Land. For each calendar month, the mean over D minus the mean
over C. The offset is the mean of these 12 differences, so every season weighs the same, although D covers
July–November twice. The 95% interval comes from the spread of the 12 differences (t, 11 degrees of freedom).

| period C against D | offset log10 | factor on ODYSSEY | shift | 95% interval |
|---|---:|---:|---:|---|
| ERA5-Land, 186 cells | +0.100 | ×1.26 | +1.6 dB | ×1.09–1.45 (+0.6 to +2.6 dB) |
| without May 2020 (artefact month) | +0.104 | ×1.27 | +1.7 dB | ×1.11–1.45 |
| cells 0–50 km from the nearest radar (139) | +0.098 | ×1.25 | +1.6 dB | ×1.07–1.47 |
| cells 50–100 km (47) | +0.106 | ×1.28 | +1.7 dB | ×1.16–1.41 |

![Radar / ERA5-Land per month: ODYSSEY period C raw and corrected, CIRRUS 7/2024–11/2025](figures/h3-level/level-offset-C.png)

- **One offset brings C to the level of D.** The ratio of the totals gives ×1.32. Without the calendar-month
  balance the offset would be +0.117, because the CIRRUS summers and autumns count twice.
- **Distance from the radar changes nothing.** The two rings differ by 0.008, far inside their intervals. No
  cell is more than 74 km from a radar, so the ring beyond 100 km is empty in Belgium.
- **Seasons: the rule is met in two seasons, on one year of D.**

  | season | offset | minus the single offset | year-to-year sd of the season in C | rule |
  |---|---:|---:|---:|---|
  | DJF | +0.143 (×1.39) | +0.042 | 0.082 | within |
  | MAM | +0.026 (×1.06) | −0.074 | 0.036 | exceeds |
  | JJA | +0.063 (×1.16) | −0.037 | 0.052 | within |
  | SON | +0.170 (×1.48) | +0.069 | 0.062 | exceeds |

  - By the letter of the rule, spring and autumn exceed the spread.
  - D has one spring, 2025, and one or two of each other season. So the seasonal offset of D is one or two
    years of weather, and its own year-to-year spread is not in the comparison.
  - The 12 monthly differences do not differ by season (one-way analysis of variance, p 0.25).
  - So the evidence for seasonal offsets is weak. Settled since: no seasonal offsets (*Level on the intensity*,
    table 2).
- **Same window for the two bridges** (comment of 13/11 on #79). C is restricted to 5/2022–6/2024. VMM has
  enough hours from 7/2022, so the window has 24 months of C and 17 of D. Both bridges use the same hours and
  cells:

  | bridge, C 7/2022–6/2024 against D | offset | 95% interval |
  |---|---:|---|
  | VMM | +0.101 (×1.26) | ×1.10–1.45 |
  | ERA5-Land, same hours and cells | +0.125 (×1.33) | ×1.13–1.57 |
  | ERA5-Land, whole C (above) | +0.100 (×1.26) | ×1.09–1.45 |

  - The two intervals overlap, so ERA5-Land can carry the whole of C. The rule, set on 13/11/2026: if the two
    bridges agree within their 95% intervals on the same window, ERA5-Land carries the whole period, and
    CERRA-Land is the independent check for A and B.
  - On this window ERA5-Land gives 0.024 more than VMM. VMM / ERA5-Land itself rises by 0.019 from the C window
    to D, about the same amount.
  - The ERA5-Land offset on the short window (×1.33) is within the interval of the whole C (×1.26).
- **Continuity across 7/2024: the jump is within the yardstick.** C is split into six July–June years
  (8/2018–6/2019 has 11 months). Each year is left out in turn: the offset is refitted on the others and
  applied to it.
  - The corrected yearly means are +0.590 to +0.696, with offsets of the others from +0.094 to +0.112.
  - The yardstick is their standard deviation: 0.044, with a 95% interval of 0.028–0.109 (chi-square, 5
    degrees of freedom). It rests on 6 yearly values, so it is very uncertain.
  - The jump is D 7/2024–6/2025 (+0.640) minus the corrected 7/2023–6/2024 (+0.603, offset fitted without that
    year): +0.037 (×1.09). That is within the yardstick (0.044), but above the lower end of its interval
    (0.028).
- **Superseded on 17/11/2026:** the offset applied to C is the intensity offset, ×1.01 (*Level on the
  intensity*), not the volume offset ×1.26 of this section. Seasonal offsets are answered there too.

### Level offsets of periods A and B

**Superseded on 17/11/2026 by *Level on the intensity*: the offsets applied are on the intensity.** This
section, on the volume, is kept as the record of how the decision was reached.

`notebooks/09-mr-level-periods.ipynb` (16/11/2026). The procedure of the section above, for the two earlier
ODYSSEY periods: A, 4/2013–11/2015, and B, 12/2015–7/2018 (*Radars over time*). D is still CIRRUS
7/2024–17/11/2025. CERRA-Land is the independent check of ERA5-Land at 12/2015 and 8/2018, where VMM is not
available (comment of 13/11/2026 on #79).

**Data.** The monthly sums per cell of the section above, from 4/2013: 152 months, A 32, B 32, C 71, D 17.

For CERRA-Land, the radar and ERA5-Land are averaged over the 186 cells and summed into 06–06 UTC days, as in
*ERA5-Land against CERRA-Land (H3b)* below. Only days with all 24 hours complete are kept (4,262 days). CERRA-Land
is averaged over its 488 cells whose centre lies in one of the 186 cells. So the check uses the same area as the
offsets, and ODYSSEY need not be recomputed on the CERRA-Land grid.

The days are aligned: ERA5-Land and CERRA-Land correlate at 0.94 on the same day and at 0.29 one day apart.

**Offsets against D, ERA5-Land, 186 cells:**

| period | offset log10 | factor on ODYSSEY | shift | 95% interval |
|---|---:|---:|---:|---|
| A, 4/2013–11/2015 | +0.155 | ×1.43 | +2.5 dB | ×1.20–1.69 (+1.3 to +3.7 dB) |
| A without the summers 2014 and 2015 | +0.147 | ×1.40 | +2.4 dB | ×1.17–1.68 |
| B, 12/2015–7/2018 | +0.054 | ×1.13 | +0.9 dB | ×0.97–1.32 (−0.2 to +2.0 dB) |
| B without 3–6/2018 (artefact months) | +0.076 | ×1.19 | +1.2 dB | ×1.03–1.37 |
| C, 8/2018–6/2024 (section above) | +0.100 | ×1.26 | +1.6 dB | ×1.09–1.45 |

![Radar / ERA5-Land per month, the three ODYSSEY periods raw and corrected, CIRRUS, and ERA5-Land / CERRA-Land](figures/h3-level/level-offsets-periods.png)

**CERRA-Land confirms the steps of ERA5-Land.** The table gives the step of log10 of the monthly ratio, with 12
months each side, and the t-test p-value (`opera_ds.homog.step`):

| step, 12 months each side | radar / ERA5-Land | radar / CERRA-Land | ERA5-Land / CERRA-Land |
|---|---:|---:|---:|
| 12/2015 | +0.094 (p 0.17) | +0.089 (p 0.23) | −0.005 (p 0.83) |
| 8/2018 | −0.128 (p 0.03) | −0.117 (p 0.06) | +0.010 (p 0.67) |
| 7/2024 | +0.132 (p < 0.001) | +0.162 (p < 0.001) | +0.029 (p 0.24) |

- The radar steps are the same with both bridges, and the ratio of the two bridges has no step. So the steps
  are in ODYSSEY, not in ERA5-Land. With 24 months each side the reading is the same (notebook).
- With CERRA-Land as the bridge, on the same days, the offsets are higher: ×1.67 for A (95% ×1.42–1.96), ×1.28
  for B (×1.05–1.56), ×1.32 for C (×1.10–1.58).
  - The ERA5-Land offsets on these days are ×1.44, ×1.14 and ×1.27.
  - The difference grows with age: +0.064 for A, +0.049 for B, +0.016 for C. This is the slow drift of
    ERA5-Land against CERRA-Land (*The monthly ratio over Belgium*, below), not a step.
  - The intervals overlap for every period. By the rule of the section above (two bridges that agree within
    their intervals), ERA5-Land carries A and B. Over Belgium the RMI check settles the difference: CERRA-Land
    drifts (*Check against the RMI automatic stations*, below).

**Continuity across the period boundaries.**
- Each period is split into 12-month blocks aligned to its end. Each block is left out in turn: the offset is
  refitted on the rest of its period and applied to it.
- The yardstick is the standard deviation of the corrected means of the 9 full blocks of A, B and C: 0.082,
  with a 95% interval of 0.055–0.157. It is larger than the 0.044 of C alone, because A and B vary more.

| boundary | jump (corrected after minus corrected before) | against the yardstick 0.082 |
|---|---:|---|
| 12/2015, A → B | +0.013 (×1.03) | within |
| 8/2018, B → C | −0.134 (×0.73) | larger; within the upper end of its interval (0.157) |
| 8/2018, without 3–6/2018 in the fit and the block | −0.086 (×0.82) | just larger |
| 7/2024, C → D | +0.037 (×1.09) | within |

- **B is not homogeneous.** Its corrected yearly means rise from +0.513 (12/2015–7/2016) to +0.584
  (8/2016–7/2017) and +0.757 (8/2017–7/2018). The offset of B fitted without its last year is +0.034; without
  its first, +0.026. With a single offset, the end of B stays above C. Spring 2018, the artefact months
  (*ODYSSEY cleaned as in H2*), explains part of it.
- **The steps depend on the distance from the radar.** Here is the local 12-month step of radar / ERA5-Land at
  each boundary, by ring:
  - 12/2015: +0.105 at 0–50 km (139 cells), +0.051 at 50–100 km (47 cells);
  - 8/2018: −0.145 near the radar, −0.079 far from it.

  So the offsets of A and B differ by ring, while those of C do not:
  - A: ×1.39 near, ×1.61 far;
  - B: ×1.08 near, ×1.38 far;
  - C: ×1.25 near, ×1.28 far.

  The intervals still overlap (B: ×0.91–1.28 near, ×1.20–1.59 far). This fits the OPERA changes at both dates,
  which act mostly near the radars (*Radars over time*).
- **Seasons.**
  - A has 2–3 years of each season, and its 12 monthly differences differ by season (one-way analysis of
    variance, p 0.04): the offsets are lower in spring and summer and higher in autumn and winter. This matches the summer echoes near
    the radars until 2015 (*Radars over time*).
  - B does not (p 0.30).

**The questions this section left open, answered on the intensity (19/11/2026):**
- **B at 8/2018:** on the intensity B does not break; the jump is within the yardstick (*Continuity and jumps on
  the intensity*). The volume break is the frequency step, documented and not corrected.
- **Rings:** the intensity residuals of the rings are within U in every period (*Level on the intensity*,
  table 2), so there are no offsets by ring.
- **Seasons of A:** no seasonal residual of A on the intensity both exceeds U and rests on two CIRRUS years or
  more (*Level on the intensity*, table 2), so there are no seasonal offsets.
- **ERA5-Land or CERRA-Land:** settled for Belgium by the RMI check (*Check against the RMI automatic stations*,
  below): CERRA-Land drifts, and the offsets use ERA5-Land.
- **Open at the time, decided on 30/11/2026 and confirmed at G1:** A at 12/2014, B outside Belgium, the Netherlands
  and the sea (*Summary for G1*, at the
  head of this chapter).

### Uncertainty budget of the level correction (for G1)

**Superseded in part on 17/11/2026 by *Level on the intensity*: the offsets applied are on the intensity.** The
tables of the first version, on the volume, are no longer here. This section keeps how the terms are built and
combined; the numbers on the intensity are in *Level on the intensity*.

Asked on #96 (16/11/2026). Every layer of H3 leaves a trace, whether it is used or dropped, so that the method can
be judged where a local check is not possible. Two kinds of layer:
- **in the correction**: they change the number applied to the pixels, and must use pan-European data only;
- **check only**: they test an assumption and can shrink a term where they exist.

The budget comes in two parts, which are not added together:
1. **The uncertainty of the level**: how well the one offset of a period is known, over the area and the year.
2. **The residual of one offset**: how far that offset stays off for a given season or ring. The offset is
   balanced over the 12 calendar months, so the seasons average out over a year by construction; the rings
   average out over the area. Their spread says how far a winter or a ring stays off after the correction, not
   how uncertain the yearly offset is. Mixed into the level, the seasons would dominate every period, as if no
   correction were possible.

`notebooks/09-mr-level-periods.ipynb`, sections 6 (volume) and 8 (intensity). Values are in log10; ×16 gives dB.

**How the terms are combined** (JCGM 100:2008, the *Guide to the expression of uncertainty in measurement*):
- **The offset.** Its 95% interval comes from 12 monthly differences, a t interval with 11 degrees of freedom,
  so u = half-width / 2.20, with 11 degrees of freedom.
- **The bridge over Europe.** The offsets are written around their ERA5-Land value; CERRA-Land, the other
  candidate, gives an offset at a gap g from it.
  - If the bridge may lie anywhere up to g from ERA5-Land, the term is rectangular with half-width g, so
    u = g/√3 (section 4.3.7). The full width g with u = g/√12, as in the first version, holds only around the
    midpoint of the two bridges, which is not where the offsets are.
  - The other choice is to leave the term out, because over Belgium the RMI check shows that CERRA-Land drifts,
    and a known systematic effect is corrected, not covered by a larger uncertainty (sections 3.2.4 and 6.3.1,
    note). Outside Belgium no such check exists.
  - **Decided on 27/11/2026:** u = g/√3 for the column over Europe, since
    there the drift of either bridge is not tested. The column over Belgium uses the RMI term instead (next).
- **The bridge over Belgium**, after the RMI check, is the 95% interval of the ERA5-Land / stations trend times
  the years between the middle of the period and the middle of D. It is a t interval, so u = half-width / t at
  its degrees of freedom.
- **Independent terms add in quadrature** (section 5.1.2), and U = k·u. The coverage factor k is the t quantile
  at the effective degrees of freedom of the Welch–Satterthwaite formula (section 6.3.3, annex G, G.4.1); a
  rectangular term with known limits counts with infinite degrees of freedom (G.4.2). Here k is 1.99–2.18.
  With k = 2, as in the first version, U came out narrower than the offset's own t interval where the offset
  term dominates.
  - The uncertainty budget of a homogenised climate record does the same: Lenssen et al. (2019) add independent
    components as variances, and warn that correlations left out make the total too small.
  - The bridge term is systematic: the same for every pixel, and going the same way for A, B and C. So wherever
    periods are combined or compared it adds linearly (section 5.2.2, note 1).

**Rule for seasons and rings** (16/11/2026): offsets by season or by ring only where the residual of one offset
exceeds U of the level over Europe and rests on more than one CIRRUS year. It is applied on the intensity in
*Level on the intensity*, table 2.

**What the budget shows:**
- **The RMI check decides which bridge to trust over Belgium, but it does not shrink the level term.** Its trend
  interval is wide, so the remaining drift term is of the order of the offset term for A. What it removes is a
  bias: without it, the A offset could have been anywhere between the two bridges.
- **This does not transfer to the rest of Europe.** The drift of CERRA-Land depends on its local gauge input
  (Monteiro and Morin 2023; Wood et al. 2025), and open stations like the RMI ones do not exist everywhere.

**Rule proposed for G1.** A local check is worth adding only where its term is at least half the largest term of
the level for the period.
- The reason is arithmetic, in quadrature: a term 0.3 times the largest raises the total by 4%, a term 0.5
  times by 12%, and an equal one by 41%.
- The threshold of one half is ours, not from a source.
- Over Belgium, on the intensity, the largest level term is the offset term in every period (*Level on the intensity*,
  table 1). The Belgian bridge term is about 0.5 of it for A, 0.4 for B and 0.2 for C.
- So by this rule the RMI check is worth it for A, just, and not for B or C.

### Volume or intensity: how often it rains and how hard

Question of 16/11/2026: should the level correction act on the volume or on the intensity of the rain? The
offsets above are on the volume, the ratio of the monthly sums. `notebooks/09-mr-level-periods.ipynb`, section 7.

**The split.** A monthly sum is the number of wet hours times their mean rain. So per month, and exactly:

log10(radar / ERA5-Land) = frequency + intensity + below-threshold share

- **frequency**: log10 of the ratio of the wet cell-hours (at least 0.1 mm, as in *Radar against ERA5-Land, month
  by month*). 0.1 mm in an hour is the rain rate at the 7 dBZ threshold below which the radar counts no rain
  (Marshall–Palmer gives 0.10 mm/h at 7 dBZ; Imhoff et al. 2020, section 2.2.1). It is also the resolution of gauge
  amounts, which sets the wet threshold in Gudmundsson et al. (2012, section 2.2);
- **intensity**: log10 of the ratio of their mean rain;
- **below-threshold share**: the rain under 0.1 mm, small (−0.008 to 0.000).

The balanced offset is linear, so the offset on the volume splits the same way. A shift in dBZ multiplies every
rain rate above the 7 dBZ threshold, so it acts mainly on the intensity. It also adds wet cell-hours: pixels below
7 dBZ cross the threshold, and a cell-hour is a sum over many pixels and frames. The 55 dBZ cap holds back the
top. The closure test of #100 measures the split on the pixels: on A (2014), a shift of +0.127 lifts the
intensity by +0.085 and the frequency by +0.043; on B (2017) +0.017 and +0.005 of +0.023; on C (2021) +0.005
and +0.001 of +0.006.

| period, against D | volume | frequency | intensity | q50 | q90 | q99 |
|---|---|---|---|---:|---:|---:|
| A | ×1.43 (+0.155) | ×1.08 (+0.035), ×0.97–1.21 | ×1.34 (+0.127), ×1.19–1.51 | +0.043 | +0.149 | +0.172 |
| B | ×1.13 (+0.054) | ×1.07 (+0.030), ×0.95–1.22 | ×1.06 (+0.023), ×0.95–1.18 | −0.035 | +0.049 | +0.029 |
| C | ×1.26 (+0.100) | ×1.26 (+0.101), ×1.14–1.40 | ×1.01 (+0.006), ×0.91–1.13 | −0.022 | +0.006 | +0.029 |

q50, q90 and q99 are the median, 90th and 99th percentiles of the wet cell-hours, as balanced offsets in log10
(95% half-widths 0.05–0.07). With thresholds of 0.5 and 1 mm the intensity offsets stay within 0.03 of these
(A +0.122 and +0.103, B +0.047 and +0.044, C +0.009 and +0.012).

**The steps** (`opera_ds.homog.step`, log10, 12 months each side; 7/2024 without 5/2020):

| step | volume | frequency | intensity |
|---|---|---|---|
| 12/2015 | +0.093 (p 0.18) | −0.054 (p 0.22) | +0.153 (p 0.001) |
| 8/2018 | −0.132 (p 0.02) | −0.143 (p 0.006) | +0.003 (p 0.95) |
| 7/2024 | +0.132 (p < 0.001) | +0.112 (p < 0.001) | +0.033 (p 0.29) |

With 16 months each side the same pattern holds. Each date was known before these tests (*Radars over time*).

**After the volume offsets.** The radar hours are multiplied by the volume offset of their period, and the split
is done again (D minus the corrected period; negative means the period is now above D):

| period | frequency | intensity | q50 | q90 | q99 |
|---|---:|---:|---:|---:|---:|
| A | −0.003 | +0.009 | −0.044 | +0.021 | +0.031 |
| B | +0.018 | −0.019 | −0.066 | +0.005 | −0.020 |
| C | +0.079 | −0.074 | −0.078 | −0.079 | −0.063 |

![Wet cell-hours and their mean rain, radar / ERA5-Land, by month and period mean, 2013–2025](figures/h3-level/level-frequency-intensity.png)

**What the split shows:**
- **The radar changes are of two kinds.**
  - At 12/2015 ODYSSEY changes how hard it rains, not how often.
  - At 8/2018 and 7/2024 it changes how often it rains, and the mean rain of the wet hours does not move.
  - The 7/2024 step in frequency matches the wet share found in *Radar against ERA5-Land, month by month*.
- **For C the whole volume offset is frequency.**
  - CIRRUS has about 26% more wet cell-hours than ODYSSEY C per ERA5-Land wet cell-hour, in every season (+0.086
    to +0.125).
  - The intensity offset is ×1.01 (×0.91–1.13), at the median, the 90th and the 99th percentile alike.
  - A shift in dBZ adds wet hours only together with intensity, through the pixels that cross the threshold
    (above). The volume offset applied to the hourly sums makes C about 19% too strong at every percentile
    (−0.06 to −0.08), and CIRRUS still has about 20% more wet cell-hours (+0.079).
- **For A the volume offset is mostly intensity**, and once applied, both frequency and intensity are within
  0.01 of D. The gap grows with the rain, though: +0.04 at the median, +0.17 at the 99th percentile. One factor
  leaves the median about 10% too strong (−0.044) and the 99th percentile about 7% too weak (+0.031).
- **For B both parts are small**, inside their intervals.
- **So the correction on the intensity is close to the volume one for A and B, and near zero for C.** The
  frequency gap of C needs a step that matches the wet frequency first, as in the probability matching method
  (Rosenfeld et al. 1993, section 5a) and in frequency adaptation (Themeßl et al. 2012, section 2.2.2). The bridge
  mapping of notebook 07 does this with its threshold pair (*Bridge mapping on synthetic data*). A shift in dBZ
  alone does not: the frequency it adds is tied to the intensity it adds, so it cannot set the two separately.
- **Limits.**
  - A wet cell-hour is a mean over 0.1° and one hour, not a pixel at 5 minutes. Whether CIRRUS has more rain area
    or more rain time, and why, this does not say.
  - ERA5-Land rains too often and too weakly (*Bridge candidates*). This cancels in the offsets as long as it
    does not change over time. The RMI check found no trend in its totals; its wet frequency was not checked.

### Are the extra echoes of CIRRUS rain? Wet and dry hours

Asked on #96 (comment of 17/11/2026): does the frequency gap of C against D sit in hours that the references
call dry (CIRRUS keeps echoes that are not rain) or in wet hours (ODYSSEY loses light rain)?
`scripts/qc_dry_wet_hours.py`.

**Setup.**
- The hourly sums of *Volume or intensity*: ODYSSEY cleaned for A, B, C; CIRRUS as it is for D, to 17/11/2025;
  complete radar hours; final ERA5-Land. Wet means at least 0.1 mm in the hour.
- **References:**
  - ERA5-Land on the 186 cells, per cell-hour;
  - the 14 RMI stations, per validated station-hour, against the radar sum of the cell that holds each station.
    A point against a cell mean gives large shares in every period, so only the differences between periods
    count.
- **Rings:** distance from the nearest Belgian radar in the composite that month: Wideumont always; Jabbeke from
  12/2014; Helchteren from 4/2018 (*Radars over time*).
- **Where a gap sits:** per month, F = radar-wet hours / reference-wet hours. It splits exactly into
  - FA = (radar wet, reference dry) / reference wet;
  - H = (radar wet, reference wet) / reference wet.

  The change of F, FA and H between two periods is balanced over the 12 calendar months, with a 95% t interval.

| period | radar wet, ERA5-Land dry | ERA5-Land wet, radar dry | F, ERA5-Land | radar wet, station dry | station wet, radar dry |
|---|---:|---:|---:|---:|---:|
| A | 0.495 | 0.378 | 1.23 | 0.493 | 0.162 |
| B | 0.483 | 0.366 | 1.23 | 0.575 | 0.219 |
| C | 0.389 | 0.348 | 1.07 | 0.525 | 0.156 |
| D | 0.493 | 0.322 | 1.34 | 0.645 | 0.127 |

| change of F, ERA5-Land | dF | in dry hours (dFA) | in wet hours (dH) | share in dry hours |
|---|---:|---:|---:|---:|
| C → D | +0.275 ± 0.141 | +0.243 ± 0.170 | +0.033 ± 0.053 | 0.88 |
| 8/2018, 12 months each side | −0.499 ± 0.365 | −0.509 ± 0.385 | +0.009 ± 0.057 | 1.02 |
| 12/2015, 12 months each side | −0.187 ± 0.283 | −0.174 ± 0.258 | −0.012 ± 0.055 | 0.93 |

**With the stations:**
- C → D: dF +0.79 ± 0.58, of which +0.77 ± 0.59 in station-dry hours and +0.02 ± 0.04 in station-wet hours.
- The share of radar-wet hours where the station is dry rises from C to D at all 13 stations with data in both
  periods.
- The largest rise is at Diepenbeek, 17 km from Helchteren: F goes from 2.33 to 4.24.

**What it shows:**
- **C against D:** the frequency gap is in the hours that both references call dry: about 90% with ERA5-Land,
  about 97% with the stations. In wet hours D gains little, and not significantly.
  - So CIRRUS, like A and B, keeps echoes that the references do not see as rain, and C has fewer of them.
  - This is not ODYSSEY C losing light rain.
- **8/2018:** the frequency step is all in dry hours. This is the fall of the near-radar echo frequency found in
  H2 (*Radars over time*), seen from H3. Its cause is not documented.
- **12/2015:** the frequency change is not significant. The step there is in intensity (*Volume or intensity*).
- **Split further:**
  - **ring:** the dry-hour gain of D over C is about the same in every ring (+0.20 to +0.30);
  - **hour:** it is largest at 03–09 UTC (+0.32 and +0.36) and smallest at 12–15 UTC (+0.14 ± 0.11);
  - **season:** it is positive in all four, and clear only in autumn (+0.31 ± 0.16; 3 calendar months each).
- **Limits:**
  - ERA5-Land can be dry where light rain falls, and wrong in timing for showers.
  - The station check compares a point with a cell.
  - D has 17 months.

**The QC chains, from the literature** (summaries in `docs/sources/`):
- The filters are the same BALTRAD modules in ODYSSEY and CIRRUS: hit accumulation, bRopo, beam blockage,
  satellite filter. Each data provider chooses which of them run on its radars (Bouilloud et al. 2024, section 8;
  CIRRUS product sheet).
- No document lists them for the Belgian radars.
- Beam blockage and the satellite filter entered ODYSSEY in December 2015 (Saltikoff et al. 2019, sections 2.2
  and 3; Peura et al. 2017; Haase and Johnson 2018, section 3.1).
- What changed in the 2023 satellite filter of CIRRUS is not documented.

### Level on the intensity (proposal of 17/11/2026 for G1)

Proposal on #96 (17/11/2026): correct the intensity only, and document the frequency gap.
- The rule of H2 is to match CIRRUS, not to be cleaner than it, with only real-time steps (review of #74).
- A, B and CIRRUS keep echoes in dry hours at about the same rate, and C has fewer (*Are the extra echoes of
  CIRRUS rain?*).
- Matching CIRRUS in frequency would therefore add to C echoes that are not rain.
- Applied to the pixels, the volume offset of C (×1.26) would scale real rain by 26% to make up for those echoes.
- The intensity offsets are applied as a shift in dBZ (+16·log10 k). On the pixels part of the shift goes into
  the frequency (*Volume or intensity*, closure test of #100).
  - On A, +0.085 of the +0.127 reaches the intensity, so ×1.34 leaves A 0.042 below D on the pixels (×1.10,
    +0.7 dB). On B and C the residual is 0.006 and 0.001.
  - **Decided on 30/11/2026:** k is kept as estimated, not calibrated on the pixels ([roadmap](roadmap.md),
    *Decisions taken*).

`notebooks/09-mr-level-periods.ipynb`, section 8. Terms combined as in *Uncertainty budget of the level
correction*:
- **Offset:** the intensity offsets of *Volume or intensity*, t interval with 11 degrees of freedom.
- **Bridge over Europe:** CERRA-Land is daily, so the intensity offset is computed on the 06–06 days (area mean
  of the 186 cells) against ERA5-Land and against CERRA-Land. A wet day has at least 1 mm, the daily wet threshold
  of Goudenhoofdt and Delobbe (2009). The interval is written around the ERA5-Land offset, and the gap g between
  the two bridges is the half-width of a rectangular term, u = g/√3 (JCGM 100:2008, 4.3.7). **Decided on
  27/11/2026:** it keeps the term over Europe, where no check like the RMI one
  exists. Leaving the term out instead gives intervals about equal to those over Belgium (notebook 09, section 8,
  prints both).
- **Bridge over Belgium:** the trend of the wet-day intensity of ERA5-Land against the 12 RMI stations is ×1.01 a
  decade (95% ×0.96–1.06, t interval with 155 degrees of freedom). The check is the same as in *Check against the
  RMI automatic stations*, with a wet day of at least 1 mm on both. For comparison, the totals of the same wet days
  give ×1.03 (×0.95–1.12).
- **Coverage factor:** k from the effective degrees of freedom (Welch–Satterthwaite), not 2.

**1. Uncertainty of the level, on the intensity.** Each interval is written around the offset:

| period | offset | u: offset | u: bridge, Europe | u: bridge, Belgium | k, Europe | 95%, Europe | k, Belgium | 95%, Belgium |
|---|---:|---:|---:|---:|---:|---|---:|---|
| A, 4/2013–11/2015 | ×1.34 (+0.127) | 0.024 | 0.030 | 0.012 | 1.99 | ×1.12–1.60 (±1.2 dB) | 2.10 | ×1.18–1.53 (±0.9 dB) |
| B, 12/2015–7/2018 | ×1.06 (+0.023) | 0.022 | 0.028 | 0.009 | 1.99 | ×0.90–1.24 (±1.1 dB) | 2.13 | ×0.94–1.18 (±0.8 dB) |
| C, 8/2018–6/2024 | ×1.01 (+0.006) | 0.022 | 0.008 | 0.004 | 2.14 | ×0.90–1.13 (±0.8 dB) | 2.18 | ×0.91–1.13 (±0.8 dB) |

- **C needs about no level correction:** its interval holds ×1.00.
- **B's interval holds ×1.00 too.**
- **A stays about +2 dB** (+16 × 0.127).
- **Over Europe the bridge term is the largest for A and B**: the ERA5-Land and CERRA-Land offsets differ by 0.052
  and 0.049 on the 06–06 days.

**2. Residual of one offset, on the intensity** (layer minus the offset, log10; * larger than U of the level over
Europe):

| period | winter | spring | summer | autumn | rings 0–50 km | rings 50–100 km | U, Europe |
|---|---:|---:|---:|---:|---:|---:|---:|
| A | +0.058 | −0.088 * | −0.022 | +0.052 | +0.013 | −0.031 | 0.076 |
| B | +0.080 * | −0.059 | −0.007 | −0.015 | −0.000 | +0.012 | 0.071 |
| C | +0.052 * | −0.065 * | −0.034 | +0.047 | +0.006 | −0.022 | 0.049 |

- The rings stay within U in every period.
- The residuals beyond U (spring of A, winter of B, winter and spring of C) rest on one CIRRUS year, so by the
  rule of the budget they stay out.
- Summer and autumn, on two CIRRUS years, are within U in every period.

**3. The frequency gap, documented, not corrected** (D against the period, log10, 95%; where it sits, as in
*Are the extra echoes of CIRRUS rain?*):

| period | frequency gap | dF | in ERA5-Land-dry hours | in wet hours |
|---|---|---:|---:|---:|
| A | ×1.08 (+0.035 ± 0.048) | +0.086 | +0.038 ± 0.166 | +0.049 ± 0.050 |
| B | ×1.07 (+0.030 ± 0.055) | +0.056 | +0.008 ± 0.234 | +0.048 ± 0.059 |
| C | ×1.26 (+0.101 ± 0.044) | +0.275 | +0.243 ± 0.170 | +0.033 ± 0.053 |

- **C:** CIRRUS has about 26% more wet cell-hours, almost all in hours that ERA5-Land and the RMI stations call
  dry. It is a difference of quality control, not of level, and its cause at 8/2018 is not documented.
- **A and B:** the frequency gaps are not significant.
- **The 2026 drop of CIRRUS** (E, from 18/11/2025) brings the wet frequency back to that of C. It also lowers the
  intensity in the hours that both call wet by about 28% (*CIRRUS in 2026: what changes and where*). That part is
  a deficit of real rain in the product that IRENE will see in operation.

**Decided on 17/11/2026 (#96):** the offsets of this section, with D as the target, are the level correction for
G1 and archive v1. E is assessed again in May 2027 (H8, #24; [roadmap](roadmap.md), *Open decisions*).

**Known limit of archive v1.**
- In the hours wet for both, operational CIRRUS (E) is about 28% weaker than D, more so near the radars
  (*CIRRUS in 2026*).
- Archive v1 is corrected towards D, so it is more intense than what IRENE receives in operation, until v1.1.
- This matters for G3 if IRENE is tested on recent CIRRUS.

### Continuity and jumps on the intensity (for G1)

Two checks asked on #96 (18/11/2026) before G1, so that archive v1 can be called level-adjusted.
`notebooks/09-mr-level-periods.ipynb`, section 9. Both run on the monthly wet-hour intensity radar / ERA5-Land
(0.1 mm per cell-hour, *Volume or intensity*), corrected with the intensity offsets above (×1.34, ×1.06, ×1.01). The
correction is applied as a constant on the log ratio. On the pixels the shift in dBZ moves part of itself into the
frequency, because of the 7 dBZ threshold and the 55 dBZ cap (closure test, #100).

**1. Continuity at the period boundaries.** The test of *Seasons, rings and continuity*, recomputed on the
intensity. Same 12-month blocks, each left out in turn and corrected with the offset refitted on the rest; the
yardstick is the standard deviation of the corrected means of the 9 full blocks.

| boundary | jump, offset refitted without the block | with the offset of the whole period | on the volume (section 4) |
|---|---:|---:|---:|
| A→B, 12/2015 | **+0.080 (×1.20)** | +0.049 | +0.013 |
| B→C, 8/2018 | −0.032 (×0.93) | −0.015 | **−0.134** |
| C→D, 7/2024 | +0.031 (×1.07) | +0.027 | +0.037 |
| yardstick (95%) | 0.067 (0.045–0.128) | | 0.082 |

- **B does not break at 8/2018 on the intensity.** The jump is within the yardstick, also without 3–6/2018 (−0.053).
  The break of the volume at 8/2018 is the frequency step, which is documented and not corrected (*Are the extra
  echoes of CIRRUS rain?*).
- **A→B is just above the yardstick** (+0.080 against 0.067), and inside its 95% interval. It comes from the last
  year of A: the block 12/2014–11/2015 is 0.17–0.22 lower than the two before it. Jabbeke enters the composite in
  12/2014 (rings of *Are the extra echoes of CIRRUS rain?*), but that is not shown to be the cause. With the offset
  of the whole period the jump is +0.049, within the yardstick.
- **C→D** is within the yardstick.

**2. Jumps with no date inside A, B and C** (acceptance criterion of #20).
- **Test:** SNHT, the maximal t test that WMO (2020, sections 2.3.1 and 3.2.1) names for one break at an unknown
  date, with the Pettitt test as a check (Ribeiro et al. 2016, section 3.1).
- **Series:** the corrected monthly intensity of each period, with the calendar-month means of the period removed
  (as notebook 08), without 3–6/2018 and 5/2020.
- **Critical values:** consecutive months are autocorrelated (WMO 2020, section 2.2.2), so the 95% critical value
  and the p value come from 20,000 Monte Carlo series (WMO 2020, section 5.3.2). They are AR(1) with the lag-1
  correlation of the series, and have the same calendar-month means removed.

| period | months | lag-1 r | most likely break (first month after) | step | SNHT, p | Pettitt, p |
|---|---:|---:|---|---:|---:|---:|
| A | 32 | 0.45 | 12/2014 | −0.113 (×0.77) | 0.09 | 0.11 |
| B | 28 | 0.24 | 2/2017 | +0.054 (×1.13) | 0.39 | 0.25 |
| C | 70 | 0.26 | 10/2022 | −0.041 (×0.91) | 0.73 | 0.50 |

- **No jump is significant at 5%** in any period.
- **The strongest candidate is A at 12/2014** (p 0.09), the same drop that lifts the A→B jump of point 1. Jabbeke
  enters the composite that month; the cause is not established.
- **B:** the rise of B over time shows as a step of +0.054 at 2/2017, not significant.
- **Limit:** A and B have about 30 months, and their lag-1 correlation is 0.24–0.45. A step of about 0.1 is
  therefore hard to tell from noise (WMO 2020, section 2.4: detectability is set by the step against the spread of
  the series).

### Whole crop: does the Belgian offset hold? (for G1)

Asked on #96 (18/11/2026). The intensity offsets come from the 186 Belgian ERA5-Land cells, while
archive v1 covers Belgium + 350 km, with French, German, Dutch, British and Swiss radars and their own national
processing. `scripts/odyssey_clean_era5grid.py --crop` and `scripts/crop_offsets.py` (`docs/usage.md`).

- **Cells:** 8,896 land cells of the crop, fully covered in both products. Sea cells are NaN in ERA5-Land, so
  there is no bridge there.
- **Quantity:** as *Volume or intensity* and *Level on the intensity*. It is the wet-hour intensity radar /
  ERA5-Land, at 0.1 mm per cell-hour, on complete radar hours and final ERA5-Land. The offset against D is
  balanced over the 12 calendar months, with the t interval of 11 df.
- **Country:** the country of the nearest radar, recomputed each month. The radars counted are those listed in
  the composite on at least 80% of the days (*Radars over time*), placed with the OPERA radar database of
  10/11/2026. Radars missing from the database, such as `deflg`, `dehan` and `deham` in Germany, are left out; the
  cells near them go to another German radar.
- **Comparison:** each offset minus the Belgian offset decided for G1, against U of the level over Europe (A 0.076,
  B 0.071, C 0.049; *Level on the intensity*, table 2, with the bridge term g/√3).

Offset against D (95%), and minus the Belgian offset in log10 (* beyond U). Cells are the mean number per month.
On the 186 Belgian cells the decided offsets come back exactly.

| group | cells | A | B | C |
|---|---:|---|---|---|
| 186 Belgian cells (check) | 186 | ×1.34 (1.19–1.51), +0.000 | ×1.06 (0.95–1.18), +0.000 | ×1.01 (0.91–1.13), +0.000 |
| whole crop | 8,896 | ×1.28 (1.21–1.35), −0.021 | ×1.17 (1.10–1.24), +0.045 | ×1.00 (0.95–1.06), −0.005 |
| Belgium | 392 | ×1.26 (1.13–1.40), −0.027 | ×0.99 (0.92–1.06), −0.028 | ×1.01 (0.92–1.11), −0.001 |
| France | 3,444 | ×1.32 (1.23–1.42), −0.006 | ×1.23 (1.13–1.33), +0.065 | ×0.98 (0.93–1.04), −0.014 |
| Germany | 2,841 | ×1.39 (1.33–1.46), +0.016 | ×1.20 (1.10–1.31), +0.057 | ×1.00 (0.93–1.07), −0.006 |
| United Kingdom | 1,453 | ×1.17 (1.06–1.29), −0.058 | ×1.28 (1.18–1.38), +0.083 * | ×1.01 (0.94–1.09), −0.002 |
| Netherlands | 295 | ×1.96 (1.77–2.17), +0.166 * | ×1.38 (1.17–1.63), +0.117 * | ×1.81 (1.49–2.20), +0.252 * |
| Switzerland | 407 | ×2.13 (1.81–2.51), +0.202 * | ×1.04 (0.90–1.20), −0.007 | ×0.81 (0.75–0.87), −0.098 * |
| Denmark | 60 | ×0.74 (0.62–0.87), −0.260 * | ×0.69 (0.58–0.82), −0.186 * | ×0.88 (0.77–1.00), −0.062 * |
| ring 0–50 km | 2,819 | ×1.22 (1.11–1.33), −0.042 | ×1.11 (1.05–1.18), +0.024 | ×1.01 (0.94–1.07), −0.003 |
| ring 50–100 km | 4,960 | ×1.24 (1.18–1.31), −0.033 | ×1.18 (1.10–1.27), +0.049 | ×1.00 (0.95–1.04), −0.008 |
| ring 100–150 km | 984 | ×1.35 (1.26–1.45), +0.003 | ×1.19 (1.05–1.36), +0.054 | ×1.03 (0.97–1.09), +0.005 |
| ring 150+ km | 134 | ×1.17 (0.95–1.44), −0.059 | ×1.03 (0.75–1.40), −0.012 | ×1.03 (0.77–1.38), +0.008 |

- **C holds on the whole crop** (×1.00), in Belgium, France, Germany, the United Kingdom and in every ring.
- **A holds** on the whole crop (×1.28), in Belgium, France, Germany, the United Kingdom (−0.058 against U 0.076)
  and in every ring.
- **B holds only at the edge of U outside Belgium.**
  - France, Germany and the United Kingdom need ×1.20–1.28, against ×1.06. France and Germany are within U
    (+0.065 and +0.057 against 0.071), the United Kingdom is beyond it (+0.083).
  - The whole crop (×1.17, +0.045) is within U.
  - Belgium alone has ×0.99.
- **With the bridge term left out of U** (A 0.052, B 0.048, C 0.048), A would also be beyond U in the United
  Kingdom and in the ring beyond 150 km, and B in France, Germany and the ring at 100–150 km (`crop_offsets.py`,
  `U_EU_BY_CHOICE`).
- **Netherlands: beyond U in every period, because of the change to CIRRUS.** Over the Dutch cells the yearly
  log10 ratio radar / ERA5-Land is about +0.48 to +0.59 in 2018–2023 and +0.82 in 2025. Over the 12 months on each
  side of 7/2024 it steps by +0.247 (×1.77). The other countries step by −0.067 to +0.028. CIRRUS over the
  Netherlands is therefore about 1.8 times more intense than ODYSSEY was. The cause is not documented here.
- **Switzerland and Denmark** sit at the edge of the crop. The Swiss radars enter over time (78 cells a month in A,
  about 550 in C), and Denmark has 60 cells. Their offsets rest on few cells or on changing ones.
- **Rings:** no pattern with distance. Within each period the rings differ by at most 0.07.

**For G1** (decided on 30/11/2026 and confirmed at G1 on 3/12/2026: offsets per country of the nearest radar, and
the sea extrapolated;
[roadmap](roadmap.md), *Decisions taken*):
- **One offset per period** holds on the whole crop for A and C outside the Netherlands, Switzerland and Denmark.
- **B** is beyond U in the United Kingdom and close to it in France and Germany: one offset, offsets per country
  of the nearest radar, or "adjusted" for Belgium only.
- **The Netherlands** need their own offset in every period.
- **Over the sea** there is no bridge. A pixel can take the offset of the country of its nearest radar, labelled
  as extrapolated in the metadata.

### Applying the correction (archive v1)

How the offsets reach the pixels, as decided on 30/11/2026 and confirmed by Vito at G1 on 3/12/2026
([roadmap.md](roadmap.md), *Decisions taken*). Code: `opera_ds/level.py` (estimation) and `opera_ds/correct.py`
(application); tests in `tests/test_level.py` and `tests/test_correct.py`.

- **Where in the chain:** on the cleaned 2 km / 15 min ODYSSEY composites, after H2 and before the interpolation,
  because the offsets were estimated on composites cleaned that way. CIRRUS frames are not corrected (real-time
  rule); CIRRUS from 18/11/2025 (period E) stays in archive v1 as a separate, labelled period.
- **The shift:** 16·log10 k dB on every echo above 0 dBZ (Marshall–Palmer). No-echo pixels and pixels outside the
  coverage are kept, and no echo goes below 0 dBZ. k is kept as estimated, not calibrated on the pixels.
- **Estimation** (`opera_ds.level`): the monthly intensity ratio radar / ERA5-Land, the offset balanced over the
  calendar months with its t interval, and the expanded uncertainty with the bridge term over Europe, as in
  *Level on the intensity*. Checked against the numbers of period A: u offset 0.024 and bridge gap 0.052 give
  k 1.99 and U 0.076.
- **Country of each pixel:** the country of its nearest radar (great-circle distance), among the radars listed in
  the composite on at least 80% of the days of the month, positions from the OPERA radar database of 10/11/2026,
  as in *Whole crop* (`opera_ds.correct.nearest_radar_country`).
- **Table of offsets** (`scripts/crop_offsets.py --write-table --min-cells N`,
  `results/h3_level/level_offsets_by_country.csv`):
  - Belgium keeps the offsets decided on 17/11/2026 on the 186 cells (A ×1.34, B ×1.06, C ×1.01); since
    7/12/2026 these are replaced by those against target D with the fixed clutter of CIRRUS filled (A ×1.28,
    B ×1.00, C ×0.96, `V2`), and the table by `level_offsets_by_country_cirrusmask.csv` (*Target D with the
    fixed clutter of CIRRUS filled (H10)*, below);
  - every other country takes its own balanced offset in a period where it has at least N cells on average;
  - below N, and for a country with no row, the pixel takes the offset of the whole crop;
  - **N = 30** (agreed on 1/12/2026 in #100). It is our choice, from the data below, not from a source.
- **Why N = 30.**
  - *Literature.* No source gives a minimum for this case. [Villarini et al. (2008)](sources/2008%20-%20Villarini%20-%20Rainfall%20and%20sampling%20uncertainties%20A%20rain%20gauge%20perspective.md)
    show that how well an areal mean is known depends on how correlated the points are, not on their number alone,
    and set working minimums of 6, 10 and 13 gauges per pixel without deriving them. [Seo et al. (1999)](sources/1999%20-%20Seo%20-%20Real-time%20estimation%20of%20mean%20field%20bias%20in%20radar%20rainfall%20data.md)
    use the mean field bias only above about 20 gauge–radar pairs; that number does not transfer, but the way it
    was set does: try a range of cutoffs and look at what changes. [Kim et al. (2018)](sources/2018%20-%20Kim%20-%20A%20Bayesian%20partial%20pooling%20approach%20to%20mean%20field%20bias%20correction%20of%20weather%20radar%20rainfall%20estimates%20Application%20to%20Osungsan%20weather%20radar%20in%20South%20Korea.md)
    name our rule (a switch between no pooling and complete pooling) and show partial pooling as the middle way;
    it is left aside. [Chen et al. (2019)](sources/2019%20-%20Chen%20-%20A%20flexible%20Bayesian%20approach%20to%20bias%20correction%20of%20radar-derived%20precipitation%20estimates%20over%20complex%20terrain%20Model%20design%20and%20initial%20verification.md)
    find that local factors beat a single one where the bias varies in space.
  - *What N changes.* Mean ERA5-Land cells per month (`--min-cells 0`): Denmark 110, 60 and 42 in A, B and C;
    Switzerland 79, 341 and 554; the Netherlands 351, 285 and 280; Belgium, the United Kingdom, France and
    Germany 240 to 3,814; Czechia, Ireland and Slovenia below 1 in A, 0 to 15 in B and 0 in C, so with no offset of
    their own for any N. Up to N = 42 every country with an offset keeps it; a larger N sends to the whole crop
    Denmark C (from 43), Denmark B (from 61), Switzerland A (from 80), Denmark A (from 111) and, above 285, the
    Netherlands B and C. France, Germany
    and the United Kingdom never change.
  - *Are the small offsets noise?* Each offset recomputed on two halves of the period's years (alternate years)
    and leaving out one year at a time, with the same quantity and balance (log10; whole crop +0.106, +0.068,
    +0.001 in A, B, C):

    | | cells | offset | half 1 / half 2 | leave one year out |
    |---|---:|---:|---|---|
    | Denmark A | 110 | −0.133 | −0.122 / −0.170 | −0.156 to −0.122 |
    | Denmark B | 60 | −0.163 | −0.104 / −0.226 | −0.215 to −0.075 |
    | Denmark C | 42 | −0.056 | −0.052 / −0.059 | −0.062 to −0.052 |
    | Switzerland A | 79 | +0.329 | +0.330 / +0.352 | +0.329 to +0.352 |

    Switzerland A is the most stable of all; Denmark is stable in A and C and, in B, moves more but stays well
    below the whole crop with the same sign. The large countries are not more stable: between the halves Belgium
    moves by up to 0.067, the Netherlands by up to 0.164, the United Kingdom by 0.090 in A. So the offsets of
    Denmark and Switzerland are reproducible differences, not the noise of few cells; the whole crop would move
    them by about ×1.7 (Denmark A and B) and ×0.6 (Switzerland A) away from their own value.
  - *The choice.* N = 30 keeps every country that has an offset of its own (the smallest is Denmark C, 42 cells);
    only countries with no offset of their own take the whole crop. It is the threshold `scripts/crop_offsets.py`
    already uses to show a country (`MIN_CELLS`), so the table and the correction follow the same rule.
  - *Caution.* The check shows that these offsets repeat, not why. The Danish and Swiss cells are at the edge of
    the crop, under other national networks, and the Swiss radars enter over time in A.
- **Labels:** each corrected frame stores, per pixel, which offset it received (`opera_ds.correct.offset_map`):
  0, the offset of its country; 1, the offset of the whole crop; 2, a pixel with no ERA5-Land land cell (the sea),
  with the offset of its nearest radar's country, extrapolated. The table and the period go into the frame's
  attributes (`correction_attrs`), so the correction can be traced and undone.
- **Hours at the month boundary** (fixed on 30/11/2026): each frame closes the hour that ends at or after its
  label, so the frame at 00:00 of the 1st closes the last hour of the month before. Until then each month was read
  from 01:00 of the 1st, so that frame was read by no month and the last hour of every month was incomplete and
  left out. `scripts/odyssey_clean_era5grid.py` and `scripts/h3_correct_closure.py` now read it with the month it
  closes (`opera_ds.level.month_files`, `hour_index`). The offsets of *Level on the intensity* were computed
  without those hours, about 0.14% of each month; they are not recomputed for this.
- **Closure with the offsets per country** (1/12/2026, `scripts/h3_correct_closure.py --crop`): the closure test
  of *Level on the intensity* on the 8,896 cells of the whole crop, each pixel shifted by the offset of the table
  with N = 30, on the same 36 months (2014, 2017 and 2021, one year per period), static mask on, no unreadable
  file. Each group is the cells whose own nearest radar is in that country; k is the mean applied on its wet
  cell-hours, the residual is k minus the change of intensity (log10):

  | | A: k | A: residual | B: k | B: residual | C: k | C: residual |
  |---|---:|---:|---:|---:|---:|---:|
  | whole crop | +0.126 | +0.038 | +0.081 | +0.027 | +0.002 | −0.003 |
  | Belgium | +0.127 | +0.041 | +0.024 | +0.007 | +0.007 | +0.002 |
  | Denmark | −0.128 | −0.055 | −0.155 | −0.051 | −0.054 | −0.017 |
  | France | +0.121 | +0.040 | +0.088 | +0.028 | −0.008 | −0.004 |
  | Germany | +0.143 | +0.055 | +0.080 | +0.025 | +0.000 | +0.000 |
  | Netherlands | +0.291 | +0.116 | +0.139 | +0.036 | +0.255 | +0.080 |
  | Switzerland | +0.323 | +0.096 | +0.017 | +0.004 | −0.091 | −0.022 |
  | United Kingdom | +0.069 | +0.018 | +0.106 | +0.031 | +0.004 | +0.001 |

  - Over Belgium the run gives the Belgian closure again (A +0.041 against +0.042), a check of the new code.
  - Everywhere the shift behaves as over Belgium: the volume changes by about k, and 0.57 to 0.76 of k reaches the
    intensity (groups with |k| above 0.01), the rest the frequency. So the residual grows with k, with the sign of k.
  - It is beyond U of the level over Europe (0.076, 0.071, 0.049) only where k is largest: the Netherlands in A
    (+0.116) and C (+0.080), Switzerland in A (+0.096). Elsewhere it is within U.
  - Some groups are not present in every month, because the country of a cell's nearest radar changes with the
    radars listed: Switzerland in A in 3 months of 2014, Belgium in A in 9, the Netherlands in B in 5 of 2017.
  - k is kept as estimated (decided on 30/11/2026), so this residual is documented, not corrected.

### Target D with the fixed clutter of CIRRUS filled (H10)

Decided on 4/12/2026 with Vito (#106): CIRRUS is filtered at its fixed points of regular clutter, and only there
(the static mask of `scripts/cirrus_static_mask.py`, #111: the H2 rule on CIRRUS of July–December 2024, 1,453
pixels, 1,228 of them near the Dutch radars and 269 in Belgium, filled as in EURADCLIM). Target D changes, so the
offsets and the closure were estimated again on 7/12/2026 (H10, #108; #113), with the option `--cirrus-mask` of
`scripts/odyssey_clean_era5grid.py`, `scripts/crop_offsets.py` and `scripts/h3_correct_closure.py --crop`. On the
Belgian cells of 8/2025 the mask removes 3.6% of the CIRRUS rain.

- **Offsets** (`crop_offsets_cirrusmask.csv`; table with N = 30 in `level_offsets_by_country_cirrusmask.csv`, the
  country table of archive v1, kept in `configs/`, `opera_ds.correct.ARCHIVE_V1_COUNTRY_TABLE`), log10, before →
  now:

  | country of the nearest radar | A | B | C |
  |---|---|---|---|
  | Belgium, the 186 cells (`V2`) | +0.127 → +0.106 | +0.023 → +0.002 | +0.006 → −0.016 |
  | Netherlands | +0.293 → +0.140 | +0.140 → −0.014 | +0.258 → +0.105 |
  | whole crop | +0.106 → +0.094 | +0.068 → +0.056 | +0.001 → −0.011 |
  | Denmark, France, Germany, Switzerland, United Kingdom | unchanged (within 0.001) | unchanged | unchanged |

  The Dutch offset falls by 0.153 in every period (×0.70), Belgium by 0.022 (×0.95). `V2` (A ×1.28, B ×1.00,
  C ×0.96) replaces `V1` for archive v1 (Federico, 7/12/2026, on #113; to be reported to Vito at G2).
- **Closure on the whole crop** (the 36 months as above), residual k − intensity (log10), before → now:

  | | A | B | C |
  |---|---|---|---|
  | whole crop | +0.038 → +0.041 | +0.027 → +0.027 | −0.003 → −0.002 |
  | Belgium | +0.041 → +0.033 | +0.007 → +0.002 | +0.002 → −0.006 |
  | Netherlands | **+0.116** → +0.051 | +0.036 → −0.004 | **+0.080** → +0.032 |
  | Switzerland | **+0.096** → **+0.096** | +0.004 → +0.004 | −0.022 → −0.022 |
  | Denmark, France, Germany, United Kingdom | unchanged, within U | | |

  The Netherlands are now within U of the level over Europe (0.076, 0.071, 0.049) in every period; the only
  residual left beyond U is Switzerland in A.
- **Switzerland A with and without a further correction** (asked on #113, 7/12/2026; months of A, 2014; Swiss
  cells in 3 of them, 180 cells): a larger shift, the Swiss log10 k of A multiplied by a factor
  (`h3_correct_closure.py --boost Switzerland:A:factor`), chosen so that the intensity reaches k. The factor is
  ours, found by two runs (1.448 overshoots, +0.339; linear interpolation gives 1.381):

  | Switzerland A | log10 k applied | intensity | residual against k | frequency | volume |
  |---|---:|---:|---:|---:|---:|
  | without (k as estimated) | +0.323 | +0.227 | +0.096 | +0.116 | +0.332 |
  | with, ×1.381 | +0.444 | +0.322 | +0.000 | +0.147 | +0.455 |

  - *Frequency against ERA5-Land and D* (log10 of the wet cell-hours radar / ERA5-Land, pooled over the months
    with Swiss cells, not balanced): A −0.457 (14 months), D −0.112. The correction raises the frequency of A by
    +0.116 without and +0.147 with the further shift, so A stays about 0.2 below D either way: unlike Belgium, the
    larger shift does not push the frequency above D.
  - *The step at the border:* the Swiss offset of A goes from +0.329 to +0.454, against +0.121 (France) and +0.143
    (Germany) next to it, so the jump at the seam between their radars' areas grows from about 0.19–0.21 to
    0.31–0.33 in log10 (×1.5–1.6 to ×2.0–2.2).
  - **Archive v1 is corrected without the further shift** (Federico, 15/12/2026, on #113; to be reported to Vito
    at G2 with the Belgian `V2`): the offsets are applied as estimated, as confirmed at G1, while ×1.381 is a
    factor of ours tuned to close the residual; the jump at the border would grow to ×2.0–2.2; and the residual
    concerns Switzerland in A only (180 cells, 3 calendar months), far from Belgium. The residual of +0.096
    beyond U is a known limit of archive v1. `--boost` stays in `scripts/h3_correct_closure.py` as a tool.

## ERA5-Land against CERRA-Land (H3b)

The second bridge (#82): first the literature on the homogeneity of
CERRA-Land, then its ratio to ERA5-Land over Belgium. The CERRA-Land variant
of the correction was not chosen: the offsets use ERA5-Land (*Summary for G1*). Code in
`notebooks/08-mr-level-correction-cerra.ipynb` (13/11/2026).

### What the literature says

- **How CERRA-Land makes its rain.** A daily (06–06 UTC) optimal
  interpolation between the CERRA forecast and rain gauges (MESCAN; Soci et
  al., [2016](sources/2016%20-%20Soci%20-%20High-resolution%20precipitation%20re-analysis%20system%20for%20climatological%20purposes.md);
  Ridal et al., [2024](sources/2024%20-%20Ridal%20-%20CERRA,%20the%20Copernicus%20European%20Regional%20Reanalysis%20system.md)).
  A gauge corrects the field within a few tens of kilometres (correlation
  length 35 km in the first version); away from gauges the field is the
  forecast. A change in the gauges used can therefore change the level, and
  C3S warns users that it can give misleading trends
  ([Schimanke 2024](sources/2024%20-%20Schimanke%20-%20CERRA%20Strengths%20and%20weaknesses.md)).
- **Gauges over time.** About 8,000–8,700 a day until the early 2000s, then
  a fall mostly in the ECA&D series to about 6,600 by about 2008, then
  6,500–6,800 to about 2019, read off figure 1.2.2.2 of
  [Le Moigne et al. 2021](sources/2021%20-%20Le%20Moigne%20-%20Documentation%20of%20the%20CERRA-Land%20system.md)
  (whole domain, before quality control). The only documented break of the
  analysis is east of 50° E from 27/11/1999 (Schimanke 2024).
- **After 6/2021.** The original production ends in 6/2021; the months
  after come from a new C3S contract, with about 8,000 gauges a day for the
  present period ([Martí et al. 2026](sources/2026%20-%20Marti%20-%20MESCAN%20precipitation%20analysis%20as%20part%20of%20the%20CERRA%20reanalysis,%20for%20near%20real%20time%20and%20back%20extension%20production.md),
  abstract only; the two counts may not be made the same way). No source
  says whether the two parts are consistent.
- **12-bit packing of 5/2021–7/2025.** Documented for snow, not for
  precipitation ([data user guide](sources/2026%20-%20C3S%20-%20CERRA-Land%20surface%20reanalysis%20Data%20User%20Guide.md)).
- **Trends.** Over Switzerland in 1986–2020 CERRA-Land precipitation follows
  the observed trends better than ERA5-Land, which shows none, but also has
  significant trends where observations have none
  ([Wood et al. 2025](sources/2025%20-%20Wood%20-%20Comparison%20of%20high-resolution%20climate%20reanalysis%20datasets%20for%20hydro-climatic%20impact%20studies.md)).

### The monthly ratio over Belgium

Belgian cells of each grid (centre inside Belgium): 389 of ERA5-Land (one
coastal cell has no values), 1,010 of CERRA-Land. ERA5-Land hourly amounts
summed into the CERRA-Land days; months as the windows (1st 06 UTC, next 1st
06 UTC], 1/2012–11/2025 (167 months). ERA5-Land is above CERRA-Land by
×1.16 over the whole period. Test of a step as in H3 (log10 ratio, n months
each side, t-test and Mann–Whitney; consecutive months may be autocorrelated,
which makes the p-values too small).

| date | 12 months | 18 months | 24 months |
|---|---|---|---|
| 5/2021 | +0.013 (×1.03), p 0.63 and 0.62 | +0.059 (×1.15), p 0.04 and 0.10 | +0.047 (×1.11), p 0.03 and 0.06 |
| 7/2021 | +0.016 (×1.04), p 0.56 and 0.67 | +0.053 (×1.13), p 0.06 and 0.16 | +0.046 (×1.11), p 0.04 and 0.07 |
| 7/2024 | +0.034 (×1.08), p 0.17 and 0.21 | +0.013 (×1.03), p 0.53 and 0.83 | −0.008 (×0.98), p 0.76 and 0.84 |

![ERA5-Land / CERRA-Land over Belgium, monthly, 1/2012–11/2025](figures/bridge/era5land-cerraland-ratio.png)

| year | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025* |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ERA5-Land / CERRA-Land | 1.07 | 1.08 | 1.09 | 1.06 | 1.09 | 1.16 | 1.21 | 1.17 | 1.13 | 1.21 | 1.28 | 1.21 | 1.23 | 1.24 |

\* 11 months.

- **No step at 7/2024**, with 12, 18 or 24 months each side: across the
  ODYSSEY → CIRRUS change the two bridges agree, as ERA5-Land and VMM do
  (H3).
- **No step at 5–7/2021 with 12 months each side.** With 18 and 24 months the
  step is +11 to +15% (p 0.03–0.06), but these windows reach back into the
  drift below, so they do not separate a step at that date from the drift.
- **A drift instead.** The ratio grows from about 1.07 in 2012–2016 to about
  1.23 in 2021–2025, in every season: +0.0063 log10 a year (×1.16 a decade,
  p 1·10⁻⁶ for the monthly values; Kendall's tau of the yearly ratios 0.74,
  p 0.0001). The 12-month steps with the smallest p are around 8–9/2016
  (+0.053) and 12/2021–3/2022 (+0.07 to +0.08), p 0.02–0.06 out of 143
  tests, so not a step that stands out.
- **Which of the two drifts is not known from the ratio.** ERA5-Land and VMM
  have no step from 7/2022 on (H3), but VMM does not reach the earlier years.
  The literature makes a change in the gauges of CERRA-Land a possible cause
  (Schimanke 2024; Wood et al. 2025), but nothing documents one over Belgium
  in 2012–2025.
- **12-bit packing: no effect on precipitation in our copy.** The smallest
  gap between distinct daily values is 7.6·10⁻⁶ mm before, during and after
  5/2021–7/2025, with about 26,000–31,000 distinct values a day over the
  window, where 12 bits would leave at most 4,096; the shares of dry cells
  (0.26) and of amounts below 0.1 mm (0.18–0.19) do not change.

### Which bridge drifts (comment of 16/11/2026 on #96)

With CERRA-Land as the bridge, the offsets of A and B rise by +0.064 and +0.049 (*Level offsets of periods A and
B*), about the size of the corrections. If one of the two bridges drifts, those offsets are biased, not only
uncertain. Here: the literature, then what each product is made of, then the shape of the drift in our data.

**Literature on the drift.**
- **No study** of the time stability of ERA5 / ERA5-Land or CERRA / CERRA-Land precipitation over Belgium or the
  Benelux after 2010 was found. Searches covered ERA5 and ERA5-Land against gauges over time in Europe, against
  E-OBS and HYRAS, CERRA-Land trends and homogeneity, and the CERRA-Land continuation.
- **ERA5 / ERA5-Land drift slowly against homogenised gauges.** In the Alps and Italy the drift is +1.4 to
  +1.6% a decade over 1940–2010, rising again from 1995 to 2020 (Lussana et al. 2024). That is about a tenth of
  the ×1.16 a decade between the two bridges.
  - ERA5 and ERA5-Land winter precipitation trends agree with a homogenised gauge reference in the Alps
    (Monteiro and Morin 2023).
  - In Switzerland they damp the observed trends (Wood et al. 2025), which is not a trend created by the
    product.
- **CERRA-Land and its predecessor create precipitation trends.**
  - MESCAN-SURFEX and CERRA-Land give spurious precipitation trends in the Alps, with the opposite sign to the
    other datasets for the 10–30-year windows centred on 2005 (Monteiro and Morin 2023).
  - In Switzerland CERRA-Land shows many significant trends that the observations do not have (Wood et al.
    2025).
  - Both studies name the same cause: a gauge input that changes in number and quality over time.

**What each product is made of, 2012–2025.**
- **ERA5-Land** is the ERA5 forecast precipitation, interpolated. It assimilates no gauges. Its changes come
  from the observing system and from the production streams, which change on 1/1/2015, 1/3/2019, 1/9/2021,
  1/1/2022 and 23/10/2022 (Hersbach et al. 2020; Soci et al. 2024; ECMWF documentation).
- **CERRA-Land** is MESCAN: the CERRA forecast corrected by daily gauges within a few tens of kilometres (Soci et
  al. 2016).
  - Its gauges come from national services (Belgium is not among those named), synoptic reports through ECMWF's
    MARS archive, and ECA&D (Le Moigne et al. 2021).
  - The total count is stable at about 6,500–6,800 a day over 2008–2019, with a small step up of the MARS
    reports around 2016 (about 1,200 → 1,550, read off the graph).
  - The continuation after 6/2021 uses about 8,000 a day from the same three kinds of source, not the same set
    (Marti et al. 2026).
  - No count for Belgium is published.

**Shape of the drift in our data.** The data are the 167 monthly ratios of 1/2012–11/2025 (*The monthly ratio
over Belgium*), with the calendar-month means removed. The models are compared by the Bayesian information
criterion (BIC; lower is better):

| model | BIC | detail |
|---|---:|---|
| linear trend | −942.2 | +0.0065 log10 a year |
| one step at 7/2021 (end of the original production) | −938.6 | +0.053 |
| trend, then flat | −938.5 | break at 10/2022 |
| one step at the best date | −938.3 | 12/2020, +0.055 |
| two steps at the best dates | −937.8 | 9/2016 and 3/2022 |
| constant | −916.6 | |

- The linear trend fits best, but by only 3.6–4.4 BIC points, so steps are not excluded.
- The trend is +0.0051 a year over 1/2012–6/2021 (p 0.006). It is −0.0029 a year over 7/2021–11/2025 (p 0.69,
  53 months).
- The Pettitt test puts a change point at 4/2017.
- The best two steps, 9/2016 and 3/2022, lie close to the two known changes in the gauge input of CERRA-Land:
  the MARS step around 2016 and the continuation production from 7/2021. That timing is a hint, not a test:
  the dates of those changes are known only to about a year, and Belgium is not in the counts.

**Which risk applies over Belgium, 2012–2025.**
- The drift that the literature documents for ERA5 is about ten times smaller than the gap between the bridges.
- The literature documents trends that CERRA-Land creates in precipitation, and our data allow steps at about
  the dates when its gauge input changed.
- Both point to CERRA-Land as the product that drifts, but neither is a test over Belgium.

The sources alone cannot settle it. The check against the RMI stations, next, does: CERRA-Land drifts.

### Check against the RMI automatic stations: CERRA-Land drifts, ERA5-Land does not

`notebooks/08-mr-level-correction-cerra.ipynb`, section 4c (16/11/2026). ERA5-Land assimilates no gauges, so the
ratio ERA5-Land / stations is an independent test of ERA5-Land: a drift of about +16% a decade would show, and no
drift leaves CERRA-Land as the product that drifts. The check states how it handles station changes, heavy rain
and the comparison of points with cells (below).

**Reference.**
- **Data:** hourly precipitation of the RMI automatic weather stations, fetched by `scripts/fetch_rmi_aws.py`
  ([data.md](data.md), *RMI automatic weather stations*).
- **Licence:** CC BY 4.0, confirmed on the RMI site. The catalogue record `RMI_DATASET_AWS_1HOUR` gives it, and
  the terms of the open-data portal ask to cite the RMI as the source.
- **Hours:** the time stamp is the end of the hour. The mean hourly correlation with ERA5-Land, over 12
  stations in 2016–2024, is 0.433 at lag 0, against 0.389 and 0.399 one hour either way.
- **Days:** 06–06 UTC, as for the bridges, from hours validated by the RMI; only days with all 24 hours.
- **Stations:** a fixed set of 12 of the 14 stations, each with at least 80% complete days in every year
  2012–2025 (our choice, no source: a fixed set, so that the pool does not change over time). Stabroek starts in 8/2012 and De Haan in 2025.
- **Bridges at the stations:** the nearest ERA5-Land cell and the nearest CERRA-Land cell.
- **Months:** sums over the days valid for all three, pooled over the stations, with calendar-month means
  removed. The trend p-values and intervals allow for the lag-1 autocorrelation of the residuals.

**Result, 159 months:**

| trend, 2012–11/2025 | all days | without the 3 stations with a step | without each station's wettest 1% / 5% of wet days |
|---|---|---|---|
| ERA5-Land / stations | ×1.02 a decade (95% ×0.95–1.11), p 0.57 | ×1.02 (×0.95–1.10), p 0.59 | ×1.01 (p 0.71) / ×1.01 (p 0.67) |
| CERRA-Land / stations | ×0.90 a decade (95% ×0.87–0.94), p 8·10⁻⁷ | ×0.89 (×0.86–0.93), p 2·10⁻⁷ | ×0.90 / ×0.89, p ≤ 10⁻⁷ |
| ERA5-Land / CERRA-Land at the stations | ×1.13 a decade (×1.06–1.21) | ×1.15 | ×1.13 / ×1.15 |

- **ERA5-Land has no drift against the stations. CERRA-Land falls by about 10% a decade.** The drift between
  the bridges at the station cells (×1.13 a decade) is the one found over Belgium (×1.16, *The monthly ratio
  over Belgium*), so the drift is in CERRA-Land.
- **This holds with CERRA-Land as the favoured side.** CERRA-Land probably assimilates these stations, which
  should pull it towards them. It still drifts away from them.
- **Station changes.**
  - No instrument history is published: the WMO OSCAR records of the stations list none for precipitation, and
    no RMI document was found. So each station was tested against the mean of the others (Pettitt test).
  - Zeebrugge (11/2018, −0.099), Melle (2/2017, −0.120) and Mont Rigi (7/2014, +0.119) have a step, p ≤ 0.01
    by the asymptotic formula of the test, which ignores the autocorrelation of the months, so the true p-values
    are larger. They are probably instrument or site changes; leaving them out changes nothing (below).
  - Without them the result is the same. With the six stations at p < 0.1 left out it is also the same:
    ERA5-Land ×1.03 (×0.95–1.11), CERRA-Land ×0.92 (×0.89–0.96).
- **Heavy rain.**
  - Tipping-bucket gauges lose water while the bucket tips, more at high intensity, unless corrected (Lanza et
    al. 2010, the WMO intercomparison). The loss is appreciable above 100 mm h⁻¹ (WMO guide, WMO-No. 8,
    2024, section 6.2.3.2).
  - Wind-induced undercatch adds to it: typically 2–10% for rain (WMO-No. 8, section 6.2.1.2). Against a
    gauge in a pit, a conventional gauge at 0.5 m lost 9.4% at an exposed lowland site and 23.8% at a windy
    upland one, linearly with wind speed (Pollock et al. 2018).
  - These errors are mostly constant for a given gauge and site. They change the level of the ratio, not
    its trend, unless the gauge, the site or the share of heavy or windy rain changes.
  - Without each station's wettest days the trends do not change (table). The level of ERA5-Land / stations
    rises from ×1.07 to ×1.18, as expected from removing the days ERA5-Land underestimates.
- **Points against cells.** A station is a point, a cell is 0.1° (ERA5-Land) or 5.5 km
  (CERRA-Land). This changes the level (ERA5-Land / stations ×1.07, CERRA-Land / stations ×0.96), not the trend.
- **Consequence for H3.**
  - Over Belgium the offsets of A and B keep their ERA5-Land values (*Level offsets of periods A and B*). The
    higher CERRA-Land offsets come from its drift. This removes a bias, not the bridge term of the uncertainty
    budget: the trend interval of the check is wide, so the term stays about the same (*Uncertainty budget of
    the level correction*).
  - This does not transfer to the rest of Europe. The drift of CERRA-Land depends on its local gauge input
    (Monteiro and Morin 2023; Wood et al. 2025), and stations like these are not open everywhere. Over Europe,
    the bridge term stays where no such check exists.
- **VMM** confirms only from 2022 on (*Homogeneity of the bridge*). It cannot test 2012–2021, where the drift
  is, and a radar is not a reference for homogeneity over time.

## Test events (D3)

D3 (#27) chooses the recent Belgian convective events for the final
verification, before any training. This section collects the material for
that choice: the literature on criteria, the events in public reports, and
a ranking of days on CIRRUS. **The events were chosen on 4/12/2026**
(*Choice of the test events*, at the end of this chapter) and agreed by
Vito on 15/12/2026 (#27).

### Criteria in the literature

| criterion | options | source |
|---|---|---|
| intensity | 20 / 31 / > 50 mm in 1 h (RMI warning yellow / orange / red; also 6 h and 24 h amounts) | RMI, *Uitleg bij de waarschuwingen* |
| intensity | 25 mm in 1 h (DWD warning level 3), up to 90 mm in 72 h for 11 durations | Lengfeld et al. 2021 (CatRaRE) |
| intensity | 40 dBZ as the convective threshold | Goudenhoofdt and Delobbe 2013; Poelman 2018 |
| intensity | classes at 5 and 10 mm/h; at 10 and 30 mm/h | Ravuri et al. 2021; Franch et al. 2020 |
| extent | contiguous object of at least 9 km² (up to 3 h) | Lengfeld et al. 2021 |
| extent | cell below 100 km², system above | Goudenhoofdt and Delobbe 2013 |
| extent | "very local" below a quarter of a province, "local" a quarter to a half, "widespread" half or more | RMI warnings |
| duration | 1, 6 and 24 h | RMI warnings; Lengfeld et al. 2021; Imhoff et al. 2020 |
| separation | at least 4 h between two events at the same place | Lengfeld et al. 2021 |
| separation | 1 h peaks less than 12 h apart are one event | Goudenhoofdt et al. 2017 |
| impacts | days on an official list of extreme events | Franch et al. 2020 |
| procedure | events only from the held-out period, chosen before training | Ravuri et al. 2021; Ayzel et al. 2020 |
| procedure | cover a range of intensity, extent and duration; report each event's duration, extent and share above 1 mm/h | Ayzel et al. 2019, 2020 |

IRENE (Camilletti et al. 2026) has no event-based test set: it uses the last
5% of a time-ordered, rain-weighted sample. Its authors list verification on
intense-rain thresholds and on accumulations as open work, which is what D3
and V5 add.

### Reported events, July 2024 – November 2026

These events were compiled on 10/11/2026 from public sources. They were not
checked against gauges, and the amounts from private stations are
indicative.
- **Sources:** RMI news and monthly climate reports, Flemish and Walloon
  disaster recognitions, Walloon crisis-cell press releases, Belgian media,
  and Belgorage.
- **Class:** C convective, C/F front with embedded convection, NC frontal.
- **Evidence:**
  - A: official (RMI, disaster recognition, crisis cell);
  - B: mainstream media;
  - C: Belgorage, often private stations.
- **Radar rank:** the best rank of the event's days among the 848 days of
  CIRRUS (next subsection).

| # | dates | area | class | evidence | radar rank | source |
|---:|---|---|---|---|---:|---|
| 1 | 9 Jul 2024 | Band Hainaut → Brussels → Antwerp | C | A | 4 | [link](https://www.meteo.be/nl/info/nieuwsoverzicht/de-onweders-van-09-juli-2024) |
| 2 | 12 Jul 2024 | Ukkel/Brussels | C? (unverified) | A (rain only) | 54 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2024/juli) |
| 3 | 31 Jul – 1 Aug 2024 | W Hainaut, Brussels, Flemish Brabant, Limburg, Antwerp prov. | C | A | 1 | [link](https://www.meteo.be/nl/info/nieuwsoverzicht/een-paar-cijfers-over-de-onweders-van-31-juli-op-01-augustus-2024) |
| 4 | 2 Aug 2024 | Entre-Sambre-et-Meuse, Hainaut, W Flanders, Deinze, Waterloo, Corenne | C | A (recognition) / C | 13 | [link](https://belgorage.be/breves-et-articles/inondations/bases-de-donnees-breves-et-articles-2024-08-02-orages/) |
| 5 | 13–14 Aug 2024 | E Liège prov., Luxembourg prov., Antwerp, Brussels | C | B / A (rain) | 12 | [link](https://www.vrt.be/vrtnws/nl/2024/08/14/onweer-regen-kmi-code-geel/) |
| 6 | 20 Aug 2024 | Hainaut, Nivelles | C | C | 76 | [link](https://belgorage.be/breves-et-articles/inondations/bases-de-donnees-breves-et-articles-2024-08-20-orages/) |
| 7 | 2 Sep 2024 | Liège prov.: Trois-Ponts, Stoumont, Waremme, Geer, Braives, Faimes, … | C | A / C | 25 | [link](https://belgorage.be/breves-et-articles/inondations/bases-de-donnees-breves-et-articles-2024-09-02-orages/) |
| 8 | 5–6 Sep 2024 | Luxembourg N, Liège W, Landen, Tienen, Keerbergen, Putte, Beerzel | C | A / C | 6 | [link](https://belgorage.be/breves-et-articles/inondations/bases-de-donnees-breves-et-articles-2024-09-06-orages/) |
| 9 | 25–26 Sep 2024 | Lacuisine rain on 25/09 | C (tornado); rain unclear | A | 26 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2024/september) |
| 10 | 9–10 Oct 2024 | Semois/Viroin/Haute Meuse | NC | A | — (no CIRRUS) | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2024/oktober) |
| 11 | 8–9 Jan 2025 | Whole of Wallonia, Ardennes | NC | A | 131 | [link](https://cortex.wallonie.be/files/Communiqu%c3%a9s%20Presse/CP%20CELEX%20Pluies%2020250109%20-%2017.00.pdf) |
| 12 | 24–26 Jan 2025 | Hainaut, Walloon Brabant, W Namur | NC | A | 100 | [link](https://cortex.wallonie.be/files/Communiqu%c3%a9s%20Presse/20250124%20-%20CP%20CELEX%2017h.pdf) |
| 13 | 31 May 2025 | Kempen: Mol, Hechtel-Eksel | C (hail; rain modest) | A | 44 | [link](https://www.vlaanderen.be/vlaamse-regering/beslissingen-van-de-vlaamse-regering/hagelbuien-van-31-mei-2025-erkend-als-ramp) |
| 14 | 7 Jun 2025 | Ormeignies – Ath | C (wind) | A | 49 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2025/juni) |
| 15 | 13–15 Jun 2025 | W Hainaut, W/E Flanders, Liège, S Luxembourg | C | C / B | 29 | [link](https://belgorage.be/breves-et-articles/rafales-convectives/bases-de-donnees-breves-et-articles-2025-06-15-orages/) |
| 16 | 25–26 Jun 2025 | Menen, Mouscron, W/E Flanders, Antwerp | C | A (rain) / C | 23 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2025/juni) |
| 17 | 2 Jul 2025 | Namur, Mettet, Huy, S Liège | C | B / C | 8 | [link](https://www.lalibre.be/belgique/societe/2025/07/02/les-intemperies-sabattent-sur-la-belgique-plusieurs-communes-fortement-touchees-photos-videos-XFRAIRMYPRDUTIXUKTH5WUZOGY/) |
| 18 | 6–7 Jul 2025 | Centre and S: Pajottenland, Flemish Ardennes, Halle, … | C/F (convective part dominant for the hourly peaks) | A | 27 | [link](https://www.meteo.be/nl/info/nieuwsoverzicht/extreme-neerslag-op-zondag-6-en-maandag-7-juli) |
| 19 | 23 Jul 2025 | Basse-Sambre: Sambreville, Jemeppe-sur-Sambre | C | A | 56 | [link](https://interieur.wallonie.be/home/calamites/reconnaissance-d-une-calamite-naturelle-publique/evenements-reconnus.html) |
| 20 | 24 Jul 2025 | Liège outskirts, Warnant-Dreye | C | C | 15 | [link](https://belgorage.be/breves-et-articles/tornades-et-trombes-marines/bases-de-donnees-breves-et-articles-2025-07-24-orages/) |
| 21 | 27 Jul 2025 | Flemish Brabant, Buggenhout, Heers, Hélécine, Waremme | C/F | B / C | 28 | [link](https://www.vrt.be/vrtnws/en/2025/07/28/heavy-rain-resulted-in-flooding-in-several-areas-of-flanders-on/) |
| 22 | 29 Aug 2025 | De Haan | ? | A (rain only) | 89 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2025/augustus) |
| 23 | 3 Sep 2025 | Pajottegem, Ternat, Zaventem, Assesse – Sint-Truiden, Hannut | C (wind-dominated) | C / B | 46 | [link](https://belgorage.be/breves-et-articles/rafales-convectives/bases-de-donnees-breves-et-articles-2025-09-03-orages/) |
| 24 | 8–9 Sep 2025 | Luxembourg prov., E Liège, G-D Luxembourg | C/F | A | 36 | [link](https://cortex.wallonie.be/files/Communiqu%c3%a9s%20Presse/20250909%20-%20CP%20CELEX%20Pluies%208h.pdf) |
| 25 | 13 Sep 2025 | Gembloux, Ramillies, Oreye, Tongeren | C (hail/wind) | C | 21 | [link](https://belgorage.be/breves-et-articles/rafales-convectives/bases-de-donnees-breves-et-articles-2025-09-13-orages/) |
| 26 | 8–10 Jan 2026 | Whole country | NC | A | 329 | [link](https://cortex.wallonie.be/files/Communiqu%c3%a9s%20Presse/20260108%20-%20CP%20CELEX%20pluies.pdf) |
| 27 | 2 May 2026 | W Hainaut, Antwerp agglomeration and port, Putte, Mechelen, Brecht | C | B / C | 9 | [link](https://www.vrt.be/vrtnws/nl/2026/05/02/wateroverlast-antwerpen/) |
| 28 | 4 May 2026 | Leuven region, Bonheiden, Heist-op-den-Berg, Lille, Flemish Ardennes, … | C | B / C | 65 | [link](https://www.vrt.be/vrtnws/nl/2026/05/04/wateroverlast-wolkbreuk-herent/) |
| 29 | 5–6 May 2026 | S and SE Wallonia | C/F | A (forecast only) | 356 | [link](https://cortex.wallonie.be/files/Communiqu%c3%a9s%20Presse/20260505%20-%20CP%20CELEX%20pluies.pdf) |
| 30 | 29–31 May 2026 | Phase 1: Flemish Brabant, Brussels, Hesbaye, … | C | A | 3 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2026/mei) |
| 31 | 19 Jun 2026 | W Hainaut, E/W Flanders | C (wind) | A (warning) / C | 20 | [link](https://cortex.wallonie.be/files/Communiqu%c3%a9s%20Presse/20260619-cp-celex-orages.pdf) |
| 32 | 20–21 Jun 2026 | W Flanders, E Flanders, Liège Hesbaye, Walloon Brabant, Basse-Sambre | C | A (rain) / C | 2 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2026/juni) |
| 33 | 27–28 Jun 2026 | Halle | C | A / B | 5 | [link](https://www.parismatch.be/actualites/environnement/2026/06/28/intemperies-en-belgique-des-orages-impressionnants-ont-touche-le-pays-une-personne-est-decedee-videos-O2NYNSAVZRB37HMBFWL3DVL6SI/) |
| 34 | 16 Jul 2026 | Humain | C (probable) | A (rain only) | 173 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2026/juli) |
| 35 | 19 Aug 2026 | Botte du Hainaut → Ciney → Marche-en-Famenne → Manhay → Malmedy → Büll, … | C (wind) | A / C | 47 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2026/augustus) |
| 36 | 27–28 Aug 2026 | Wallonia | C | A (forecast only) | 31 | [link](https://cortex.wallonie.be/files/Communiqu%c3%a9s%20Presse/20260827-cp-celex-orages.pdf) |
| 37 | 13 Sep 2026 | Ophoven, NE Limburg | ? | A (rain only) | 497 | [link](https://www.meteo.be/nl/klimaat/klimaat-van-belgie/klimatologisch-overzicht/2026/september) |
| 38 | 22–25 Oct 2026 | Whole country | NC | A / B | 117 | [link](https://cortex.wallonie.be/files/Communiqu%c3%a9s%20Presse/20261023-cp-celex-pluies.pdf) |

### Days ranked on CIRRUS

`notebooks/12-mr-test-events.ipynb`, on 848 days (1/7/2024–9/11/2026).
- **Data and sums.** For each day and each pixel of Belgium, the highest
  1 h sum of the Marshall–Palmer rate (7–55 dBZ, Imhoff et al. 2020;
  values above 70 dBZ count as no rain).
- **Ranking.** Days are ranked by the area of the contiguous objects of at
  least 9 km² whose 1 h sum reaches 25 mm (CatRaRE).
- **These sums are an index.** The composite is a column maximum, so the
  sums are higher than the rain at the ground. Fixed clutter is not yet
  cleaned (H2): 1,236 pixels reach 25 mm in 1 h on at least 5% of the days.

![Highest-ranked days](figures/d3-test-events/top-days-cirrus2024-2026.png)

- **The top of the ranking is the reported convective events:**
  - 1/8/2024 (Leuven, Tienen, Tournai) first;
  - 20/6/2026 (Roeselare) second;
  - 30/5/2026 (Charleroi, Basse-Sambre) third;
  - 9/7/2024 fourth;
  - 27–28/6/2026 fifth.

  21 of the 37 reported events covered by CIRRUS have a day in the top 40.
- **The frontal events rank low,** as a convective criterion should place
  them: 100th to 329th.
- **Events of wind, hail or very local rain rank in the middle:**
  - the tornado of 7/6/2025: 49th;
  - Sambreville, 23/7/2025, 83 mm on a small area: 56th.

  An area-based ranking misses very local storms.
- **12 days of the top 40 have no report,** for example 18/6/2026, 7/9/2024,
  3/8/2026 and 31/7/2025. They are candidates to check.
- **The highest 1 h sum is about 99.9 mm on most days.** That is the 55 dBZ
  cap, reached by fixed points. So the object area, not the maximum, is the
  usable key until the H2 cleaning is applied.

### Open questions for the choice (answered on 4/12/2026, below)

1. **Intensity.** RMI thresholds (20/31/50 mm in 1 h) or CatRaRE
   (25 mm)? The radar sums are an index, so how should the thresholds be
   translated?
2. **Impacts.** Must an event have a documented impact (an orange or red
   warning, a recognised disaster), or is the radar enough?
3. **Number and duration.** How many events, and with which window
   (1, 6 or 24 h)?
4. **Event types.** Include fronts with embedded convection? Include
   wind- or hail-only events?
5. **Buffer.** How much time around each event must be left out of
   training (D4)?
6. **Basins.** Should the basins of V5 guide the choice?

### Choice of the test events (4/12/2026)

Decided by Federico on 4/12/2026, after G1; the list agreed by Vito on
15/12/2026 (#27).
Files: `configs/test_block.csv` (the held-out block) and
`configs/test_events.csv` (the events), which D4 reads.

- **A held-out block, May–September 2026.** Every day from 1/5/2026 to
  30/9/2026 stays out of training and validation, as the literature asks
  (events only from a held-out period, chosen before training: Ravuri et al.
  2021; Ayzel et al. 2020; IRENE also tests on the last block in time,
  Camilletti et al. 2026). The block is in period E (CIRRUS 1.5.0, from
  18/11/2025), so it costs no training data: training uses D by default. It
  also tests on the product IRENE receives in operation; the level change from
  D to E (*CIRRUS in 2026*) is then part of what the test sees and must be
  stated with every score.
- **Convective rain only** (answer to question 4): fronts and events whose
  impact was only wind or hail are not chosen for their impact; two events with
  wind damage are kept because the radar shows heavy rain in them.
- **Ten events, whole UTC days** (answer to question 3), so that 1, 6 and 24 h
  scores can all be computed (durations of the RMI warnings and of CatRaRE). The
  number is ours. Together they span intensity, extent and duration (Ayzel et
  al. 2019, 2020): widespread systems, lines, and very local cells.
- **How they were found** (answer to questions 1 and 2): the two disastrous
  events of 29–31/5 and 27–28/6/2026 were set first; the others come from a
  search of the CIRRUS days of the block, ranked as above
  (`scripts/d3_test_events.py`), checked against the reported events and by
  eye on their maps. The radar is the criterion; a report supports it but is
  not required (event 8 has none). On the maps the top days show storm tracks,
  not fixed points; the 1,401 pixels that reach 25 mm in 1 h on at least 5% of
  the days (ours, as above) are left out of the ranking only.
- **Days of one event:** two days form one event when their peak hours are
  less than 12 h apart (Goudenhoofdt et al. 2017). So 29/5 joins 30–31/5
  (peaks at 22 and 05 UTC), while 19/6 and 20/6, and 27/8 and 28/8, stay apart.
- **Buffer** (question 5): none is needed inside the block, which is held out
  whole. **Basins** (question 6) did not guide the choice; V5 comes later.

| event | days (UTC) | best rank of 153 | area, km² | highest 1 h, mm (index) | reported event | evidence | kind |
|---:|---|---:|---:|---:|---:|---|---|
| 1 | 29–31/5/2026 | 2 | 15,120 | 99.9 | 30 | A | widespread, the most intense of the period |
| 2 | 2/5/2026 | 4 | 7,750 | 85.5 | 27 | B | lines of cells |
| 3 | 4/5/2026 | 18 | 1,596 | 84.2 | 28 | B | isolated cells, local |
| 4 | 19/6/2026 | 7 | 5,810 | 86.6 | 31 | A | intense line (impact mostly wind) |
| 5 | 20–21/6/2026 | 1 | 18,150 | 99.9 | 32 | A | the most widespread of the period |
| 6 | 27–28/6/2026 | 3 | 10,562 | 77.1 | 33 | A | widespread |
| 7 | 16/7/2026 | 29 | 388 | 58.1 | 34 | A | very local, south |
| 8 | 3/8/2026 | 6 | 6,216 | 79.5 | — | none | scattered cells, radar only |
| 9 | 19/8/2026 | 13 | 3,053 | 61.8 | 35 | A | squall line (impact mostly wind) |
| 10 | 27/8/2026 | 8 | 4,747 | 65.9 | 36 | A | medium extent |

Area: the objects of at least 9 km² reaching 25 mm in 1 h, without the fixed
points, on the event's largest day. 99.9 mm is the 55 dBZ cap, not a measure.

![Test events: event sum and highest 1 h sum](figures/d3-test-events/test-events-2026.png)

- **Limits.** The sums are an index of a column-maximum composite, not rain at
  the ground; they were not checked against gauges. Strong days of the block
  that are not in the list (18/6, 21/8, 17/8, 2/6, 4/6) stay held out with the
  block and are scored with it, only not reported one by one.

## Training windows

### Sampling on ODYSSEY at 2 km

Same scheme as IRENE's `importance_sampler`, but on the ODYSSEY files at 2 km,
so that only the selected windows are interpolated. A window of T frames at
5 min needs ⌊(T−1)·5/15⌋ + 2 consecutive ODYSSEY frames (9 for T = 24): if one
is missing the window is discarded. It is also discarded if the fraction
outside coverage exceeds `max_nan_frac` (default 0.64%, as IRENE), and accepted
with probability q = min(1, q_min + m · mean(1 − e^(−R/s))).

The seed generates an independent generator per block (`SeedSequence.spawn`),
so results do not depend on how the period is split. (In the IRENE code, with a
fixed seed, every window would receive the same random number.)

Each chosen window also carries `edge_km`, its distance from the edge of the
area read (the crop), in km: near the edge the motion of the interpolation is
estimated with less context, so the error can later be checked against it.
Windows near the edge are kept, as in IRENE (review of #110, 4/12/2026).

**Parameters (D2, #29; Federico, 10/12/2026).** IRENE's, the defaults of
`cirrus_store.py sample` (Camilletti et al. 2026, sections 3.2–3.3): q_min = 10⁻⁴,
m = 0.1, s = 1 mm/h, candidates every 15 min and every 16 km (3 frames and
16 pixels on CIRRUS at 1 km and 5 min, 1 start time and 8 pixels on ODYSSEY at
2 km and 15 min). One rule for both products, so A, B and C are trained on
windows chosen the same way, for the whole of phase 1; to be revisited once T3
measures the real cost. With them, and windows near the edge kept:

| | windows | mean rain score | q10 | q50 | q90 | q99 | score < 0.01 | score ≥ 0.5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ODYSSEY, 4/2013–6/2024 (expected) | 6.30 M | 0.271 | 0.05 | 0.24 | 0.54 | 0.76 | 1.6% | 13.5% |
| CIRRUS, period D (drawn, store A) | 686,503 | 0.288 | 0.06 | 0.26 | 0.57 | 0.77 | 1.9% | 15.6% |

The rain score is the cube mean of 1 − e^(−R/s). The ODYSSEY row is the
expected count and distribution from the histogram of every valid candidate
(`scripts/window_budget.py`, notebook 10, 4/12/2026); the CIRRUS row is the
cubes drawn for store A (`cirrus_d_cubes.csv`, 10/12/2026). Since the stores
keep the archive once and the cubes as rows of a CSV (*Training store (D4)*),
the store size no longer depends on the number of windows.

### Window content

Windows are T × H × W (24 × 256 × 256 as IRENE) in R (mm/h), with dBZ clipped
to [0, 60] as in IRENE, NaN outside coverage, and `alpha` for every frame.
Motion is estimated on a crop larger than the window (`context_km` on each
side). Windows with missing ODYSSEY frames are discarded.

### Training store (D4)

Decided on 4/12/2026 (Federico), for configuration A on CIRRUS; code in
`opera_ds/archive.py` and `scripts/cirrus_store.py`, tests in
`tests/test_archive.py`.

**Layout: the archive and the coordinates of the cubes, as IRENE.** IRENE's
loader (`convgru_ensemble/datamodule.py` in the FBK code) reads one Zarr of the
whole archive and a CSV of cube corners (t, x, y), split by rows. Cubes overlap
in time and space, so storing each one, as `windows` does, makes the store grow
with their number: with IRENE's parameters D2 (#110) counts about 6.3 million
ODYSSEY windows over 4/2013–6/2024, windows near the edge included, and about
10 TB at 1.66 MB each. Here the store holds every frame once, and the
cubes are rows of a CSV.

**CIRRUS filtered at its fixed points.** The store fills the static mask of
regular clutter of CIRRUS (*CIRRUS: the fixed points of regular clutter*, in
H2), as every CIRRUS frame DECADE uses. On 1–14/7/2025 no pixel outside the
mask changes, and the share of masked pixel-times at 55 dBZ or more falls from
2.67% to 0.02% (one frame in 24); the build takes 70 s instead of 45.

**Encoding: dBZ in one byte.** Tested on 2/7/2025 and 6/7/2025 (convective) and
9/1/2025 (frontal), CIRRUS over the crop (956 × 998 pixels), zstd with shuffle
or bitshuffle, chunks of one IRENE cube (24 × 256 × 256):

| encoding | MB per day | read of one cube | precision |
|---|---:|---:|---|
| rain rate, float32 | 281 | 17 ms | exact |
| rain rate, float16 | 197 | 14 ms | about 0.1% |
| rain rate, uint16 in steps of 0.01 mm/h | 106 | 13 ms | ±0.005 mm/h |
| rain rate, uint16 in steps of 0.1 mm/h | 58 | 11 ms | ±0.05 mm/h |
| **dBZ, uint8 in steps of 0.5 dB** | **94** | **11 ms** | **exact: the values of the source** |
| dBZ, uint8, below 0 dBZ as no echo | 85 | 11 ms | drops only what IRENE clips |

- **Why dBZ in one byte.** The CIRRUS DBZH values are on 0.5 dB steps (checked
  on every frame of the three days), so code = (dBZ + 32.5) / 0.5 keeps them
  exactly from −32 to 94.5 dBZ, with 0 for no echo and 255 for outside coverage
  or a missing frame. A 0.5 dB step is about 7.5% of the rain rate with
  Z = 200 R^1.6: finer than 0.1 mm/h below about 1.3 mm/h and coarser above, as
  in the product itself. A rain rate in steps of 0.1 mm/h would be smaller
  (58 MB per day) but loses information below 1.3 mm/h.
- **Fit to IRENE.** IRENE turns rain rate into dBZ, clips it to [0, 60] and
  scales it to [−1, 1] (Camilletti et al. 2026, section 3.1); from the codes this
  is a table of 256 values (`opera_ds.archive.irene_lut`).
- **Files.** One shard per day (288 frames): two files a day instead of 193,
  for Windows and for the HPC file systems, at 10 ms per cube instead of 7
  (6/7/2025).

**Cubes.** Sampled as IRENE (Camilletti et al. 2026, sections 3.2–3.3), with
its parameters, kept for configuration A on 10/12/2026 (D2, #110): candidates every 3 frames and 16 pixels,
wholly inside the array, so windows near its edge are kept (decided on
4/12/2026, #110); dropped when a frame is missing or more than 10⁴ pixels are
outside coverage; kept with probability q = min(1, q_min + m · mean(1 − e^(−R/s))),
q_min = 10⁻⁴, m = 0.1, s = 1 mm/h. Each day has its own random stream, so the
result does not depend on how the days are shared among processes.

**Splits.**
- **Test:** the held-out block of D3, `configs/test_block.csv` (May–September
  2026). Cubes that touch it are dropped; with the store limited to period D
  there are none.
- **Training and validation: sequential, as IRENE.** IRENE sorts its cubes in
  time and splits them 90/5/5 (section 3.3, no reason given; the code's default
  is 70/15/15). Here the test is the D3 block, so the last 5% of the cubes in
  time go to validation and the rest to training. Training cubes that share a
  frame with the first validation cube are dropped: IRENE accepts this overlap
  at its boundaries (two cubes in 359,000), here it is removed. With 16 months of
  D the validation falls in the last weeks of D, in autumn 2025: it serves to
  stop the training, not to score it.
- **Period:** D, 1/7/2024–17/11/2025, as training uses D by default (roadmap,
  *Decisions taken*). The days of 1–5/7/2024 have no CIRRUS frame at the
  quarter hours, so their cubes fall out as cubes with a missing frame.

**Measured on 1–14/7/2025** (this machine, 8 processes): 4,032 frames, 596 MB
(43 MB per day), written in 45 s; 17,032 cubes accepted of 2.76 million valid
candidates (mean rain score 0.257), split into 16,050 for training and 852 for
validation; none of 40 random frames differs from its file; a cube read by
xarray and turned into IRENE's input takes 23 ms.

### Feeding IRENE (T1)

Code in `opera_ds/irene_data.py` (no torch), `opera_ds/irene_torch.py` (torch and
Lightning) and `scripts/irene_train.py`; tests in `tests/test_irene_data.py` and
`tests/test_irene_torch.py` (4/12/2026).

- **Input.** IRENE's normalisation of every sample comes from the store codes
  through `archive.irene_lut`, in float32: no rain rate passes through float16,
  so 48–60 dBZ keep their value (the overflow of T0). The mask and the −1 for
  pixels outside coverage are IRENE's.
- **Random choices fixed by (seed, epoch, index).** IRENE's
  `SampledRadarDataset` seeds one generator from the clock and every DataLoader
  worker gets a copy of it (T0). Here the start of the 18 frames and the
  augmentation of a sample (IRENE's: a quarter turn with probability 0.5, then a
  horizontal and a vertical flip each with probability 0.5; Camilletti et al.
  2026, section 3.4) are drawn from a generator seeded with (seed, epoch,
  index), and the order of an epoch from (seed, epoch). Workers draw different
  samples, and the same ones as a single process. Validation draws one fixed
  view per cube, without augmentation.
- **Exact resume.** IRENE's `train()` reloads only the weights of a checkpoint.
  `scripts/irene_train.py` resumes with `Trainer.fit(ckpt_path=...)`, which
  restores the weights, the optimiser, the learning-rate schedule and the step;
  the data module saves its position (epoch, samples used), and a callback saves
  the random generators of torch, CUDA, numpy and Python, which Lightning does
  not and from which IRENE draws the noise of its ensemble members. They are put
  back at the first batch after the resume, because creating the DataLoader
  iterators draws from torch. Tested: a run of 25 steps stopped at step 13, in
  the middle of an epoch, and resumed, trains on the same samples in the same
  order, draws the same noise and ends with the same weights as a run without
  a stop.
- **Jobs with a time limit.** Lightning's own time limit (`max_time`) does not
  fit a chain of jobs (checked with Lightning 2.6, 11/12/2026): it stores the
  time used in the checkpoint, so a resumed job stops at once; it can stop in
  the middle of an accumulation of gradients; and it does not write `last.ckpt`
  at the stop, so the steps since the last periodic checkpoint are lost. A
  checkpoint written when training ends does not help, since Lightning has then
  marked the epoch as finished and a resume would skip the rest of it. So
  `scripts/irene_train.py` stops a job itself (`JobTimeLimit`): the limit counts
  from the start of the job, the stop comes only after a whole optimiser step,
  and `last.ckpt` is written at that step, as a periodic checkpoint, also when
  the job ends on `--max-steps`. Tested: with 2 batches per step, a job stopped
  by its limit after step 7, in the middle of an epoch, and a second job resumed
  with the same limit trains on the same samples, draws the same noise and ends
  with the same weights as a run without a stop, although Lightning validates
  once more at the stop.
- **Checkpoints.** Every `--save-every` steps (default 1,000) and at the end of a
  job (`--max-time` or `--max-steps`), the last two kept, plus the best on
  validation. A checkpoint of IRENE is about 770 MB (weights and Adam state).
  Validation every
  `--val-every` training batches (default 2,000), since an epoch of D can be
  tens of thousands of batches; early stopping as IRENE (100 validations
  without improvement).
- **Choosing the model** (`scripts/irene_validate.py`). The IRENE paper
  keeps the checkpoint with the lowest validation loss (Camilletti and Franch
  2026, section 4.4). With validation once per epoch a weekend run validates
  twice, so the model is chosen after the run, among the periodic checkpoints
  (kept apart, since the run keeps two) and means of the weights of the latest
  k of them: LAWA (Kaddour 2022, section 2) averages the latest k checkpoints
  uniformly and was tested with k up to 16, hence 2 ≤ k ≤ 16 here; averaging
  works on a run at a constant learning rate (Izmailov et al. 2018, section
  4.4), as configuration A. Neither paper tested Adam at a constant rate on
  under two epochs, nor checkpoints 250 steps apart, so k is not fixed in
  advance: every candidate is validated, and the lowest loss wins. Each model
  is validated as in the run: IRENE's validation step on 10 members, the same
  fixed subset (`--val-stride`) and the same random draws (seed set before
  each validation); the same checkpoint validated twice gives the same loss
  (checked on the CPU on two checkpoints of run A, and on the RTX 4090 on
  15/12/2026: `step00033500.ckpt` validated twice gives 0.083020 both times,
  as on 14/12, to the six decimals of the CSV, review of #117). So the gap of
  0.000016 between the mean of 4 and the mean of 8 is not noise of the GPU.
  The validation uses the precision of the run (`run.json`) and IRENE's own
  number of frames, as the training does. IRENE has no
  normalisation layers, so a mean of weights needs no statistics recomputed.
  Only the validation split is read; the test split and the D3 events are
  not. A cooldown of the learning rate at the end of the run (Hägele et al.
  2024) was not used on configuration A, which stays in the paper's setting
  at a constant rate (Federico, 11/12/2026, #112); it can be tried later as a
  measured experiment against the constant rate on validation.
- **Run on 1–14/7/2025** (this machine, CPU, batch 2, 8 training and 2
  validation cubes): 2 steps and a checkpoint, then the same command resumed
  from it, went to 4 steps and validated; about 14 s per step on the CPU.

## IRENE on the workstation (T0)

Test training of the IRENE code (ConvGRU-Ensemble, FBK) on the RTX 4090 with
fake data shaped like the training windows (24 × 256 × 256 at 5 min, rain rate
in mm/h, NaN outside coverage), before the stores exist (#34). Code read and run:
`module2-irene-nowcasting` of
[IT4LIA-FBK-Seminar](https://github.com/DSIP-FBK/IT4LIA-FBK-Seminar), commit
`676ffe7` (23/9/2026), BSD 2-Clause licence, training entry point
`convgru_ensemble/train.py`. The run is `scripts/irene_t0.py`, which calls that
code unchanged.

### Installation on native Windows

IRENE runs on native Windows 11 (RTX 4090, driver 610.60), without WSL2. Three
points differ from IRENE's own setup:

- **PyTorch with CUDA.** `uv.lock` takes torch from PyPI, whose Windows wheels
  have no CUDA. Install with `uv pip install --torch-backend cu128` (torch
  2.11.0+cu128, CUDA 12.8 here) in a separate Python 3.13 environment
  (`requires-python >= 3.13`; DECADE uses 3.12).
- **pysteps** has no Windows wheel and needs a C compiler to build. Training
  does not import it (only the module 2 notebooks do), so it is left out:
  every other dependency of `pyproject.toml` is installed, then the package with
  `--no-deps`.
- **DataLoader.** `train.py` sets `multiprocessing_context="fork"`, which does
  not exist on Windows: `spawn` with `persistent_workers=True` instead.

Triton is not available on Windows, so `torch.compile` cannot be used there
(`compile_model` is off by default in IRENE).

**WSL2 is not needed for the workstation**: the test training runs natively,
and WSL2 is not installed (installing it needs administrator rights). The runs
that count are on Leonardo (Linux), where `fork`, pysteps and Triton work as in
IRENE's setup.

### Data, normalisation and loss (as in the code)

- **Input.** A Zarr store with `RR` (t, x, y) in mm/h on the whole grid, and a
  CSV of window corners (t, x, y); each sample is 24 × 256 × 256, of which a
  random run of `steps = 18` frames is used: 6 past, 12 future (30 min → 60 min).
  The split is chronological on the CSV rows: 90% train, 5% validation, 5% test.
  Training samples get random 90° rotations and flips.
- **Normalisation.** R → dBZ with Z = 200 R^1.6, clipped to [0, 60] dBZ (R
  below about 0.036 mm/h gives 0 dBZ), then x/30 − 1, so that the input and the
  output are in [−1, 1]. Predictions are clamped to [−1, 1].
- **Missing data.** The mask is the set of pixels valid in every frame of the
  sample; NaN are then set to −1 (0 dBZ). With `masked_loss` the loss is the
  mean over the masked pixels only.
- **Loss.** CRPS of the ensemble in normalised dBZ (not in mm/h):
  mean |X_m − y| − ½ · mean |X_i − X_j|, where the second mean runs over all
  M² pairs, the M pairs with i = j included. With `temporal_lambda = 0.01` the
  CRPS is averaged over the 12 lead times and 0.01 · mean |X(t+1) − X(t)| is
  added. Training uses M = 2 members; validation and test use M = 10. Members
  differ by the random noise fed to the decoder.
- **Model and optimiser.** ConvGRU encoder-decoder with 5 blocks, 64.2 million
  parameters; Adam (lr 1e-4, fused), ReduceLROnPlateau on `val_loss`, batch 16.

### Test training on fake data

`scripts/irene_t0.py`: 400 fake windows (moving Gaussian cells, peaks 0.5–80
mm/h, one window in four with a strip outside coverage), 4 `spawn` workers.
GPU memory is the peak allocated by PyTorch during the training steps and during
the validation steps (10 members); the 4090 has 24 GiB.

| batch | precision | steps | time per step (median) | memory, training | memory, validation |
|---|---|---|---|---|---|
| 8 | fp32 | 100 | 0.22 s | 4.2 GiB | 5.9 GiB |
| 16 | fp32 | 300 | 0.32 s | 7.4 GiB | 11.2 GiB |
| 32 | fp32 | 100 | 0.57 s | 13.8 GiB | 13.8 GiB (batch 20) |
| 16 | bf16-mixed | 100 | 0.27 s | 7.8 GiB | 11.2 GiB |

300 steps at batch 16 take about 3.5 minutes with validation and test, with no
errors; the training CRPS falls from 0.72 (step 10) to 0.13 (step 300) and the
validation CRPS from 0.65 to 0.12. In validation the pairwise term holds
B × 12 × 10 × 10 × 256 × 256 values, about 5 GB in fp32 at batch 16, which is
why validation needs more memory than training and why bf16 does not lower it.
The time per step starts when the batch is already loaded
(`on_train_batch_start`), so it is GPU work only: T0 does not show whether the
data loader keeps up with the GPU, which T1 (#37) measures.

### Training cost on the 4090 (T9)

What the workstation alone can train if Leonardo is not available (#90):
`scripts/irene_t0.py` on the fake windows of T0, with IRENE's loss and
members in training changed from outside (`--loss-class`, `--ensemble-size`),
gradient accumulation (`--accumulate`) and no checkpoint files. Time per step
is the median from the 11th step on, with the batch already loaded (GPU work
only, a lower bound); memory is the peak allocated by PyTorch in training and
in validation (10 members). Table and conditions in [usage.md](usage.md),
*Measured costs*.

- **2 members (the code's default) fit at every batch.** CRPS, fp32: 0.22,
  0.32 and 0.56 s per step at batch 8, 16 and 32 (4.2, 7.4 and 13.8 GiB in
  training), as in T0.
- **10 members in training do not fit at batch 8.** With CRPS the peak
  allocated is 21.9 GiB and the peak reserved goes beyond the 24 GiB of the
  card; with afCRPS 24.7 GiB. There is no out-of-memory error: the run goes
  on (1.6 and 2.1 s per step, per sample as fast as at batch 4 with CRPS and
  30% slower with afCRPS), which fits the Windows driver falling back to
  shared system memory (not checked in the driver settings; how to turn the
  fallback off: [usage.md](usage.md), *IRENE test training on the workstation
  (T0)*). The fallback
  can cost far more: at batch 16 (CRPS) fewer than 10 steps ran in 15
  minutes, so more than 90 s per step (run stopped); batch 32, and afCRPS at
  batch 16, were not run, since they need even more memory. The pairwise term
  of the CRPS grows with the square of the members (*Data, normalisation and
  loss* above).
- **The largest batch that fits with 10 members is 6**: 16.7 GiB (CRPS) and
  18.8 GiB (afCRPS) in training, 0.93 and 0.97 s per step. Batch 4: 11.3 and
  12.8 GiB, 0.80 and 0.82 s.
- **Gradient accumulation to the paper's batch** (afCRPS, 10 members): 4
  batches of 4 make an effective batch of 16 at 3.3 s per optimiser step, 8
  batches of 4 an effective batch of 32 at 6.6 s; the time per batch does not
  change with accumulation (0.82–0.87 s), and memory stays at 12.8 GiB.
- **bf16-mixed does not lower memory here, it raises it**: at batch 8 with 2
  members it takes 5.8 GiB against 4.2 in fp32; with 10 members at batch 4,
  22.4 GiB (CRPS) and 23.9 GiB (afCRPS, beyond the card) against 11.3 and
  12.8, and it is slower (1.03 and 1.24 s against 0.80 and 0.82); at batch 8
  it goes beyond the card and slows to about 27 s per step (run stopped after
  69 steps). It saves time only at 2 members and batch 16–32 (0.27 and 0.42 s,
  against 0.32 and 0.56 in fp32). Why the mixed precision needs more memory is
  not checked here.
- **So the paper's setting costs about 10 times the code's default per
  optimiser step on the 4090**: 3.3 s against 0.32 s at effective batch 16,
  that is 92 h against 8.8 h per 10⁵ steps.

### Notes for the data loader (T1)

- **Layout.** The DECADE store holds `RR` (n, T, H, W) per window (*Window
  content*), not one grid (t, x, y) with a CSV of corners: the loader has to
  read windows by index.
- **float16.** The DECADE store keeps `RR` in float16 (maximum about 65,500).
  IRENE computes 200 R^1.6 in the dtype it receives: in float16 it overflows
  above about 37 mm/h, so everything from 48 to 60 dBZ becomes 60 dBZ (checked
  on IRENE's `rainrate_to_reflectivity`). Convert to float32 before the
  normalisation.
- **Frames.** IRENE uses 18 of the 24 frames of a window.

### Inference on the whole domain (T8)

GPU memory and time of one forecast of the whole Belgian CIRRUS crop by the
pre-trained weights `it4lia/irene`, as a function of the ensemble size (#86).
The weights have no layer of fixed size, so they apply to the whole grid
padded to a multiple of 32, without tiles; the paper evaluates only
256 × 256 patches (Camilletti et al. 2026, section 6). T0 measured training
on patches only.

- **Input.** Six consecutive CIRRUS frames of `data/cirrus_bel/`
  (956 × 998 at 1 km, padded by `predict` to 960 × 1024), 5/7/2024
  22:20–22:45 UTC. Every second frame of 5/7/2024 from 06:05 was read, and
  22:40 has the largest wet share in the crop (24.5% of the pixels at 0.1 mm/h
  or more); the six frames end at 22:45 so that they include it; rain
  rate from Marshall–Palmer as in `opera_ds.clean.rain_rate`. Before 5/7/2024
  06:05 CIRRUS has no frames at the quarter hours (*Overlap between products*
  in [data.md](data.md)), so 1–4/7/2024 has no six consecutive frames.
- **Runs.** IRENE's `predict` unchanged, fp32: forecasts of 12 and 24 steps
  (60 and 120 min) with K = 1, 5, 10, 15, 20, 25 members, one warm-up then 5
  timed forecasts per case; the same on the central 256 × 256 patch with
  K = 10. `predict` runs without gradients and decodes the members one after
  the other, keeping them all on the GPU until the end.
- **Measured.** Wall time of `predict` (rain rate in, rain rate out, with the
  copy of the members to the CPU) and of the model's forward pass alone;
  peak memory allocated and reserved by PyTorch; peak GPU memory in use by
  `nvidia-smi` (CUDA context and the desktop included), polled every 0.2 s,
  so a peak shorter than that can be missed.

**Weights.** `it4lia/irene` at revision `6a37e54` (27/2/2026), `model.ckpt`
of 770,192,441 bytes (SHA-256 checked against the HuggingFace record). The
code published with the weights (`convgru_ensemble/model.py`,
`lightning_model.py`, `utils.py`, `losses.py`) is the same as the clone at
`676ffe7`, apart from line endings. The weights configuration, identical in
`config.json` and in the hyperparameters stored in the checkpoint:
`num_blocks` 5, `ensemble_size` 10, `forecast_steps` 12, `noisy_decoder`
true, `loss_class` "crps" with `temporal_lambda` 0.01, `masked_loss` false,
Adam with lr 1e-4. In IRENE's code "crps" is the class `CRPS`, the standard
ensemble CRPS of *Data, normalisation and loss* above, not the class
`afCRPS`; the paper describes afCRPS with α = 0.95 (Camilletti et al. 2026,
section 4.1). The model card of `it4lia/irene` (`README.md`, same
revision) gives "CRPS with temporal consistency penalty (lambda=0.01)", 2
members in training, and a masked loss for missing radar data, while the
configuration has `masked_loss` false. So the published weights and the paper
may differ in the loss and in the masking; neither is checked here.

**Results** (12/11/2026; table and figure in [usage.md](usage.md),
*Measured costs*):

- **Memory is not a limit on the 4090.** The largest case, 25 members at
  120 min, peaks at 4.9 GiB allocated, 6.2 GiB reserved by PyTorch and 7.5
  GiB in use by `nvidia-smi` (0.9 GiB of it the desktop before the run), of
  24 GiB. With 10 members at 120 min: 2.2, 3.0 and 4.2 GiB, at or below the
  3–6 GB estimated from the code in #86.
- **Memory grows by 0.083 GiB per member at 60 min and 0.17 GiB at 120
  min**, twice the forecast of one member on the padded grid (960 × 1024 ×
  steps × 4 bytes, 0.044 and 0.088 GiB): `predict` keeps every member on the
  GPU and `torch.cat` copies them into one tensor at the end.
- **Time is linear in K**: about 0.18 s per member at 60 min and 0.36 s at
  120 min; 3.7 s for 10 members at 120 min, about 1,000 such forecasts per
  hour. The 5 repetitions of a case differ by about 7% at most.
- **The forward pass is 18–27% of the time on the whole domain.** The rest
  is outside the model: rain rate to normalised reflectivity in numpy on the
  CPU, the copy of the members back to the CPU, and back to rain rate in
  numpy.
- **Against T0.** One 256 × 256 patch with 10 members takes 0.25 s (60 min)
  and 0.53 s (120 min) with 0.42–0.46 GiB allocated, of which the forward
  pass is 64–66%; the whole domain, 15 times the area, takes 7 times as long.
  Training in T0 needed far more memory (11.2 GiB in validation at batch 16,
  from the pairwise term of the CRPS), which inference does not compute.

### Open point

Where the IRENE code lives for DECADE (fork or pinned dependency). Here it is a
clone of the FBK repository next to DECADE, with its own environment.

## First comparison with STEPS (V1)

Asked on 10/12/2026 (Federico, #43): on Monday 14/12, the checkpoint of the
weekend run of configuration A against STEPS on the D3 events, with the CRPS
per lead time; the other scores are V2. Code in `opera_ds/nowcast.py` and
`scripts/nowcast_refs.py`, tests in `tests/test_nowcast.py`; commands in
[usage.md](usage.md), *Nowcasts of STEPS and IRENE on the test events (V1)*.

**Setting, from IRENE's paper** (Camilletti et al. 2026) unless said:

- **Data.** The D3 events (`configs/test_events.csv`, #76) are in 2026,
  outside the store of period D, so they come from a store of the D3 block
  built the same way (`cirrus_store.py build`, May–September 2026, fixed
  clutter filled as every CIRRUS frame of DECADE; `data/stores/cirrus_d3.zarr`
  in [data.md](data.md)). Frames are read as rain rate with IRENE's
  Marshall-Palmer table (`archive.rr_lut`, dBZ clipped to [0, 60]).
- **Inputs and lead times.** 6 frames in (30 min) and 12 out (60 min), as
  IRENE is trained (section 4.4); the same start times and grid for every model.
  The paper scores 120 min (section 6); 60 min was asked on #43.
- **Start times.** Every 15 min from the start of each event, with all 18
  frames present: 1,325 of 1,344 possible. 15 min is the time stride of IRENE's
  cube grid (section 3.2); the paper does not say how its test samples are
  spaced, so this is open for review.
- **Grid.** The whole crop (956 × 998 at 1 km). The paper scores 256 × 256
  patches, but IRENE is fully convolutional and the same weights run on any grid
  (section 6), as measured in T8 (*Inference on the whole domain*).
- **STEPS** as section 5.5.1: pysteps, Lucas-Kanade motion from the 6 input
  frames, 6 cascade levels, AR(2) on the last 3 frames, non-parametric noise,
  perturbed velocities (Bowler et al. 2006), CDF matching, incremental masking
  below 5 dBZ (0.075 mm/h with Marshall-Palmer), 10 members, in dB of rain
  rate as in pysteps' examples. Outside coverage is set to the no-rain value
  before the motion, as pysteps' own tests do. One fixed seed per start time.
- **IRENE.** `RadarLightningModel.predict` of IRENE's code on the whole grid,
  10 members, from a checkpoint file, or from a run folder its best checkpoint
  on validation (the lowest loss in the names if more than one) or else
  `last.ckpt`. The run below uses configuration A's chosen model: the uniform
  mean of its last 4 checkpoints (steps 32,750–33,500), the lowest validation
  loss of the candidates in #117. One seed per start time, as STEPS, so that
  the members do not depend on how many start times ran before (15/12/2026,
  Federico on #116); the run of 14/12/2026 seeded once before the loop and ran
  in one go, so its numbers below are not affected.
- **Score.** CRPS per lead time in mm/h: the ensemble estimator of Eq. (8),
  averaged over points and start times (Eq. 22), on the points where the
  observation and every member of every model are finite at that lead time
  (section 6), so that the NaN margins of STEPS do not favour either model.
- **Storage.** Each forecast is kept, one byte per pixel with the codes of the
  store (0.5 dB steps, values above 60 dBZ read back as 60 dBZ as IRENE does):
  about 14 MB per start time and model, 17 GB for the 1,325 start times of
  STEPS, so that V2 scores the same members.

**pysteps 2.** The `pysteps` extra asks for pysteps 2.1 or later (`uv.lock`:
2.1.0), because pysteps 1.21.5, locked before, has no wheel for Python 3.12 on
Windows and needs a C compiler to build (as in T0); 2.1.0 has wheels for
Python 3.11–3.13 on Linux and Windows and needs Python 3.11.5 or later, hence
`requires-python >= 3.11.5`. Its interface takes xarray datasets, and its
STEPS defaults are those of section 5.5.1. The setting above is passed
explicitly, so it does not depend on the defaults. pysteps 2.1.0 also asks
for `opencv-python`, which DECADE excludes (`[tool.uv] exclude-dependencies` in
`pyproject.toml`): it installs the same `cv2/` files as DECADE's
`opencv-python-headless`, so removing either removes `cv2` for both, and
`uv sync` without the extra, after `uv sync --extra pysteps`, removed
`opencv-python` and left `opera_ds.classify` and `opera_ds.validate` without
`cv2` (Federico on #116, 15/12/2026). pysteps' Lucas-Kanade and STEPS work with
the headless build alone (`tests/test_nowcast.py`). The STEPS run above, before
the exclusion, had both installed (5.1.0.95 and 5.0.0.93).

**Not yet.** The Lucas-Kanade nowcast of Flood4Cast (in the ticket's scope) and
the other scores (V2).

**Cost** (workstation, 10/12/2026). One STEPS forecast takes 120–170 s on one
process (134 s on average over the run). With pysteps 2 a process kept growing,
from 2.6 to 8.4 GB in six minutes, and 8 processes ran out of the 64 GB after
192 start times; `steps` therefore starts a fresh process for every start time,
which keeps each below 6 GB. With 6 processes the run took 22.5 s per start
time (1,118 start times in 7.0 h), so about 8.3 h for the 1,325. IRENE took 7.0–7.3 s per start time on the 4090
(16 start times with the published weights, while STEPS ran on the processor):
about 2.6 h for the 1,325. The forward pass is a small part of it (T8: 0.18 s
per member at 60 min); the rest is reading, compressing and writing. With
configuration A's model and nothing else running (14/12/2026), IRENE took
5.5 s per start time: 1,325 start times in 2.0 h (7,353 s). `score` of both
models took 1.5 h on one process.

**Check of the code path** (10/12/2026). `irene` with the published weights
of IRENE (Hugging Face `it4lia/irene`, trained on Italy, not on CIRRUS) and
`score` on the first 16 start times of event 1 (29/5/2026, 00:00–03:45): CRPS
0.24–0.44 mm/h for IRENE and 0.28–0.46 mm/h for STEPS between 5 and 60 min,
the same order as the paper's (Figure 5). These numbers check the code, not
configuration A. Both curves are lower at 15, 30, 45 and 60 min; over 29–31/5
the mean rain and the wet fraction of the frames at the quarter hours are the
same as at the other minutes (0.486, 0.495 and 0.484 mm/h at minutes 0, 5 and
10 of each quarter hour), so this is to be looked at again on all start times.

**STEPS on the D3 events** (10/12/2026). On the 1,325 start times the CRPS of
STEPS rises smoothly from 0.25 mm/h at 5 min to 0.54 mm/h at 60 min (0.36 at
15 min, 0.45 at 30, 0.51 at 45), with 1.12–1.25 × 10⁹ scored points per lead
time; no start time lacked a model. The dips at the quarter hours of the check
above do not appear on all start times, at least for STEPS. `score` took
50 min on one process.

**IRENE of configuration A against STEPS** (14/12/2026). On the same 1,325
start times and points (1.12–1.25 × 10⁹ per lead time, no start time without
a model), CRPS in mm/h:

| Lead (min) | 5 | 10 | 15 | 20 | 30 | 45 | 60 |
|---|---|---|---|---|---|---|---|
| IRENE (A) | 0.300 | 0.312 | 0.333 | 0.358 | 0.396 | 0.440 | 0.472 |
| STEPS | 0.250 | 0.310 | 0.361 | 0.400 | 0.454 | 0.506 | 0.539 |

STEPS is better at 5 min (17% lower CRPS) and the two are level at 10 min;
from 15 min IRENE is lower, by 13% at 30 min and 12.5% at 60 min. Every lead
time is in `crps_by_lead.csv`. IRENE's curve rises smoothly too, so the dips
at the quarter hours of the check do not appear on all start times for either
model. Why IRENE is worse at the first lead time is not studied here; the
other scores and the cases are V2.

## Limitations

- **Detail below 2 km is not created.** Recovering that variability would need
  a stochastic (e.g. RainFARM) or learned downscaling.
- **The dynamics within the 15 min are synthetic**: two frames out of three are
  combinations of real ones.
- **The ODYSSEY/CIRRUS overlap is only 4 summer days** in the public archive,
  without CIRRUS at the quarter hours; for rain it is zero.
- **Motion is stationary within the interval.** With very fast systems (above
  about 120 km/h) LK can lock onto a wrong match.
- **The time shift is not yet applied in production.**
- **Archive v1 is more intense than operational CIRRUS.** Its level is corrected towards CIRRUS 7/2024–17/11/2025
  (D). From 18/11/2025, CIRRUS is about 28% weaker in the hours that it and ERA5-Land both call wet, more so near
  the radars (*Level on the intensity*, *CIRRUS in 2026*). Until v1.1 (H8) re-targets the level, this matters for
  G3 if IRENE is tested on recent CIRRUS.
