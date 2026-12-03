# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Training provenance and evaluation resolve the robot URDF through one function."""

from pathlib import Path
from types import SimpleNamespace

from locomotion.env import experiment_urdf


def test_experiment_urdf_prefers_robot_then_module_level():
    robot_urdf = Path("robot.urdf")
    legacy_urdf = Path("legacy.urdf")
    robot = SimpleNamespace(URDF_PATH=robot_urdf)
    assert experiment_urdf(SimpleNamespace(ROBOT=robot)) == robot_urdf
    assert experiment_urdf(SimpleNamespace(URDF_PATH=legacy_urdf)) == legacy_urdf
    assert experiment_urdf(SimpleNamespace(ROBOT=robot, URDF_PATH=legacy_urdf)) == robot_urdf
    assert experiment_urdf(SimpleNamespace()) is None
