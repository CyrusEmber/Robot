# Copyright (c) 2022-2026, The Isaac Lab Project Developers (https://github.com/isaac-sim/IsaacLab/blob/main/CONTRIBUTORS.md).
# All rights reserved.
#
# SPDX-License-Identifier: BSD-3-Clause

"""Several perspective cameras read with one app update per step.

``IsaacsimKitPerspectiveVideo.render_rgb_array`` runs ``omni.kit.app.update()`` on every call, so
N instances cost N updates per step. Here the update runs once and each annotator is read after it.
Kit must be running before any method is called.
"""

from __future__ import annotations

import numpy as np


class MultiCameraCapture:
    """``len(names)`` camera prims, one render product and RGB annotator each.

    Args:
        names: camera names, one prim each under ``parent``.
        width: frame width [px].
        height: frame height [px].
        parent: Xform prim that holds the camera prims.
    """

    def __init__(self, names: list[str], width: int = 640, height: int = 360,
                 parent: str = "/World/video_cams"):
        import omni.replicator.core as rep
        import omni.usd
        from pxr import UsdGeom

        stage = omni.usd.get_context().get_stage()
        UsdGeom.Xform.Define(stage, parent)
        self.paths = [f"{parent}/{name}" for name in names]
        self.size = (height, width)
        self.blank = [0] * len(names)
        self._annotators = []
        for path in self.paths:
            camera = UsdGeom.Camera.Define(stage, path)
            # the USD default lens (50 mm on a 20.955 mm aperture, ~23 deg) frames only part of the robot at 5 m
            camera.GetFocalLengthAttr().Set(18.0)
            product = rep.create.render_product(path, (width, height))
            annotator = rep.AnnotatorRegistry.get_annotator("rgb", device="cpu")
            annotator.attach([product])
            self._annotators.append(annotator)

    def set_view(self, index: int, eye, target) -> None:
        """Aim camera ``index`` from ``eye`` at ``target`` [m, world frame]."""
        from isaacsim.core.rendering_manager import ViewportManager

        ViewportManager.set_camera_view(self.paths[index], eye=list(eye), target=list(target))

    def render(self) -> list[np.ndarray]:
        """One ``(h, w, 3)`` uint8 frame per camera. A warmup frame comes back as zeros and is counted in ``blank``."""
        import omni.kit.app

        omni.kit.app.get_app().update()
        h, w = self.size
        frames = []
        for i, annotator in enumerate(self._annotators):
            data = annotator.get_data()
            if isinstance(data, dict):
                data = data.get("data", np.array([], dtype=np.uint8))
            data = np.asarray(data, dtype=np.uint8)
            if data.size == 0:
                self.blank[i] += 1
                frames.append(np.zeros((h, w, 3), dtype=np.uint8))
                continue
            if data.ndim == 1:
                data = data.reshape(h, w, -1)
            frames.append(data[:, :, :3])
        return frames
