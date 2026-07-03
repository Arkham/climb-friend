import numpy as np
from climb_friend import landmarks as L
from climb_friend.params import Params
from climb_friend.pipeline import analyze
from climb_friend.schema import Analysis


def _standing_pose(foot_y: float, cog_x_shift: float = 0.0) -> np.ndarray:
    """A plausible upright pose with feet at `foot_y`, visibility 1.0."""
    lm = np.zeros((33, 3), dtype=float)
    lm[:, 2] = 1.0
    x = 0.5 + cog_x_shift
    lm[L.LEFT_EAR, :2] = (x - 0.03, foot_y - 0.72)
    lm[L.RIGHT_EAR, :2] = (x + 0.03, foot_y - 0.72)
    lm[L.LEFT_SHOULDER, :2] = (x - 0.08, foot_y - 0.62)
    lm[L.RIGHT_SHOULDER, :2] = (x + 0.08, foot_y - 0.62)
    lm[L.LEFT_ELBOW, :2] = (x - 0.10, foot_y - 0.50)
    lm[L.RIGHT_ELBOW, :2] = (x + 0.10, foot_y - 0.50)
    lm[L.LEFT_WRIST, :2] = (x - 0.10, foot_y - 0.40)
    lm[L.RIGHT_WRIST, :2] = (x + 0.10, foot_y - 0.40)
    lm[L.LEFT_INDEX, :2] = (x - 0.10, foot_y - 0.38)
    lm[L.RIGHT_INDEX, :2] = (x + 0.10, foot_y - 0.38)
    lm[L.LEFT_HIP, :2] = (x - 0.06, foot_y - 0.36)
    lm[L.RIGHT_HIP, :2] = (x + 0.06, foot_y - 0.36)
    lm[L.LEFT_KNEE, :2] = (x - 0.06, foot_y - 0.18)
    lm[L.RIGHT_KNEE, :2] = (x + 0.06, foot_y - 0.18)
    lm[L.LEFT_ANKLE, :2] = (x - 0.06, foot_y - 0.02)
    lm[L.RIGHT_ANKLE, :2] = (x + 0.06, foot_y - 0.02)
    lm[L.LEFT_HEEL, :2] = (x - 0.06, foot_y - 0.01)
    lm[L.RIGHT_HEEL, :2] = (x + 0.06, foot_y - 0.01)
    lm[L.LEFT_FOOT_INDEX, :2] = (x - 0.06, foot_y)
    lm[L.RIGHT_FOOT_INDEX, :2] = (x + 0.06, foot_y)
    return lm


def _synthetic_climb():
    # 30 frames standing (feet at 0.9), 60 climbing (feet at 0.5), 30 back down.
    # The climb (60 frames @ 30fps = 2s) exceeds the default min_climb_s of 1.0s,
    # and the long stationary runs let the smoothing settle and feet read planted.
    frames = [_standing_pose(0.9) for _ in range(30)]
    frames += [_standing_pose(0.5) for _ in range(60)]
    frames += [_standing_pose(0.9) for _ in range(30)]
    return frames


def test_returns_valid_analysis():
    frames = _synthetic_climb()
    a = analyze(frames, fps=30.0, width=1080, height=1920, params=Params())
    assert isinstance(a, Analysis)
    assert len(a.frames) == 120
    # schema roundtrip proves it is contract-valid
    Analysis.model_validate_json(a.model_dump_json())


def test_climb_window_excludes_standing():
    frames = _synthetic_climb()
    a = analyze(frames, fps=30.0, width=1080, height=1920, params=Params())
    # standing frames are idle, climbing frames are active
    assert a.frames[0].balance.state == "idle"
    assert a.frames[0].active is False
    assert a.frames[60].active is True
    assert a.frames[-1].active is False


def test_no_pose_frames_are_marked():
    frames = _synthetic_climb()
    frames[45] = None
    a = analyze(frames, fps=30.0, width=1080, height=1920, params=Params())
    assert a.frames[45].balance.state == "no_pose"
    assert a.frames[45].cog is None
    assert a.frames[45].contacts is None


def test_balanced_climb_reads_green():
    # centered COG over both planted feet during the climb
    frames = _synthetic_climb()
    a = analyze(frames, fps=30.0, width=1080, height=1920, params=Params())
    mid = a.frames[60]
    assert mid.active is True
    assert mid.balance.state == "green"  # COG centered over both planted feet
    assert mid.balance.offset is not None
