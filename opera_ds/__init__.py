"""Downscaling spazio-temporale OPERA ODYSSEY (2 km / 15 min) -> 1 km / 5 min.

The names below are imported on first use (PEP 562), so that a light module such as `opera_ds.irene_data` can be
imported where OpenCV or wradlib are not installed (IRENE's environment, T1)."""
import importlib

_NAMES = {"DownscaleConfig": "interp", "PairInterpolator": "interp", "LKParams": "motion",
          "estimate_motion": "motion", "Frame": "odim_io", "index_files": "odim_io",
          "read_odim_composite": "odim_io", "write_odim_composite": "odim_io", "FrameSource": "pipeline",
          "run_downscaling": "pipeline", "run_validation": "validate"}

__all__ = list(_NAMES)


def __getattr__(name):
    if name in _NAMES:
        return getattr(importlib.import_module(f".{_NAMES[name]}", __name__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
