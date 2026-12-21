# Roadmap

The project specification: goals, plan, what is done and what is left, and the
decisions taken or still open. This is the only place for status. How the
built parts work is in [method.md](method.md); facts about the data are in
[data.md](data.md).

Update this page in the same pull request that completes or changes a task.

## Goal

DECADE (DEep-learning nowCasting from A harmonised DEcade of radar data),
HydroScan with the University of Basilicata, compute on Leonardo Booster. The
motivation is in the [README](../README.md).

### Research questions

1. **Harmonisation.** Can ODYSSEY be brought to 1 km / 5 min, by optical-flow
   interpolation plus a statistical correction, consistently with the current
   products, accurately enough for training and with a cost per year of data
   that makes the whole OPERA domain feasible (measured on Belgium,
   extrapolated in C1)?
2. **Value of the data.** How much does pre-training on the legacy decade
   improve a model trained on the current products alone, and how much of the
   gain comes from harmonisation rather than from data volume?
3. **Hydrological value.** Does the best configuration improve rainfall
   accumulations and the detection of intense-rain thresholds on Belgian
   convective events, compared with STEPS and the Lucas-Kanade nowcast of
   Flood4Cast?

### Constraints

- **Only pan-European sources in the method** (OPERA, EURADCLIM, ERA5-Land, CERRA-Land), so
  that it scales to the whole OPERA domain. National products only as validation,
  unless the level correction decides otherwise (*Open decisions*, bridge).
