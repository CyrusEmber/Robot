# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Offline check that ``video_matrix.replay`` builds its env through ``prepare_env`` with the caller's mode, seed and columns."""

import argparse
import pathlib
import sys
import types

import pytest

from evaluation import experiment_eval, video_matrix


class _Stop(Exception):
    pass


def test_replay_builds_env_through_prepare_env(monkeypatch):
    # replay imports Kit modules on entry; stubs let it run up to the env build without a simulator
    omni = types.ModuleType("omni")
    omni.usd = types.ModuleType("omni.usd")
    pxr = types.ModuleType("pxr")
    pxr.UsdGeom = types.SimpleNamespace()
    monkeypatch.setitem(sys.modules, "omni", omni)
    monkeypatch.setitem(sys.modules, "omni.usd", omni.usd)
    monkeypatch.setitem(sys.modules, "pxr", pxr)

    seen = {}

    check = {"status": "matched", "allow_drift": False}

    def fake_prepare_env(protocol, **kwargs):
        seen.update(kwargs, protocol=protocol)
        return object(), object(), None, (None, None, None), None, check

    def stop_at_env_build(*_args, **_kwargs):
        raise _Stop

    import locomotion.env as loco_env
    from evaluation import suites

    monkeypatch.setattr(experiment_eval, "prepare_env", fake_prepare_env)
    monkeypatch.setattr(suites, "pin_ground", lambda *_: None)
    monkeypatch.setattr(loco_env, "make_env", stop_at_env_build)
    files = (pathlib.Path("flat_v7.py"), {})
    args = argparse.Namespace(
        experiment_files=files, checkpoint="policy.pt", checkpoint_sha256=None, allow_drift=False,
        mode="robust", seed=7, sim_device="cuda:0", out_dir=pathlib.Path("."), experiment_source={},
    )
    protocol = {"suite": "lizard_suite_v3", "name": "stub"}
    with pytest.raises(_Stop):
        video_matrix.replay(args, protocol, ["flat"], {"side": (0.0, -5.0, 1.4)}, stem="x", column=0)

    assert seen["protocol"] is protocol
    assert (seen["mode"], seen["seed"], seen["terrains"]) == ("robust", 7, ["flat"])
    assert seen["device"] == "cuda:0" and seen["allow_drift"] is False and seen["files"] is files
    assert seen["checkpoint"] == pathlib.Path("policy.pt").resolve()
    assert args.experiment_source["config_check"] is check, "matrix.json must record the check prepare_env ran"
