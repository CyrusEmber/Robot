# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Lizard2 v7 flat-ground experiment with uniform random spawn heading.

Identical to ``flat_v7`` except ``reset_base`` draws yaw uniformly from
``locomotion.events.YAW_RANGE`` -- the same interval the eval heading grid
discretizes -- so the policy no longer trains along +x only.
"""

from isaaclab.managers import EventTermCfg as EventTerm

from locomotion.events import reset_root_state_heading_uniform

import experiments.lizard2.flat_v7 as _base

ROBOT = _base.ROBOT

_ZERO = dict.fromkeys(("x", "y", "z", "roll", "pitch", "yaw"), (0.0, 0.0))


def make_env_cfg(*, play: bool = False):
    """Return the v7 env cfg with uniform random spawn yaw."""
    cfg = _base.make_env_cfg(play=play)
    cfg.events.reset_base = EventTerm(
        func=reset_root_state_heading_uniform,
        mode="reset",
        params={"pose_range": _ZERO.copy(), "velocity_range": _ZERO.copy()},
    )
    return cfg


def make_runner_cfg():
    """Return the v7 PPO runner configuration."""
    return _base.make_runner_cfg().replace(experiment_name="lizard2_v7_heading")
