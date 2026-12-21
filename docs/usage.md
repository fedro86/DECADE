# Usage

How to run the command-line tools, what they write, and how much they cost.
These are the entry points for batch jobs on HPC. Installation is in the
[README](../README.md); why the tools work the way they do is in
[method.md](method.md).

Every script prints its full options with `--help`.

The examples are written for bash (Linux, macOS, Git Bash). In Windows
PowerShell, end continued lines with a backtick `` ` `` instead of `\`, or
write the command on one line.

## Download

```bash
# whole files from the public ORD bucket
uv run python scripts/fetch_ord_archive.py --product DBZH_QIND \
  --start 2024-07-01 --end 2024-07-06 --out data/odyssey
uv run python scripts/fetch_ord_archive.py --product DBZH \
  --start 2024-07-01 --end 2024-07-06 --out data/cirrus

# only Belgium + 350 km: reads the GeoTIFFs in pieces, or downloads and crops
# the whole HDF5 where there is no GeoTIFF (about 3 h for 12 years of ODYSSEY)
uv run python scripts/fetch_cog_crop.py --product DBZH_QIND \
  --ref "data/odyssey/OPERA@20240702T1200@0@DBZH_QIND.h5" \
  --bbox 2.5 49.45 6.45 51.55 --buffer-km 350 \
  --start 2012-09-01 --end 2024-07-06 --out data/odyssey_bel --threads 32

# pan-European bridge data from the Copernicus Climate Data Store, one file per
# month over Belgium + 350 km (token COPERNICUS_CDS_API_KEY in .env; accept the
# dataset licence on the CDS website first); a rerun skips the months on disk,
# except ERA5-Land months with preliminary hours, and waits for a request
# already queued instead of sending it again
uv run python scripts/fetch_cds.py --dataset era5-land --start 2012-01 --end 2026-10 --out data/era5land_bel
uv run python scripts/fetch_cds.py --dataset cerra-land --start 2012-01 --end 2025-12 --out data/cerraland_bel
# EURADCLIM v4, the 24 h amounts ending at 06 UTC, one request per month, each
# day cut to the crop without lat/lon and checked against the download
uv run python scripts/fetch_cds.py --dataset euradclim --start 2013-01 --end 2025-12 --out data/euradclim_bel

# ERA5-Land as one Zarr store of hourly amounts in mm, CERRA-Land as one store
# of daily amounts in mm; each written anew each time
uv run python scripts/bridge_to_zarr.py --dataset era5-land --src data/era5land_bel --out data/era5land_bel.zarr
uv run python scripts/bridge_to_zarr.py --dataset cerra-land --src data/cerraland_bel --out data/cerraland_bel.zarr

# Belgium mask on the full CIRRUS 1 km grid (Natural Earth 1:10m)
uv run python scripts/make_region_mask.py --ref "data/cirrus/OPERA@20240702T1205@0@DBZH.h5" \
  --country BEL --out data/mask_BEL_1km.npy
```

`fetch_ord_archive.py --dry-run` prints the number of files and the size
without downloading. Cropped files keep the crop offset in `where`, so they are
read like whole files.

## Validation against CIRRUS

```bash
uv run python scripts/opera_ds_cli.py validate \
  --odyssey-glob "data/odyssey/*@DBZH_QIND.h5" --cirrus-glob "data/cirrus/*@DBZH.h5" \
  --time-regex "@(\d{8}T\d{4})@" --time-format "%Y%m%dT%H%M" \
  --start 2024-07-01 --end 2024-07-06 \
  --bbox 2.5 49.45 6.45 51.55 --buffer-km 200 --region-mask data/mask_BEL_1km.npy \
  --shifts 0 -2.5 -5 2.5 --methods nearest linear lk lk:dB \
  --pair-stride 1 --workers 12 --out results/val_2024-07_BEL
```

Run time for these 4 days on each machine: see *Measured costs*. Output folder:

| file | content |
|---|---|
| `summary.csv` | scores by method, shift and `alpha`: dBZ scores, categorical scores, FSS, small-scale energy, `r*` columns in R by scale (1, 2, 5, 10, 25 km) |
| `mass_internal.csv` | conservation against ODYSSEY itself: output volume against (1−a)·V(F0) + a·V(F1), 2 × 2 block means at `a = 0` |
| `accum_1h.csv` | hourly accumulations against CIRRUS on the available times, by scale (needs `--pair-stride 1`) |
| `per_time.csv` | scores for each time |
| `qq.json` | quantiles for the QQ plot |
| `grid_check.txt` | alignment of the two grids from the `where` metadata |
| `*.png` | `validation_overview.png`, `qq.png`, `time_shift.png` (which shift minimises the error) |

## Production of 1 km / 5 min frames

```bash
uv run python scripts/opera_ds_cli.py downscale \
  --odyssey-glob "data/odyssey/*@DBZH_QIND.h5" \
  --time-regex "@(\d{8}T\d{4})@" --time-format "%Y%m%dT%H%M" \
  --start 2024-07-01 --end 2024-07-02 \
  --bbox 2.5 49.45 6.45 51.55 --buffer-km 200 --workers 8 --out results/ds
