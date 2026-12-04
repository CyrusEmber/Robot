# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause
"""Replay an evaluation protocol on video: three camera views per replay, plus the first failure.

The env is built the way ``eval.py`` builds it (``experiment_eval.prepare_env``: same protocol,
mode, seed, terrain columns, spawn headings), and the protocol's whole command timeline is played,
turning segments included; ``--mode robust`` adds the protocol's recovery push. Each terrain column
is one replay: three cameras (side, front, rear_oblique) follow that column's first env for the
full episode, every other env is hidden, and the cameras are read with one app update per step.

Given ``--eval-json`` (the ``eval.json`` of the same protocol, mode and seed), the first failed env in
``report_only.per_env`` (smallest ``first_done``, lowest index on a tie) gets one more replay. It
stops after the frame of step ``first_done - 1``: the step ``first_done`` is the auto-reset respawn
and is never rendered, so the clip has ``first_done`` frames. A replay whose first_done differs from
``eval.json`` is kept and marked ``not_reproduced``. Only terminated envs are recorded; a
never-recovered env that did not terminate is not. Without ``--eval-json`` no failure clip is shot.

This is a camera, not a judge. It writes mp4 plus the conditions each clip was shot under, and
**no verdict**: the frozen protocols under ``protocols/`` keep their meaning because nothing here
scores anything.
"""

from __future__ import annotations

import argparse
from importlib.util import find_spec
import json
import math
import os
import pathlib
import sys
import traceback

_REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))

DEFAULT_OUT_DIR = pathlib.Path(__file__).resolve().parent / "videos"
#: Chase-camera offsets from the robot root [m], in the robot's spawn frame (+x = ahead). Each
#: view is one camera prim that ``replay`` re-aims every step, so these offsets stay fixed while
#: the robot moves. To change a camera position, edit this table.
DEFAULT_VIEWS = {
    "side": (0.0, -5.0, 1.4),
    "front": (5.0, 0.0, 1.6),
    "rear_oblique": (-4.0, -3.0, 2.2),
}


def selected_views(args) -> dict:
    """Return the camera offsets [m] named by ``--views``."""
    names = [name.strip() for name in args.views.split(",") if name.strip()]
    if not names or len(set(names)) != len(names) or any(name not in DEFAULT_VIEWS for name in names):
        raise SystemExit(f"--views takes unique names from {','.join(DEFAULT_VIEWS)}")
    return {name: DEFAULT_VIEWS[name] for name in names}


def follow_view(root, yaw: float, eye_off, lookat_off) -> tuple[tuple, tuple]:
    """World ``(eye, target)`` for one frame: the offsets rotated into the robot's spawn frame.

    Rotating by the *spawn* yaw rather than the live one keeps the shot steady -- a chase camera
    that re-aims with every yaw wobble is a worse record of the gait than one that holds still.
    """
    ca, sa = math.cos(yaw), math.sin(yaw)

    def place(offset):
        return (float(root[0]) + offset[0] * ca - offset[1] * sa,
                float(root[1]) + offset[0] * sa + offset[1] * ca,
                float(root[2]) + offset[2])

    return place(eye_off), place(lookat_off)


