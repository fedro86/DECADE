"""Tests of the nowcast comparison of V1 (`opera_ds.nowcast`), on synthetic data."""
import numpy as np
import pandas as pd

from opera_ds import archive, nowcast


def _crps_brute(ens, y):
    K = len(ens)
    return np.mean(np.abs(ens - y)) - np.abs(ens[:, None] - ens[None, :]).sum() / (2 * K * K)


def test_crps_matches_eq8():
    rng = np.random.default_rng(0)
    ens = rng.gamma(0.5, 2.0, size=(10, 7))
    obs = rng.gamma(0.5, 2.0, size=7)
    got = nowcast.crps_ensemble(ens, obs)
    want = np.array([_crps_brute(ens[:, i], obs[i]) for i in range(7)])
    np.testing.assert_allclose(got, want, rtol=1e-12)


def test_crps_of_a_point_forecast_is_the_absolute_error():
    ens = np.full((10, 3), 2.0)
    np.testing.assert_allclose(nowcast.crps_ensemble(ens, np.array([2.0, 0.0, 5.0])), [0.0, 2.0, 3.0])


def test_encode_rr_round_trip():
    rr = np.array([0.0, 0.01, 0.5, 3.0, 40.0, 300.0, np.nan], np.float32)
    back = archive.rr_lut()[nowcast.encode_rr(rr)]
    assert back[0] == 0 and back[1] == 0                     # below 0 dBZ (0.037 mm/h) reads as no rain
    np.testing.assert_allclose(back[2:5], rr[2:5], rtol=0.08)  # 0.5 dB steps: within about 7.5% in rain rate
    np.testing.assert_allclose(back[5], nowcast.mp_rain_rate(60.0), rtol=1e-5)  # above 60 dBZ: read clipped, as IRENE
    assert np.isnan(back[6])


def test_start_times_need_every_frame():
    times = pd.date_range("2026-05-01", periods=288 * 2, freq="5min")
    valid = np.ones(len(times), bool)
    valid[100] = False
    events = pd.DataFrame({"event": [1], "start_utc": ["2026-05-01T00:00"], "end_utc": ["2026-05-02T00:00"]})
    s = nowcast.start_times(times, valid, events, stride=3)
    assert s.issue.min() == pd.Timestamp("2026-05-01T00:30")       # the first issue with 6 frames before it
    assert (s.issue.diff().dropna() >= pd.Timedelta(minutes=15)).all()
    assert s.issue.max() < pd.Timestamp("2026-05-02")
    for r in s.itertuples():                                       # no window touches the missing frame
        assert not (r.t0 <= 100 < r.t0 + nowcast.PAST + nowcast.LEAD)
    assert (times[s.t0 + nowcast.PAST - 1] == s.issue).all()


def test_score_uses_the_common_points():
    obs = np.ones((2, 2, 2))
    obs[0, 0, 0] = np.nan
    a = np.ones((3, 2, 2, 2))
    b = np.full((3, 2, 2, 2), 3.0)
    b[1, 1, 1, 1] = np.nan                                         # one member of one model missing at lead 2
    sc = nowcast.score_start(obs, {"a": a, "b": b})
    n = sc.set_index(["model", "lead"]).n
    assert n[("a", 1)] == n[("b", 1)] == 3
    assert n[("a", 2)] == n[("b", 2)] == 3
    t = nowcast.crps_by_lead(sc).set_index(["model", "lead"]).crps
    assert t[("a", 1)] == 0 and t[("b", 1)] == 2


def test_steps_forecast_shape_and_units():
    import pytest
    pytest.importorskip("pysteps")
    pytest.importorskip("cv2")
    y, x = np.mgrid[0:128, 0:128]
    frames = np.stack([5.0 * np.exp(-((y - 64) ** 2 + (x - 30 - 3 * t) ** 2) / 200.0) for t in range(6)])
    frames[:, :5, :] = np.nan                                       # a strip outside coverage
    rr = nowcast.steps_forecast(frames.astype(np.float32), members=3, lead=4, seed=1)
    assert rr.shape == (3, 4, 128, 128)
    fin = rr[np.isfinite(rr)]
    assert fin.min() >= 0 and fin.max() < 100                         # mm/h, no blow-up
    assert (fin > 0).any()


def test_steps_forecast_without_rain_is_zero():
    frames = np.zeros((6, 32, 32), np.float32)
    assert (nowcast.steps_forecast(frames, members=2, lead=3) == 0).all()


def _refs():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "nowcast_refs", Path(__file__).resolve().parents[1] / "scripts" / "nowcast_refs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pick_checkpoint_takes_the_lowest_loss(tmp_path):
    refs = _refs()
    for name in ["best-val-step00020360-loss0.0852.ckpt", "best-val-step00033515-loss0.0828.ckpt",
                 "best-val-step00040000-loss0.0901.ckpt", "last.ckpt"]:
        (tmp_path / name).write_bytes(b"")
    assert refs.pick_checkpoint(str(tmp_path)).endswith("best-val-step00033515-loss0.0828.ckpt")


def test_pick_checkpoint_stops_when_the_best_is_unclear(tmp_path):
    import pytest
    refs = _refs()
    for name in ["best-a.ckpt", "best-b.ckpt"]:
        (tmp_path / name).write_bytes(b"")
    with pytest.raises(SystemExit):
        refs.pick_checkpoint(str(tmp_path))


def test_a_failing_steps_start_is_reported_not_raised(tmp_path):
    refs = _refs()
    issue = pd.Timestamp("2026-05-29 00:00")
    path, sec, err = refs._steps_one((str(tmp_path / "missing.zarr"), str(tmp_path), 1, 0, issue, 1))
    assert err and path.endswith("20260529T0000.npz")