```

Output: ODIM HDF5 2.4, DBZH uint16 (gain 0.01, offset −50), gzip. `alpha`,
`interpolated`, `time_shift_min`, `source_t0` and `method` are in
`dataset1/how`. `--time-shift -2.5` gives CIRRUS-convention labels (see
[method.md](method.md), *Output labels*).

## Training windows

### CIRRUS store for configuration A (D4)

`scripts/cirrus_store.py` builds the store that IRENE reads for configuration
A ([method.md](method.md), *Training store (D4)*): the archive of CIRRUS DBZH
as one Zarr, one byte per pixel and one shard per day, then the cubes, then the
splits. Each step can be run again: `build` skips the days already written.

```bash
uv run python scripts/cirrus_store.py build --out STORE.zarr --start 2024-07-01 --end 2025-11-17 --processes 8
uv run python scripts/cirrus_store.py sample --store STORE.zarr --processes 8
uv run python scripts/cirrus_store.py split --store STORE.zarr --test-block configs/test_block.csv
```

- `build` reads `data/cirrus_bel/`, fills the fixed points of regular clutter
  (`configs/cirrus_static_mask.npz`; `--static-mask ""` for none) and writes
  `STORE.zarr` (arrays `DBZH`, `valid`, `time`). Period D (505 days) on the
  workstation: 1,224 s with 8 processes and another job running, 24.7 GB
  (about 49 MB per day), 140,074 of 145,440 frames (Marìca, 7/12/2026,
  [#111](https://github.com/fedro86/DECADE/pull/111)).
- `scripts/cirrus_static_mask.py` computes that mask again from CIRRUS of
  July–December 2024 (252 s on the workstation).
- `sample` writes `STORE_cubes.csv` (every accepted cube, with `q`,
  `rain_score` and `n_nan`) and `STORE_cubes.json` (parameters and counts);
  `--q-min`, `--m`, `--step-t`, `--step-px` and `--max-nan` take the values of
  D2 when set. Period D with IRENE's parameters on the workstation: 686,503
  cubes of 94.2 million valid candidates, mean rain score 0.288, 31 min with
  4 processes (Marìca, 10/12/2026,
  [#110](https://github.com/fedro86/DECADE/pull/110)).
- `split` writes `STORE_train.csv` and `STORE_val.csv` with the three columns
  `t, x, y` of IRENE's loader: `t` the frame index, `x` the row and `y` the
  column of the corner. Period D: 651,523 training cubes (5/7/2024 to
  29/10/2025) and 34,325 validation cubes (29/10 to 17/11/2025), 655 dropped
  at the gap (10/12/2026). The D3 block is outside D, so the run with
  `--test-block ""` gives the same splits as the default.
- In IRENE's loader, read `DBZH` instead of `RR` and replace
  `rainrate_to_normalized` with `opera_ds.archive.irene_lut()[codes]` (T1).

### Store A plus the ODYSSEY convective storms (T10)

`scripts/storm_store.py` makes the store of run A+S
([method.md](method.md), *Run A plus ODYSSEY convective storms (T10)*):
store A copied into a longer store, the storm frames of archive v1 from the
ODYSSEY crops, then the storm cubes and the splits. Each step can be run
again: days already written are skipped.

```bash
uv run python scripts/storm_store.py create --store-a data/stores/cirrus_d.zarr --out data/stores/cirrus_d_s.zarr
uv run python scripts/storm_store.py build --out data/stores/cirrus_d_s.zarr --processes 8
uv run python scripts/storm_store.py sample --store-a data/stores/cirrus_d.zarr --out data/stores/cirrus_d_s.zarr
uv run python scripts/storm_store.py split --store-a data/stores/cirrus_d.zarr --out data/stores/cirrus_d_s.zarr
```

- **Needs:** the ODYSSEY crops (`data/odyssey_bel/`) and the H2 files of
  `results/h2_artefacts/` (static masks, `nodes_odyssey.csv`,
  `db_rowcol_odyssey_crop.json`), as `h3_correct_closure.py`; no download.
- `build --days 2013-07-27` writes one day, for a trial: storm 1, 114
  frames, took 25 s on the workstation (21/12/2026).
- **Then train** with the settings of run A and its number of steps; the
  splits are `cirrus_d_s_train.csv` and `cirrus_d_s_val.csv`, read by
  default next to the store:

  ```bash
  PYTHONPATH=. <IRENE python> -u scripts/irene_train.py --store data/stores/cirrus_d_s.zarr --out runs/AS \
      --seed 0 --num-workers 8 --loss-class afcrps --ensemble-size 10 --batch-size 4 --accumulate 8 \
      --precision 32-true --lr 0.0001 --val-batch-size 8 --val-stride 10 --val-every 162880 --save-every 250 \
      --max-steps 33515 --max-time DD:HH:MM:SS
  ```

  Keep a hard link of every checkpoint in `runs/AS/archive`, as for run A.
  The training code is that of run A (no change in `irene_train.py`,
  `irene_torch.py`, `irene_data.py` or `archive.py` since 323913b).

### Training IRENE on a DECADE store (T1)

`scripts/irene_train.py` trains IRENE on a store built as above
([method.md](method.md), *Feeding IRENE (T1)*). It runs with the Python of the
IRENE environment of T0 (the clone of IT4LIA-FBK-Seminar at commit `676ffe7`,
next to `DECADE`), with `DECADE` on `PYTHONPATH`; that environment needs
`zarr` 3 or later to read the store. From `DECADE`, on Windows:

```bash
PYTHONPATH=. ../IT4LIA-FBK-Seminar/module2-irene-nowcasting/.venv/Scripts/python.exe scripts/irene_train.py \
  --store STORE.zarr --out runs/A --max-steps 400000 --max-time 00:23:30:00
