"""Pose estimation behind a swappable protocol.

`estimate(frame_bgr)` returns an (33,3) array of [x, y, visibility] in
normalized image coordinates, or None if no pose was detected.
"""

from typing import Protocol

import numpy as np


class PoseProvider(Protocol):
    def estimate(self, frame_bgr: np.ndarray) -> np.ndarray | None: ...


class FakePoseProvider:
    """Yields pre-supplied landmark arrays in order (for tests/offline use)."""

    def __init__(self, frames: list[np.ndarray | None]) -> None:
        self._frames = list(frames)
        self._i = 0

    def estimate(self, frame_bgr) -> np.ndarray | None:
        if self._i >= len(self._frames):
            return None
        out = self._frames[self._i]
        self._i += 1
        return out


class MediaPipePoseProvider:
    """Adapter over MediaPipe Tasks PoseLandmarker (heavy model)."""

    def __init__(self, model_asset_path: str | None = None) -> None:
        import os

        import mediapipe as mp
        from mediapipe.tasks import python
        from mediapipe.tasks.python import vision

        path = model_asset_path or _default_model_path()
        if not os.path.isfile(path):
            raise FileNotFoundError(
                f"pose model not found at {path}. Run ./scripts/fetch_model.sh "
                "(or set CLIMB_FRIEND_POSE_MODEL to its location)."
            )
        base = python.BaseOptions(model_asset_path=path)
        options = vision.PoseLandmarkerOptions(
            base_options=base,
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
        )
        self._mp = mp
        self._landmarker = vision.PoseLandmarker.create_from_options(options)
        self._ts = 0

    def estimate(self, frame_bgr) -> np.ndarray | None:
        import cv2

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        self._ts += 33  # ms; monotonic, spacing is not critical in VIDEO mode
        result = self._landmarker.detect_for_video(image, self._ts)
        if not result.pose_landmarks:
            return None
        pts = result.pose_landmarks[0]
        arr = np.zeros((33, 3), dtype=float)
        for j, p in enumerate(pts):
            arr[j] = (p.x, p.y, getattr(p, "visibility", 1.0))
        return arr


def _default_model_path() -> str:
    """Path to the bundled pose_landmarker_heavy.task model."""
    import os

    return os.environ.get("CLIMB_FRIEND_POSE_MODEL", "models/pose_landmarker_heavy.task")
