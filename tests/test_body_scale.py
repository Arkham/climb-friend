import numpy as np
import pytest
from climb_friend import landmarks as L
from climb_friend.body_scale import torso_length


def _blank():
    return np.zeros((33, 3), dtype=float)


def test_vertical_torso_length():
    lm = _blank()
    lm[L.LEFT_SHOULDER, :2] = (0.4, 0.2)
    lm[L.RIGHT_SHOULDER, :2] = (0.6, 0.2)  # shoulders mid = (0.5, 0.2)
    lm[L.LEFT_HIP, :2] = (0.45, 0.6)
    lm[L.RIGHT_HIP, :2] = (0.55, 0.6)       # hips mid = (0.5, 0.6)
    assert torso_length(lm) == pytest.approx(0.4)


def test_zero_when_collapsed():
    lm = _blank()  # all points at origin
    assert torso_length(lm) == 0.0