- **Only real-time inputs in the operational chain** (decided 9/11/2026, review
  of #74). The pipeline is fed by real-time CIRRUS, so every step that CIRRUS
  goes through uses only data available in real time: the composite itself,
  and masks or statistics computed beforehand from past composites. Satellite
  products, gauges and national products serve only to validate, or to make
  ODYSSEY look like CIRRUS. Cleaning ODYSSEY aims to match CIRRUS, not to be
  cleaner than it.
- **Belgium is the pilot.** The harmonised archive is produced and released for
  Belgium + 350 km; the European extension comes later and needs pan-European
  references. Validation references: VMM and RADCLIM ([data.md](data.md),
  *Inventory of sources and licences*). Validation against private Belgian
  archives is run by their owners through the injectable `reader`.
- **Production runs on Leonardo Booster** (EuroHPC, CINECA) as Slurm batch
  jobs, without notebooks. Compute nodes have no internet access and a job lasts
  at most 24 hours, so long runs save partial results and resume
  ([usage.md](usage.md), *Running on Leonardo Booster*).
- **All inputs and outputs in Zarr** (crops, archive, training stores), with
  chunks, compression, data type and sharding chosen for GPU data loading and
  parallel reads, and to keep the size down.
- The harmonised archive and the code are released openly.

## Team and timeline

- **Federico Conticello** (HydroScan): code and method; writes the tickets and
  the emails to data providers.
- **Marìca Rondinone** (PhD student, University of Basilicata): notebooks and
  exploration; full time on the project from 3/11/2026 to 28/2/2027, renewable
  by 3 months if needed.
- **Vito Telesca** (University of Basilicata): review at the gates and periodic
  reviews, as available.

The **intensive phase** runs from 3/11/2026 to 28/2/2027. The Leonardo call
(4500 node-hours on nodes with 4 GPUs, 12 months from 16/11/2026) was not won
(known on 27/11/2026), so the work runs on a workstation with one RTX 4090.
The University of Basilicata applies for an ISCRA C allocation on Leonardo
Booster (P1).

| gate | date | condition | review |
|---|---|---|---|
| G1 | 6/12/2026 (held on 3/12/2026, passed) | method frozen: cleaning, level-correction bridge, time shift | Vito |
| G2 | 20/12/2026 | archive v1 and training stores ready | Vito |
| G3 | 28/2/2027 | archive tested with IRENE (phase 1), technical report | Vito |
| G4 | 15/11/2027 (indicative) | final archive and results: archive v1.1 and code released, research questions answered, costs extrapolated to Europe | — |

Tickets below carry an id, an owner (F Federico, M Marìca, F+M both, M→F
explored by Marìca and coded by Federico) and the planned dates; dates after
February are indicative. Each id links to its GitHub issue, which holds the
goal, scope, data and compute, how to verify and the acceptance criteria; a
ticket is ticked here when its issue is closed. Each phase of WP3 starts only if the compute budget
left allows it.

## Work packages and status

### Setup

- [x] [**S0**](https://github.com/fedro86/DECADE/issues/9) Reproduce the
  existing pipeline on Marìca's Windows machine (M, 3–15/11).
- [ ] [**S6**](https://github.com/fedro86/DECADE/issues/10) Set up SSH access to
  the Windows workstation (F, 3–22/11).
- [x] [**S4**](https://github.com/fedro86/DECADE/issues/11) Ask VMM about
  licence, access token, gauge adjustment and start date (F, 3–15/11).
- [x] [**S5**](https://github.com/fedro86/DECADE/issues/12) Check the period of
  the RADCLIM copy and read it on the OPERA grid (M, 3–22/11).
- [x] [**S7**](https://github.com/fedro86/DECADE/issues/13) Get pan-European
  bridge data over the Belgian domain: ERA5-Land, and the CERRA-Land download
  started newest year first; EURADCLIM 3.0 ends in 2023 and is not used
  (F, 3–22/11; decided 10/11/2026, dropped 13/11/2026).
- [x] [**S8**](https://github.com/fedro86/DECADE/issues/81) Complete the
  CERRA-Land download over the Belgian domain (F, 11/11–6/12; split from S7
  on 11/11/2026).
- [x] [**S9**](https://github.com/fedro86/DECADE/issues/83) Convert ERA5-Land
  to one Zarr store of hourly amounts (F, 12–13/11).
- [x] [**S10**](https://github.com/fedro86/DECADE/issues/93) Convert
  CERRA-Land to one Zarr store of daily amounts (F, 12–13/11).
- [ ] [**S1**](https://github.com/fedro86/DECADE/issues/14) Build the Python
  environment on the CINECA modules (F, if ISCRA C is granted).
- [ ] [**S2**](https://github.com/fedro86/DECADE/issues/15) Copy the inputs to
  Leonardo via the data movers (F, if ISCRA C is granted).
- [ ] [**S3**](https://github.com/fedro86/DECADE/issues/16) Write chained,
  resumable Slurm job scripts (F, if ISCRA C is granted).
- [ ] [**P1**](https://github.com/fedro86/DECADE/issues/17) Write the ISCRA C
  application on Leonardo Booster, a project of the University of Basilicata
  only (M with Vito, deadline 15/1/2027; decided 15/12/2026, after a planned
  request by HydroScan to the EuroHPC AI Factory Playground was dropped).

### WP1 – Harmonisation of ODYSSEY

- [x] Reading of ODYSSEY (ODIM 2.0) and CIRRUS (ODIM 2.4), crops aligned to
  2 km, Belgium mask, download from the public bucket.
- [x] LK optical-flow interpolation to 1 km / 5 min with mass conservation
  (CPU, OpenCV).
- [x] Validation against CIRRUS on the only overlap, 1–5/7/2024
  ([method.md](method.md), *Results*).
- [x] Synthetic end-to-end test, run by CI.
- [x] Crops of Belgium + 350 km: ODYSSEY 2012–2024 and CIRRUS 2024–2026
  ([data.md](data.md), *Derived datasets*).
- [x] [**H1**](https://github.com/fedro86/DECADE/issues/18) Measure
  interpolation error on degraded CIRRUS (M, 16–29/11).
- [x] [**H2**](https://github.com/fedro86/DECADE/issues/19) Clean outliers and
  radar artefacts from ODYSSEY (M→F, 16–29/11).
- [x] [**H3**](https://github.com/fedro86/DECADE/issues/20) Harmonise the
  ODYSSEY level with CIRRUS through a bridge, period by period; absorbs H3b
  and H4 (M→F, 16/11–18/12, method frozen at G1). Decided on 17/11/2026:
  one offset per period on the wet-hour intensity, bridged by ERA5-Land
  ([method.md](method.md), *Level on the intensity*); continuity, jumps with
  no date and the whole crop checked on 19/11/2026 ([method.md](method.md),
  *Continuity and jumps on the intensity* and *Whole crop*), in #96. How it
  is applied was decided on 30/11/2026 and confirmed by Vito at G1 on
  3/12/2026 (*Decisions taken*). The residual beyond U is tested in H10
  ([#108](https://github.com/fedro86/DECADE/issues/108)).
- [x] [**H6**](https://github.com/fedro86/DECADE/issues/21) Decide the time
  shift used in production (F+M, 30/11–6/12). Shift 0, decided on 27/11/2026
  in #99 and confirmed by Vito at G1 (*Decisions taken*).
- [x] [**H9**](https://github.com/fedro86/DECADE/issues/103) Test the
  boundaries of the ODYSSEY periods with a change-point procedure (M→F,
  7–18/12). Run on 15–16/12/2026, again on 21/12/2026 after the review:
  SNHT with the stepwise search of Wang (2008) per radar, the coincidence of
  the break dates across radars (p = 0.001 for the clustering of all dates,
  not per boundary), and the dates merged into boundaries (Menne and Williams
  2009, extended by us to different radars).
  A/B is 12/2015, as documented; B/C is in 2019, not at 8/2018 (8/2019 or
  3/2019 depending on the ring: German radars 8/2019, French 3/2019), so
  the periods of H3 are reopened in a *Problem* issue ([#120](https://github.com/fedro86/DECADE/issues/120))
  ([method.md](method.md), *Period boundaries*).
- [ ] [**H5**](https://github.com/fedro86/DECADE/issues/22) Validate archive v1
  over Belgium against VMM and RADCLIM (M, 7–24/1).
- [ ] [**H8**](https://github.com/fedro86/DECADE/issues/24) Produce archive v1.1
  with the validation corrections (F, 4–5/2027).
- [ ] [**H7**](https://github.com/fedro86/DECADE/issues/25) Port the
  interpolation to GPU with PyTorch (F, 5–7/2027).

### WP2 – Archive and training data in IRENE format

- [x] Window sampler on ODYSSEY at 2 km (`sample`).
- [x] Zarr store of interpolated windows in IRENE format (`windows`).
- [ ] [**D7**](https://github.com/fedro86/DECADE/issues/26) Move all inputs and
  outputs to Zarr (F, 16–29/11).
- [x] [**D3**](https://github.com/fedro86/DECADE/issues/27) Choose the Belgian
  convective test events (M, 3/11–9/12, before D4; chosen by F on 4/12/2026,
  agreed by Vito on 15/12/2026).
- [ ] [**D1**](https://github.com/fedro86/DECADE/issues/28) Produce the archive
  by time, with resume (F, 30/11–13/12).
- [x] [**D2**](https://github.com/fedro86/DECADE/issues/29) Set the window
  budget (M, 30/11–11/12; IRENE's parameters for phase 1, F on 10/12/2026).
- [x] [**D4**](https://github.com/fedro86/DECADE/issues/30) Build the CIRRUS
  store with train, validation and test splits (F, 4–11/12; built 7/12/2026,
  cubes and splits 10/12/2026).
- [ ] [**D6**](https://github.com/fedro86/DECADE/issues/31) Produce harmonised
  archive v1 and store C (F, 7–20/12).
- [ ] [**D5**](https://github.com/fedro86/DECADE/issues/32) Build the store
  for configuration B: cleaned ODYSSEY interpolated to 1 km / 5 min, without
  the level correction (F, 21/12–10/1).
- [ ] [**R1**](https://github.com/fedro86/DECADE/issues/33) Release archive v1
  for Belgium (F, 1–21/2).

### WP3 – IRENE training (configurations A, B, C)

IRENE architecture trained from scratch, evaluated on the same held-out Belgian
convective events from the current products:

| configuration | pre-training | fine-tuning | measures |
|---|---|---|---|
| A | none | current OPERA (from 7/2024) | baseline, about two years of data |
| B | ODYSSEY 2012–2024 cleaned (H2) and interpolated to 1 km / 5 min (H1), without the level correction | current OPERA | value of the legacy data |
| C | as B, plus the level correction (H3) | current OPERA | value of the level correction |

A is the baseline: IRENE trained on the current product only. A vs B is the
value of the unlocked archive; B vs C isolates the level correction, since the
two differ in that step only. Cleaning and interpolation are in both B and C,
so their value on their own is not measured.

**Learning curve on the years of pre-training (extension of C).** Variants of C
pre-trained on the last k years of harmonised ODYSSEY (years added backwards
from 2024), each with the same fine-tuning and the same total number of
training steps, so that the curve measures data diversity, not compute. A is
the point k = 0 and C the point k = 12. A non-stationarity control compares two
variants with the same number of years, old (2013–2014) against recent
(2022–2023). Each variant is scored before fine-tuning (distance between the
ODYSSEY and CIRRUS domains) and after (the number that decides). It shows how
many years are worth harmonising, which sets the cost of the European
extension (WP5).

The work runs in phases; each phase starts only if the compute budget left
allows it. Planning estimate: 10% of the 4500 node-hours in reserve, the rest
over 24 runs, about 169 node-hours per run (about 7 days on one node, so a
chain of about 7 jobs of 24 hours), to be replaced by the cost measured in T3.

| phase | trainings | seeds | runs | estimate |
|---|---|---|---|---|
| 1 | A, B, C | 3 | 9 | about 1520 node-hours; on 2 nodes, 5 rounds of a week from 21/12, B last |
| 2 | C with k = 2 and k = 4, old/recent control | 1 | 3 | about 505 node-hours |
| 3 | C with k = 1, 2, 4, 8, old/recent control | 3 | 15 (12 more than phase 2) | about 2025 node-hours, Leonardo only |

On the RTX 4090 alone (T9, measured on fake windows with the batch already
loaded, so a lower bound): IRENE's default setting (CRPS on 2 members, batch
16, fp32) takes 0.32 s per step, 8.8 h per 10⁵ steps; the paper's (afCRPS on
10 members, effective batch 16 by accumulating 4 batches of 4, since 10
members do not fit at batch 8) takes 3.3 s per step, 92 h per 10⁵ steps.
Between 21/12/2026 and 31/1/2027 (1,008 GPU hours) phase 1 fits, per run:

| setting | 3 runs (1 seed) | 9 runs (3 seeds) |
|---|---|---|
| CRPS, 2 members, batch 16 | up to about 3.8 × 10⁶ steps | up to about 1.3 × 10⁶ steps |
| afCRPS, 10 members, effective batch 16 | up to about 3.7 × 10⁵ steps | up to about 1.2 × 10⁵ steps |
| afCRPS, 10 members, effective batch 32 | up to about 1.8 × 10⁵ steps | up to about 6 × 10⁴ steps |

The steps to convergence are not known (T3); the paper gives only the warm-up
of its GAN discriminator, 4 × 10⁵ steps at batch 16 (Camilletti et al. 2026,
section 4.2): with the paper's setting the 4090 reaches it in about 15 days
per run, so for two runs by the end of January, not for the three of phase 1.
Validation, the data loader and checkpoints add to these times; the share of a
node stays to T3.

- [x] [**T0**](https://github.com/fedro86/DECADE/issues/34) Run IRENE on the
  4090 with fake data (M, 3–22/11).
- [x] [**T8**](https://github.com/fedro86/DECADE/issues/86) Measure IRENE
  inference memory and time on the whole domain (M, 13–20/11).
- [x] [**T9**](https://github.com/fedro86/DECADE/issues/90) Measure IRENE
  training cost on the 4090 as the fallback plan (M, 13–20/11).
- [x] [**T2**](https://github.com/fedro86/DECADE/issues/35) Decide the loss and
  the time step of configuration B (F+M, 23/11–6/12). Decided on 30/11/2026,
  revised on 3/12/2026 and confirmed by Vito at G1 (*Decisions taken*).
- [ ] [**T7**](https://github.com/fedro86/DECADE/issues/36) Train on 4 GPUs with
  data parallelism (F, 23/11–13/12).
- [x] [**T1**](https://github.com/fedro86/DECADE/issues/37) Write the IRENE data
  loader, with checkpoint and resume (F, 4–11/12; store A, run A trained on it
  11–14/12/2026; stores B and C are read once D5 and D6 write the layout of
  D4).
- [ ] [**T3**](https://github.com/fedro86/DECADE/issues/38) Run a small training
  and measure the cost (F, 14–20/12).
- [ ] [**T4**](https://github.com/fedro86/DECADE/issues/39) Train phase 1:
  configurations A, B and C (F, 11/12–31/1; A first, on the 4090, since it
  needs only the CIRRUS store).
- [ ] [**T10**](https://github.com/fedro86/DECADE/issues/121) Train run A
  plus ODYSSEY convective storms and compare it with run A (M, 21/12–11/1).
- [ ] [**T5**](https://github.com/fedro86/DECADE/issues/40) Train phase 2:
  configuration C with 2 and 4 years (F, 3–4/2027).
- [ ] [**T6**](https://github.com/fedro86/DECADE/issues/41) Train phase 3: the
  full learning curve (F, 5–8/2027).

### WP4 – Verification

- [ ] [**V5**](https://github.com/fedro86/DECADE/issues/42) Agree basins and
  thresholds for research question 3 with Vito (F+M, 14–20/12).
- [ ] [**V1**](https://github.com/fedro86/DECADE/issues/43) Produce the STEPS
  and Lucas-Kanade reference nowcasts (F+M, 14/12–31/1; a first comparison
  with A on 14/12).
- [ ] [**V2**](https://github.com/fedro86/DECADE/issues/44) Compute verification
  scores with pysteps (F+M, 7–31/1).
- [ ] [**V3**](https://github.com/fedro86/DECADE/issues/45) Analyse
  configurations A, B and C (M, 1–21/2).
- [ ] [**V4**](https://github.com/fedro86/DECADE/issues/46) Verify all trained
  models (F, 5–9/2027).

### WP5 – Costs, release and publications

- [ ] [**C5**](https://github.com/fedro86/DECADE/issues/47) Submit the EGU 2027
  abstract (F+M, 7–12/1).
- [ ] [**R2**](https://github.com/fedro86/DECADE/issues/48) Write the technical
  report of the intensive phase (F+M, 8–28/2).
- [ ] [**C6**](https://github.com/fedro86/DECADE/issues/49) Write the data paper
  on the Belgian archive (F+M, 3–5/2027).
- [ ] [**C4**](https://github.com/fedro86/DECADE/issues/50) Write the paper on
  the results (F, 6–10/2027).
- [ ] [**C1**](https://github.com/fedro86/DECADE/issues/51) Measure costs and
  extrapolate them to Europe (F, 8–9/2027).
- [ ] [**C2**](https://github.com/fedro86/DECADE/issues/52) Write the EuroHPC
  Regular Access proposal (F, 9–10/2027).
- [ ] [**C3**](https://github.com/fedro86/DECADE/issues/53) Release archive v1.1
  and the code (F, by 15/11/2027).

## Decisions taken

- **Variable:** DBZH (maximum reflectivity) for both ODYSSEY and CIRRUS,
  converted to R with Marshall-Palmer.
- **Interpolated frames are flagged** with `alpha` (0 = real ODYSSEY frame).
- **CIRRUS is filtered only at its fixed points of regular clutter** (Federico,
  with Vito, 4/12/2026; #105, #106). The static mask of H2 computed on CIRRUS
  of July–December 2024, 1,453 pixels at 1 km, 1,228 of them near the Dutch
  radars (`configs/cirrus_static_mask.npz`, `scripts/cirrus_static_mask.py`),
  filled as in EURADCLIM; nothing else of CIRRUS is cleaned. On the overlap
  days the Dutch excess of CIRRUS over ODYSSEY sits at these points, which
  stay fixed in every month ([method.md](method.md), *CIRRUS: the fixed points
  of regular clutter*). The same mask is applied to every CIRRUS frame that
  DECADE uses: target D of the level correction, store A, and the input of
  IRENE in operation. The Dutch offsets are estimated again against the
  filtered CIRRUS in H10 ([#108](https://github.com/fedro86/DECADE/issues/108)).
- **Windows are chosen on ODYSSEY at 2 km** and cut from the harmonised archive.
- **Output labels stay on ODYSSEY times** (shift 0), so that real frames remain
  real (3/11/2026; confirmed in H6 on 27/11/2026 and by Vito at G1 on
  3/12/2026). The ODYSSEY content lies
  between the CIRRUS labels T and T+5, nearer T, as the declared windows give;
  the shift changes the scores against CIRRUS by less than 1%, and relabelling
  to T+5 would not reduce the offset ([method.md](method.md), *Choice of the
  time shift (H6)*).
- **WP3 runs in phases** (A/B/C, then a reduced learning curve, then the full
  one), as far as the compute budget allows (decided 3/11/2026).
- **Configurations and loss of phase 1 (T2)** (Federico, 30/11/2026, revised
  on 3/12/2026; confirmed by Vito at G1, 3/12/2026):
  - **Configurations:** A is CIRRUS only, the baseline. B is ODYSSEY cleaned
    and interpolated to 1 km / 5 min, without the level correction. C is B
    plus the level correction. Each comparison changes one step: A vs B adds
    the archive, B vs C the level. The plan of 30/11 had B as raw ODYSSEY
    linearly interpolated to 5 min, so that B vs C measured the whole
    harmonisation at once; it was revised so that B vs C isolates the level.
  - **Loss:** pre-training of B and C computes the loss on every frame, real
    (`alpha = 0`) and interpolated. C is meant to test the interpolated 5 min
    sequences; with the loss on real frames only, IRENE would train on 4 of
    its 12 lead times. Interpolated frames are less reliable: their RMSE is
    1.9–2.2 times that of real frames with `lk` on degraded CIRRUS, five
    months of 2025 ([method.md](method.md),
    *Interpolation error on degraded CIRRUS (H1)*). Fine-tuning is on CIRRUS,
    whose frames are all real. A variant with the loss on real frames only
    would be a further run, outside phase 1.
  - **Time step of B:** 5 min, as C. Turned down: 15 min steps in
    pre-training and 5 min in fine-tuning, which change the step the model
    learns between the two phases; and each frame repeated three times, which
    gives sequences that stand still and then jump.
- **IRENE's code is used as published, not forked** (Federico, 7/12/2026,
  T1, [#112](https://github.com/fedro86/DECADE/pull/112)): a clone of
  [IT4LIA-FBK-Seminar](https://github.com/DSIP-FBK/IT4LIA-FBK-Seminar) at
  commit `676ffe7`, next to `DECADE`, unchanged; DECADE's loader and training
  script reach it through `PYTHONPATH` ([usage.md](usage.md), *Training IRENE
  on a DECADE store (T1)*). The workstation's clone has no local change
  (Marìca, 7/12/2026). A fork is needed only if IRENE's code has to change.
- **No ECA&D in DECADE.** The correction is anchored to CIRRUS through a
  bridge and the Belgian validation to VMM and RADCLIM; so the non-commercial
  ECA&D terms do not touch the release (decided 3/11/2026). ECA&D returns only
  with the parked rain archive.
- **The whole archive is harmonised and released for Belgium + 350 km**, not
  only the training windows; Europe follows when the method is fast enough (H7)
  and pan-European references exist (decided 3/11/2026).
- **Zarr for every input and output** (decided 3/11/2026).
- **ODYSSEY is cleaned per period** (review of #74, 10/11/2026). Two changes of
  OPERA's processing split the archive: December 2015 and August 2018
  ([method.md](method.md), *Radars over time*). Masks and catalogues are
  computed per period, and each static-mask pixel follows its radar in
  `how/nodes`.
- **Static mask of the first version** (review of #74, 10/11/2026): ≥ 55 dBZ in
  at least 1% of the valid times, or > 70 dBZ in at least 0.1%. The thresholds
  are set on our data. Masked pixels are filled as in EURADCLIM. `histo_cut` on
  annual sums is ruled out. For CIRRUS the mask comes from past CIRRUS
  composites ([method.md](method.md), *Choice*).
- **Gabella stays in the first version** (review of #74, 10/11/2026), but every
  before/after is reported with and without it. The final choice is made
  against a reference (RADCLIM or VMM, H5).
- **No quality fields (`QIND`) in the cleaning** (review of #74, 10/11/2026):
  CIRRUS has no equivalent, so a `QIND` mask could not run in the
  operational chain. The crops stay without quality bands.

- **H3 checks the homogeneity of its bridge first** (11/11/2026). The bridge
  separates the product change from wetter or drier years only if it has no
  break of its own, and ERA5-Land precipitation can change with the
  observations ERA5 assimilates. H3 checks it in the literature, against VMM
  and against CERRA-Land over 2013–2025. A change over time counts as climate
  only with a published source.
- **H3 corrects the level period by period, and only the level** (13/11/2026).
  ODYSSEY changes level at 12/2015 and 8/2018 ([method.md](method.md), *Radars
  over time*), so an offset fitted on one period does not hold for the others.
  H3 absorbs H3b (CERRA-Land, the only independent check of ERA5-Land before
  2022) and H4 (jumps inside 2012–2024). The bridge is a transfer standard:
  each period gets one offset against CIRRUS, applied to the pixels as a shift
  in dBZ, so the radar keeps its own structure. EURADCLIM is not used: it is
  built on the OPERA composites. G1 freezes the procedure; offsets not ready
  for archive v1 enter v1.1 (H8).
- **Volume or intensity, and the target (H3)** (17/11/2026, #96).
  - **Target:** the level offsets for G1 and archive v1 (G2) use D, CIRRUS
    7/2024–17/11/2025.
  - **Offsets:** they are on the intensity, applied as a shift in dBZ: A ×1.34, B ×1.06, C ×1.01
    (95% over Belgium ±0.8–0.9 dB, over Europe ±0.8–1.2 dB; [method.md](method.md), *Level on the
    intensity*).
  - **Frequency gap:** not corrected, documented as a difference of quality control. The
    extra echoes of CIRRUS against C sit in hours that ERA5-Land and the RMI
    stations call dry ([method.md](method.md), *Level on the intensity* and
    *Are the extra echoes of CIRRUS rain?*).
  - **Period E:** CIRRUS from 18/11/2025 (CIRRUS 1.5.0) is assessed again in
    May 2027, with data complete to 30/4/2027. H3 then runs with E as the
    target, and the target of v1.1 is chosen at that point (H8,
    [#24](https://github.com/fedro86/DECADE/issues/24)).
  - **The H2 rule** is to match CIRRUS and not to clean it. Confirmed by Vito
    at G1 (3/12/2026).
- **The bridge term of U over Europe (H3)** (27/11/2026, #96): kept, u = g/√3
  around ERA5-Land. The RMI check covers Belgium only, and the drift of
  CERRA-Land depends on its local gauge input, so outside Belgium it is not
  known which bridge drifts. Without the term, U would be about the interval
  over Belgium, and more countries would fall beyond it ([method.md](method.md),
  *Uncertainty budget of the level correction*).
- **Level correction of archive v1 (H3)** (Federico, 30/11/2026; confirmed by
  Vito at G1, 3/12/2026). Numbers in [method.md](method.md), *Level on the intensity*,
  *Continuity and jumps on the intensity* and *Whole crop*.
  - **Bridge:** ERA5-Land, pan-European. National data (RMI stations, VMM)
    are used only as checks.
  - **A keeps one offset:** it is not split at 12/2014. The break there is not
    significant (SNHT p 0.09), the second piece would have one year, and the
    cause (Jabbeke entering the composite) is not shown. It is a known limit,
    looked at again in H5 or H8.
  - **k is kept, not calibrated on the pixels.** The shift raises the volume
    by k, and part of it goes into the frequency: after the correction A is at
    about the frequency of D (+0.008) and 0.042 below it in intensity, inside
    U over Belgium (0.056). Matching the intensity would need a shift of about
    +0.19 (×1.55, a linear estimate, not measured), beyond the interval of k,
    with the frequency of A then above D. On the whole crop the residual
    exceeds U for the Netherlands in A and C and for Switzerland in A
    ([method.md](method.md), *Applying the correction (archive v1)*): agreed
    at G1 to test it with and without a further correction before archive v1
    (H10, [#108](https://github.com/fedro86/DECADE/issues/108)).
  - **Offsets per country of the nearest radar**, recomputed each month as in
    `scripts/crop_offsets.py`, on the ERA5-Land land cells of that country.
    Belgium takes the offsets recomputed on its 186 cells on 7/12/2026
    against target D with the fixed clutter of CIRRUS filled (A ×1.28,
    B ×1.00, C ×0.96; `opera_ds.correct.V2`, which replaces those of
    17/11/2026, `V1`, kept for traceability; H10, #108), and the table of the
    countries is computed against the same target
    (`configs/level_offsets_by_country_cirrusmask.csv`, `ARCHIVE_V1_COUNTRY_TABLE`;
    to be reported to Vito at G2). The Netherlands follow the same rule. A country below a minimum number of
    cells takes the offset of the whole crop; the minimum is our choice, set
    to 30 on 1/12/2026 in #100, so Denmark and Switzerland keep their own
    offsets ([method.md](method.md), *Applying the correction (archive v1)*).
    Reasons: the level
    of each country comes from its own processing, and the members' switch to
    sending their own processed data from 3/2017 was gradual ([Saltikoff et al. 2019](sources/2019%20-%20Saltikoff%20-%20OPERA%20the%20Radar%20Project.md),
    section 4), inside B; the rule scales to Europe; one offset would leave the
    United Kingdom beyond U in B and the Netherlands beyond U in every period.
  - **Switzerland in A without a further correction** (Federico, 15/12/2026,
    on #113; to be reported to Vito at G2 with the Belgian `V2`). The offsets
    are applied as estimated, as confirmed at G1, while ×1.381 would be a
    factor of ours tuned to close the residual; the jump at the border with
    France and Germany would grow from ×1.5–1.6 to ×2.0–2.2; and the residual
    concerns Switzerland in A only (180 cells, 3 calendar months), far from
    Belgium. The residual of +0.096 beyond U is a known limit of archive v1
    ([method.md](method.md), *Target D with the fixed clutter of CIRRUS
    filled (H10)*). `--boost` stays in `scripts/h3_correct_closure.py` as a
    tool.
  - **The sea** takes the offset of the country of the nearest radar,
    labelled as extrapolated in the store metadata.
  - **CIRRUS in archive v1 goes past 17/11/2025.** E is kept as a separate
    period, labelled in the store metadata, and its frames are not corrected
    (real-time rule). Training uses D by default; fine-tuning or tests can
    include E without rebuilding the store.
- **Compute is rationed until a new allocation** (Federico, 10/12/2026). Until
  new HPC compute is granted, WP3 runs only on the RTX 4090 of the
  workstation, in fixed windows of days, with one seed. A run keeps the
  paper's setting and is resumed in the next window, so it grows across
  windows instead of being cut down. Configuration A runs first; B and C,
  more seeds and phases 2 and 3 wait for the new compute, unless the windows
  of the 4090 allow them.
- **Training setting of phase 1 (T4)** (Federico, 10/12/2026): the paper's
  (Camilletti et al. 2026, section 4.4 and Table 2): afCRPS with α = 0.95 on
  K = 10 members, temporal penalty 0.01, Adam with learning rate 10⁻⁴, batch
  32, validation once per epoch on 10 members, stop when the validation loss
  stops improving, best checkpoint kept.
  - **On the 4090** the batch of 32 is 8 accumulated batches of 4, since 10
    members at batch 8 do not fit in 24 GiB: 6.6 s per step, about 13,000
    steps a day, about 3.6·10⁴ over a weekend
    ([method.md](method.md), *Training cost on the 4090 (T9)*). Validation on
    every tenth cube of the validation split, at batch 8: at batch 16 it ran
    out of memory on top of the training state (Marìca's check on the
    workstation, 11/12/2026, #112: 7.2 s per step, 17.9 GB at most, 2 min 15 s
    per validation).
  - **Turned down:** K = 2 (the code's default, about 10 times faster per
    step) and K = 5. K matters only in training (the trained model draws
    any number of members), but the paper gives no other value, and A, B and
    C must share it.
  - **Length:** the paper gives no number of steps; its GAN variant switches
    on the discriminator after 4·10⁵ steps (section 4.2), about a month of the
    4090.
  - **First run:** A from 11/12/2026 to the morning of 14/12/2026 (33,515
    steps; about 9 h lost to a restart by Windows Update), then a first
    comparison of its chosen model with STEPS on the D3 events (V1, #116).
    Cost in [usage.md](usage.md), *Measured costs*.
  - **Turned down: a learning-rate cooldown** (Federico, 11/12/2026, #112):
    lowering the rate to zero over the last 10–20% of the steps matches a
    schedule planned for the whole budget (Hägele et al. 2024), but A is the
    reference run in the paper's setting and goes on at the same constant rate
    in later windows, and the gain was measured on language models, not on
    IRENE. It may come back as an experiment measured against the constant
    rate on validation, when there is compute to spare.
  - **Kept: averages of the latest checkpoints and the choice on validation**
    (Federico, 11/12/2026, #112): the mean of the weights of the latest k
    checkpoints of a run at a constant rate (Kaddour 2022, k ≤ 16; Izmailov et
    al. 2018) costs no training. Before V1, checkpoints of the run, the last,
    the best and a few averages are validated on the same fixed subset, and
    the one with the lowest validation loss goes to V1; the D3 events are not
    used for the choice.
- **Run A plus ODYSSEY convective storms (T10)** (Federico, 16/12/2026,
  #121). A cheap test of what B and C ask, on the events that matter most:
  the 22 convective storms over Belgium of 2013–2023 in
  `configs/odyssey_storms.csv` (chosen by Federico on EURADCLIM v4 with the
  CatRaRE W3 thresholds; kind `short` for a burst, `long` for persistent
  convective rain; times are hour labels in UTC, the first hour ending at
  `start_utc`) are taken from archive v1 with the level correction and added
  to the training split of A. The run starts from scratch with A's seed and
  hyperparameters and the same number of steps, keeps A's validation split,
  and is compared with A on the D3 events. Convective storms of July
  2024–2025 are already in A's period, and those of 2026 are D3 test events,
  so neither is in the list.
- **Test set: a held-out block, 1/5–30/9/2026, with ten Belgian convective
  events inside it** (D3, Federico on 4/12/2026, agreed by Vito on
  15/12/2026). The block is in period E, so it costs no training data and tests
  on the product IRENE receives in operation; the level change from D to E is
  part of every score. Criteria and list in [method.md](method.md), *Choice of
  the test events*; files `configs/test_block.csv` and
  `configs/test_events.csv`.

## Open decisions

- **Pre-train and fine-tune, or train once (T2, 3/12/2026):** one run on
  ODYSSEY and CIRRUS together instead of pre-training on ODYSSEY and
  fine-tuning on CIRRUS. A further run, only if the compute budget allows
  after phase 1. In a joint run ODYSSEY (about 11 years) outweighs CIRRUS
  (16 months of D) unless CIRRUS is oversampled.
- **Basins and thresholds (V5).**
- **Rain archive at 2 km / 15 min** (ODYSSEY `RATE`/`ACRR` plus NIMBUS, outlier
  cleaning, homogenisation of the two periods anchored to ECA&D gauges). Planned
  before DECADE, not in the proposal: parked unless decided otherwise.

## Open questions (external)

- **ISCRA C on Leonardo Booster (P1):** granted or not; result expected at the
  end of January 2027.
- How much does IRENE degrade with fewer years of data? Asked to the authors,
  answer unknown.
- Are there parallel ODYSSEY/NIMBUS or ODYSSEY/CIRRUS data beyond the 4 days in
  the public archive? To ask support.opera@eumetnet.eu.
- Which radars does CIRRUS extrapolate with LK (`how/comment`)? Presumably
  Spain, not verified.

## References

- IRENE: Camilletti et al., 2026, arXiv 2609.17175; model on HuggingFace
  `it4lia/irene`; code ConvGRU-Ensemble (FBK, IT4LIA AI Factory).
- Pulkkinen et al., EGU 2026: convolutional nowcasting on OPERA at
  2 km / 15 min.
