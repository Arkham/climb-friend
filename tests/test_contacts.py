from climb_friend.contacts import detect_planted


def test_stationary_then_moving():
    # 6 frames stationary, then 6 frames jumping by 0.2 each frame
    pts = [(0.5, 0.9)] * 6 + [(0.5 + 0.2 * i, 0.9) for i in range(1, 7)]
    scales = [0.4] * len(pts)
    planted = detect_planted(pts, scales, fps=30.0, speed_threshold=0.5, hysteresis_s=0.1)
    assert planted[0] is True
    assert planted[2] is True
    assert planted[-1] is False  # fast motion -> in transit


def test_missing_points_carry_state():
    pts = [(0.5, 0.9)] * 4 + [None, None] + [(0.5, 0.9)] * 4
    scales = [0.4] * len(pts)
    planted = detect_planted(pts, scales, fps=30.0, speed_threshold=0.5, hysteresis_s=0.05)
    assert all(planted)  # gaps don't flip a stationary foot to in-transit