def replay(args, protocol: dict, selection, views: dict, *, stem: str, column: int | None = None,
           env: int | None = None, frames: int | None = None) -> list[dict]:
    """One protocol replay, one clip per view; Kit must already be up.

    The env is built the way ``eval.py`` builds it (``prepare_env``, same seed, same order), every
    other env is hidden, and the cameras are read with one app update per step. ``column`` follows
    that column's first env for the whole episode. ``env`` follows that env and renders ``frames``
    frames (steps 0 to ``frames - 1``); the step ``frames`` is advanced once more, unrendered, only
    to check that the env terminates there -- its picture would be the auto-reset respawn.
    """
    import imageio
    import omni.usd
    import torch
    from pxr import UsdGeom

    from evaluation import suites
    from evaluation.components import recovery as recovery_mod
    from evaluation.components.command_player import CommandPlayer
    from evaluation.components.multi_camera import MultiCameraCapture
    from evaluation.experiment_eval import (
        check_signature, perturbation_reference, prepare_env, recovery_push, spawn_yaws,
    )
    from locomotion.env import load_policy, make_env, wrap_env
    from locomotion.run import interface_signature

    env_cfg, agent_cfg, _, (stream, binding, expected), _, config_check = prepare_env(
        protocol, files=args.experiment_files, checkpoint=pathlib.Path(args.checkpoint).resolve(),
        checkpoint_sha256=args.checkpoint_sha256, allow_drift=args.allow_drift, mode=args.mode,
        seed=args.seed, device=args.sim_device, terrains=selection)
    args.experiment_source["config_check"] = config_check
    suites.pin_ground(protocol["suite"])
    gym_env = make_env(env_cfg)
    wrapper = wrap_env(gym_env, agent_cfg)
    try:
        live = gym_env.unwrapped
        check_signature(expected, interface_signature(live))
        agent_cfg.seed = args.seed
        policy = load_policy(wrapper, agent_cfg, stream, live.device)
        step_dt = live.step_dt
        num_steps = int(round(float(protocol["episode_length_s"]) / step_dt))
        player = CommandPlayer(protocol["command_timeline"], live.num_envs, live.device)
        cmd_term = live.command_manager.get_term("base_velocity")
        robot = live.scene["robot"]
        termination = live.termination_manager

        yaws = spawn_yaws(protocol, live.num_envs, live.device)
        if yaws is None:
            yaws = torch.zeros(live.num_envs, device=live.device)
        push = recovery_push(protocol, mode=args.mode, seed=args.seed, num_envs=live.num_envs,
                             device=live.device, step_dt=step_dt)
        # the same record eval.json carries as conditions.perturbation
        perturbation = perturbation_reference(protocol, push, mode=args.mode, seed=args.seed)
        target = env if env is not None else int((live.scene.terrain.terrain_types == column).nonzero()[0])
        yaw = float(yaws[target])

        stage = omni.usd.get_context().get_stage()
        for other in range(live.num_envs):
            if other != target:
                UsdGeom.Imageable(stage.GetPrimAtPath(f"/World/envs/env_{other}")).MakeInvisible()
        cams = MultiCameraCapture(list(views))
        out = pathlib.Path(args.out_dir)
        clips = [out / f"{stem}_{view}.mp4" for view in views]
        writers = [imageio.get_writer(clip, fps=round(1.0 / step_dt)) for clip in clips]
        state = {"obs": wrapper.get_observations(), "done": None, "terms": []}

        def advance(step: int) -> None:
            cmd_term.vel_command_b[:] = player.command_at(step * step_dt)
            if push is not None and step == push[0]:
                recovery_mod.apply_kick(robot, push[1], push[2])
            with torch.inference_mode():
                actions = policy(state["obs"])
            state["obs"], _, _, _ = wrapper.step(actions)
            if state["done"] is None and bool(termination.dones[target]):
                state["done"] = step
                state["terms"] = [t for t in termination.active_terms if bool(termination.get_term(t)[target])]

        steps = num_steps if frames is None else frames
        try:
            for step in range(steps):
                advance(step)
                root = robot.data.root_pos_w.torch[target]
                for index, offset in enumerate(views.values()):
                    eye, aim = follow_view(root, yaw, offset, (0.0, 0.0, 0.2))
                    cams.set_view(index, eye, aim)
                for writer, frame in zip(writers, cams.render()):
                    writer.append_data(frame)
            if frames is not None and state["done"] is None:
                advance(steps)
        finally:
            for writer in writers:
                writer.close()
        shots = []
        for index, (view, clip) in enumerate(zip(views, clips)):
            if not clip.exists() or clip.stat().st_size == 0:
                raise RuntimeError(f"no clip was written to {clip}")
            shot = {"view": view, "clip": str(clip), "env": target, "spawn_yaw": yaw, "frames": steps,
                    "fps": round(1.0 / step_dt, 4), "blank_frames": cams.blank[index],
                    "clip_bytes": clip.stat().st_size, "replay_first_done": state["done"],
                    "replay_terminations": state["terms"], "perturbation": perturbation}
            if frames is not None:
                shot["not_reproduced"] = state["done"] != frames
            shots.append(shot)
        return shots
    finally:
        wrapper.close()


def first_failed(per_env: list[dict]) -> dict | None:
    """The failed env with the smallest ``first_done``, lowest env index on a tie; None if none failed."""
    failed = [row for row in per_env if row["failed"]]
    return min(failed, key=lambda row: (row["first_done"], row["env"])) if failed else None


def failure_stem(row: dict) -> str:
    """Clip name stem of a failure replay: env index and the termination terms that fired."""
    return f"fail_env{row['env']}_{'+'.join(row['terminations']) or 'unknown'}"


