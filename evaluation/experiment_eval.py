# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Load a standalone experiment and check policy input and output order."""

from datetime import datetime
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
from uuid import uuid4

from locomotion.env import experiment_urdf, load_experiment, make_runner_cfg
from locomotion.run import asset_fingerprints
from tools.runrecord.binding import sha256_bytes, sha256_file

_REPO = Path(__file__).resolve().parents[1]


def experiment_files(checkpoint: Path, explicit: Path | None) -> tuple[Path, dict]:
    """Find the experiment in the current checkout and its Run, if available."""
    if not checkpoint.is_file():
        raise FileNotFoundError(f"Checkpoint not found: {checkpoint}")
    path = checkpoint.parent / "provenance.json"
    provenance = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if explicit is not None:
        if not explicit.is_file() or explicit.suffix != ".py":
            raise ValueError(f"--exp must identify an existing Python file: {explicit}")
        return explicit.resolve(), provenance
    entry = provenance.get("experiment")
    if not entry:
        raise ValueError("Checkpoint has no Run experiment. Supply its experiment with --exp.")
    experiment = (_REPO / entry["repo_path"] if "repo_path" in entry else Path(entry["path"])).resolve()
    if not experiment.is_file():
        raise ValueError(f"Restore the Run's experiment to {experiment}, or supply it with --exp.")
    return experiment, provenance


def experiment_task(path: Path) -> str:
    """Name the task by its path under ``experiments/``, so same-named files of two robots differ.

    A file outside ``experiments/`` (an ``--exp`` copy elsewhere) falls back to its stem.
    """
    try:
        return path.resolve().relative_to(_REPO / "experiments").with_suffix("").as_posix()
    except ValueError:
        return path.stem


def eval_dir_pattern(mode: str) -> re.Pattern:
    """Whole-name pattern of an evaluation directory for ``mode``: ``<timestamp>_<mode>_<8 hex>``."""
    return re.compile(rf"\d{{4}}-\d{{2}}-\d{{2}}_\d{{2}}-\d{{2}}-\d{{2}}_{re.escape(mode)}_[0-9a-f]{{8}}")


def eval_dir_name(mode: str) -> str:
    """Name a new evaluation directory; the one place both entry points take it from."""
    return f"{datetime.now():%Y-%m-%d_%H-%M-%S}_{mode}_{uuid4().hex[:8]}"


def check_output_dir(output_dir: Path, checkpoint: Path, mode: str) -> Path:
    """Require ``<checkpoint dir>/evaluation/<eval dir name for mode>/metrics`` and return it resolved.

    Both sides are resolved first and the evaluation directory name must match as a whole, so a
    stray directory, a wrong mode or a lookalike name (``foo_robust_bar``) cannot stand in.
    """
    out = output_dir.resolve()
    root = (checkpoint.parent / "evaluation").resolve()
    if out.name != "metrics" or out.parent.parent != root or not eval_dir_pattern(mode).fullmatch(out.parent.name):
        raise ValueError(
            f"--output-dir must be {root}{os.sep}<timestamp>_{mode}_<id>{os.sep}metrics, got {out}. "
            "Omit it to use the default."
        )
    return out


def experiment_source(checkpoint: Path, files: tuple[Path, dict]) -> dict:
    """Identify the workspace experiment and compare its bytes with the Run copy."""
    path, provenance = files
    digest = sha256_bytes(path.read_bytes())
    copy = provenance.get("experiment", {}).get("copy")
    saved_digest = sha256_file(checkpoint.parent / copy) if copy else None
    return {"path": str(path), "sha256": digest,
            "matches_run_copy": digest == saved_digest if saved_digest is not None else None}


def _yaml_loader():
    import yaml

    class ConfigLoader(yaml.FullLoader):
        pass

    ConfigLoader.add_constructor(
        "tag:yaml.org,2002:python/object/apply:builtins.slice",
        lambda loader, node: slice(*loader.construct_sequence(node)),
    )
    return ConfigLoader


def resolved_config(path: Path) -> dict:
    """Read a saved Isaac Lab config including its unresolved scene indices."""
    import yaml

    return yaml.load(path.read_text(encoding="utf-8"), Loader=_yaml_loader())


