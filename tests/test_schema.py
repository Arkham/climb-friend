import pytest
from pydantic import ValidationError
from climb_friend.schema import Analysis, Frame, Balance


def _min_frame(**over):
    base = dict(
        i=0,
        t=0.0,
        confidence=0.0,
        active=False,
        landmarks=[],
        cog=None,
        contacts=None,
        base_of_support=None,
        balance=Balance(state="no_pose"),
    )
    base.update(over)
    return Frame(**base)


def test_no_pose_frame_validates():
    f = _min_frame()
    assert f.balance.offset is None


def test_invalid_state_rejected():
    with pytest.raises(ValidationError):
        Balance(state="purple")


def test_full_analysis_roundtrips_json():
    a = Analysis(
        version=1,
        video={
            "path": "video.mp4",
            "width": 1080,
            "height": 1920,
            "fps": 30,
            "frame_count": 1,
            "duration_s": 0.033,
        },
        params={"pose_model": "mediapipe_pose_heavy"},
        landmark_names=["nose"],
        floor={"y": 0.9, "auto": True},
        climb_window={"start_t": 0.0, "end_t": 0.0, "auto": True},
        frames=[_min_frame()],
    )
    dumped = a.model_dump_json()
    reparsed = Analysis.model_validate_json(dumped)
    assert reparsed.frames[0].balance.state == "no_pose"