```

- The splits are `STORE_train.csv` and `STORE_val.csv` (`--train-csv`,
  `--val-csv` to choose others).
- Run again, the same command resumes from `runs/A/checkpoints/last.ckpt`
  (`--resume none` starts anew).
- `--max-time DD:HH:MM:SS` counts from the start of each job, not from the
  start of the run and not to a time of day. When it is up, the job stops after
  the current optimiser step, writes `last.ckpt` and runs one more validation
  (Lightning validates at every stop), so leave a margin of one validation and
  a checkpoint before the job must end: about 10 min on the workstation for
  configuration A. The same applies when the job ends on `--max-steps`.
- IRENE's model settings are its own (`convgru_ensemble.train.experiment()`);
  `--batch-size`, `--ensemble-size`, `--loss-class`, `--precision`,
  `--accumulate` and `--lr` change them, as in T9.
- IRENE validates on 10 members whatever the members in training, so a
  validation batch needs more memory than a training batch with 2 members
  (13.8 GiB at batch 20 in T9, *Measured costs*): `--val-batch-size` sets it
  apart from `--batch-size`. `--val-stride N` validates on every N-th cube of
  the validation split, a fixed subset spread over the whole split.
- Checkpoints go to `runs/A/checkpoints` (about 770 MB each; the last two, the
  last, and the best on validation), TensorBoard logs to `runs/A/logs`, and the
  arguments to `runs/A/run.json`.
- **Choosing the model after a run** (`scripts/irene_validate.py`, same
  environment): validates periodic checkpoints and means of the weights of the
  latest k (2 ≤ k ≤ 16), as the run validates, and appends one row per model
  to a CSV; the model with the lowest validation loss goes to the comparisons
  ([method.md](method.md), *Feeding IRENE (T1)*, *Choosing the model*). Keep
  the checkpoints first: the run keeps only the last two (for run A a hard link
  of each in `runs/A/archive`, 770 MB each). For example, a checkpoint about
  every 5 h of run A, its `last.ckpt` and four means:

  ```bash
  PYTHONPATH=. <IRENE python> scripts/irene_validate.py --store STORE.zarr \
      --checkpoints runs/A/archive --every 11 --also runs/A/checkpoints/last.ckpt \
      --average 2,4,8,16 --out runs/A/validation.csv --save-best runs/A/chosen.ckpt
  ```

  `--save-best` writes the model with the lowest loss as a checkpoint for
  `nowcast_refs.py irene --checkpoint` (a mean: the weights only, about 240 MB,
  without the optimiser state, so it cannot be resumed as a step of the run).

  Each model takes one validation (2 min 15 s for configuration A on the
  workstation, plus loading the checkpoints).
- **Windows Update restarts the workstation.** On 11/12/2026 at 23:31 a
  scheduled restart (System log, event 1074, `MoUsoCoreWorker.exe`) stopped
  run A and closed the app that drove it; the run resumed from `last.ckpt` the
  next morning, about 9 h later. Before a training window, set the active hours
  or pause the updates for its length (*Settings* → *Windows Update*), and keep
  `--save-every` small enough (250 steps, about 30 min) that a stop costs little.
- The tests that need torch run in the same environment:
  `PYTHONPATH=. <IRENE python> -m pytest tests/test_irene_torch.py
  tests/test_irene_validate.py`; in
  DECADE's environment they are skipped. IRENE's environment has no `pytest`:
  add it once with `uv pip install --python <IRENE python> pytest`.

### Nowcasts of STEPS and IRENE on the test events (V1)

`scripts/nowcast_refs.py` ([method.md](method.md), *First comparison with
STEPS (V1)*). From `DECADE`, on Windows:

```bash
# the store of the D3 block (May–September 2026), as the store of configuration A
uv run python scripts/cirrus_store.py build --out data/stores/cirrus_d3.zarr --start 2026-05-01 --end 2026-09-30
# start times every 15 min inside the events (configs/test_events.csv of D3, #76)
uv run python scripts/nowcast_refs.py starts --store data/stores/cirrus_d3.zarr --events configs/test_events.csv --out results/v1
# STEPS, on the processor
uv run python scripts/nowcast_refs.py steps --store data/stores/cirrus_d3.zarr --out results/v1 --processes 6
# IRENE, on the GPU, with the Python of IRENE's environment
PYTHONPATH=. ../IT4LIA-FBK-Seminar/module2-irene-nowcasting/.venv/Scripts/python.exe scripts/nowcast_refs.py irene   --store data/stores/cirrus_d3.zarr --out results/v1 --checkpoint runs/A/chosen.ckpt
# CRPS per lead time
uv run python scripts/nowcast_refs.py score --store data/stores/cirrus_d3.zarr --out results/v1
```

- `build`: 153 days, 43,923 of 44,064 frames, 5.6 GB, with 8 processes
  (10/12/2026).
- `steps` and `irene` write `results/v1/<model>/event_NN/YYYYmmddTHHMM.npz`
  and skip the forecasts already written, so a stopped run resumes (`steps`
  drops them before starting its processes);
  a start time on which STEPS fails does not stop the others: it is listed at
  the end of the run;
  `steps` with 6 processes: 8.3 h and 17 GB for the 1,325 start times, at most
  29 GB of memory at once (10/12/2026);
  `--limit N` runs only the first N start times.
- `steps` needs pysteps 2 (`uv sync --extra pysteps`, which installs the
  locked pysteps 2.1.0, a wheel on Linux and Windows, no C compiler).
- `irene` takes a checkpoint file or the folder of a run: the best on
  validation if one is named so (with more than one, the lowest `loss` in the
  names; it stops if a name has none), otherwise `last.ckpt`. It seeds each
  start time on its own, so a resumed run gives the same members. On 14/12/2026 it ran
  with `runs/A/chosen.ckpt`, the mean of the last 4 checkpoints of run A
  (#117): 2.0 h for the 1,325 start times; `score` of both models then took
  1.5 h.
- `score` writes `scores.csv` (CRPS sums and points per start, model and lead
  time), `crps_by_lead.csv` and `crps_by_lead.png`, on the points where every
  model and the observation are finite.

### Windows on ODYSSEY (`sample`, `windows`)

```bash
# 1. choose windows on ODYSSEY at 2 km
uv run python scripts/opera_ds_cli.py sample \
  --odyssey-glob "data/odyssey/*@DBZH_QIND.h5" \
  --time-regex "@(\d{8}T\d{4})@" --time-format "%Y%m%dT%H%M" \
  --start 2024-07-01 --end 2024-07-06 --workers 10 --out results/windows.csv

# 2. interpolate them into a Zarr store in IRENE format
uv run python scripts/opera_ds_cli.py windows \
  --odyssey-glob "data/odyssey/*@DBZH_QIND.h5" \
  --time-regex "@(\d{8}T\d{4})@" --time-format "%Y%m%dT%H%M" \
  --windows-csv results/windows.csv --T 24 --H 256 --W 256 --context-km 150 \
  --workers 8 --out results/windows.zarr