def _normalize_yaml(data: dict) -> dict:
    """Normalize an in-memory config dict through the same YAML round trip as ``dump_yaml``."""
    import yaml

    dumped = yaml.dump(data, default_flow_style=False, sort_keys=False)
    return yaml.load(dumped, Loader=_yaml_loader())


def _inference_subset(env: dict, runner: dict) -> dict:
    """Extract training-time inference parameters that change rollout dynamics."""
    return {
        "robot": env["scene"]["robot"],
        "actions": env["actions"],
        "observations": env["observations"],
        "sim_dt": env["sim"]["dt"],
        "decimation": env["decimation"],
        "clip_actions": runner.get("clip_actions"),
        "obs_groups": runner.get("obs_groups"),
        "actor": runner.get("actor"),
    }


def check_inference_config(checkpoint: Path, env_cfg, runner_cfg, *,
                           provenance: dict | None = None, allow_drift: bool = False) -> dict:
    """Compare training-mode inference parameters against the Run's ``resolved_cfg.yaml``."""
    config_path = checkpoint.parent / "resolved_cfg.yaml"
    if provenance is None:
        prov_path = checkpoint.parent / "provenance.json"
        provenance = json.loads(prov_path.read_text(encoding="utf-8")) if prov_path.is_file() else {}
    if not config_path.is_file():
        if provenance.get("experiment"):
            message = f"Training Run is missing resolved_cfg.yaml: {config_path}"
            if not allow_drift:
                raise ValueError(f"{message}. Restore it or pass --allow-drift.")
            print(f"Allowing evaluation without resolved_cfg.yaml: {message}", file=sys.stderr, flush=True)
            return {"status": "missing", "allow_drift": True, "reason": message}
        return {"status": "unavailable", "reason": "resolved_cfg.yaml not found"}
    saved = resolved_config(config_path)
    expected = _inference_subset(saved["env"], saved["runner"])
    actual = _normalize_yaml(_inference_subset(env_cfg.to_dict(), runner_cfg.to_dict()))
    try:
        _require_match(expected, actual, "Training inference config")
    except ValueError as exc:
        if not allow_drift:
            raise ValueError(f"{exc}. Restore the training config or pass --allow-drift.") from None
        print(f"Allowing inference config drift: {exc}", file=sys.stderr, flush=True)
        return {"status": "drifted", "allow_drift": True, "diff": str(exc)}
    return {"status": "matched", "allow_drift": bool(allow_drift)}


def height_scanner_prim_path(env_cfg, experiment) -> str:
    """Resolve the evaluation height-scanner mount prim from ``experiment.ROBOT``."""
    robot = getattr(experiment, "ROBOT", None)
    root_prim = getattr(robot, "ROOT_BODY_PRIM", "Geometry/base_link")
    return f"{env_cfg.scene.robot.prim_path}/{root_prim}"


def configurations(files: tuple[Path, dict], *, play: bool = False,
                   checkpoint: Path | None = None, allow_drift: bool = False):
    """Construct fresh environment and runner configs for a checkpoint."""
    path, provenance = files
    experiment = load_experiment(path)
    train_env_cfg = experiment.make_env_cfg()
    runner_cfg = make_runner_cfg(experiment)
    config_check = (
        check_inference_config(checkpoint, train_env_cfg, runner_cfg,
                               provenance=provenance, allow_drift=allow_drift)
        if checkpoint is not None
        else {"status": "unavailable", "reason": "checkpoint not provided"}
    )
    env_cfg = experiment.make_env_cfg(play=True) if play else train_env_cfg
    urdf = experiment_urdf(experiment)
    assets = asset_fingerprints(env_cfg.scene.robot.spawn.usd_path, urdf)
    for kind, asset in provenance.get("assets", {}).items():
        current = assets.get(kind, {})
        for key in ("sha256", "dependencies"):
            if key in asset and (asset[key] is None or asset[key] != current.get(key)):
                raise ValueError(f"{kind.upper()} {key} differs from the training Run: {current.get('path')}")
    return env_cfg, runner_cfg, assets, config_check, experiment


def spawn_headings(protocol: dict) -> int:
    """Headings per column the protocol declares, 0 when every env spawns at yaw 0."""
    return int((protocol.get("suite_layout") or {}).get("headings") or 0)


