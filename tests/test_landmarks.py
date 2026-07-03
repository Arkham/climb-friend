from climb_friend import landmarks as L


def test_names_has_33_entries():
    assert len(L.NAMES) == 33


def test_key_indices_map_to_expected_names():
    assert L.NAMES[L.LEFT_SHOULDER] == "left_shoulder"
    assert L.NAMES[L.RIGHT_HIP] == "right_hip"
    assert L.NAMES[L.LEFT_FOOT_INDEX] == "left_foot_index"
    assert L.NAMES[L.NOSE] == "nose"


def test_key_joints_are_eight():
    assert len(L.KEY_JOINTS) == 8
    assert L.LEFT_SHOULDER in L.KEY_JOINTS
    assert L.RIGHT_ANKLE in L.KEY_JOINTS
