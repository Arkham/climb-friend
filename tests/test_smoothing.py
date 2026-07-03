import statistics
from climb_friend.smoothing import OneEuroFilter


def test_constant_signal_is_unchanged():
    f = OneEuroFilter(freq=30.0, min_cutoff=1.0, beta=0.007, d_cutoff=1.0)
    outs = [f(5.0) for _ in range(10)]
    assert all(abs(o - 5.0) < 1e-9 for o in outs)


def test_first_value_passes_through():
    f = OneEuroFilter(freq=30.0)
    assert f(3.14) == 3.14


def test_reduces_variance_of_noisy_signal():
    f = OneEuroFilter(freq=30.0, min_cutoff=1.0, beta=0.0, d_cutoff=1.0)
    noisy = [0.0, 1.0] * 40  # alternating square wave around 0.5
    smoothed = [f(v) for v in noisy]
    # discard warmup, compare spread of the tail
    assert statistics.pstdev(smoothed[20:]) < statistics.pstdev(noisy[20:])
