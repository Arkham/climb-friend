import pytest
from climb_friend.balance import base_of_support, offset_for, classify


def test_base_two_feet():
    base = base_of_support((0.4, 0.9), (0.6, 0.9), True, True)
    assert base == (0.4, 0.6, "two_feet")


def test_base_one_foot():
    base = base_of_support((0.4, 0.9), (0.6, 0.9), True, False)
    assert base == (0.4, 0.4, "one_foot")


def test_base_none():
    assert base_of_support((0.4, 0.9), (0.6, 0.9), False, False) is None


def test_offset_zero_inside_base():
    assert offset_for(0.5, (0.4, 0.6, "two_feet"), body_scale=0.4) == 0.0


def test_offset_outside_base_normalized():
    # cog at 0.8, base edge at 0.6 -> raw 0.2, / scale 0.4 = 0.5
    assert offset_for(0.8, (0.4, 0.6, "two_feet"), body_scale=0.4) == pytest.approx(0.5)


def test_classify_thresholds():
    assert classify(0.10, yellow=0.15, red=0.35) == "green"
    assert classify(0.15, yellow=0.15, red=0.35) == "yellow"  # boundary -> yellow
    assert classify(0.34, yellow=0.15, red=0.35) == "yellow"
    assert classify(0.35, yellow=0.15, red=0.35) == "red"     # boundary -> red
