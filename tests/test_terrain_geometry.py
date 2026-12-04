# -*- coding: utf-8 -*-
"""Offline gate for terrain geometry: the digest, the seeding, and the suite it measures.

Three claims, each aimed at a failure that would otherwise show up as "two runs disagree":

1. A real generation can be hashed, and two generations of the same ground hash alike when the
   global streams are seeded first. Unseeded generations differ.
2. The eval suite's rough columns are actually rough. V1's single-value
   ``noise_range`` collapsed the sampler to a constant plate, so a "rough" column measured
   nothing. v1 stays as it is -- results were taken on it -- and v2 is the fix.
3. The column layout is unchanged between v1 and v2, so the two are readable side by side.
4. The ground a real run archived is reproducible from what the archive names, and the relief of
   its rough columns is real -- the check that turns "the suite is rough" from a claim about code
   into a claim about the ground a run stood on.
"""
from importlib import import_module
import json
import math
import pathlib
import sys

import yaml

_REPO = pathlib.Path(__file__).resolve().parents[1]

import isaaclab.terrains as terrain_gen  # noqa: E402
from isaaclab.terrains import TerrainGeneratorCfg  # noqa: E402
from isaaclab.terrains.height_field import HfTerrainBaseCfg  # noqa: E402
import trimesh  # noqa: E402

from evaluation import suites  # noqa: E402
from evaluation.terrain_geometry import evidence, foot_relief, seed_rngs  # noqa: E402
from evaluation import terrain_split_probe

_SEED = 7

#: One real v7 run's archived ground: written by ``eval.py`` at the end of the rollout, committed
#: with the run's other records. Regenerating from it is what makes the archive checkable.
_V3_EVIDENCE = (_REPO / "evaluation" / "results" / "locomotion_eval_v3"
                / "provenance-v7-20261104-161257" / "Lizard2-Flat-v7_short_robust_seed123"
                / "terrain" / "geometry.json")


def _cfg() -> TerrainGeneratorCfg:
    """One flat column and one that draws from the global numpy stream."""
    return TerrainGeneratorCfg(
        size=(8.0, 8.0),  # the spline under downsampled_scale=0.5 needs ~10 samples per axis
        border_width=1.0,
        num_rows=1,
        num_cols=2,
        curriculum=True,
        difficulty_range=(1.0, 1.0),
        seed=123,
        use_cache=False,
        sub_terrains={
            "flat": terrain_gen.MeshPlaneTerrainCfg(proportion=1.0),
            "rough": terrain_gen.HfRandomUniformTerrainCfg(
                proportion=1.0,
                noise_range=(0.02, 0.06),
                noise_step=0.01,
                downsampled_scale=0.5,
                border_width=1.0,
            ),
        },
    )


def _generate(seed: int | None) -> dict:
    if seed is not None:
        seed_rngs(seed)
    return terrain_split_probe.generate_record(_cfg())


def _build_sub_terrain(gen_cfg, sub_cfg, difficulty, seed):
    """Materialize one sub-terrain the way TerrainGenerator would, on a copy of its cfg.

    The global RNGs are seeded per sub-terrain, which the real generator does not do: this trades
    the run's stream order for a relief that depends on (difficulty, seed, name) alone.
    """
    sub = sub_cfg.copy()
    sub.size = tuple(gen_cfg.size)
    if isinstance(sub, HfTerrainBaseCfg):
        sub.horizontal_scale = gen_cfg.horizontal_scale
        sub.vertical_scale = gen_cfg.vertical_scale
        sub.slope_threshold = gen_cfg.slope_threshold
    sub.difficulty = float(difficulty)
    sub.seed = int(seed)
    seed_rngs(seed)
    meshes, _ = sub.function(sub.difficulty, sub)
    return trimesh.util.concatenate(meshes)


def test_a_real_generation_hashes_every_cell() -> None:
    """The capture sees the mesh the generator built, cell by cell."""
    record = _generate(_SEED)
    assert record["anomalies"] == [], f"a sound generation must not raise anomalies: {record['anomalies']}"
    assert len(record["cells"]) == 2, f"one flat + one rough column: {record['cells']}"
    for cell in record["cells"]:
        assert (cell.get("geometry") or "").startswith("sha256:"), f"unhashed cell: {cell}"
    assert record["geometry_digest"].startswith("sha256:"), record
    archived = evidence(record, identity={"seed": _SEED})
    assert import_module(archived["definition"]["module"]).evidence is evidence


