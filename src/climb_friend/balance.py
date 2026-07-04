"""Base of support and balance scoring (feet-centric, 2D)."""

from typing import Literal

BaseKind = Literal["two_feet", "one_foot", "none"]
BalanceState = Literal["green", "yellow", "red"]
Base = tuple[float, float, BaseKind]  # (x_min, x_max, kind)


def base_of_support(
    left_foot: tuple[float, float] | None,
    right_foot: tuple[float, float] | None,
    left_planted: bool,
    right_planted: bool,
) -> Base | None:
    """Horizontal support span from the planted feet, or None if none planted."""
    xs: list[float] = []
    if left_planted and left_foot is not None:
        xs.append(left_foot[0])
    if right_planted and right_foot is not None:
        xs.append(right_foot[0])
    if len(xs) == 2:
        return (min(xs), max(xs), "two_feet")
    if len(xs) == 1:
        return (xs[0], xs[0], "one_foot")
    return None


def offset_for(cog_x: float, base: Base, body_scale: float) -> float:
    """Horizontal distance from COG to the nearest base edge, normalized.

    0.0 when the COG is inside the base. A collapsed (single-foot) base has zero
    width, so any deviation registers immediately — the desired coaching signal.
    """
    x_min, x_max, _ = base
    if cog_x < x_min:
        raw = x_min - cog_x
    elif cog_x > x_max:
        raw = cog_x - x_max
    else:
        raw = 0.0
    return raw / body_scale


def classify(offset: float, yellow: float, red: float) -> BalanceState:
    """Map a normalized offset to a balance state (boundaries escalate)."""
    if offset < yellow:
        return "green"
    if offset < red:
        return "yellow"
    return "red"
