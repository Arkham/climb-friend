from climb_friend.floor_window import detect_floor, detect_climb_window


def test_detect_floor_is_near_lowest_feet():
    # feet resting at y=0.9 (floor), rising to 0.4 mid-clip
    ys = [0.9] * 10 + [0.4] * 10 + [0.9] * 10
    floor = detect_floor(ys, percentile=95.0)
    assert 0.85 <= floor <= 0.9


def test_detect_floor_ignores_none():
    assert detect_floor([None, None, 0.9, 0.9], percentile=95.0) is not None


def test_climb_window_is_the_off_floor_span():
    left = [0.9] * 10 + [0.4] * 20 + [0.9] * 10
    right = [0.9] * 10 + [0.45] * 20 + [0.9] * 10
    window = detect_climb_window(left, right, floor_y=0.9, margin=0.1,
                                 fps=30.0, min_climb_s=0.1)
    assert window == (10, 29)


def test_no_window_when_never_off_floor():
    left = [0.9] * 20
    right = [0.9] * 20
    assert detect_climb_window(left, right, floor_y=0.9, margin=0.1,
                               fps=30.0, min_climb_s=0.1) is None


def test_mid_route_rest_does_not_end_climb():
    # feet stay off floor throughout (a hang), never returning to 0.9
    left = [0.9] * 5 + [0.4] * 5 + [0.5] * 5 + [0.4] * 5 + [0.9] * 5
    right = list(left)
    window = detect_climb_window(left, right, floor_y=0.9, margin=0.1,
                                 fps=30.0, min_climb_s=0.1)
    assert window == (5, 19)