def test_the_seed_is_what_pins_the_ground() -> None:
    """Same seed, same ground -- and without the seed, the same cfg does not repeat.

    Disabling :func:`seed_rngs` makes the equality assertion fail, demonstrating that a
    reproducible seed must cover the global streams.
    """
    first, second = _generate(_SEED), _generate(_SEED)
    assert first["geometry_digest"] == second["geometry_digest"], \
        "two seeded generations of one cfg must stand on the same ground"
    assert _generate(_SEED)["cells"][1]["geometry"] == first["cells"][1]["geometry"], \
        "the moving column is the one that draws from a global stream"

    unseeded = {_generate(None)["geometry_digest"] for _ in range(3)}
    assert len(unseeded) > 1, (
        "without the seeding the same cfg must not repeat -- if this fails, the terrain "
        "functions have stopped drawing from the global streams and this check guards nothing"
    )


def test_eval_suite_rough_columns_are_rough() -> None:
    """v2's rough columns vary inside a foot cell; v1's do not, and stay frozen that way.

    ``relief_p95`` is the surface's height range inside one 0.5 m cell -- the sole-sized metric
    the preflight uses. It is exactly zero on v1's rough columns, because a single-value
    ``noise_range`` leaves ``np.random.choice`` one height to choose from.
    """
    assert suites.LIZARD_SUITE_V2_NAMES == suites.LIZARD_SUITE_V1_NAMES, "the columns must line up"

    def relief(generator, name: str) -> float:
        mesh = _build_sub_terrain(generator, generator.sub_terrains[name], 1.0, 123)
        measured = foot_relief(mesh)
        assert measured is not None, f"{name}: a height-field column is densely meshed and must measure"
        return measured

    for name in ("rough_a", "rough_b"):
        v2 = relief(suites._LIZARD_SUITE_V2_GENERATOR, name)
        v1 = relief(suites._LIZARD_SUITE_V1_GENERATOR, name)
        assert v2 > 0.02, f"{name}: v2 must vary inside a footprint (relief_p95={v2})"
        assert v1 == 0.0, f"{name}: v1's constant plate is frozen -- do not 'fix' v1 in place (relief_p95={v1})"
    assert relief(suites._LIZARD_SUITE_V2_GENERATOR, "rough_b") > relief(suites._LIZARD_SUITE_V2_GENERATOR, "rough_a"), \
        "rough_b must stay the harder of the two, as its amplitude says"


def test_the_archived_ground_of_a_real_run_regenerates() -> None:
    """A real run's archived terrain verifies offline, and its rough columns are rough.

    This is the ⑤b half that does not need a simulator: the file a run wrote says what generated
    it (suite + seed), so regenerating from that and comparing cell by cell is a real check on
    the archived ground rather than a read-back of it. It also carries the relief inside one foot
    cell. A column named "rough" has to show relief at that scale.

    Ceiling: this verifies the *evidence*, not the bytes. If the framework's terrain code changes,
    the regenerated digest moves and the comparison below fails against the archived file -- the
    archive pins what the ground was, it does not resurrect it.
    """
    artifact = json.loads(_V3_EVIDENCE.read_text(encoding="utf-8"))
    identity = artifact["identity"]
    seed_rngs(identity["seed"])
    regenerated = terrain_split_probe.generate_record(getattr(suites, identity["suite"])().terrain_generator)
    assert regenerated["geometry_digest"] == artifact["geometry_digest"], (
        f"the archived ground ({identity}) must regenerate: {artifact['geometry_digest']} != "
        f"{regenerated['geometry_digest']}"
    )
    archived = {(cell["row"], cell["col"]): cell for cell in artifact["cells"]}
    assert len(archived) == len(artifact["cells"]) > 0, "the archive must carry unique cells"
    for cell in regenerated["cells"]:
        assert archived[(cell["row"], cell["col"])]["geometry"] == cell["geometry"], \
            f"cell ({cell['row']}, {cell['col']}) drifted from the archived one"

    relief = {cell["sub_terrain"]: cell["relief"] for cell in artifact["cells"]}
    assert relief["rough_a"] > 0.02, f"a rough column must vary inside a footprint: {relief}"
    assert relief["rough_b"] > relief["rough_a"], f"the harder rough column must be bumpier: {relief}"
    # the gate, not a missing value: a staircase and a plane are meshed with faces far bigger than
    # a foot cell, and a vertex measure there reads the corners of one face (see foot_relief)
    assert relief["stairs_20cm"] is None, f"a coarse column must not report a relief: {relief}"
    assert relief["flat"] is None, f"two 16 m triangles are not a measurement: {relief}"


