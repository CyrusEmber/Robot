# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause
"""Offline checks for the round-feet probe validators and its formal stimulus."""

import ast
import copy
from pathlib import Path
import struct
import unittest

from tools.diagnose.lizard2_round_feet_probe import check_interface, check_columns, check_reset_rows


class RoundFeetProbeTest(unittest.TestCase):
    def _formal_stimulus(self):
        import types
        import torch
        from isaaclab.utils.math import quat_from_euler_xyz
        from tools.diagnose import lizard2_round_feet_probe as probe
        tree = ast.parse(Path(probe.__file__).read_text(encoding='utf-8'))
        formal = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'formal_probe')
        start = next(i for i, n in enumerate(formal.body) if isinstance(n, ast.Assign)
                     and isinstance(n.targets[0], ast.Name) and n.targets[0].id in ('axis', 'action'))
        end = next(i for i, n in enumerate(formal.body[start:], start)
                   if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
                   and isinstance(n.value.func, ast.Attribute)
                   and n.value.func.attr == 'write_root_pose_to_sim_index')
        data = types.SimpleNamespace(default_joint_pos=types.SimpleNamespace(torch=torch.zeros(2, 26)),
                                     joint_pos_limits=types.SimpleNamespace(torch=torch.tensor([-1., 1.]).repeat(2, 26, 1)))
        default = torch.zeros(2, 13)
        default[:, 6] = 1.
        scope = dict(torch=torch, quat_from_euler_xyz=quat_from_euler_xyz,
                     live=types.SimpleNamespace(device='cpu'), root_default=default,
                     robot=types.SimpleNamespace(data=data))
        exec(compile(ast.Module(body=formal.body[start:end], type_ignores=[]), '<formal stimulus>', 'exec'), scope)
        return scope

    def test_formal_stimulus_cross_env(self):
        scope = self._formal_stimulus()
        for key in ('q', 'dq', 'action'):
            values = scope[key].tolist()
            self.assertTrue(all(a != b for a, b in zip(*values)), key)
            for row in values:
                self.assertTrue(all(v != 0 for v in row), key)
                self.assertEqual(len(set(row)), 26, key)
                with self.assertRaises(ValueError):
                    check_columns([row[0]] * 26, row, key)
            with self.assertRaises(ValueError):
                check_columns(values[0], values[1], key)

    def test_formal_stimulus_transform(self):
        import torch
        from isaaclab.utils.math import quat_apply_inverse
        root = self._formal_stimulus()['root']
        for segment in (slice(7, 10), slice(10, 13)):
            source = quat_apply_inverse(root[:, 3:7], root[:, segment]).tolist()
            for i in range(2):
                with self.assertRaises(ValueError):
                    check_columns(root[i, segment].tolist(), source[i], 'unrotated velocity')
            self.assertTrue(all(a != b for a, b in zip(*source)))
        gravity = quat_apply_inverse(root[:, 3:7], torch.tensor([[0., 0., -1.]]).repeat(2, 1)).tolist()
        for row in gravity:
            check_columns(row, row, 'gravity', require_nonzero=True)
            with self.assertRaises(ValueError):
                check_columns([0., 0., -1.], row, 'unrotated gravity')
        with self.assertRaises(ValueError):
            check_columns(gravity[0], gravity[1], 'broadcast gravity')

    def test_reset_extra_fields_and_byte_preservation(self):
        fields = ('command', 'processed', 'targets', 'backend_targets')
        before = {key: [[.1, -.2], [.3, -0.]] for key in fields}
        after = copy.deepcopy(before)
        for key in fields:
            after[key][0] = [.7, .8]  # Selected persistence/change allowed, not forced zero.
        check_reset_rows(before, after, {}, [0])
        for key in fields:
            bad = copy.deepcopy(after)
            bad[key][1][0] = .4
            with self.assertRaises(ValueError):
                check_reset_rows(before, bad, {}, [0])
        bad = copy.deepcopy(after)
        bad['command'][1][1] = 0.
        self.assertNotEqual(struct.pack('d', before['command'][1][1]), struct.pack('d', 0.))
        with self.assertRaises(ValueError):
            check_reset_rows(before, bad, {}, [0])

    def test_nonzero_columns_and_reset_residue(self):
        expected = [.13, -.24, .35]
        check_columns(expected, expected, 'velocity', require_nonzero=True)
        for bad in ([0., 0., 0.], expected[::-1], expected[:-1], [float('nan'), -.24, .35]):
            with self.assertRaises(ValueError):
                check_columns(bad, expected, 'velocity', require_nonzero=True)
        with self.assertRaises(ValueError):
            check_columns([0., 0.], [0., 0.], 'false nonzero', require_nonzero=True)
        before = dict(root=[[1., 2.], [3., 4.]], action=[[.1], [.2]],
                      prev_action=[[.3], [.4]], episode_length=[7, 8])
        after = dict(root=[[0., 0.], [3., 4.]], action=[[0.], [.2]],
                     prev_action=[[0.], [.4]], episode_length=[0, 8])
        defaults = dict(root=[[0., 0.], [0., 0.]])
        check_reset_rows(before, after, defaults, [0])
        for field in ('root', 'action', 'prev_action', 'episode_length'):
            bad = copy.deepcopy(after)
            bad[field][0] = copy.deepcopy(before[field][0])
            with self.assertRaises(ValueError):
                check_reset_rows(before, bad, defaults, [0])
        bad = copy.deepcopy(after)
        bad['action'][1] = [0.]
        with self.assertRaises(ValueError):
            check_reset_rows(before, bad, defaults, [0])

    def test_complete_interface_and_negative_routes(self):
        names = [f'joint_{i}' for i in range(26)]
        mapping = [dict(joint=name, global_index=i, joint_index=25-i,
                        scale=.5, offset=.2, clip=[-.5, .5]) for i, name in enumerate(names)]
        loaded = names[::-1]
        raw = [0.] * 26
        raw[3] = .02
        processed = [.2] * 26
        processed[3] = .21
        targets = processed[::-1]
        check_interface(names, loaded, mapping, raw, processed, targets)
        for bad in (mapping[:-1], mapping[:-1] + [mapping[0]]):
            with self.assertRaises(ValueError):
                check_interface(names, loaded, bad)
        misrouted = targets.copy()
        misrouted[22], misrouted[21] = misrouted[21], misrouted[22]
        with self.assertRaises(ValueError):
            check_interface(names, loaded, mapping, raw, processed, misrouted)
        bad = targets.copy()
        bad[0] = float('nan')
        with self.assertRaises(ValueError):
            check_interface(names, loaded, mapping, raw, processed, bad)
        check_interface(names, loaded, mapping, raw, processed, targets, backend=targets)
        for backend in (misrouted, bad, targets[:-1], [float('inf')] + targets[1:]):
            with self.assertRaises(ValueError):
                check_interface(names, loaded, mapping, raw, processed, targets, backend=backend)
        raw[3] = 2.
        processed[3] = .5
        targets = processed[::-1]
        check_interface(names, loaded, mapping, raw, processed, targets)


if __name__ == '__main__':
    unittest.main()
