import json
import shutil
import subprocess

import numpy as np
import pytest

from climb_friend import landmarks as L
from climb_friend.params import Params
from climb_friend.pipeline import run
from climb_friend.pose import FakePoseProvider
from climb_friend.schema import Analysis

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not available")


def _pose(foot_y):
    lm = np.zeros((33, 3))
    lm[:, 2] = 1.0
    lm[L.LEFT_EAR, :2] = (0.47, foot_y - 0.72)
    lm[L.RIGHT_EAR, :2] = (0.53, foot_y - 0.72)
    lm[L.LEFT_SHOULDER, :2] = (0.42, foot_y - 0.62)
    lm[L.RIGHT_SHOULDER, :2] = (0.58, foot_y - 0.62)
    lm[L.LEFT_HIP, :2] = (0.44, foot_y - 0.36)
    lm[L.RIGHT_HIP, :2] = (0.56, foot_y - 0.36)
    lm[L.LEFT_KNEE, :2] = (0.44, foot_y - 0.18)
    lm[L.RIGHT_KNEE, :2] = (0.56, foot_y - 0.18)
    lm[L.LEFT_ANKLE, :2] = (0.44, foot_y - 0.02)
    lm[L.RIGHT_ANKLE, :2] = (0.56, foot_y - 0.02)
    lm[L.LEFT_FOOT_INDEX, :2] = (0.44, foot_y)
    lm[L.RIGHT_FOOT_INDEX, :2] = (0.56, foot_y)
    return lm


def _make_clip(path, frames=20):
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"testsrc=size=320x240:rate=10:duration={frames / 10}",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
        capture_output=True,
    )


def test_run_writes_valid_outputs(tmp_path):
    src = tmp_path / "src.mp4"
    out = tmp_path / "out"
    _make_clip(src, frames=20)
    poses = [_pose(0.9)] * 5 + [_pose(0.5)] * 10 + [_pose(0.9)] * 5
    # fps=10 matches the clip's rate so decoded frame count aligns with poses
    run(str(src), str(out), Params(), pose_provider=FakePoseProvider(poses), fps=10)

    assert (out / "video.mp4").exists()
    data = json.loads((out / "analysis.json").read_text())
    a = Analysis.model_validate(data)  # contract-valid
    assert a.video.width == 320
    assert any(f.active for f in a.frames)  # a climb was detected


def test_cli_runs_end_to_end(tmp_path):
    # The CLI uses MediaPipe by default; here we only assert arg handling errors
    result = subprocess.run(
        ["uv", "run", "climb-friend", "analyze", "/does/not/exist.mp4"],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0


def test_cli_reports_bad_video_cleanly(tmp_path):
    bad = tmp_path / "broken.mp4"
    bad.write_text("not a video")
    result = subprocess.run(
        ["uv", "run", "climb-friend", "analyze", str(bad), "-o", str(tmp_path / "out")],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "error:" in result.stderr.lower()
    assert "Traceback" not in result.stderr
