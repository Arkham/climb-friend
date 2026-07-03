"""Detect the floor line and the active climb window from foot heights.

Normalized coords: y grows downward, so the floor is near the maximum foot-y
and a foot is 'off the floor' when its y is below `floor_y - margin`.
"""

import numpy as np


def detect_floor(foot_ys: list[float | None], percentile: float = 95.0) -> float | None:
    """Estimate the floor y as a high percentile of observed foot heights."""
    vals = [y for y in foot_ys if y is not None]
    if not vals:
        return None
    return float(np.percentile(vals, percentile))


def detect_climb_window(
    left_ys: list[float | None],
    right_ys: list[float | None],
    floor_y: float,
    margin: float,
    fps: float,
    min_climb_s: float,
) -> tuple[int, int] | None:
    """Return (start_frame, end_frame) where both feet are off the floor.

    Returns None if the climber is never clearly off the floor.
    """
    n = len(left_ys)
    threshold = floor_y - margin
    active = [
        left_ys[i] is not None
        and right_ys[i] is not None
        and left_ys[i] < threshold
        and right_ys[i] < threshold
        for i in range(n)
    ]
    # Keep only contiguous off-floor runs at least `min_climb_s` long (rejects
    # fidgets); the window spans from the first to the last kept run. Using run
    # lengths rather than a debounce keeps the run's exact frame boundaries.
    min_frames = max(1, round(min_climb_s * fps))
    runs: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if not active[i]:
            i += 1
            continue
        j = i
        while j < n and active[j]:
            j += 1
        if (j - i) >= min_frames:
            runs.append((i, j - 1))
        i = j
    if not runs:
        return None
    return runs[0][0], runs[-1][1]
