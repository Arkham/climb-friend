"""Whole-body center of gravity via Dempster/Winter segment masses.

Fixed table so the calculation is deterministic across implementations.
Each non-head segment contributes a point at `proximal + com*(distal-proximal)`,
weighted by its mass fraction. The head is a point mass at the ears' midpoint.
Coordinates are normalized image space; only x/y are used (2D).
"""

import numpy as np

from . import landmarks as L

HEAD_MASS = 0.081  # point mass at midpoint(left_ear, right_ear)

# (proximal_idx_or_pair, distal_idx_or_pair, mass_fraction, com_ratio)
# A tuple index -> single landmark; a 2-tuple -> midpoint of two landmarks.
MASS_TABLE = [
    ((L.LEFT_SHOULDER, L.RIGHT_SHOULDER), (L.LEFT_HIP, L.RIGHT_HIP), 0.497, 0.50),  # trunk
    (L.LEFT_SHOULDER, L.LEFT_ELBOW, 0.028, 0.436),   # upper arm L
    (L.RIGHT_SHOULDER, L.RIGHT_ELBOW, 0.028, 0.436),  # upper arm R
    (L.LEFT_ELBOW, L.LEFT_WRIST, 0.016, 0.430),      # forearm L
    (L.RIGHT_ELBOW, L.RIGHT_WRIST, 0.016, 0.430),    # forearm R
    (L.LEFT_WRIST, L.LEFT_INDEX, 0.006, 0.506),      # hand L
    (L.RIGHT_WRIST, L.RIGHT_INDEX, 0.006, 0.506),    # hand R
    (L.LEFT_HIP, L.LEFT_KNEE, 0.100, 0.433),         # thigh L
    (L.RIGHT_HIP, L.RIGHT_KNEE, 0.100, 0.433),       # thigh R
    (L.LEFT_KNEE, L.LEFT_ANKLE, 0.0465, 0.433),      # shank L
    (L.RIGHT_KNEE, L.RIGHT_ANKLE, 0.0465, 0.433),    # shank R
    (L.LEFT_HEEL, L.LEFT_FOOT_INDEX, 0.0145, 0.50),  # foot L
    (L.RIGHT_HEEL, L.RIGHT_FOOT_INDEX, 0.0145, 0.50),  # foot R
]


def _point(lm: np.ndarray, ref) -> np.ndarray:
    if isinstance(ref, tuple):
        return (lm[ref[0], :2] + lm[ref[1], :2]) / 2.0
    return lm[ref, :2]


def center_of_gravity(lm: np.ndarray) -> tuple[float, float]:
    """Return the mass-weighted COG (x, y) in normalized coordinates."""
    acc = _point(lm, (L.LEFT_EAR, L.RIGHT_EAR)) * HEAD_MASS
    for proximal, distal, mass, com in MASS_TABLE:
        p = _point(lm, proximal)
        d = _point(lm, distal)
        acc = acc + (p + com * (d - p)) * mass
    return float(acc[0]), float(acc[1])
