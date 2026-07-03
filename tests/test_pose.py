import numpy as np
from climb_friend.pose import FakePoseProvider


def test_fake_provider_yields_preset_frames_in_order():
    a = np.zeros((33, 3))
    b = None
    provider = FakePoseProvider([a, b])
    assert provider.estimate(object()) is a
    assert provider.estimate(object()) is None


def test_fake_provider_exhaustion_returns_none():
    provider = FakePoseProvider([np.zeros((33, 3))])
    provider.estimate(object())
    assert provider.estimate(object()) is None