def spawn_yaws(protocol: dict, num_envs: int, device: str):
    """Per-env spawn yaw [rad] as a tensor, or None when the protocol spawns every env at yaw 0."""
    headings = spawn_headings(protocol)
    if not headings:
        return None
    import torch
    from locomotion.events import grid_yaw

    return grid_yaw(torch.arange(num_envs, device=device), headings)


def recovery_push(protocol: dict, *, mode: str, seed: int, num_envs: int, device: str, step_dt: float):
    """The robust recovery push as ``(step, kick_mps, directions)``; None in nominal or when undeclared.

    The direction is world-frame by construction; under spawn headings it is rotated into each env's
    spawn frame, or eight headings would meet eight different body-relative pushes.
    """
    if mode != "robust" or "recovery_push" not in protocol.get("robust", {}):
        return None
    from evaluation.components import recovery

    cfg = protocol["robust"]["recovery_push"]
    directions = recovery.make_kick_directions(num_envs, seed, device, spawn_yaws(protocol, num_envs, device))
    return int(round(float(cfg["t"]) / step_dt)), float(cfg["kick_mps"]), directions


def perturbation_reference(protocol: dict, push, *, mode: str, seed: int) -> dict | None:
    """The robust push as applied: step, kick magnitude, direction seed and horizon.

    A robust protocol that declares no ``recovery_push`` applied no perturbation; that is recorded as
    'unknown' rather than left empty, so such a run cannot read as comparable to a pushed one. Under
    spawn headings each direction is rotated into its env's spawn frame; a yaw-0 protocol records no
    frame because world and body are the same frame there. ``eval.json`` and ``matrix.json`` both
    take this record, so the two cannot drift apart.
    """
    if mode != "robust":
        return None
    from evaluation import record

    push_cfg = (protocol.get("robust") or {}).get("recovery_push") or {}
    reference = {
        "t": push_cfg.get("t", record.UNKNOWN),
        "kick_mps": push_cfg.get("kick_mps", record.UNKNOWN),
        "direction_seed": seed,
        "num_steps": int(push[0]) if push is not None else record.UNKNOWN,
    }
    if spawn_headings(protocol):
        reference["direction_frame"] = "spawn_body"
    return reference


def prepare_env(protocol: dict, *, files, checkpoint: Path, checkpoint_sha256: str | None, allow_drift: bool,
                mode: str, seed: int, device: str | None = None, terrains: list[str] | None = None,
                envs_per_terrain: int | None = None):
    """Load the experiment and apply the evaluation protocol.

    Shared by ``eval.py`` and the video recorder so both build the same env. ``terrains`` is the
    resolved column selection (None = every column). Suite and Kit-dependent imports stay inside the
    function: this module is imported before the app launches.

    Returns:
        ``(env_cfg, agent_cfg, suite_cfg_digest, pinned_checkpoint, assets, config_check)``.
    """
    from evaluation import cfg_snapshot, suites
    from evaluation.components.dr_controller import apply_eval_mode

    env_cfg, agent_cfg, assets, config_check, experiment = configurations(
        files, checkpoint=checkpoint, allow_drift=allow_drift,
    )
    stream, binding = checkpoint_snapshot(checkpoint, checkpoint_sha256)
    pinned_checkpoint = stream, binding, checkpoint_signature(stream, binding)

    suite_factory = suites.SUITES[protocol["suite"]][1]
    num_cols = len(terrains) if terrains is not None else int(protocol["suite_layout"]["num_cols"])
    if envs_per_terrain is None:
        envs_per_terrain = int(protocol["suite_layout"]["envs_per_terrain"])

    env_cfg.scene.terrain = suite_factory()
    if terrains is not None:
        suites.select_terrains(env_cfg.scene.terrain, terrains)
    suites.bind_head_ground_to_terrain(env_cfg)
    env_cfg.scene.num_envs = envs_per_terrain * num_cols
    env_cfg.episode_length_s = float(protocol["episode_length_s"])
    env_cfg.seed = seed
    if env_cfg.curriculum is not None:
        env_cfg.curriculum.terrain_levels = None  # fixed suite: no terrain roaming
    if device is not None:
        env_cfg.sim.device = device
    apply_eval_mode(env_cfg, mode)
    # Spawn headings, given at the event layer: both the construction-time reset and every in-rollout
    # auto-reset come through ``reset_base``, so the heading survives the auto-reset that a reset-after
    # pose write would miss. Swapped after ``configurations`` above, which is where the drift check
    # runs: events are not inference config, and the yaw grid is the protocol's, not the experiment's.
    headings = spawn_headings(protocol)
    if headings:
        if headings != envs_per_terrain:
            raise ValueError(f"headings={headings} must equal envs_per_terrain={envs_per_terrain}")
        from locomotion.events import require_yaw_invariant, reset_root_state_heading_grid

        require_yaw_invariant(env_cfg.observations, agent_cfg.obs_groups.get("actor", []))
        env_cfg.events.reset_base.func = reset_root_state_heading_grid
        env_cfg.events.reset_base.params["headings"] = headings
    from isaaclab.sensors import RayCasterCfg, patterns

    # Evaluation-only ground clearance at the root XY. It stays outside the policy inputs.
    env_cfg.scene.height_scanner = RayCasterCfg(
        prim_path=height_scanner_prim_path(env_cfg, experiment),
        offset=RayCasterCfg.OffsetCfg(pos=(0.0, 0.0, 20.0)),
        ray_alignment="world", mesh_prim_paths=["/World/ground"],
        pattern_cfg=patterns.GridPatternCfg(resolution=0.1, size=(0.0, 0.0)),
    )
    # The suite as the harness built it, digestible before the simulator starts: the check that can
    # refuse a wrong ground without paying for an app launch.
    suite_cfg_digest = cfg_snapshot.digest(cfg_snapshot.snapshot(env_cfg.scene.terrain))
    return env_cfg, agent_cfg, suite_cfg_digest, pinned_checkpoint, assets, config_check


