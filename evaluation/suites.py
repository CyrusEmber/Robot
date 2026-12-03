# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Fixed terrain suites for deterministic evaluation (Locomotion-Eval protocol).

A suite is a ``TerrainImporterCfg`` where every terrain type is locked:
column-per-type, fixed difficulty, pinned seed. Key determinism tricks
(verified against ``TerrainGenerator`` source):

* ``curriculum=True`` + equal ``proportion`` -> the curriculum generator assigns
  columns DETERMINISTICALLY by cumulative proportion: column ``j`` gets exactly
  sub-terrain ``j`` (dict insertion order). The random generator samples types
  per cell and can miss types entirely -- never use it for a suite.
* ``difficulty_range=(1.0, 1.0)`` locks the difficulty parameter (belt and
  suspenders on top of single-value parameter ranges).
* ``seed`` pins the generator's own rng, but **not** the terrain functions: they draw from the
  global numpy stream (the height-field family) and the global torch stream (the random boxes),
  which the generator deliberately leaves alone (``terrain_generator.py:148``). A suite is only
  reproducible if the caller seeds those streams first -- :func:`eval.py` does it with
  :func:`evaluation.terrain_geometry.seed_rngs` right before environment construction. V1 got away with it
  by accident: its ``rough`` columns pinned their amplitude to a single value, which collapses
  the internal ``np.random.choice`` to a constant. V2 gives them a range, so reproducing the
  geometry requires seeding the global streams.

