"""Generate a small viewer fixture: public/data/{analysis.json,video.mp4}."""

import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../src"))
from climb_friend import landmarks as L  # noqa: E402
from climb_friend.params import Params  # noqa: E402
from climb_friend.pipeline import run  # noqa: E402
from climb_friend.pose import FakePoseProvider  # noqa: E402


def pose(foot_y, dx=0.0):
    """Feet stay planted (fixed x 0.44/0.56); the upper body leans by dx so the
    COG drifts off the base of support (produces green -> yellow -> red)."""
    lm = np.zeros((33, 3))
    lm[:, 2] = 1.0
    ux = 0.5 + dx  # upper-body / hips center (leans laterally)
    fxl, fxr = 0.44, 0.56  # planted feet, fixed regardless of dx
    hl, hr = ux - 0.06, ux + 0.06  # hips follow the lean
    kl, kr = (fxl + hl) / 2, (fxr + hr) / 2  # knees between fixed ankles and hips
    pts = {
        L.LEFT_EAR: (ux - 0.03, foot_y - 0.72),
        L.RIGHT_EAR: (ux + 0.03, foot_y - 0.72),
        L.LEFT_SHOULDER: (ux - 0.08, foot_y - 0.62),
        L.RIGHT_SHOULDER: (ux + 0.08, foot_y - 0.62),
        L.LEFT_ELBOW: (ux - 0.10, foot_y - 0.50),
        L.RIGHT_ELBOW: (ux + 0.10, foot_y - 0.50),
        L.LEFT_WRIST: (ux - 0.10, foot_y - 0.40),
        L.RIGHT_WRIST: (ux + 0.10, foot_y - 0.40),
        L.LEFT_INDEX: (ux - 0.10, foot_y - 0.38),
        L.RIGHT_INDEX: (ux + 0.10, foot_y - 0.38),
        L.LEFT_HIP: (hl, foot_y - 0.36),
        L.RIGHT_HIP: (hr, foot_y - 0.36),
        L.LEFT_KNEE: (kl, foot_y - 0.18),
        L.RIGHT_KNEE: (kr, foot_y - 0.18),
        L.LEFT_ANKLE: (fxl, foot_y - 0.02),
        L.RIGHT_ANKLE: (fxr, foot_y - 0.02),
        L.LEFT_HEEL: (fxl, foot_y - 0.01),
        L.RIGHT_HEEL: (fxr, foot_y - 0.01),
        L.LEFT_FOOT_INDEX: (fxl, foot_y),
        L.RIGHT_FOOT_INDEX: (fxr, foot_y),
    }
    for i, (px, py) in pts.items():
        lm[i, :2] = (px, py)
    return lm


here = os.path.dirname(__file__)
data = os.path.join(here, "../public/data")
os.makedirs(data, exist_ok=True)
src = os.path.join(data, "_src.mp4")
subprocess.run(
    [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc=size=360x640:rate=10:duration=4",
        "-pix_fmt",
        "yuv420p",
        src,
    ],
    check=True,
    capture_output=True,
)
# 10 standing (centered), 20 climbing with feet planted while the upper body
# leans progressively right (COG drifts off the base -> green -> yellow -> red),
# then 10 back down.
poses = [pose(0.9)] * 10 + [pose(0.5, dx=0.30 * i / 19) for i in range(20)] + [pose(0.9)] * 10
run(src, data, Params(), pose_provider=FakePoseProvider(poses), fps=10)
os.remove(src)
print("fixture written to", data)
