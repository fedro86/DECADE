"""What IRENE reads from a DECADE store (T1, #37), without torch: cubes, their random view, the order of an epoch.

The stores of configurations A, B and C share one layout (`opera_ds.archive`): the archive as one Zarr with DBZH
in one byte, and CSV files of cube corners (t, x, y), one per split. IRENE's own loader (`SampledRadarDataset`,
FBK code at commit 676ffe7) reads rain rate and draws its random choices from one generator seeded from the
clock when the dataset is built: every DataLoader worker gets a copy of the same generator, and a resumed run
draws differently from a continuous one (`docs/method.md`, *IRENE on the workstation (T0)*). Here every random
choice of a sample is a function of (seed, epoch, index):

- **the view** (`draw_view`): the start of the `steps` frames inside the cube, and, for training, IRENE's
  augmentation (a rotation by 90, 180 or 270 degrees with probability 0.5, then a horizontal and a vertical flip
  each with probability 0.5; Camilletti et al. 2026, section 3.4);
- **the order of an epoch** (`epoch_order`): a permutation of the training cubes.

So two workers draw different samples (their indices differ), and a run stopped and resumed at the same batch
draws what a continuous run draws. Validation draws one fixed view per cube, without augmentation.

The input is IRENE's normalisation: dBZ clipped to [0, 60] and scaled to [-1, 1] (`archive.irene_lut`), float32
from a table, so no rain rate passes through float16 (the overflow of T0). NaN marks pixels outside coverage;
`mask` is 1 where no frame of the sample is NaN, and NaN become -1, as in IRENE.
"""
from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
import zarr

from . import archive

VAL_EPOCH = -1          # the "epoch" of the fixed validation views


@dataclasses.dataclass(frozen=True)
class View:
    start: int          # first frame inside the cube
    k_rot: int          # quarter turns, 0-3
    hflip: bool
    vflip: bool


def sample_rng(seed: int, epoch: int, index: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence([seed, epoch + 1, index]))


def draw_view(rng: np.random.Generator, cube_t: int, steps: int, augment: bool) -> View:
    """IRENE's choices for one sample, in IRENE's order: start, then rotation, horizontal and vertical flip."""
    start = int(rng.integers(0, cube_t - steps + 1)) if steps < cube_t else 0
    k = int(rng.integers(1, 4)) if augment and rng.random() < 0.5 else 0
    h = bool(augment and rng.random() < 0.5)
    v = bool(augment and rng.random() < 0.5)
    return View(start, k, h, v)


def apply_view(a: np.ndarray, view: View) -> np.ndarray:
    """Rotate and flip over the last two axes, as torch.rot90(dims=[-2, -1]) and torch.flip in IRENE."""
    if view.k_rot:
        a = np.rot90(a, view.k_rot, axes=(-2, -1))
    if view.hflip:
        a = a[..., ::-1]
    if view.vflip:
        a = a[..., ::-1, :]
    return np.ascontiguousarray(a)


def epoch_order(n: int, seed: int, epoch: int) -> np.ndarray:
    return np.random.default_rng(np.random.SeedSequence([seed, epoch + 1, 2**31])).permutation(n)


def read_corners(csv_path: str) -> np.ndarray:
    """The corners (t, x, y) of a split, int64 (n, 3), in the order of the file."""
    c = pd.read_csv(csv_path)
    return c[["t", "x", "y"]].to_numpy(np.int64)


class CubeSource:
    """Reads normalised samples from one store. The Zarr is opened on first use, so that every DataLoader worker
    opens its own handle."""

    def __init__(self, store: str, corners: np.ndarray, steps: int = 18, cube_t: int = 24, size: int = 256,
                 seed: int = 0, augment: bool = True):
        self.store, self.corners, self.steps, self.cube_t, self.size = store, corners, steps, cube_t, size
        self.seed, self.augment = seed, augment
        self._dbz = None
        self._lut = archive.irene_lut()

    def __len__(self) -> int:
        return len(self.corners)

    def view(self, index: int, epoch: int) -> View:
        e = epoch if self.augment else VAL_EPOCH
        return draw_view(sample_rng(self.seed, e, index), self.cube_t, self.steps, self.augment)

    def sample(self, index: int, epoch: int) -> tuple[np.ndarray, np.ndarray, View]:
        """(data (steps, 1, H, W) float32 in [-1, 1], mask (1, 1, H, W) float32, view)."""
        if self._dbz is None:
            self._dbz = zarr.open_group(self.store, mode="r")["DBZH"]
        t, x, y = (int(v) for v in self.corners[index])
        v = self.view(index, epoch)
        codes = self._dbz[t + v.start:t + v.start + self.steps, x:x + self.size, y:y + self.size]
        data = self._lut[codes]
        mask = (~np.isnan(data).any(axis=0, keepdims=True)).astype(np.float32)
        data = np.nan_to_num(data, nan=-1.0)
        data, mask = apply_view(data, v), apply_view(mask, v)
        return data[:, None], mask[:, None], v