```

- `sample` writes a CSV with `t_start`, `row0`, `col0` (1 km grid), `q`,
  `rain_score`, `nan_frac`, and next to it a JSON with parameters and
  statistics. `--max-nan-frac`, `--q-min`, `--m` and the steps control the
  selection.
- The store has `RR` (n, T, H, W) in mm/h float16, `alpha` and `time` (n, T),
  `row0` and `col0` (n,) on the OPERA 1 km grid; its attributes describe grid,
  Z–R and configuration.

## Test events (D3)

`scripts/d3_test_events.py` ranks the CIRRUS days over Belgium in a period by
their heavy-rain objects ([method.md](method.md), *Test events (D3)*). It
reads `data/cirrus_bel/`, writes the day maps (1 h maximum, 24 h sum and the
24 clock hours, per pixel of Belgium) to
`results/d3_events/cirrus_bel_days_<start>_<end>.npz` and the ranking to
`cirrus_bel_ranking_<start>_<end>.csv`. With 8 processes, about 3 minutes and
54 MB of maps for the 153 days of May–September 2026; `--summary` reprints
the ranking from the saved maps.

```bash
uv run python scripts/d3_test_events.py --start 2026-05-01 --end 2026-09-30 --processes 8
```

The chosen events are in `configs/test_events.csv` and the held-out block in
`configs/test_block.csv`.

## Hourly VMM rain on the ERA5-Land cells (H3)

For the homogeneity test of the bridge ([method.md](method.md), *Homogeneity
of the bridge*): the VMM 5 min rasters (`data/vmm/`, any folder layout, one
HDF5 file per step; [data.md](data.md), VMM row) averaged over the ERA5-Land
0.1° cells and summed per hour on the Belgian cells.

```bash
uv run python scripts/vmm_hourly.py --vmm-dir data/vmm --out results/h3_level --processes 16
```

- Output `results/h3_level/vmm_hourly_era5grid.npz`: hourly sums per Belgian
  cell (mm), rasters per hour (12 = complete), the Belgian cells and the
  ERA5-Land axes (0.1° over the default `--area` of `scripts/fetch_cds.py`).
- A raster stands for the step ending at its label, so the hour ending at H
  sums the labels H−55 min … H, as ERA5-Land hourly amounts.
- `--pattern` sets the file name pattern (default `*.hdf5`, as in the
  project's copy, e.g. `vmm/2026/01/VMM202601010000.hdf5`); `--chunk` the
  rasters per task.
- A cell not fully covered in any raster of an hour is NaN for that hour.

## Hourly ODYSSEY rain on the ERA5-Land cells, cleaned as in H2 (H3)

For the level correction on cleaned ODYSSEY ([method.md](method.md), *ODYSSEY
cleaned as in H2, against ERA5-Land and VMM*): the ODYSSEY crops of
`data/odyssey_bel/` cleaned with `opera_ds.clean.clean_composite` and summed
per hour on the Belgian ERA5-Land cells, raw and cleaned side by side. It
needs the H2 outputs of `notebooks/05-mr-artefacts.ipynb` in
`results/h2_artefacts/`: `static_mask_proposal_P1–P3.npy`, `nodes_odyssey.csv`
and `db_rowcol_odyssey_crop.json`.

```bash
uv run python scripts/odyssey_clean_era5grid.py --first 2013-04 --last 2024-06 --processes 16
```

- Output `results/h3_level/era5grid_odyssey_clean_<YYYY-MM>.npz`, one per
  month: `rain_raw` and `rain_clean` (mean mm per cell and hour), frames per
  hour (4 = complete), covered pixels, the cells and the hour ends; the
  layout of the `era5grid_odyssey_<YYYY-MM>.npz` of notebook 07.
- One line per month when it is written; months already written are
  skipped. 30 min for 135 months with 16 processes on the workstation.
- `--last 2024-07` adds the overlap days, 1–5/7/2024, with the mask of the
  last period. Months outside 4/2013–7/2024 stop with an error: the static
  mask has no period for them.
- `--product cirrus` writes the Belgian CIRRUS sums of the target D, CIRRUS
  as it is (1 km, 5 min frames, 12 = complete hour), the CIRRUS input of
  notebook 09: `results/h3_level/era5grid_cirrus_<YYYY-MM>.npz`, with the sums
  in `rain`. They equal those of notebook 07, section 4 (checked on 7 and
  8/2024); about 3 min for two months with 2 processes.

```bash
uv run python scripts/odyssey_clean_era5grid.py --product cirrus --first 2024-07 --last 2025-11 --processes 16
```

### Whole crop, and the offsets per country and per ring

Does the Belgian offset hold on the whole crop (review of #96, 18/11/2026)?
With `--crop` the sums cover every land ERA5-Land cell of the crop: cleaned
ODYSSEY for A, B and C, and CIRRUS as it is for D (`--product cirrus`, the
sums of notebook 07, section 4). Then `scripts/crop_offsets.py` computes the
intensity offsets per country of the nearest radar and per ring of distance.

```bash
uv run python scripts/odyssey_clean_era5grid.py --crop --first 2013-04 --last 2024-07 --processes 16
uv run python scripts/odyssey_clean_era5grid.py --crop --product cirrus --first 2024-07 --last 2025-11 --processes 16
uv run python scripts/crop_offsets.py --processes 8
```

- Outputs `results/h3_level/era5grid_odyssey_clean_crop_<YYYY-MM>.npz` and
  `era5grid_cirrus_crop_<YYYY-MM>.npz`, the layout above with only the cleaned
  rain (`rain_clean`; `rain` for CIRRUS); the Belgian files are not touched.
- With one process on the workstation, about 11 MB and 95 s per ODYSSEY
  month (1/2017) and 13 MB and 6.5 min per CIRRUS month (2/2025). On the
  Belgian cells with the same pixels the sums equal those of the Belgian files.
- Radars listed in the composite but missing from the OPERA database (for
  example `deflg`) are left out of the nearest radar and printed.
- `crop_offsets.py` writes `results/h3_level/crop_monthly.npz` (wet counts
  and sums per month and cell, country and distance of the nearest radar) and
  `crop_offsets.csv`, and prints the tables; `--summary` prints them again.
- `--write-table --min-cells N` also writes
  `results/h3_level/level_offsets_by_country.csv`, the offsets per country
  that `opera_ds.correct.CountryOffsets.from_csv` reads for the correction
  ([method.md](method.md), *Applying the correction*). N has no default.
- The table of archive v1 (`opera_ds.correct.ARCHIVE_V1_COUNTRY_TABLE`,
  `configs/level_offsets_by_country_cirrusmask.csv`, H10) is made again
  with `--cirrus-mask --write-table --min-cells 30`, which writes it to
  `results/h3_level/`, and then copied to `configs/`; the other outputs stay
  in `results/`.

```bash
uv run python scripts/crop_offsets.py --summary --write-table --min-cells N
# the table of archive v1, against target D with the fixed clutter of CIRRUS filled
uv run python scripts/crop_offsets.py --cirrus-mask --write-table --min-cells 30
cp results/h3_level/level_offsets_by_country_cirrusmask.csv configs/
```

The closure test of the correction ([method.md](method.md), *Applying the
correction (archive v1)*): on the Belgian cells with the offsets of
17/11/2026, and with `--crop` on the whole crop with the table per country.
It writes `results/h3_level/closure_<YYYY-MM>.npz` (`closure-crop_` with
`--crop`), skips the months already written and prints the table. On the
workstation with 12 processes, about 8 minutes for the 36 months of the
Belgian run and 9 for the crop (25 MB per month).

```bash
uv run python scripts/h3_correct_closure.py --months 2014-01:2014-12 2017-01:2017-12 2021-01:2021-12 --processes 12
uv run python scripts/h3_correct_closure.py --crop --months 2014-01:2014-12 2017-01:2017-12 2021-01:2021-12 --processes 12
```

## Checks of the level correction (H3)

Scripts behind the checks of [method.md](method.md), *Level correction (H3)*.
Each prints its result; the method and the reading are in its docstring.

```bash
# hourly precipitation of the RMI automatic weather stations (open data, CC BY 4.0)
uv run python scripts/fetch_rmi_aws.py --first 2012 --last 2025
# #88: single-radar volumes of behel, bewid and bejab on rainy hours around 18/11/2025
uv run python scripts/fetch_issue88_volumes.py
# are the extra echoes of CIRRUS rain? radar against ERA5-Land and the RMI stations
uv run python scripts/qc_dry_wet_hours.py --out results/h3_level
# does CIRRUS take the maximum over the volumes of one radar in its time window?
uv run python scripts/cirrus_window_volumes.py --days 2025-01-05 2025-08-28 2025-08-31 --out results/h3_level/window_test1.csv
# how much does the CIRRUS time window change ODYSSEY?
uv run python scripts/cirrus_window_odyssey.py --processes 16 --out results/h3_level/window_test2 \
    --days 2018-08 2019-01 2019-09 2020-02 2020-10 2021-03 2021-07 2022-04 2022-11 2023-05 2023-12 2024-06