def run(args) -> dict:
    """Protocol line: replay the protocol's timeline with 3 cameras on one env per replay.

    One replay per terrain column (cameras follow the column's first env, full episode). With
    ``--eval-json`` and at least one failed env, one more replay follows the first failed env and
    stops after the frame of step ``first_done - 1``: the step ``first_done`` itself is the
    auto-reset respawn and is never rendered.
    """
    import yaml

    from evaluation import suites

    path = pathlib.Path(__file__).with_name("protocols") / f"{args.protocol}.yaml"
    protocol = yaml.safe_load(path.read_text(encoding="utf-8"))
    names = suites.SUITES[protocol["suite"]][0]
    try:
        columns = suites.resolve_terrains(
            args.terrains, names, (protocol.get("suite_layout") or {}).get("default_terrains"))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    selection = None if columns == list(names) else columns
    views = selected_views(args)
    if args.dry_run:
        return {"dry_run": True, "protocol": args.protocol, "mode": args.mode,
                "terrains": columns, "views": list(views)}

    args.out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"task": args.task, "seed": args.seed, "experiment": args.experiment_source,
                "protocol": args.protocol, "mode": args.mode, "terrains": columns, "cells": []}
    for col, terrain in enumerate(columns):
        print(f"[VIDEO-MATRIX] protocol replay on {terrain} ({args.mode})", flush=True)
        shots = replay(args, protocol, selection, views, stem=f"{terrain}_protocol", column=col)
        manifest["cells"] += [{**shot, "terrain": terrain} for shot in shots]
        (args.out_dir / "matrix.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    if args.eval_json is not None:
        report = json.loads(pathlib.Path(args.eval_json).read_text(encoding="utf-8"))
        if (report["protocol"], report["mode"], report["seed"]) != (protocol["name"], args.mode, args.seed):
            raise SystemExit(f"{args.eval_json} was not measured under this protocol, mode and seed")
        per_env = report["report_only"]["per_env"]
        row = first_failed(per_env)
        manifest["failure"] = {
            "failed_envs": sum(item["failed"] for item in per_env),
            "recorded_env": row["env"] if row else None,
            "scope": "first failed env only; never_recovered envs are not recorded",
        }
        manifest["failure_clips"] = []
        if row is not None:
            stem = failure_stem(row)
            print(f"[VIDEO-MATRIX] failure replay on env {row['env']} ({stem})", flush=True)
            manifest["failure_clips"] = replay(args, protocol, selection, views, stem=stem,
                                               env=row["env"], frames=row["first_done"])
    return manifest


def build_parser() -> argparse.ArgumentParser:
    """Build recording arguments without importing or starting the simulator."""
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--checkpoint", "--ckpt", help="policy checkpoint; required unless --dry-run")
    parser.add_argument("--checkpoint-sha256", help=argparse.SUPPRESS)
    parser.add_argument("--exp", type=pathlib.Path, help="Standalone experiment for a historical checkpoint.")
    parser.add_argument("--protocol", default="locomotion_eval_v3",
                        help="protocol whose command timeline, episode length, env count and spawn "
                             "headings the protocol line replays")
    parser.add_argument("--mode", choices=("nominal", "robust"), default="nominal",
                        help="protocol line only: robust adds the protocol's recovery push")
    parser.add_argument("--terrains", default=None,
                        help="suite columns, comma-separated, or 'all'; default is the protocol's own")
    parser.add_argument("--eval-json", type=pathlib.Path, default=None,
                        help="the eval.json of this run. Given, the first failed env in its "
                             "report_only.per_env gets a failure replay. Not given, no failure clips")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--views", default=",".join(DEFAULT_VIEWS),
                        help="comma-separated camera views: side,front,rear_oblique")
    parser.add_argument("--out_dir", type=pathlib.Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--allow-drift", action="store_true",
                        help="Allow recording when training-time inference config differs from the Run.")
    parser.add_argument("--dry_run", action="store_true",
                        help="print the resolved protocol, mode, terrains and views, then exit; launches no simulator")
    return parser


def main() -> None:
    parser = build_parser()
    from isaaclab.app import AppLauncher

    AppLauncher.add_app_launcher_args(parser)
    args = parser.parse_args()
    if not args.dry_run and not args.checkpoint:
        parser.error("--checkpoint is required to shoot a clip")
    if args.dry_run:
        print(json.dumps(run(args), indent=2))
        return
    from evaluation.experiment_eval import experiment_files, experiment_source, experiment_task

    checkpoint = pathlib.Path(args.checkpoint).resolve()
    try:
        files = experiment_files(checkpoint, args.exp)
        args.experiment_source = experiment_source(checkpoint, files)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    args.task = experiment_task(files[0])
    args.experiment_files = files
    # rgb_array frames come from the recorder, which needs cameras regardless of --headless.
    args.enable_cameras = True
    if find_spec("isaacsim") is None:
        raise SystemExit("Isaac Sim/Kit is unavailable. Video recording requires it.")
    launcher = AppLauncher(args)
    app = launcher.app
    args.sim_device = launcher.device
    try:
        # Terrain columns are resolved only now: naming one imports the suite, and that import
        # chain must not run before the app, or Kit's own USD stack comes up poisoned (pitfalls P003).
        manifest = run(args)
        args.out_dir.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(manifest, indent=2, ensure_ascii=False, allow_nan=False)
        (args.out_dir / "matrix.json").write_text(payload, encoding="utf-8")
        print(payload)
    except BaseException:
        # app.close() ends the process, so a traceback raised past it never reaches the terminal.
        try:
            traceback.print_exc()
            sys.stderr.flush()
            sys.stdout.flush()
        finally:
            os._exit(1)
    finally:
        app.close()


if __name__ == "__main__":
    main()