def checkpoint_snapshot(checkpoint: Path, expected_sha256: str | None = None) -> tuple[BytesIO, dict]:
    """Pin the exact bytes used for signature checks and inference in this process."""
    with checkpoint.open("rb") as handle:
        content = handle.read()
        stat = os.fstat(handle.fileno())
    digest = sha256_bytes(content)
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError(f"Checkpoint changed before loading: {checkpoint}")
    return BytesIO(content), {
        "path": str(checkpoint), "resolved": str(checkpoint.resolve()), "sha256": digest,
        "size": len(content), "mtime": round(stat.st_mtime, 6),
    }


def checkpoint_signature(checkpoint: BytesIO, binding: dict) -> dict:
    """Read the embedded signature or the signature measured once for a legacy checkpoint."""
    import torch

    payload = torch.load(checkpoint, map_location="cpu", weights_only=True)
    signature = (payload.get("infos") or {}).get("interface_signature")
    if signature is not None:
        return signature
    path = Path(binding["path"])
    sidecar = path.with_suffix(path.suffix + ".interface.json")
    if not sidecar.is_file():
        raise ValueError(f"Checkpoint has no interface signature. Expected legacy signature: {sidecar}")
    record = json.loads(sidecar.read_text(encoding="utf-8"))
    if record["sha256"] != binding["sha256"]:
        raise ValueError(f"Legacy interface signature belongs to a different checkpoint: {sidecar}")
    return record["interface_signature"]


def check_signature(expected: dict, actual: dict) -> None:
    """Reject the first ordered observation or action mismatch before loading policy weights."""
    _require_match(expected, actual, "Checkpoint interface")


def _require_match(expected, actual, path: str) -> None:
    if isinstance(expected, dict) and isinstance(actual, dict):
        for key in expected:
            if key not in actual:
                raise ValueError(f"{path}.{key} is missing")
            _require_match(expected[key], actual[key], f"{path}.{key}")
        unexpected = next((key for key in actual if key not in expected), None)
        if unexpected is not None:
            raise ValueError(f"{path}.{unexpected} was not in the saved definition")
    elif isinstance(expected, list) and isinstance(actual, list):
        for index, (left, right) in enumerate(zip(expected, actual)):
            _require_match(left, right, f"{path}[{index}]")
        if len(expected) != len(actual):
            index = min(len(expected), len(actual))
            raise ValueError(f"{path}[{index}] mismatch: expected length {len(expected)}, got {len(actual)}")
    elif expected != actual:
        raise ValueError(f"{path} mismatch: expected {expected!r}, got {actual!r}")
