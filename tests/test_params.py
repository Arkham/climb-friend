from climb_friend.params import Params


def test_defaults_match_spec():
    p = Params()
    assert p.contact_speed_threshold == 0.02
    assert p.contact_hysteresis_s == 0.15
    assert p.balance_thresholds == {"yellow": 0.15, "red": 0.35}
    assert p.confidence_threshold == 0.6
    assert p.floor == {"margin": 0.05, "min_climb_s": 1.0, "hysteresis_s": 0.3}
    assert p.smoothing == {"min_cutoff": 1.0, "beta": 0.007, "d_cutoff": 1.0}
    assert p.pose_model == "mediapipe_pose_heavy"


def test_as_dict_roundtrips():
    assert Params().as_dict()["balance_thresholds"]["red"] == 0.35
