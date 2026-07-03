"""Body-scale reference used to normalize distances (zoom-independent)."""

import numpy as np

from . import landmarks as L


def _mid(lm: np.ndarray, a: int, b: int) -> np.ndarray:
    return (lm[a, :2] + lm[b, :2]) / 2.0


def torso_length(lm: np.ndarray) -> float:
    """Euclidean distance from mid-shoulder to mid-hip (normalized coords)."""
    shoulders = _mid(lm, L.LEFT_SHOULDER, L.RIGHT_SHOULDER)
    hips = _mid(lm, L.LEFT_HIP, L.RIGHT_HIP)
    return float(np.hypot(*(shoulders - hips)))