```

- `fetch_rmi_aws.py` writes `data/rmi_aws/aws_1hour_precip.npz` and
  `stations.json` ([data.md](data.md), *RMI automatic weather stations*);
  years already fetched are skipped; `--codes` limits it to some stations.
- `fetch_issue88_volumes.py` picks the 15 rainiest hours, one per day, near
  each radar before and after 18/11/2025 (from the Belgian CIRRUS sums and
  ERA5-Land), and downloads their lowest-elevation `DBZH` volumes from the
  public ORD bucket into `data/opera_pvol/issue88/` (about 75 MB), with
  `hours.json` and `delivered.json`. Files already there are not downloaded
  again; on the workstation, with the volumes already there, about 1 min.
  Notebook 07, section 11, reads them.
- `qc_dry_wet_hours.py` reads the Belgian sums above and the RMI stations,
  and writes `qc_dry_wet_era5.csv` and `qc_dry_wet_rmi.csv`; `--summary`
  prints the summary again, `--preliminary` adds the ERA5T hours.
- `cirrus_window_volumes.py` reads the single-radar volumes of
  `data/opera_single/<YYYYMMDD>/<node>/` and writes one CSV.
- `cirrus_window_odyssey.py` needs the H2 outputs, like
  `odyssey_clean_era5grid.py`, and writes `w_<YYYYMMDD>.npz` per day; days
  already written are skipped; about 25 min for the 12 months above with 16
  processes.

## IRENE test training on the workstation (T0)

IRENE has its own environment (Python 3.13, torch with CUDA), next to DECADE;
why each step is needed is in [method.md](method.md), *IRENE on the workstation
(T0)*. On Windows, from the folder that holds `DECADE`:

```bash
git clone https://github.com/DSIP-FBK/IT4LIA-FBK-Seminar.git
cd IT4LIA-FBK-Seminar/module2-irene-nowcasting
uv venv --python 3.13 .venv
uv run --no-project python -c "import tomllib; d = tomllib.load(open('pyproject.toml', 'rb')); print('\n'.join(x for x in d['project']['dependencies'] if not x.startswith('pysteps')))" > ../deps_no_pysteps.txt
uv pip install --python .venv/Scripts/python.exe --torch-backend cu128 -r ../deps_no_pysteps.txt
uv pip install --python .venv/Scripts/python.exe --no-deps -e .
```

On Linux and on Leonardo the Python of that environment is `.venv/bin/python`
instead of `.venv/Scripts/python.exe`, here and below.

On Windows the NVIDIA driver can spill GPU memory into shared system memory
instead of failing: in T9 runs beyond the 24 GiB of the card went on at a
fraction of the speed. Before long runs, set NVIDIA Control Panel → *Manage 3D
settings* → *CUDA - Sysmem Fallback Policy* → *Prefer No Sysmem Fallback*, so
that a training that outgrows the card stops with an out-of-memory error, as
on Linux ([Cognex documentation](https://docs.cognex.com/deep-learning_400/web/EN/deep-learning/Content/Topics/optimization/gpu-disable-shared.htm));
set on the workstation on 12/11/2026, not yet checked with a run beyond the card.

Then, from `DECADE`, with that Python:

```bash
../IT4LIA-FBK-Seminar/module2-irene-nowcasting/.venv/Scripts/python.exe scripts/irene_t0.py \
  --out results/irene_t0 --batch-size 16 --steps 300
```

It writes 400 fake windows (about 600 MB) to `--out` once (a later run with a
different `--windows` stops with an error: use a new `--out`), trains with IRENE's
`train.py`, and prints a line `T0 STATS` with time per step and GPU memory
(also in `stats_bs<batch>_k<members>_<loss>_<precision>_acc<accumulate>.json`);
TensorBoard logs and checkpoints go to `--out/logs`. `--precision bf16-mixed`,
`--ensemble-size` and `--num-workers` change the run.

## IRENE training cost on the workstation (T9)

The same script measures the training cost of other settings ([method.md](method.md),
*Training cost on the 4090 (T9)*). One case per run, alone on the GPU (check
`nvidia-smi` first), for example the paper's loss with 10 members:

```bash
../IT4LIA-FBK-Seminar/module2-irene-nowcasting/.venv/Scripts/python.exe scripts/irene_t0.py \
  --out results/irene_t9 --ensemble-size 10 --loss-class afcrps --batch-size 4 --accumulate 4 \
  --steps 110 --no-checkpoints