def test_protocol_v3_differs_from_v2_only_where_it_says() -> None:
    """A new protocol file is a copy plus one documented change -- not a slow re-typing drift.

    v3's reason to exist is the suite, so name / version / suite are the only fields allowed to
    move. Anything else that moves is an undocumented semantic change hiding in a version bump.
    """
    root = _REPO / "evaluation" / "protocols"
    v2 = yaml.safe_load((root / "locomotion_eval_v2.yaml").read_text(encoding="utf-8"))
    v3 = yaml.safe_load((root / "locomotion_eval_v3.yaml").read_text(encoding="utf-8"))
    assert v3["version"] == v2["version"] + 1 and v3["name"] != v2["name"], "version discipline"
    assert v3["suite"] == "lizard_suite_v2", v3["suite"]
    moved = sorted(key for key in set(v2) | set(v3) if v2.get(key) != v3.get(key))
    assert moved == ["name", "suite", "version"], f"v3 must move only what it documents: {moved}"


def test_video_matrix_views_and_follow() -> None:
    """The video recorder's camera table, its retired options, and its import hygiene.

    ``evaluation/video_matrix.py`` replays the protocol with three cameras. Pinned here: the three
    views and nothing else, the constant-speed options gone (argparse must refuse them, not
    ignore them), the chase-camera offsets riding the robot's spawn frame, and the module
    importing no simulator at its top level (P003: a heavy import before ``AppLauncher`` poisons
    Kit's USD stack for the whole run).
    """
    from evaluation import video_matrix
    import pytest

    parser = video_matrix.build_parser()
    args = parser.parse_args(["--checkpoint", "policy.pt"])
    assert video_matrix.selected_views(args) == {
        "side": (0.0, -5.0, 1.4), "front": (5.0, 0.0, 1.6), "rear_oblique": (-4.0, -3.0, 2.2)}
    args.views = "front"
    assert list(video_matrix.selected_views(args)) == ["front"]
    for bad in ("custom", "side,side", " , "):
        args.views = bad
        with pytest.raises(SystemExit):
            video_matrix.selected_views(args)
    for removed in ("--speeds", "--seconds", "--eye", "--lookat", "--follow", "--num_envs"):
        with pytest.raises(SystemExit):
            parser.parse_args([removed, "1"])

    # a heavy module bound at module level is the regression; the import itself is the symptom
    for name, value in vars(video_matrix).items():
        root = getattr(value, "__name__", "").split(".")[0]
        assert root not in ("torch", "isaaclab", "gymnasium", "rsl_rl", "imageio"), \
            f"video_matrix imported {name} at module level, before Kit is up"

    eye, aim = video_matrix.follow_view((10.0, -2.0, 0.5), 0.0, (-4.0, -3.0, 2.2), (1.5, 0.0, 0.3))
    assert eye == (6.0, -5.0, 2.7) and aim == (11.5, -2.0, 0.8), (eye, aim)
    turned, aimed = video_matrix.follow_view((0.0, 0.0, 0.5), math.pi / 2, (-4.0, -3.0, 2.2), (1.5, 0.0, 0.3))
    assert abs(turned[0] - 3.0) < 1e-9 and abs(turned[1] + 4.0) < 1e-9, turned
    assert abs(aimed[0]) < 1e-9 and abs(aimed[1] - 1.5) < 1e-9, aimed
    assert turned[2] == 0.5 + 2.2 and aimed[2] == 0.5 + 0.3, "height must stay an offset"
    print("  ok video matrix: gears resolve off the suite, one column per gear, camera rides the root")


