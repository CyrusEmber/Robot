# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Offline checks for the helpers ``eval.py`` and ``video_matrix.py`` share: spawn yaws, recovery push, perturbation record."""

import math

import torch

from evaluation import record
from evaluation.experiment_eval import perturbation_reference, recovery_push, spawn_yaws

STEP_DT = 0.02
PUSHED = {
    "suite_layout": {"headings": 8},
    "robust": {"recovery_push": {"t": 12.0, "kick_mps": 4.0}},
}


def test_spawn_yaws_follow_the_protocol_headings():
    assert spawn_yaws({"suite_layout": {}}, 8, "cpu") is None
    assert spawn_yaws({}, 8, "cpu") is None
    yaws = spawn_yaws(PUSHED, 8, "cpu")
    assert yaws.shape == (8,)
    assert math.isclose(float(yaws[4]), 0.0, abs_tol=1e-6), "env 4 spawns at yaw 0"
    assert len(set(yaws.tolist())) == 8


def test_recovery_push_only_in_robust_with_a_declared_push():
    kwargs = dict(seed=123, num_envs=8, device="cpu", step_dt=STEP_DT)
    assert recovery_push(PUSHED, mode="nominal", **kwargs) is None
    assert recovery_push({"suite_layout": {}, "robust": {}}, mode="robust", **kwargs) is None
    step, kick, directions = recovery_push(PUSHED, mode="robust", **kwargs)
    assert (step, kick) == (600, 4.0)
    assert directions.shape == (8, 2)
    assert torch.allclose(directions.norm(dim=-1), torch.ones(8)), "directions are unit vectors"


def test_perturbation_record_matches_what_was_applied():
    kwargs = dict(seed=123, num_envs=8, device="cpu", step_dt=STEP_DT)
    push = recovery_push(PUSHED, mode="robust", **kwargs)
    assert perturbation_reference(PUSHED, push, mode="nominal", seed=123) is None
    assert perturbation_reference(PUSHED, push, mode="robust", seed=123) == {
        "t": 12.0, "kick_mps": 4.0, "direction_seed": 123, "num_steps": 600, "direction_frame": "spawn_body"}
    flat = {"suite_layout": {}, "robust": {"recovery_push": {"t": 12.0, "kick_mps": 4.0}}}
    assert "direction_frame" not in perturbation_reference(flat, push, mode="robust", seed=123)
    undeclared = perturbation_reference({"suite_layout": {}}, None, mode="robust", seed=7)
    assert undeclared == {"t": record.UNKNOWN, "kick_mps": record.UNKNOWN, "direction_seed": 7,
                          "num_steps": record.UNKNOWN}, "an undeclared push reads as unknown, never as empty"
