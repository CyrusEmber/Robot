# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Offline numeric checks for the locomotion reward and termination terms."""

from types import SimpleNamespace

import torch

from locomotion.rewards import belly_contact_force, miki_tracking_kernel
from locomotion.terminations import HeadGroundContactDwell

_SUBSTEPS = 2
_DT = 0.1
_ENV = SimpleNamespace(num_envs=1, device="cpu")


def test_tracking_kernel_is_symmetric_and_penalises_standstill():
    cmd = torch.tensor([[1.0, 0.0]])
    full = miki_tracking_kernel(cmd, cmd)
    standstill = miki_tracking_kernel(cmd, torch.zeros(1, 2))
    overspeed = miki_tracking_kernel(cmd, torch.tensor([[2.0, 0.0]]))
    lateral = miki_tracking_kernel(cmd, torch.tensor([[1.0, 1.0]]))
    torch.testing.assert_close(full, torch.ones(1))
    expected = torch.exp(torch.tensor([-4.0]))
    for value in (standstill, overspeed, lateral):
        torch.testing.assert_close(value, expected)


def test_belly_contact_force_reads_selected_bodies_only():
    forces = torch.tensor([[[100.0, 0.0, 0.0], [3.0, 4.0, 0.0]]])
    sensor = SimpleNamespace(data=SimpleNamespace(net_forces_w=SimpleNamespace(torch=forces)))
    env = SimpleNamespace(scene=SimpleNamespace(sensors={"contact_forces": sensor}))
    cfg = SimpleNamespace(name="contact_forces", body_ids=[1])
    torch.testing.assert_close(belly_contact_force(env, cfg, 5.0), torch.ones(1))


def _term() -> HeadGroundContactDwell:
    term = object.__new__(HeadGroundContactDwell)
    term._substeps = _SUBSTEPS
    term._dt = _DT
    term._steps = torch.zeros(1, dtype=torch.long)
    return term


def _call(term: HeadGroundContactDwell, *touching: bool) -> bool:
    """Run one control window; ``touching`` lists the physics samples oldest first (dwell 0.3 s = 3 samples)."""
    history = torch.zeros(1, _SUBSTEPS, 1, 1, 3)
    for age, hit in enumerate(reversed(touching)):
        history[0, age, 0, 0, 0] = 5.0 if hit else 0.0
    term._sensor = SimpleNamespace(
        cfg=SimpleNamespace(history_length=_SUBSTEPS),
        data=SimpleNamespace(force_matrix_w_history=SimpleNamespace(torch=history)),
    )
    return bool(term(_ENV, "sensor", "head", "/floor", threshold=1.0, dwell_s=0.3)[0])


def test_dwell_accumulates_across_control_windows_oldest_first():
    term = _term()
    assert not _call(term, False, True)
    assert _call(term, True, True)


def test_dwell_gap_resets_before_next_sample():
    term = _term()
    assert not _call(term, True, True)
    assert not _call(term, False, True)


def test_dwell_reset_clears_state():
    term = _term()
    assert not _call(term, True, True)
    term.reset()
    assert not _call(term, True, True)
