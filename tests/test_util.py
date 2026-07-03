from climb_friend.util import debounce


def test_empty():
    assert debounce([], 3) == []


def test_no_switch_when_below_k():
    # single opposite reading with k=3 must not flip state
    assert debounce([True, True, False, True, True], 3) == [True] * 5


def test_switches_after_k_consecutive():
    flags = [True] * 5 + [False] * 5
    # first False run is length 5 >= 3, so it flips on the 3rd False (index 7)
    assert debounce(flags, 3) == [True, True, True, True, True, True, True, False, False, False]


def test_k_one_is_passthrough():
    flags = [True, False, True, False]
    assert debounce(flags, 1) == flags