```

- `--loss-class` is a key of IRENE's `PIXEL_LOSSES` (`crps`, `afcrps`, `mse`,
  `mae`); `--accumulate` sets Lightning's `accumulate_grad_batches`, and
  `--steps` counts optimiser steps; `--no-checkpoints` writes no model files.
- A run needs more steps than one epoch (360 training windows / batch), or
  IRENE's early stopping finds no `val_loss` and stops with an error.
- A case that runs out of GPU memory writes `"oom": true`; one whose peak goes
  beyond the memory of the GPU writes `"exceeds_gpu_memory": true` (on Windows
  the run then goes on, much slower).
- `--table results/irene_t9` prints all the `stats_*.json` of the folder as a
  table, with seconds per optimiser step and hours per 10⁵ steps.

## IRENE inference cost on the whole domain (T8)

`scripts/irene_inference_cost.py` measures GPU memory and time of one IRENE
forecast of the whole Belgian CIRRUS crop with the pre-trained weights
`it4lia/irene` (what is measured and why: [method.md](method.md), *Inference
on the whole domain (T8)*). Two steps, from `DECADE`. First the input, with
DECADE's environment: six consecutive CIRRUS frames ending at `--end` (UTC),
as rain rate in mm/h:

```bash
uv run python scripts/irene_inference_cost.py --make-input --end 2024-07-05T22:45 --out results/irene_inference
```

It writes `cirrus_6frames.npy` (6 × 956 × 998, float32, about 23 MB) and
`cirrus_6frames.json` (files and times). Then the measurement, with the Python
of the IRENE environment (previous section), with no other job on the GPU:

```bash
../IT4LIA-FBK-Seminar/module2-irene-nowcasting/.venv/Scripts/python.exe scripts/irene_inference_cost.py \
  --input results/irene_inference/cirrus_6frames.npy --out results/irene_inference
```

The first run downloads the weights (`model.ckpt`, about 770 MB) into the
HuggingFace cache; the revision used is recorded. It prints one line per case
and writes `stats.json` and `irene_inference_cost.png` to `--out`. It stops if
another Python job is on the GPU (`--force` to ignore). `--ensemble`, `--steps`
(of 5 min), `--reps` and `--revision` change the run; `--random-weights` builds
the model without the download, to check the script only.

## Options shared by the sub-commands

- `--time-regex` must capture the timestamp in the file name; without it the
  time is read from the ODIM attributes, more slowly.
- `--bbox` and `--buffer-km` crop on read a window aligned to 2 km, identical
  for the two grids. A `--region-mask` on the full grid is cropped the same way.
- `--config configs/config_example.json` changes the parameters of
  `DownscaleConfig` and of LK.
- `--workers` sets the number of processes.

## Running on Leonardo Booster

Leonardo Booster (EuroHPC, CINECA) runs jobs with Slurm. Facts from the
[CINECA documentation](https://docs.hpc.cineca.it/hpc/hpc_data_storage.html)
(checked 3/11/2026):

- **Compute nodes have no internet access.** Every input must be on the
  cluster storage before a job starts: ORD files, the Natural Earth shapes used
  by `make_region_mask.py`, Python packages.
- **Login nodes are not for running programs.** They stop a process after
  10 min of CPU time and are shared by all users: use them only to install the
  environment, submit jobs and start transfers on the data movers. Everything
  else, even short, runs in a Slurm job.
- **Data movers** (`data.leonardo.cineca.it`) have no CPU time limit but no
  interactive shell and no Python: only `scp`, `rsync`, `sftp`, `wget`, `curl`,
  `rclone` and `aws s3`. `$WORK` and the other storage variables are not
  defined there, so paths must be absolute. From a login node they are reached
  without a new certificate, but not from inside a batch job.
- **Storage:** `$WORK` 1 TB per project by default (can be extended), `$FAST`
  1 TB per project, `$SCRATCH` deleted after 40 days without access.
- **A job lasts at most 24 hours** in `boost_usr_prod` (up to 64 nodes). The
  QoS `boost_qos_lprod` allows 4 days, with at most 8 nodes per project;
  `boost_qos_dbg` allows 30 minutes for tests
  ([CINECA documentation](https://docs.hpc.cineca.it/hpc/leonardo.html),
  checked 3/11/2026).

### 1. Environment (login node, the only step that runs there)

Leonardo provides compilers, libraries and Python packages as environment
modules (`module av`, `module load`). PyTorch and other machine-learning
packages are in `cineca-ai`: `module load profile/deeplrn`, then
`module av cineca-ai` lists the versions
([CINECA documentation](https://docs.hpc.cineca.it/hpc/hpc_cineca-ai-hpyc.html)).
How the project environment is built on top of the modules is still open
([roadmap.md](roadmap.md), *Setup on Leonardo Booster*); until then:

```bash
uv sync
```

In job scripts set `UV_OFFLINE=1` and `UV_FROZEN=1`, so that `uv run` never
tries to reach the network.

### 2. Data (data mover)

The Python download scripts cannot run on the data movers. Two ways:

```bash
# whole files of one year straight from the public bucket (no credentials);
# typed on a login node, runs on the data mover ($WORK is expanded before ssh)
ssh -xt data.leonardo.cineca.it rclone copy \
  ":s3,provider=Other,endpoint='https://s3.waw3-1.cloudferro.com':openradar-archive/2013/" \
  "$WORK/opera/odyssey/2013" --include "*/*/OPERA/COMP/OPERA@*@0@DBZH_QIND.h5" \
  --transfers 16

# files that already exist on another machine (e.g. the Belgian crops),
# from that machine
rsync -PravzHS data/odyssey_bel/ <username>@data.leonardo.cineca.it:<absolute path>/odyssey_bel/
```

`rclone` keeps the bucket layout (`MM/DD/OPERA/COMP/` under the year), so the
globs become recursive, e.g. `--odyssey-glob "<path>/**/*@DBZH_QIND.h5"`. The region
mask downloads Natural Earth: make it on another machine and copy it, or fetch
the shapes on the data mover and run `make_region_mask.py` in a job, which then
finds them in `--cache-dir`:

```bash
ssh -xt data.leonardo.cineca.it wget -P "$WORK/opera/naturalearth" \
  https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip
