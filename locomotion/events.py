# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause
"""Spawn-heading definition shared by training and evaluation."""

import math

import torch

import isaaclab.utils.math as math_utils
from isaaclab.managers import ObservationTermCfg, SceneEntityCfg

#: Spawn yaw interval [rad]. Training draws uniformly from it; evaluation takes evenly spaced points of it.
YAW_RANGE = (-math.pi, math.pi)

#: Observation functions whose value is the same at every spawn heading: base-frame or joint
#: quantities. A heading grid is only comparable while every term the policy reads is one of these.
YAW_INVARIANT_OBS = frozenset({
    "base_lin_vel", "base_ang_vel", "projected_gravity", "generated_commands",
    "joint_pos_rel", "joint_vel_rel", "last_action",
})


def grid_yaw(index: torch.Tensor, count: int) -> torch.Tensor:
    """``count`` evenly spaced yaws [rad] over :data:`YAW_RANGE`; ``index`` picks one (modulo ``count``)."""
    low, high = YAW_RANGE
    return low + (index % count).to(torch.float32) * ((high - low) / count)


def require_yaw_invariant(observations, groups: list[str]) -> None:
    """Refuse a heading grid for an experiment whose policy observes something that depends on yaw.

    With every term taken from :data:`YAW_INVARIANT_OBS` the policy input is the same at every
    heading, which is what makes the headings comparable. Anything else -- a world-frame
    position, a heading term -- and the per-heading numbers would measure the observation, not
    the gait.

    Args:
        observations: the env cfg's ``observations`` (observation groups).
        groups: the groups the policy reads, e.g. ``obs_groups["actor"]``.
    """
    import dataclasses

    for group in groups:
        group_cfg = getattr(observations, group)
        for field in dataclasses.fields(group_cfg):
            term = getattr(group_cfg, field.name)
            if not isinstance(term, ObservationTermCfg):
                continue
            func_name = getattr(term.func, "__name__", "")
            if func_name not in YAW_INVARIANT_OBS:
                raise ValueError(
                    f"spawn headings need yaw-invariant observations, but group {group!r} term {field.name!r} "
                    f"is {func_name!r}; allowed: {sorted(YAW_INVARIANT_OBS)}")


def _reset_root_state(env, env_ids: torch.Tensor, pose_range: dict, velocity_range: dict,
                      asset_cfg: SceneEntityCfg, yaw: torch.Tensor) -> None:
    """``reset_root_state_uniform`` with the yaw given instead of sampled from ``pose_range``."""
    asset = env.scene[asset_cfg.name]
    default_root_pose = asset.data.default_root_pose.torch[env_ids].clone()
    default_root_vel = asset.data.default_root_vel.torch[env_ids].clone()

    keys = ["x", "y", "z", "roll", "pitch"]
    ranges = torch.tensor([pose_range.get(key, (0.0, 0.0)) for key in keys], device=asset.device)
    pose = math_utils.sample_uniform(ranges[:, 0], ranges[:, 1], (len(env_ids), 5), device=asset.device)

    positions = default_root_pose[:, 0:3] + env.scene.env_origins[env_ids] + pose[:, 0:3]
    delta = math_utils.quat_from_euler_xyz(pose[:, 3], pose[:, 4], yaw)
    orientations = math_utils.quat_mul(default_root_pose[:, 3:7], delta)

    keys = ["x", "y", "z", "roll", "pitch", "yaw"]
    ranges = torch.tensor([velocity_range.get(key, (0.0, 0.0)) for key in keys], device=asset.device)
    velocities = default_root_vel + math_utils.sample_uniform(
        ranges[:, 0], ranges[:, 1], (len(env_ids), 6), device=asset.device)

    asset.write_root_pose_to_sim_index(root_pose=torch.cat([positions, orientations], dim=-1), env_ids=env_ids)
    asset.write_root_velocity_to_sim_index(root_velocity=velocities, env_ids=env_ids)


def reset_root_state_heading_grid(
    env,
    env_ids: torch.Tensor,
    pose_range: dict[str, tuple[float, float]],
    velocity_range: dict[str, tuple[float, float]],
    headings: int,
    asset_cfg: SceneEntityCfg = SceneEntityCfg("robot"),
) -> None:
    """Like ``reset_root_state_uniform``, but yaw is :func:`grid_yaw` of the env's index in its column.

    Columns are contiguous blocks of ``headings`` envs, so ``env_id % headings`` is the index inside
    the column. Both the construction-time reset and every in-rollout auto-reset come through here,
    so the heading is never reset to 0. ``pose_range`` yaw is ignored; roll and pitch stay random.

    Args:
        env: the manager-based env.
        env_ids: envs being reset.
        pose_range: position [m] and roll/pitch [rad] ranges, keys ``x y z roll pitch``.
        velocity_range: root velocity ranges, keys ``x y z roll pitch yaw``.
        headings: envs per column, which is also the number of distinct yaws.
        asset_cfg: articulation to reset.
    """
    _reset_root_state(env, env_ids, pose_range, velocity_range, asset_cfg, grid_yaw(env_ids, headings))


def reset_root_state_heading_uniform(
    env,
    env_ids: torch.Tensor,
    pose_range: dict[str, tuple[float, float]],
    velocity_range: dict[str, tuple[float, float]],
    asset_cfg: SceneEntityCfg = SceneEntityCfg("robot"),
) -> None:
    """Like ``reset_root_state_uniform``, but yaw is sampled uniformly from :data:`YAW_RANGE`.

    Training version of :func:`reset_root_state_heading_grid`: draws random yaw from the same
    interval eval discretizes. ``pose_range`` yaw is ignored; roll and pitch stay random.

    Args:
        env: the manager-based env.
        env_ids: envs being reset.
        pose_range: position [m] and roll/pitch [rad] ranges, keys ``x y z roll pitch``.
        velocity_range: root velocity ranges, keys ``x y z roll pitch yaw``.
        asset_cfg: articulation to reset.
    """
    asset = env.scene[asset_cfg.name]
    _reset_root_state(env, env_ids, pose_range, velocity_range, asset_cfg,
                      torch.empty(len(env_ids), device=asset.device).uniform_(*YAW_RANGE))
