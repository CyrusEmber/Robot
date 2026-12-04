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

import yaml

from evaluation.experiment_eval import eval_dir_name, experiment_files, experiment_source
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


def _resolve_terrains(protocol: str, cli_value: str | None) -> list[str]:
    """Resolve ``--terrains`` to column names.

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
        return []
    default = (spec.get("suite_layout") or {}).get("default_terrains") or columns
    unknown = [t for t in default if t not in columns]
    if unknown:
        raise ValueError(f"protocol {protocol} default_terrains {unknown} not in suite columns {columns}")

    if cli_value is not None:
        return suites.resolve_terrains(cli_value, columns)
    if sys.stdin.isatty():
        print(f"Terrain columns of suite ({len(columns)}): {', '.join(columns)}")
        try:
            answer = input(f"Terrains to evaluate [{','.join(default)}]: ").strip()
        except EOFError:
            answer = ""
        if answer:
            return suites.resolve_terrains(answer, columns)
    print(f"Terrains: {','.join(default)} (default)", flush=True)
    return list(default)


def _protocol_video_problem(matrix: dict, report: dict | None, terrains: list[str]) -> str | None:
    """Why a protocol-line matrix is incomplete, or None.

    ``report`` is eval.json; without it (metrics failed) only the whole-episode clips are counted.
    """
    from evaluation.video_matrix import failure_stem, first_failed

    cells = matrix["cells"]
    clips = [Path(cell["clip"]) for cell in cells]
    if len(set(clips)) != 3 * len(terrains) or {cell["terrain"] for cell in cells} != set(terrains):
        return f"expected 3 clips on each of {sorted(terrains)}, got {len(set(clips))}"
    shots = matrix.get("failure_clips", [])
    if not all(file.is_file() for file in clips + [Path(shot["clip"]) for shot in shots]):
        return "a recorded clip is missing on disk"
    stale = [shot["clip"] for shot in shots if shot.get("not_reproduced")]
    if stale:
        return f"failure replay did not end at eval.json's first_done (not_reproduced): {stale}"
    if report is None:
        return None
    num_steps = report["conditions"]["metrics"]["num_steps"]
    short = [cell["clip"] for cell in cells if cell["frames"] != num_steps]
    if short:
        return f"whole-episode clips must have {num_steps} frames: {short}"
    row = first_failed(report["report_only"]["per_env"])
    if row is None:
        return "failure clips recorded but eval.json has no failed env" if shots else None
    stem = failure_stem(row)
    if len(shots) != 3 or any(shot["env"] != row["env"] or shot["frames"] != row["first_done"]
                              or not Path(shot["clip"]).name.startswith(stem) for shot in shots):
        return f"expected 3 failure clips of {row['first_done']} frames on env {row['env']} ({stem})"
    return None


def evaluate(checkpoint: Path, protocol: str = "locomotion_eval_v5", mode: str = "robust", *, exp: Path | None = None,
             seed: int = 123, device: str | None = None, allow_drift: bool = False,
             terrains: str | None = None) -> int:
    """Collect metrics and video, returning nonzero if either child fails.

    ``--terrains`` reaches both children as resolved. The video replays the same protocol, mode and
    seed (3 cameras per column, plus a failure replay of the first failed env when metrics succeeded),
    and the clip check counts those clips, not the constant-speed matrix.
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
    terrain_names = _resolve_terrains(protocol, terrains)

    output = checkpoint.parent / "evaluation" / eval_dir_name(mode)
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

    eval_json = metrics_dir / "eval.json"
    report = json.loads(eval_json.read_text(encoding="utf-8")) if metrics_code == 0 and eval_json.is_file() else None
    video_args = ["--protocol", protocol, "--mode", mode]
    if terrain_names:
        video_args += ["--terrains", ",".join(terrain_names)]
    if report is not None:
        video_args += ["--eval-json", str(eval_json)]
    video_code = _run([sys.executable, str(_REPO / "evaluation/video_matrix.py"), *common,
                       *experiment, "--out_dir", str(video_dir), *video_args], video_dir, "video.log")
    matrix_path = video_dir / "matrix.json"
    if video_code == 0 and matrix_path.is_file():
        matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
        problem = _protocol_video_problem(matrix, report, terrain_names)
        if problem is None:
            print(f"Video matrix: {matrix_path}", flush=True)
        else:
            video_code = 1
            print(f"Incomplete video matrix: {problem}. See {matrix_path}", file=sys.stderr)
    else:
        video_code = video_code or 1
        print(f"Recording failed or produced no matrix. See {video_dir / 'video.log'}", file=sys.stderr)
    return metrics_code or video_code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ckpt", type=Path, required=True)
    parser.add_argument("--protocol", choices=PROTOCOLS, default="locomotion_eval_v5")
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