Lizard scale: 3.6 m body, ~2.8 m foot span, 16 m tiles (matches the training
terrain tile size so the policy sees familiar-sized features).
"""

import math

import isaaclab.sim as sim_utils
import isaaclab.terrains as terrain_gen
from isaaclab.terrains import TerrainGeneratorCfg, TerrainImporterCfg

# protocol-pinned generation seed (same for every eval, every run)
SUITE_SEED = 123

# column order == dict insertion order in the generator (see module docstring)
LIZARD_SUITE_V1_NAMES = [
    "flat",
    "slope_5deg",
    "slope_10deg",
    "stairs_10cm",
    "stairs_20cm",
    "rough_a",
    "rough_b",
    "gap_20cm",
    "gap_40cm",
]

_LIZARD_SUITE_V1_GENERATOR = TerrainGeneratorCfg(
    size=(16.0, 16.0),
    border_width=5.0,
    num_rows=1,
    num_cols=len(LIZARD_SUITE_V1_NAMES),
    curriculum=True,
    difficulty_range=(1.0, 1.0),
    seed=SUITE_SEED,
    use_cache=False,
    sub_terrains={
        "flat": terrain_gen.MeshPlaneTerrainCfg(proportion=1.0),
        "slope_5deg": terrain_gen.HfPyramidSlopedTerrainCfg(
            proportion=1.0,
            slope_range=(math.radians(5.0), math.radians(5.0)),
            platform_width=2.0,
        ),
        "slope_10deg": terrain_gen.HfPyramidSlopedTerrainCfg(
            proportion=1.0,
            slope_range=(math.radians(10.0), math.radians(10.0)),
            platform_width=2.0,
        ),
        "stairs_10cm": terrain_gen.MeshPyramidStairsTerrainCfg(
            proportion=1.0,
            step_height_range=(0.10, 0.10),
            step_width=0.7,
            platform_width=4.0,
            border_width=1.5,
            holes=False,
        ),
        "stairs_20cm": terrain_gen.MeshPyramidStairsTerrainCfg(
            proportion=1.0,
            step_height_range=(0.20, 0.20),
            step_width=0.7,
            platform_width=4.0,
            border_width=1.5,
            holes=False,
        ),
        "rough_a": terrain_gen.HfRandomUniformTerrainCfg(
            proportion=1.0,
            noise_range=(0.05, 0.05),
            noise_step=0.04,
            border_width=5.0,
        ),
        "rough_b": terrain_gen.HfRandomUniformTerrainCfg(
            proportion=1.0,
            noise_range=(0.15, 0.15),
            noise_step=0.04,
            border_width=5.0,
        ),
        "gap_20cm": terrain_gen.MeshGapTerrainCfg(
            proportion=1.0,
            gap_width_range=(0.20, 0.20),
            platform_width=6.0,
        ),
        "gap_40cm": terrain_gen.MeshGapTerrainCfg(
            proportion=1.0,
            gap_width_range=(0.40, 0.40),
            platform_width=6.0,
        ),
    },
)


#: v2 keeps v1's column layout: what changed is the geometry of the two rough columns, which in
#: v1 were uniform plates (a single-value ``noise_range`` collapses ``np.random.choice`` to a
#: constant). Only the amplitude ranges move, so a v2 row is still readable against the same
#: column semantics.
LIZARD_SUITE_V2_NAMES = list(LIZARD_SUITE_V1_NAMES)

_LIZARD_SUITE_V2_GENERATOR = _LIZARD_SUITE_V1_GENERATOR.copy()
_LIZARD_SUITE_V2_GENERATOR.sub_terrains = {
    **{name: cfg.copy() for name, cfg in _LIZARD_SUITE_V1_GENERATOR.sub_terrains.items()},
    "rough_a": terrain_gen.HfRandomUniformTerrainCfg(
        proportion=1.0,
        noise_range=(0.02, 0.06),
        noise_step=0.01,
        downsampled_scale=0.5,  # ~= one sole: bumps at the scale the policy can feel
        border_width=5.0,
    ),
    "rough_b": terrain_gen.HfRandomUniformTerrainCfg(
        proportion=1.0,
        noise_range=(0.08, 0.16),
        noise_step=0.02,
        downsampled_scale=0.5,
        border_width=5.0,
    ),
}


#: v3 adds two inverted columns (the origin sits at the bottom of the pit, so every heading is an
#: uphill) and widens the outer border so a 30 s timeline fits on one column. Tiles and every
#: v2 column's parameters are unchanged.
LIZARD_SUITE_V3_NAMES = [
    "flat",
    "slope_5deg",
    "slope_10deg",
    "inv_slope_10deg",
    "stairs_10cm",
    "stairs_20cm",
    "inv_stairs_10cm",
    "rough_a",
    "rough_b",
    "gap_20cm",
    "gap_40cm",
]

_V3_NEW_COLUMNS = {
    "inv_slope_10deg": terrain_gen.HfInvertedPyramidSlopedTerrainCfg(
        proportion=1.0,
        slope_range=(math.radians(10.0), math.radians(10.0)),
        platform_width=2.0,
    ),
    "inv_stairs_10cm": terrain_gen.MeshInvertedPyramidStairsTerrainCfg(
        proportion=1.0,
        step_height_range=(0.10, 0.10),
        step_width=0.7,
        platform_width=4.0,
        border_width=1.5,
        holes=False,
    ),
}

_LIZARD_SUITE_V3_GENERATOR = _LIZARD_SUITE_V2_GENERATOR.copy()
_LIZARD_SUITE_V3_GENERATOR.border_width = 30.0
_LIZARD_SUITE_V3_GENERATOR.num_cols = len(LIZARD_SUITE_V3_NAMES)
_LIZARD_SUITE_V3_GENERATOR.sub_terrains = {
    name: _V3_NEW_COLUMNS[name] if name in _V3_NEW_COLUMNS
    else _LIZARD_SUITE_V2_GENERATOR.sub_terrains[name].copy()
    for name in LIZARD_SUITE_V3_NAMES
}


def lizard_suite_v3() -> TerrainImporterCfg:
    """Fixed terrain suite for the lizard, v3: v2 plus two inverted columns and a 30 m outer border.

    Returns a fresh ``TerrainImporterCfg`` each call; ``replace`` rebuilds it, so the frozen
    generator is never shared with a caller that narrows or edits it.
    """
    return lizard_suite_v2().replace(terrain_generator=_LIZARD_SUITE_V3_GENERATOR.copy())


def resolve_terrains(selection: str | list[str] | None, names: list[str],
                     default: list[str] | None = None) -> list[str]:
    """Turn a ``--terrains`` value into column names, in suite order.

    Args:
        selection: comma-separated names, ``"all"``, a list of names, or ``None`` for ``default``.
        names: every column of the suite, in suite order.
        default: columns used when ``selection`` is ``None``; ``None`` means all of them.

    Raises:
        ValueError: empty, duplicated or unknown names.
    """
    if selection is None:
        return list(default if default is not None else names)
    tokens = ([t.strip() for t in selection.split(",")] if isinstance(selection, str) else list(selection))
    tokens = [t for t in tokens if t]
    if tokens == ["all"]:
        return list(names)
    if not tokens or len(set(tokens)) != len(tokens) or any(t not in names for t in tokens):
        raise ValueError(f"--terrains takes 'all' or unique names from {names}, got {selection!r}")
    return [name for name in names if name in tokens]


def select_terrains(importer: TerrainImporterCfg, names: list[str]) -> TerrainImporterCfg:
    """Narrow ``importer`` to the named columns, kept in suite order (not request order).

    The curriculum generator maps column ``j`` to sub-terrain ``j``, so dropping entries and
    setting ``num_cols`` is the whole selection. Mutates and returns ``importer``, which every
    factory builds fresh.
    """
    generator = importer.terrain_generator
    unknown = [name for name in names if name not in generator.sub_terrains]
    if unknown or not names or len(set(names)) != len(names):
        raise ValueError(f"terrain selection {names} must be unique names from {list(generator.sub_terrains)}")
    generator.sub_terrains = {name: cfg for name, cfg in generator.sub_terrains.items() if name in names}
    generator.num_cols = len(generator.sub_terrains)
    return importer


#: Suites whose columns are each generated from a freshly seeded ``SUITE_SEED``. Only the rough
#: columns draw from the global streams, so in v1/v2 a column's ground depends on how many columns
#: ahead of it drew first; replaying the seed per column makes it ``(cfg, seed)`` alone, which is
#: what lets a subset board stand on the same ground as the full suite.
COLUMN_SEEDED = frozenset({"lizard_suite_v3"})


def pin_ground(suite: str) -> None:
    """Make the next generation of ``suite`` reproduce the ground its frozen digests were taken on.

    Must be called before the env is built, by every path that generates a suite: metrics and
    video gears alike, or a gear would not be the ground the metrics stood on.
    """
    from evaluation import terrain_geometry, terrain_split_probe

    terrain_geometry.seed_rngs(SUITE_SEED)
    terrain_split_probe.install(column_seed=SUITE_SEED if suite in COLUMN_SEEDED else None)


def bind_head_ground_to_terrain(cfg) -> None:
    """Bind the head-ground termination to the collider of the selected terrain."""
    term = getattr(cfg.terminations, "head_ground_contact", None)
    if term is None:
        return
    terrain = cfg.scene.terrain
    paths = {"plane": "/terrain/GroundPlane/CollisionPlane", "generator": "/terrain/mesh"}
    if terrain.terrain_type not in paths:
        raise ValueError(f"Unsupported head-ground terrain type: {terrain.terrain_type}")
    floor = terrain.prim_path + paths[terrain.terrain_type]
    cfg.scene.head_ground_contact.filter_prim_paths_expr = [floor]
    term.params["floor_prim_path"] = floor


def lizard_suite_v2() -> TerrainImporterCfg:
    """Fixed terrain suite for the lizard, v2: v1's layout with genuinely rough columns.

    Returns a fresh ``TerrainImporterCfg`` each call, as :func:`lizard_suite_v1` does.
    """
    return TerrainImporterCfg(
        prim_path="/World/ground",
        terrain_type="generator",
        terrain_generator=_LIZARD_SUITE_V2_GENERATOR,
        max_init_terrain_level=0,
        collision_group=-1,
        physics_material=sim_utils.RigidBodyMaterialCfg(
            friction_combine_mode="multiply",
            restitution_combine_mode="multiply",
            static_friction=1.0,
            dynamic_friction=1.0,
        ),
        debug_vis=False,
    )


def lizard_suite_v1() -> TerrainImporterCfg:
    """Fixed terrain suite for the lizard (9 columns, one terrain type each).

    Returns a fresh ``TerrainImporterCfg`` each call so callers can freely
    mutate it (e.g. override ``max_init_terrain_level``) without touching the
    frozen generator definition.
    """
    return TerrainImporterCfg(
        prim_path="/World/ground",
        terrain_type="generator",
        terrain_generator=_LIZARD_SUITE_V1_GENERATOR,
        max_init_terrain_level=0,
        collision_group=-1,
        physics_material=sim_utils.RigidBodyMaterialCfg(
            friction_combine_mode="multiply",
            restitution_combine_mode="multiply",
            static_friction=1.0,
            dynamic_friction=1.0,
        ),
        debug_vis=False,
    )


#: Every suite a protocol may name: its columns in order, and its factory.
SUITES = {
    "lizard_suite_v1": (LIZARD_SUITE_V1_NAMES, lizard_suite_v1),
    "lizard_suite_v2": (LIZARD_SUITE_V2_NAMES, lizard_suite_v2),
    "lizard_suite_v3": (LIZARD_SUITE_V3_NAMES, lizard_suite_v3),
}
