# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Evaluation output directory: mode in the name, and --output-dir restricted to the default shape."""

from pathlib import Path

import pytest

from evaluation.experiment_eval import check_output_dir, eval_dir_name, eval_dir_pattern

STAMP = "2026-12-04_10-20-30"


@pytest.fixture
def ckpt(tmp_path: Path) -> Path:
    run = tmp_path / "run"
    run.mkdir()
    return run / "model_0.pt"


def test_names_carry_their_own_mode():
    nominal, robust = eval_dir_name("nominal"), eval_dir_name("robust")
    assert eval_dir_pattern("nominal").fullmatch(nominal) and "_nominal_" in nominal
    assert eval_dir_pattern("robust").fullmatch(robust) and "_robust_" in robust
    assert not eval_dir_pattern("robust").fullmatch(nominal)


def test_default_shape_is_accepted(ckpt):
    out = ckpt.parent / "evaluation" / f"{STAMP}_robust_0123abcd" / "metrics"
    assert check_output_dir(out, ckpt, "robust") == out.resolve()


@pytest.mark.parametrize("rel", [
    "../elsewhere/metrics",
    "../diagnose/foo/metrics",
    "evaluation/foo_robust_bar/metrics",
    f"evaluation/{STAMP}_robust_0123abcd",
    f"evaluation/{STAMP}_nominal_0123abcd/metrics",
    f"evaluation/{STAMP}_robust_0123abcd/other",
    f"evaluation/x/{STAMP}_robust_0123abcd/metrics",
    f"evaluation/{STAMP}_robust_0123abcdef/metrics",
])
def test_other_shapes_are_rejected(ckpt, rel):
    with pytest.raises(ValueError, match="--output-dir"):
        check_output_dir(ckpt.parent / rel, ckpt, "robust")
