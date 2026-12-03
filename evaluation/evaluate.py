# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Run checkpoint metrics and the labeled video matrix in separate simulator processes."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

import yaml

from evaluation.experiment_eval import experiment_files, experiment_source
from tools.runrecord.binding import sha256_file

_REPO = Path(__file__).resolve().parents[1]
PROTOCOLS = tuple(sorted(path.stem for path in Path(__file__).with_name("protocols").glob("*.yaml")))


def _run(command: list[str], output: Path, log_name: str) -> int:
    output.mkdir(parents=True, exist_ok=True)
    receipt = {"command": command, "cwd": str(_REPO), "started_at": datetime.now(timezone.utc).isoformat()}
    code = 1
    try:
        with (output / log_name).open("x", encoding="utf-8") as log:
            code = subprocess.run(command, cwd=_REPO, stdout=log, stderr=subprocess.STDOUT).returncode
    finally:
        receipt.update(ended_at=datetime.now(timezone.utc).isoformat(), exit_code=code)
        (output / "execution.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return code


def _resolve_terrains(protocol: str, cli_value: str | None) -> tuple[list[str], bool]:
    """Resolve ``--terrains`` to column names; the bool says the user picked them explicitly.

    Without a value the protocol's ``suite_layout.default_terrains`` is used, else every column.
    On a terminal the columns are listed and Enter keeps that default; not on a terminal, nothing
    blocks and the default is printed.
    """
    with (_REPO / "evaluation" / "protocols" / f"{protocol}.yaml").open(encoding="utf-8") as f:
        spec = yaml.safe_load(f)
    from evaluation import suites

    columns = suites.SUITES[spec["suite"]][0] if spec.get("suite") in suites.SUITES else None
    if columns is None:
        if cli_value is not None:
            raise ValueError(f"protocol {protocol} has no terrain suite; --terrains is not applicable")
        return [], False
    default = (spec.get("suite_layout") or {}).get("default_terrains") or columns
    unknown = [t for t in default if t not in columns]
    if unknown:
        raise ValueError(f"protocol {protocol} default_terrains {unknown} not in suite columns {columns}")

    if cli_value is not None:
        return suites.resolve_terrains(cli_value, columns), True
    if sys.stdin.isatty():
        print(f"Terrain columns of suite ({len(columns)}): {', '.join(columns)}")
        try:
            answer = input(f"Terrains to evaluate [{','.join(default)}]: ").strip()
        except EOFError:
            answer = ""
        if answer:
            return suites.resolve_terrains(answer, columns), True
    print(f"Terrains: {','.join(default)} (default)", flush=True)
    return list(default), False


def evaluate(checkpoint: Path, protocol: str = "locomotion_eval_v3", mode: str = "robust", *, exp: Path | None = None,
             seed: int = 123, device: str | None = None, allow_drift: bool = False,
             terrains: str | None = None) -> int:
    """Collect metrics and video, returning nonzero if either child fails.

    ``--terrains`` reaches the metrics as resolved. The video gets it only when it was picked
    explicitly (on the command line or at the terminal prompt); otherwise the video keeps its own
    default of the recipe's plane, and the clip check expects exactly that one ground.
    """
    checkpoint = checkpoint.resolve()
    source = experiment_source(checkpoint, experiment_files(checkpoint, exp))
    if source["matches_run_copy"] is False:
        print(f"Experiment differs from the training Run copy. Using workspace file: {source['path']}",
              file=sys.stderr, flush=True)
    checkpoint_sha = sha256_file(checkpoint)
    if checkpoint_sha is None:
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint}")
    if protocol not in PROTOCOLS:
        raise ValueError(f"Unknown evaluation protocol: {protocol}")
    terrain_names, user_picked = _resolve_terrains(protocol, terrains)

    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    output = checkpoint.parent / "evaluation" / f"{timestamp}_{uuid4().hex[:8]}"
    output.mkdir(parents=True)
    print(f"Evaluation directory: {output}", flush=True)
    metrics_dir, video_dir = output / "metrics", output / "video"
    common = ["--ckpt", str(checkpoint), "--checkpoint-sha256", checkpoint_sha,
              "--seed", str(seed), "--viz", "none"]
    if device is not None:
        common += ["--device", device]
    if allow_drift:
        common += ["--allow-drift"]
    experiment = ["--exp", str(exp.resolve())] if exp is not None else []

    metrics_args = ["--terrains", ",".join(terrain_names)] if terrain_names else []
    metrics_code = _run([sys.executable, str(_REPO / "evaluation/eval.py"), *common, *experiment,
                         "--protocol", protocol, "--mode", mode, "--output-dir", str(metrics_dir),
                         *metrics_args],
                        metrics_dir, "eval.log")
    if metrics_code == 0 and (metrics_dir / "eval.json").is_file():
        report = json.loads((metrics_dir / "eval.json").read_text(encoding="utf-8"))
        print(json.dumps(report["global"], ensure_ascii=False, indent=2), flush=True)
        clearance = report.get("report_only", {}).get("fall_clearance")
        if clearance and clearance.get("missing_reason"):
            print(f"Fall rate: {clearance['missing_reason']}", flush=True)
    else:
        metrics_code = metrics_code or 1
        print(f"Evaluation failed or produced no report. See {metrics_dir / 'eval.log'}", file=sys.stderr)

    video_args = ["--terrains", ",".join(terrain_names)] if user_picked and terrain_names else []
    video_code = _run([sys.executable, str(_REPO / "evaluation/video_matrix.py"), *common,
                       *experiment, "--out_dir", str(video_dir), *video_args], video_dir, "video.log")
    matrix_path = video_dir / "matrix.json"
    # the grounds the video was asked for: the picked columns, else the recipe's own plane
    video_terrains = set(terrain_names) if user_picked and terrain_names else {"plane"}
    if video_code == 0 and matrix_path.is_file():
        matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
        clips = [Path(cell["clip"]) for cell in matrix["cells"]]
        grids = [Path(grid) for grid in matrix.get("grids", [])]
        # one grid per terrain (at most three speeds a page); nine clips per terrain. The names are
        # checked too: a plane and a flat-column board both give nine clips and one grid.
        expected_clips, expected_grids = 9 * len(video_terrains), len(video_terrains)
        shot = {cell["terrain"] for cell in matrix["cells"]}
        if (len(set(clips)) == expected_clips and len(grids) == expected_grids and shot == video_terrains
                and all(file.is_file() for file in clips + grids)):
            print(f"Video matrix: {matrix_path}", flush=True)
        else:
            video_code = 1
            print(f"Incomplete video matrix: expected {expected_clips} clips on {sorted(video_terrains)} and "
                  f"{expected_grids} grids, got {len(set(clips))} clips on {sorted(shot)} and {len(grids)} "
                  f"grids. See {matrix_path}", file=sys.stderr)
    else:
        video_code = video_code or 1
        print(f"Recording failed or produced no matrix. See {video_dir / 'video.log'}", file=sys.stderr)
    return metrics_code or video_code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ckpt", type=Path, required=True)
    parser.add_argument("--protocol", choices=PROTOCOLS, default="locomotion_eval_v3")
    parser.add_argument("--mode", choices=("robust", "nominal"), default="robust")
    parser.add_argument("--exp", type=Path)
    parser.add_argument("--seed", type=int, default=123)
    parser.add_argument("--device")
    parser.add_argument("--allow-drift", action="store_true",
                        help="Allow evaluation when training-time inference config differs from the Run.")
    parser.add_argument("--terrains", help="Comma-separated suite columns, or 'all'. Defaults to the protocol's "
                                           "suite_layout.default_terrains, else all.")
    args = parser.parse_args()
    try:
        return evaluate(args.ckpt, args.protocol, args.mode, exp=args.exp, seed=args.seed,
                        device=args.device, allow_drift=args.allow_drift, terrains=args.terrains)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