def test_video_matrix_failure_exit_status() -> None:
    import os
    import subprocess
    import tempfile

    script = """
import importlib.util, io, os, pathlib, sys, types
from evaluation import experiment_eval, video_matrix
app_module = types.ModuleType('isaaclab.app')
class AppLauncher:
    @staticmethod
    def add_app_launcher_args(parser):
        pass
    def __init__(self, args):
        self.app = self
        self.device = 'cpu'
    def close(self):
        pathlib.Path(output, 'close_called').touch()
        os._exit(0)
app_module.AppLauncher = AppLauncher
sys.modules['isaaclab'] = types.ModuleType('isaaclab')
sys.modules['isaaclab.app'] = app_module
orig_find_spec = importlib.util.find_spec
importlib.util.find_spec = lambda name, pkg=None: object() if name == 'isaacsim' else orig_find_spec(name, pkg)
experiment_eval.configurations = lambda *a, **k: (
    types.SimpleNamespace(sim=types.SimpleNamespace(device='cpu')),
    types.SimpleNamespace(),
    {},
    {'status': 'unavailable'},
    types.SimpleNamespace(),
)
experiment_eval.checkpoint_snapshot = lambda *a, **k: (io.BytesIO(b'ckpt'), {'path': ckpt, 'sha256': '0'})
experiment_eval.checkpoint_signature = lambda *a, **k: {}
mode, output, ckpt, exp = sys.argv[1:]
sys.argv = ['video_matrix.py', '--checkpoint', ckpt, '--exp', exp, '--out_dir', output]
def run(args):
    if mode == 'error':
        raise RuntimeError('injected video failure')
    if mode == 'system_exit':
        raise SystemExit('injected video refusal')
    if mode == 'broken_stdout':
        class BrokenStdout(io.StringIO):
            def flush(self):
                raise OSError('stdout flush failed')
        sys.stdout = BrokenStdout()
        raise RuntimeError('injected broken stdout')
    return {'cells': []}
video_matrix.run = run
video_matrix.main()
"""
    with tempfile.TemporaryDirectory() as output:
        ckpt = pathlib.Path(output) / "unused.pt"
        exp = pathlib.Path(output) / "exp.py"
        ckpt.write_bytes(b"ckpt")
        exp.write_text("# stub\n", encoding="utf-8")
        for mode, message in (("error", "injected video failure"),
                              ("system_exit", "injected video refusal"),
                              ("broken_stdout", "injected broken stdout"),
                              ("success", "")):
            run_dir = pathlib.Path(output) / mode
            run_dir.mkdir()
            result = subprocess.run([sys.executable, "-c", script, mode, str(run_dir), str(ckpt), str(exp)],
                                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                                    cwd=_REPO, env=os.environ.copy())
            if mode == "success":
                assert result.returncode == 0, (result.returncode, result.stderr)
                assert (run_dir / "matrix.json").is_file()
                assert (run_dir / "close_called").is_file()
            else:
                assert result.returncode != 0, (mode, result.returncode, result.stderr)
                assert "Traceback" in result.stderr and message in result.stderr, result.stderr
                assert not (run_dir / "close_called").exists(), mode