```

### 3. Jobs (compute nodes)

Run the sub-commands of `opera_ds_cli.py` inside Slurm jobs, with `--workers`
equal to the CPUs of the task (`$SLURM_CPUS_PER_TASK`) and every path on the
cluster storage.

Anything longer than the 24-hour limit runs as a chain of jobs, each started
when the previous one ends (`sbatch --dependency=afterany:<job id>`), and must
resume from partial results: production skips the chunks already written,
training restarts from its last checkpoint. The current CLI does not resume yet
([roadmap.md](roadmap.md), D1 and T1).

## Measured costs

Two machines: a Linux machine with 16 cores and local disk, and the Windows
workstation (Windows 11, Intel i9-13900KF, 32 threads, 64 GB RAM, local disk;
measured in November 2026 for S0). "—" means not measured on that machine.

The workstation in full, on 1/12/2026: read from Windows and `nvidia-smi`, and from the original configuration
of this unit on Dell support (looked up with its service tag):

| part | |
|---|---|
| model | Alienware Aurora R15 (Dell) |
| CPU | Intel Core i9-13900KF, 24 cores, 32 threads, 3.0 to 5.8 GHz; liquid cooling |
| RAM | 64 GB, 2 × 32 GB DDR5, 5,200 MHz |
| GPU | NVIDIA GeForce RTX 4090, 24 GB GDDR6X, power limit 450 W |
| disks | 4 TB M.2 PCIe NVMe SSD (WD PC SN820), 2 TB SATA HDD at 7,200 rpm (Seagate ST2000DM008) |
| power supply | 1,350 W, Platinum |
| system | Windows 11 Pro |

The power supply cannot be read from Windows. The original configuration lists it as "Lunar Light 1350W PSU".
The Aurora R15 manual gives its ratings: "1350 W SFFX Platinum", input 90–264 V AC, at most 16 A (the other
unit of the model is 750 W) ([Dell, Aurora R15 Setup and Specifications, *Power ratings*](https://www.dell.com/support/manuals/en-us/alienware-aurora-r15-desktop/alienware-aurora-r15-setup-and-specifications/power-ratings?guid=guid-62a71595-e1bb-408f-86e0-f3e450812e4b&lang=en-us)).

| step | 16 cores | workstation |
|---|---|---|
| `validate`, Belgium + 200 km, 4 days, 4 methods, 4 shifts | about 21 min with 12 processes | 4.4 min with 12 processes |
| `sample`, whole domain | 5 days in 43 s with 10 processes, so about 10 h for 12 years of ODYSSEY | — |
| `windows` | about 8 s of CPU and 1.1–1.6 MB per 24 × 256 × 256 window | ODYSSEY crops, 7/2021, windows with their full 150 km context (D2, 4/12/2026): 20 windows in 18.5 s on one process (start included), 120 in 26 s with 12 processes and 33 s with 24; 1.66 MB per window (RR in float16) |
| `fetch_ord_archive.py`, whole files of both products, 1–6/7/2024 | — | 3.1 GB in 5 min |
| `fetch_cog_crop.py`, Belgium + 350 km, ODYSSEY | about 3 h for 12 years with 32 threads | 15 min and 3.0 GB for one year (2023) with 32 threads |
| `fetch_cog_crop.py`, Belgium + 350 km, CIRRUS | — | 1.2 h and 25.5 GB (258 kB per frame) for one year (2025) with 32 threads |
| `fetch_cds.py`, ERA5-Land, Belgium + 350 km | 6.6 h and 2.9 GB for 178 months with 4 requests at a time (queue on the CDS, not local work) | — |
| `fetch_cds.py`, CERRA-Land, Belgium + 350 km | 47 h and 0.7 GB for 168 months, 10–12/11/2026, mostly one yearly request at a time, almost all of it waiting in the MARS queue of the CDS; the last 7 years came in the last 3 h | — |
| `fetch_cds.py`, EURADCLIM v4 24 h, Belgium + 350 km | 4.7 h and 2.3 GB for 156 months, 7/12/2026, one request at a time: about 1.8 min a month, 92–156 MB downloaded and 5–21 MB kept | — |
| `bridge_to_zarr.py`, ERA5-Land, 178 months | 4.5 min, 3.0 GB | — |
| `bridge_to_zarr.py`, CERRA-Land, 168 months | 2.1 min, 0.52 GB | — |
| synthetic test (`uv run pytest`) | about 2.5 min locally, 3 min on GitHub Actions | 3.9 min |

With the IRENE parameters `sample` selects about 56,000 windows in 5 days, so
about 50 million over 12 years.

### One IRENE forecast of the whole domain (T8)

`scripts/irene_inference_cost.py` on the workstation, 12/11/2026: RTX 4090
(24 GiB, driver 610.60), torch 2.11.0+cu128, fp32, weights `it4lia/irene` at
revision `6a37e54`, IRENE code `676ffe7`, no other job on the GPU (checked
with `nvidia-smi` before the run). Input: 6 CIRRUS frames of 956 × 998 km
(5/7/2024 22:20–22:45), padded to 960 × 1024.
Time: median of 5 forecasts after a warm-up, from rain rate in to rain rate
out. Memory: peak allocated and reserved by PyTorch, and peak in use by
`nvidia-smi` (CUDA context and the desktop included, 0.9 GiB before the
run). What the numbers mean: [method.md](method.md), *Inference on the whole
domain (T8)*.

| members K | time, 60 min | time, 120 min | allocated, 60 / 120 min | reserved, 60 / 120 min | `nvidia-smi`, 60 / 120 min |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.27 s | 0.43 s | 0.63 / 0.72 GiB | 0.69 / 0.98 GiB | 1.96 / 2.24 GiB |
| 5 | 0.95 s | 1.78 s | 0.86 / 1.34 GiB | 1.23 / 1.92 GiB | 2.52 / 3.18 GiB |
| 10 | 1.81 s | 3.65 s | 1.29 / 2.22 GiB | 1.78 / 2.96 GiB | 3.08 / 4.23 GiB |
| 15 | 2.86 s | 5.38 s | 1.74 / 3.10 GiB | 2.17 / 4.06 GiB | 3.45 / 5.33 GiB |
| 20 | 3.77 s | 7.17 s | 2.17 / 3.97 GiB | 2.71 / 5.09 GiB | 3.99 / 6.36 GiB |
| 25 | 4.59 s | 9.12 s | 2.61 / 4.85 GiB | 3.26 / 6.20 GiB | 4.54 / 7.47 GiB |
| 10, one 256 × 256 patch | 0.25 s | 0.53 s | 0.42 / 0.46 GiB | 0.56 / 0.56 GiB | 1.83 / 1.83 GiB |

No case ran out of memory.

![IRENE forecast of the whole domain: time and peak GPU memory against the ensemble size](figures/irene/inference-cost.png)

### IRENE training on the 4090 (T9)

`scripts/irene_t0.py` on the workstation, 12/11/2026: RTX 4090 (24 GiB,
driver 610.60), torch 2.11.0+cu128, IRENE code `676ffe7`, 400 fake windows of
24 × 256 × 256, 4 `spawn` workers, no checkpoints, one case at a time with no
other job on the GPU (checked with `nvidia-smi`). Time: median per batch from
the 11th step, with the batch already loaded (GPU work only); per optimiser
step it is that times the accumulated batches. Memory: peak allocated by
PyTorch in training and in validation (10 members; validation batch 20 when
the batch is 32). "Beyond" means a peak above the memory of the card, where
the run goes on, slower. What the numbers mean: [method.md](method.md),
*Training cost on the 4090 (T9)*.

| members | loss | precision | batch × accumulated | s per batch | s per optimiser step | h per 10⁵ steps | GiB, training | GiB, validation |
|---:|---|---|---|---:|---:|---:|---:|---:|
| 2 | CRPS | fp32 | 8 | 0.22 | 0.22 | 6.0 | 4.2 | 5.9 |
| 2 | CRPS | fp32 | 16 | 0.32 | 0.32 | 8.8 | 7.4 | 11.2 |
| 2 | CRPS | fp32 | 32 | 0.56 | 0.56 | 15.4 | 13.8 | 13.8 |
| 2 | CRPS | bf16 | 8 | 0.21 | 0.21 | 5.9 | 5.8 | 5.9 |
| 2 | CRPS | bf16 | 16 | 0.27 | 0.27 | 7.6 | 7.8 | 11.2 |
| 2 | CRPS | bf16 | 32 | 0.42 | 0.42 | 11.7 | 11.9 | 13.8 |
| 10 | CRPS | fp32 | 4 | 0.80 | 0.80 | 22.2 | 11.3 | 3.3 |
| 10 | CRPS | fp32 | 6 | 0.93 | 0.93 | 25.8 | 16.7 | 4.6 |
| 10 | CRPS | fp32 | 8 | 1.63 | 1.63 | 45.2 | 21.9, beyond | 5.9 |
| 10 | CRPS | fp32 | 16 | more than 90 | | | beyond | |
| 10 | CRPS | bf16 | 4 | 1.03 | 1.03 | 28.7 | 22.4 | 3.3 |
| 10 | CRPS | bf16 | 8 | about 27 | | | beyond | |
| 10 | afCRPS | fp32 | 4 | 0.82 | 0.82 | 22.9 | 12.8 | 5.7 |
| 10 | afCRPS | fp32 | 4 × 4 = 16 | 0.87 | 3.47 | 96.3 | 12.8 | 5.7 |
| 10 | afCRPS | fp32 | 4 × 8 = 32 | 0.82 | 6.60 | 183.3 | 12.8 | 5.7 |
| 10 | afCRPS | fp32 | 6 | 0.97 | 0.97 | 26.8 | 18.8 | 8.1 |
| 10 | afCRPS | fp32 | 8 | 2.13 | 2.13 | 59.2 | 24.7, beyond | 10.6 |
| 10 | afCRPS | bf16 | 4 | 1.24 | 1.24 | 34.5 | 23.9, beyond | 5.7 |

- Not run: 10 members at batch 32 (CRPS and afCRPS) and afCRPS at batch 16,
  which need more memory than the batch-16 CRPS case that already ran at more
  than 90 s per step; afCRPS in bf16 at batch 8, beyond the card like CRPS.
- Stopped and read from the TensorBoard log: CRPS bf16 at batch 8 after 69 of
  110 steps (27.4 s per step from step 9 to 69); CRPS fp32 at batch 16 after
  15 minutes with fewer than 10 steps.
- The 4 × 4 case ran while a CPU job (VMM hourly sums, 12 processes) was
  running: 0.87 s per batch against 0.82 s alone. The phase-1 plan in
  [roadmap.md](roadmap.md) uses 0.825 s.

Each window currently rereads and decompresses its 9–11 whole ODYSSEY files:
see [roadmap.md](roadmap.md) for the planned grouping by time.

### Run A on the 4090 (T4)

`scripts/irene_train.py` on the workstation (Marìca, 11–14/12/2026, #112):
store A (`cirrus_d.zarr`, 651,523 training and 34,325 validation cubes), the
setting of phase 1 ([roadmap.md](roadmap.md), *Training setting of phase 1
(T4)*): afCRPS on 10 members, batch 32 as 8 accumulated batches of 4, fp32,
validation on every tenth cube of the validation split (3,433 cubes).

| | |
|---|---:|
| s per training batch of 4 | 0.87–0.93 |
| s per optimiser step (8 batches) | about 7.2 (6.6 in T9, on fake windows) |
| one epoch (162,880 batches) | about 41 h |
| validation, 3,433 cubes at batch 8 | 2 min 15 s |
| peak GPU memory (`nvidia-smi`, sysmem fallback off) | 17.9 GB of 24 |
| validation at batch 16 | out of memory on top of the training state |
| checkpoint | about 770 MB (257 MB for weights only) |

The run went from 11/12 09:20 to 14/12 07:38, when the time limit stopped it
at step 33,515, with a stop of about 9 h on the first night (Windows Update,
*Training IRENE on a DECADE store (T1)*); last validation loss 0.0828.
