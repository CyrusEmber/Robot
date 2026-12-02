# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause
"""Offline checks for the round-feet builder pin, formal USD audit and live sensor presets."""

import json
import shutil
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


class RoundFeetTest(unittest.TestCase):
    def test_formal_usd_digest_mismatch_exits_nonzero(self):
        root = Path(__file__).resolve().parents[1]
        with TemporaryDirectory() as temp:
            formal = Path(temp) / 'formal'
            shutil.copytree(root / 'robots/lizard2/round_feet/assets', formal)
            urdf = formal / 'lizard2_round_feet.urdf'
            with urdf.open('ab') as stream:
                stream.write(b'\n')
            output = Path(temp) / 'audit.json'
            result = subprocess.run(
                [sys.executable, '-B', str(root / 'tools/diagnose/lizard2_round_feet_usd.py'),
                 '--formal_dir', str(formal), '--output', str(output)],
                cwd=root, capture_output=True, text=True,
            )
            self.assertTrue(output.is_file(), result.stderr)
            report = json.loads(output.read_bytes())
            self.assertTrue(report['baseline']['pass'])
            self.assertFalse(report['pass'])
            self.assertIn(str(urdf.resolve()), report['binding_failures'])
            self.assertEqual(result.returncode, 1, result.stdout)

    def test_live_task_resolves_native_presets(self):
        from isaaclab_physx.sensors.contact_sensor.contact_sensor_cfg import ContactSensorCfg
        from experiments.lizard2 import flat_v7

        for play in (False, True):
            with self.subTest(play=play):
                sensor = flat_v7.make_env_cfg(play=play).scene.head_ground_contact
                self.assertIsInstance(sensor, ContactSensorCfg)
                self.assertEqual(sensor.prim_path, '{ENV_REGEX_NS}/Robot/Geometry/neck_pitch')
                self.assertEqual(sensor.history_length, 4)
                self.assertEqual(sensor.filter_prim_paths_expr,
                                 ['/World/ground/terrain/GroundPlane/CollisionPlane'])


if __name__ == '__main__':
    unittest.main()
