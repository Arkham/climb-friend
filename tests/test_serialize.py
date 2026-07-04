import json
import re

from climb_friend.pipeline import serialize_analysis
from climb_friend.schema import (
    Analysis,
    Balance,
    ClimbWindow,
    FloorInfo,
    Frame,
    Point,
    VideoMeta,
)


def _tiny_analysis() -> Analysis:
    fr = Frame(
        i=0,
        t=0.0333333333,
        confidence=0.98765432,
        active=True,
        landmarks=[(0.123456789, 0.987654321)],
        cog=Point(x=0.5000001, y=0.4999999),
        contacts=None,
        base_of_support=None,
        balance=Balance(state="green", offset=0.1234567),
    )
    return Analysis(
        video=VideoMeta(
            path="video.mp4", width=1080, height=1920, fps=30.0, frame_count=1, duration_s=0.0333333
        ),
        params={"nested": {"threshold": 0.123456789}},
        landmark_names=["nose"],
        floor=FloorInfo(y=0.816532462, auto=True),
        climb_window=ClimbWindow(start_t=0.0, end_t=0.0333, auto=True),
        frames=[fr],
    )


def test_serialize_is_compact():
    s = serialize_analysis(_tiny_analysis())
    assert "\n" not in s  # no pretty-print indentation
    assert ", " not in s and ": " not in s  # compact separators
    # still a valid Analysis after the round trip
    Analysis.model_validate_json(s)


def test_serialize_rounds_floats():
    s = serialize_analysis(_tiny_analysis())
    data = json.loads(s)
    assert data["frames"][0]["landmarks"][0] == [0.12346, 0.98765]  # 5 dp, flat [x, y]
    assert data["params"]["nested"]["threshold"] == 0.12346  # rounds nested dicts too
    # no decimal fraction in the whole document exceeds 5 digits
    for frac in re.findall(r"\d+\.(\d+)", s):
        assert len(frac) <= 5


def test_serialize_is_much_smaller_than_pretty():
    a = _tiny_analysis()
    assert len(serialize_analysis(a)) < len(a.model_dump_json(indent=2))
