"""Motion-based contact detection: a limb endpoint is 'planted' when slow."""

import math

from .util import debounce


def detect_planted(
    points: list[tuple[float, float] | None],
    body_scales: list[float | None],
    fps: float,
    speed_threshold: float,
    hysteresis_s: float,
) -> list[bool]:
    """Return per-frame planted flags for one limb endpoint.

    `speed_threshold` is in body-scale units per second. A frame counts as
    'slow' when its normalized speed is below the threshold; the result is then
    debounced so brief blips don't toggle the state.
    """
    n = len(points)
    if n == 0:
        return []
    slow = [True] * n
    for i in range(1, n):
        p, q = points[i], points[i - 1]
        bs = body_scales[i]
        if p is None or q is None or not bs:
            slow[i] = slow[i - 1]  # carry across gaps
            continue
        dist = math.hypot(p[0] - q[0], p[1] - q[1])
        speed = dist * fps / bs
        slow[i] = speed < speed_threshold
    slow[0] = slow[1] if n > 1 else True
    return debounce(slow, round(hysteresis_s * fps))
