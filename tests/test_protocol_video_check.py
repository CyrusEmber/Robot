# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Offline check for ``evaluate.py::_protocol_video_problem``: every way a protocol-line matrix can be incomplete must be named."""

import copy
import pathlib

from evaluation.evaluate import _protocol_video_problem

STEPS = 1500
VIEWS = ("side", "front", "rear_oblique")


def _fixture(root: pathlib.Path):
    def clip(name: str) -> str:
        path = root / name
        path.write_bytes(b"x")
        return str(path)

    cells = [{"terrain": "flat", "view": v, "frames": STEPS, "clip": clip(f"flat_protocol_{v}.mp4")} for v in VIEWS]
    failure = [{"view": v, "env": 4, "frames": 633, "clip": clip(f"fail_env4_base_contact_{v}.mp4")} for v in VIEWS]
    per_env = [
        {"env": 3, "first_done": STEPS - 1, "failed": False, "terminations": ["time_out"]},
        {"env": 4, "first_done": 633, "failed": True, "terminations": ["base_contact"]},
        {"env": 7, "first_done": 633, "failed": True, "terminations": ["base_contact"]},
    ]
    report = {"conditions": {"metrics": {"num_steps": STEPS}}, "report_only": {"per_env": per_env}}
    return {"cells": cells, "failure_clips": failure}, report


def _no_failure_clips(matrix, report):
    matrix["failure_clips"] = []


def _failure_clip_renders_respawn(matrix, report):
    matrix["failure_clips"][0]["frames"] = 634


def _wrong_env(matrix, report):
    for shot in matrix["failure_clips"]:
        shot["env"] = 7


def _short_whole_clip(matrix, report):
    matrix["cells"][0]["frames"] = STEPS - 1


def _clip_missing_on_disk(matrix, report):
    pathlib.Path(matrix["cells"][1]["clip"]).unlink()


def _missing_view(matrix, report):
    matrix["cells"].pop()


def _clips_without_a_failure(matrix, report):
    for row in report["report_only"]["per_env"]:
        row["failed"] = False


def _failure_not_reproduced(matrix, report):
    matrix["failure_clips"][1]["not_reproduced"] = True


def test_complete_matrix_passes(tmp_path):
    matrix, report = _fixture(tmp_path)
    assert _protocol_video_problem(matrix, report, ["flat"]) is None
    assert _protocol_video_problem(matrix, None, ["flat"]) is None


def test_no_failed_env_means_no_failure_clips(tmp_path):
    matrix, report = _fixture(tmp_path)
    matrix["failure_clips"] = []
    for row in report["report_only"]["per_env"]:
        row["failed"] = False
    assert _protocol_video_problem(matrix, report, ["flat"]) is None


def test_each_gap_is_named(tmp_path):
    cases = (_no_failure_clips, _failure_clip_renders_respawn, _wrong_env, _short_whole_clip,
             _clip_missing_on_disk, _missing_view, _clips_without_a_failure, _failure_not_reproduced)
    for case in cases:
        root = tmp_path / case.__name__
        root.mkdir()
        matrix, report = _fixture(root)
        case(matrix, report)
        assert _protocol_video_problem(copy.deepcopy(matrix), report, ["flat"]) is not None, case.__name__