def test_eval_resolves_dynamic_sensor_presets() -> None:
    import argparse
    from io import BytesIO
    from unittest.mock import patch

    from isaaclab.envs import mdp
    from isaaclab.sensors import SensorBaseCfg
    import pytest
    import yaml

    from evaluation import experiment_eval, suites
    from experiments.lizard2 import flat_v7
    from locomotion.events import reset_root_state_heading_grid

    exp_path = _REPO / "experiments" / "lizard2" / "flat_v7.py"
    args = argparse.Namespace(envs_per_terrain=None, terrains=None)

    def build(protocol: dict, envs_per_terrain: int | None):
        return experiment_eval.prepare_env(
            protocol, files=(exp_path, {}), checkpoint=_REPO / "unused.pt", checkpoint_sha256=None,
            allow_drift=False, mode="nominal", seed=123, terrains=args.terrains,
            envs_per_terrain=envs_per_terrain,
        )

    protocols = _REPO / "evaluation" / "protocols"

    def prepare(name: str, envs_per_terrain: int | None = None):
        protocol = yaml.safe_load((protocols / f"{name}.yaml").read_text(encoding="utf-8"))
        with patch.object(
            experiment_eval, "configurations",
            return_value=(flat_v7.make_env_cfg(), flat_v7.make_runner_cfg(), {}, {"status": "unavailable"},
                          flat_v7),
        ), patch.object(
            experiment_eval, "checkpoint_snapshot",
            return_value=(BytesIO(b"ckpt"), {"path": "unused.pt", "sha256": "0"}),
        ), patch.object(
            experiment_eval, "checkpoint_signature", return_value={},
        ):
            return build(protocol, envs_per_terrain)[0]

    env_cfg = prepare("locomotion_eval_v3")
    assert isinstance(env_cfg.scene.head_ground_contact, SensorBaseCfg)
    floor = env_cfg.scene.terrain.prim_path + "/terrain/mesh"
    assert env_cfg.scene.head_ground_contact.filter_prim_paths_expr == [floor]
    assert env_cfg.terminations.head_ground_contact.params["floor_prim_path"] == floor
    assert env_cfg.scene.num_envs == 72 and env_cfg.events.reset_base.func is mdp.reset_root_state_uniform, \
        "a protocol without headings must spawn every env at yaw 0, as before"
    env_cfg.scene.terrain.prim_path = "/World/custom"
    suites.bind_head_ground_to_terrain(env_cfg)
    assert env_cfg.scene.head_ground_contact.filter_prim_paths_expr == ["/World/custom/terrain/mesh"]
    assert env_cfg.terminations.head_ground_contact.params["floor_prim_path"] == "/World/custom/terrain/mesh"
    env_cfg.scene.terrain.terrain_type = "usd"
    try:
        suites.bind_head_ground_to_terrain(env_cfg)
    except ValueError:
        pass
    else:
        raise AssertionError("unknown terrain cannot be silently bound to a guessed collider")

    # v5: the selection is built (flat alone, one column of 8), and the heading grid sits on the
    # reset event itself -- the one place both the construction-time reset and the auto-reset pass
    args.terrains = ["flat"]
    env_cfg = prepare("locomotion_eval_v5")
    assert list(env_cfg.scene.terrain.terrain_generator.sub_terrains) == ["flat"], "selection must be built"
    assert env_cfg.scene.num_envs == 8
    assert env_cfg.events.reset_base.func is reset_root_state_heading_grid
    assert env_cfg.events.reset_base.params["headings"] == 8

    # the gate that keeps the grid honest: a policy reading a yaw-dependent term is refused
    args.terrains = None
    with pytest.raises(ValueError, match="headings=8 must equal envs_per_terrain=4"):
        prepare("locomotion_eval_v5", envs_per_terrain=4)
    yawful = flat_v7.make_env_cfg()
    yawful.observations.policy.base_lin_vel.func = mdp.root_quat_w
    with patch.object(
        experiment_eval, "configurations",
        return_value=(yawful, flat_v7.make_runner_cfg(), {}, {"status": "unavailable"}, flat_v7),
    ), patch.object(
        experiment_eval, "checkpoint_snapshot",
        return_value=(BytesIO(b"ckpt"), {"path": "unused.pt", "sha256": "0"}),
    ), patch.object(
        experiment_eval, "checkpoint_signature", return_value={},
    ):
        with pytest.raises(ValueError, match="term 'base_lin_vel' is 'root_quat_w'"):
            build(yaml.safe_load((protocols / "locomotion_eval_v5.yaml").read_text(encoding="utf-8")), None)


def _main() -> None:
    tests = [fn for name, fn in sorted(globals().items()) if name.startswith("test_") and callable(fn)]
    for fn in tests:
        fn()
        print(f"[OK] {fn.__name__}")
    print(f"test_terrain_geometry: {len(tests)} passed")


if __name__ == "__main__":
    _main()
