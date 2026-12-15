"""Choice of the models and mean of the weights in `scripts/irene_validate.py` (T1). Needs torch, so it runs in
IRENE's environment and is skipped in DECADE's:

  PYTHONPATH=. <IRENE>/.venv/bin/python -m pytest tests/test_irene_validate.py
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

spec = importlib.util.spec_from_file_location("irene_validate",
                                              Path(__file__).parents[1] / "scripts" / "irene_validate.py")
iv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(iv)


def save(path, w, n):
    torch.save({"state_dict": {"w": w, "n": torch.tensor(n)}, "global_step": n}, path)
    return str(path)


def test_mean_of_the_weights(tmp_path):
    a = save(tmp_path / "step00000250.ckpt", torch.tensor([1.0, 2.0]), 250)
    b = save(tmp_path / "step00000500.ckpt", torch.tensor([3.0, 6.0]), 500)
    c = save(tmp_path / "step00000750.ckpt", torch.tensor([5.0, 1.0]), 750)
    mean = iv.mean_state([a, b, c])
    assert torch.allclose(mean["w"], torch.tensor([3.0, 3.0])) and mean["w"].dtype == torch.float32
    assert mean["n"] == 750                                         # not averaged: taken from the last
    assert torch.equal(iv.mean_state([b])["w"], torch.tensor([3.0, 6.0]))


def test_the_models_to_validate():
    ckpts = [f"run/step{s:08d}.ckpt" for s in range(250, 2751, 250)]          # 11 checkpoints, shuffled below
    models = iv.candidates(ckpts[::-1], every=4, also=["run/last.ckpt"], average=[2, 4], average_at=[1500])
    names = [m[0] for m in models]
    assert names[:3] == ["step00000750.ckpt", "step00001750.ckpt", "step00002750.ckpt"]   # back from the last
    assert names[3] == "last.ckpt"
    assert [(m[1], [iv.step_of(p) for p in m[2]]) for m in models[4:]] == [
        (2750, [2500, 2750]), (2750, [2000, 2250, 2500, 2750]), (1500, [1250, 1500]), (1500, [750, 1000, 1250, 1500])]
    assert iv.candidates(ckpts[:3], average=[8]) == iv.candidates(ckpts[:3])          # k larger than the run: none
    with pytest.raises(ValueError):
        iv.candidates(ckpts, average=[17])                          # beyond what Kaddour (2022) tested
    with pytest.raises(ValueError):
        iv.candidates(ckpts, average=[2], average_at=[1600])        # no checkpoint at that step


def test_a_mean_written_as_a_checkpoint(tmp_path):
    a = save(tmp_path / "step00000250.ckpt", torch.tensor([1.0, 2.0]), 250)
    b = save(tmp_path / "step00000500.ckpt", torch.tensor([3.0, 6.0]), 500)
    for path in (a, b):                                             # as a run's checkpoint: with the optimiser
        c = torch.load(path, weights_only=False)
        torch.save({**c, "optimizer_states": [{}], "hyper_parameters": {"x": 1}}, path)
    iv.write_checkpoint([a, b], str(tmp_path / "mean.ckpt"))
    m = torch.load(tmp_path / "mean.ckpt", weights_only=False)
    assert torch.equal(m["state_dict"]["w"], torch.tensor([2.0, 4.0])) and m["hyper_parameters"] == {"x": 1}
    assert "optimizer_states" not in m and m["averaged_from"] == ["step00000250.ckpt", "step00000500.ckpt"]


def test_one_file_per_step_keeps_the_last_version():
    ckpts = ["run/step00007500.ckpt", "run/step00007750.ckpt", "run/step00007750-v1.ckpt", "run/step00008000.ckpt"]
    kept, dropped = iv.one_per_step(ckpts[::-1])
    assert kept == ["run/step00007500.ckpt", "run/step00007750-v1.ckpt", "run/step00008000.ckpt"]
    assert dropped == ["run/step00007750.ckpt"]
    with pytest.raises(ValueError):
        iv.candidates(ckpts, average=[2])                           # two files of one step: refused
    assert [iv.step_of(p) for p in iv.candidates(kept, average=[3])[-1][2]] == [7500, 7750, 8000]


def test_every_below_one_is_refused():
    for every in (0, -1):
        with pytest.raises(ValueError):
            iv.candidates(["run/step00000250.ckpt"], every=every)
