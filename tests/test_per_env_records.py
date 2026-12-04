# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Offline check for ``eval.py::_per_env_records``: the ``failed`` criterion and the row shape."""

import ast
import pathlib

import torch

_EVAL = pathlib.Path(__file__).resolve().parents[1] / "evaluation" / "eval.py"


def _load():
    tree = ast.parse(_EVAL.read_text(encoding="utf-8"))
    fns = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_per_env_records"]
    assert len(fns) == 1, "_per_env_records must exist in eval.py"
    namespace: dict = {}
    exec(compile(ast.Module(body=fns, type_ignores=[]), "eval.py", "exec"), namespace)
    return namespace["_per_env_records"]


def test_failed_matches_early_terminations_criterion():
    steps = 1500
    first_done = torch.tensor([1499, steps, 650, 621])
    terms = {0: ["time_out"], 2: ["base_contact"], 3: ["base_contact"]}
    rows = _load()(first_done, terms, [0.0, 0.5, 1.0, 1.5], steps)

    assert [r["failed"] for r in rows] == [False, False, True, True]
    assert sum(r["failed"] for r in rows) == int((first_done < steps - 1).sum())
    assert [r["first_done"] for r in rows] == [1499, steps, 650, 621]
    assert [r["env"] for r in rows] == [0, 1, 2, 3]
    assert rows[3]["spawn_yaw"] == 1.5
    assert rows[3]["terminations"] == ["base_contact"]
    assert rows[1]["terminations"] == [], "a never-terminated env has no termination name"
