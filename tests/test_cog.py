import numpy as np
from climb_friend import landmarks as L
from climb_friend.cog import center_of_gravity, MASS_TABLE, HEAD_MASS


def test_mass_fractions_sum_to_one():
    total = HEAD_MASS + sum(m for *_, m, _ in MASS_TABLE)
    assert abs(total - 1.0) < 1e-9


def test_all_points_same_location():
    lm = np.full((33, 3), 0.5, dtype=float)
    x, y = center_of_gravity(lm)
    assert abs(x - 0.5) < 1e-9
    assert abs(y - 0.5) < 1e-9


def test_head_up_rest_down_weighted_y():
    # Head (ears) at y=0.0, every other landmark at y=1.0, all x=0.5.
    lm = np.full((33, 3), 1.0, dtype=float)
    lm[:, 0] = 0.5
    lm[L.LEFT_EAR, 1] = 0.0
    lm[L.RIGHT_EAR, 1] = 0.0
    x, y = center_of_gravity(lm)
    assert abs(x - 0.5) < 1e-9
    # y = HEAD_MASS*0 + (1 - HEAD_MASS)*1
    assert abs(y - (1.0 - HEAD_MASS)) < 1e-9
