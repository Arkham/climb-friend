# climb-friend — Analysis Pipeline Implementation Plan (Plan 1 of 2)

> For agentic workers: REQUIRED: Use subagent-driven-development
> (if subagents available) or executing-plans to implement this plan.

Goal: Build the Python `analyze` pipeline that turns a climbing video into
`out/analysis.json` + `out/video.mp4`, exactly matching the contract in
`docs/superpowers/specs/2026-07-03-climb-friend-design.md`.

Architecture: A thin CLI + IO layer (ffmpeg transcode, ffprobe, frame reading,
MediaPipe pose) wraps a **pure, deterministic core** (`analyze()`), which takes
a sequence of per-frame pose landmarks and produces a validated `Analysis`
object. All the interesting logic — center of gravity, One-Euro smoothing,
motion-based contact detection, floor-based climb-window detection, base of
support + balance scoring — lives in small pure modules tested with synthetic
landmark data, so the whole algorithm is covered without needing MediaPipe or a
real video in CI. MediaPipe and OpenCV/ffmpeg are isolated behind swappable
adapters (a `PoseProvider` protocol + a `video` module).

Tech Stack: Python 3.13, `uv`, numpy, pydantic v2 (schema/validation), MediaPipe
Pose (pose adapter only), OpenCV (frame reading only), ffmpeg/ffprobe
(subprocess), pytest + ruff.

Scope note: This is Plan 1 (the analysis pipeline). Plan 2 (the browser viewer +
export) is a separate plan that consumes `analysis.json` + `video.mp4`. The
`Analysis` schema built here is the contract between them.

Coordinate convention everywhere: normalized `[0,1]`, x increases right, y
increases **down** (0 = top of frame, 1 = bottom). The floor is therefore near
the **maximum** foot-y; a foot is "off the floor" when its y is **smaller** than
the floor line.

---

## File structure

Created under a `src/` layout:

- `src/climb_friend/__init__.py` — package marker.
- `src/climb_friend/util.py` — `debounce()` hysteresis helper (shared).
- `src/climb_friend/landmarks.py` — MediaPipe landmark index constants + names.
- `src/climb_friend/body_scale.py` — `torso_length()` scale reference.
- `src/climb_friend/cog.py` — `center_of_gravity()` + fixed Dempster segment table.
- `src/climb_friend/smoothing.py` — `OneEuroFilter`.
- `src/climb_friend/contacts.py` — `detect_planted()` motion-based contact.
- `src/climb_friend/floor_window.py` — `detect_floor()`, `detect_climb_window()`.
- `src/climb_friend/balance.py` — `base_of_support()`, `offset_for()`, `classify()`.
- `src/climb_friend/params.py` — `Params` defaults dataclass.
- `src/climb_friend/schema.py` — pydantic models for `analysis.json`.
- `src/climb_friend/pipeline.py` — pure `analyze()` + IO `run()`.
- `src/climb_friend/pose.py` — `PoseProvider` protocol, `FakePoseProvider`, `MediaPipePoseProvider`.
- `src/climb_friend/video.py` — `transcode()`, `probe()`, `iter_frames()`.
- `src/climb_friend/cli.py` — `analyze` command entry point.
- `tests/...` — one test file per module above.

---

## Task 0: Project scaffolding

**Files:**
- Create: `pyproject.toml`, `src/climb_friend/__init__.py`, `tests/__init__.py`

- [ ] Step 1: Initialize the uv project (package layout)

Run:
```
cd /Users/arkham/code/climb-friend
uv init --package --name climb-friend --python 3.13
```

- [ ] Step 2: Replace `pyproject.toml` with the full config

```toml
[project]
name = "climb-friend"
version = "0.1.0"
description = "Balance-coaching overlay for climbing videos"
requires-python = ">=3.11,<3.14"
dependencies = [
    "numpy>=1.26",
    "pydantic>=2.6",
    "opencv-python>=4.9",
    "mediapipe>=0.10.35",
]

[project.scripts]
climb-friend = "climb_friend.cli:main"

[dependency-groups]
dev = [
    "pytest>=8.0",
    "ruff>=0.6",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.pytest.ini_options]
testpaths = ["tests"]

[tool.ruff]
line-length = 100
```

- [ ] Step 3: Create package + test markers

```
mkdir -p src/climb_friend tests
touch src/climb_friend/__init__.py tests/__init__.py
```

`src/climb_friend/__init__.py`:
```python
__version__ = "0.1.0"
```

- [ ] Step 4: Sync and verify the toolchain

Run:
```
uv sync
uv run pytest -q
```
Expected: pytest runs and reports `no tests ran` (exit code 5) — the environment
resolves and MediaPipe/OpenCV install cleanly. If MediaPipe fails to install,
STOP and report; do not proceed.

- [ ] Step 5: Commit

```
git add -A
git commit -m "chore: scaffold climb-friend python package"
```

---

## Task 1: `debounce()` hysteresis helper

**Files:**
- Create: `src/climb_friend/util.py`
- Test: `tests/test_util.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_util.py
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
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_util.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.util`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/util.py
"""Small shared helpers with no domain dependencies."""


def debounce(flags: list[bool], k: int) -> list[bool]:
    """Suppress state changes shorter than `k` consecutive opposite readings.

    Starts in the state of the first flag. Switches to the opposite state only
    after seeing `k` opposite readings in a row (then resets the counter).
    """
    if not flags:
        return []
    k = max(1, k)
    out: list[bool] = []
    state = flags[0]
    opposite = 0
    for f in flags:
        if f == state:
            opposite = 0
        else:
            opposite += 1
            if opposite >= k:
                state = f
                opposite = 0
        out.append(state)
    return out
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_util.py`
Expected: PASS (4 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/util.py tests/test_util.py
git commit -m "feat: add debounce hysteresis helper"
```

---

## Task 2: Landmark index constants

**Files:**
- Create: `src/climb_friend/landmarks.py`
- Test: `tests/test_landmarks.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_landmarks.py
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
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_landmarks.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.landmarks`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/landmarks.py
"""MediaPipe Pose landmark indices and names (33-point BlazePose topology)."""

NOSE = 0
LEFT_EYE_INNER = 1
LEFT_EYE = 2
LEFT_EYE_OUTER = 3
RIGHT_EYE_INNER = 4
RIGHT_EYE = 5
RIGHT_EYE_OUTER = 6
LEFT_EAR = 7
RIGHT_EAR = 8
MOUTH_LEFT = 9
MOUTH_RIGHT = 10
LEFT_SHOULDER = 11
RIGHT_SHOULDER = 12
LEFT_ELBOW = 13
RIGHT_ELBOW = 14
LEFT_WRIST = 15
RIGHT_WRIST = 16
LEFT_PINKY = 17
RIGHT_PINKY = 18
LEFT_INDEX = 19
RIGHT_INDEX = 20
LEFT_THUMB = 21
RIGHT_THUMB = 22
LEFT_HIP = 23
RIGHT_HIP = 24
LEFT_KNEE = 25
RIGHT_KNEE = 26
LEFT_ANKLE = 27
RIGHT_ANKLE = 28
LEFT_HEEL = 29
RIGHT_HEEL = 30
LEFT_FOOT_INDEX = 31
RIGHT_FOOT_INDEX = 32

NAMES = [
    "nose", "left_eye_inner", "left_eye", "left_eye_outer",
    "right_eye_inner", "right_eye", "right_eye_outer",
    "left_ear", "right_ear", "mouth_left", "mouth_right",
    "left_shoulder", "right_shoulder", "left_elbow", "right_elbow",
    "left_wrist", "right_wrist", "left_pinky", "right_pinky",
    "left_index", "right_index", "left_thumb", "right_thumb",
    "left_hip", "right_hip", "left_knee", "right_knee",
    "left_ankle", "right_ankle", "left_heel", "right_heel",
    "left_foot_index", "right_foot_index",
]

# Joints used to compute per-frame confidence (mean visibility).
KEY_JOINTS = (
    LEFT_SHOULDER, RIGHT_SHOULDER, LEFT_HIP, RIGHT_HIP,
    LEFT_KNEE, RIGHT_KNEE, LEFT_ANKLE, RIGHT_ANKLE,
)
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_landmarks.py`
Expected: PASS (3 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/landmarks.py tests/test_landmarks.py
git commit -m "feat: add MediaPipe landmark index constants"
```

---

## Task 3: Body-scale reference (`torso_length`)

**Depends on:** Task 2

**Files:**
- Create: `src/climb_friend/body_scale.py`
- Test: `tests/test_body_scale.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_body_scale.py
import numpy as np
import pytest
from climb_friend import landmarks as L
from climb_friend.body_scale import torso_length


def _blank():
    return np.zeros((33, 3), dtype=float)


def test_vertical_torso_length():
    lm = _blank()
    lm[L.LEFT_SHOULDER, :2] = (0.4, 0.2)
    lm[L.RIGHT_SHOULDER, :2] = (0.6, 0.2)  # shoulders mid = (0.5, 0.2)
    lm[L.LEFT_HIP, :2] = (0.45, 0.6)
    lm[L.RIGHT_HIP, :2] = (0.55, 0.6)       # hips mid = (0.5, 0.6)
    assert torso_length(lm) == pytest.approx(0.4)


def test_zero_when_collapsed():
    lm = _blank()  # all points at origin
    assert torso_length(lm) == 0.0
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_body_scale.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.body_scale`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/body_scale.py
"""Body-scale reference used to normalize distances (zoom-independent)."""

import numpy as np

from . import landmarks as L


def _mid(lm: np.ndarray, a: int, b: int) -> np.ndarray:
    return (lm[a, :2] + lm[b, :2]) / 2.0


def torso_length(lm: np.ndarray) -> float:
    """Euclidean distance from mid-shoulder to mid-hip (normalized coords)."""
    shoulders = _mid(lm, L.LEFT_SHOULDER, L.RIGHT_SHOULDER)
    hips = _mid(lm, L.LEFT_HIP, L.RIGHT_HIP)
    return float(np.hypot(*(shoulders - hips)))
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_body_scale.py`
Expected: PASS (2 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/body_scale.py tests/test_body_scale.py
git commit -m "feat: add torso-length body-scale reference"
```

---

## Task 4: Center of gravity (`center_of_gravity`)

**Depends on:** Task 2

**Files:**
- Create: `src/climb_friend/cog.py`
- Test: `tests/test_cog.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_cog.py
import numpy as np
from climb_friend import landmarks as L
from climb_friend.cog import center_of_gravity, MASS_TABLE, HEAD_MASS


def test_mass_fractions_sum_to_one():
    total = HEAD_MASS + sum(m for *_ , m, _ in MASS_TABLE)
    assert abs(total - 1.0) < 1e-9


def test_all_points_same_location():
    lm = np.full((33, 3), 0.5, dtype=float)
    x, y = center_of_gravity(lm)
    assert abs(x - 0.5) < 1e-9
    assert abs(y - 0.5) < 1e-9


def test_head_up_rest_down_weighted_y():
    # Head (ears) at y=0.0, every other landmark at y=1.0, all x=0.5.
    lm = np.full((33, 3), 1.0, dtype=float)
    lm[:, 0] = 0.5
    lm[L.LEFT_EAR, 1] = 0.0
    lm[L.RIGHT_EAR, 1] = 0.0
    x, y = center_of_gravity(lm)
    assert abs(x - 0.5) < 1e-9
    # y = HEAD_MASS*0 + (1 - HEAD_MASS)*1
    assert abs(y - (1.0 - HEAD_MASS)) < 1e-9
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_cog.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.cog`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/cog.py
"""Whole-body center of gravity via Dempster/Winter segment masses.

Fixed table so the calculation is deterministic across implementations.
Each non-head segment contributes a point at `proximal + com*(distal-proximal)`,
weighted by its mass fraction. The head is a point mass at the ears' midpoint.
Coordinates are normalized image space; only x/y are used (2D).
"""

import numpy as np

from . import landmarks as L

HEAD_MASS = 0.081  # point mass at midpoint(left_ear, right_ear)

# (proximal_idx_or_pair, distal_idx_or_pair, mass_fraction, com_ratio)
# A tuple index -> single landmark; a 2-tuple -> midpoint of two landmarks.
MASS_TABLE = [
    ((L.LEFT_SHOULDER, L.RIGHT_SHOULDER), (L.LEFT_HIP, L.RIGHT_HIP), 0.497, 0.50),  # trunk
    (L.LEFT_SHOULDER, L.LEFT_ELBOW, 0.028, 0.436),   # upper arm L
    (L.RIGHT_SHOULDER, L.RIGHT_ELBOW, 0.028, 0.436), # upper arm R
    (L.LEFT_ELBOW, L.LEFT_WRIST, 0.016, 0.430),      # forearm L
    (L.RIGHT_ELBOW, L.RIGHT_WRIST, 0.016, 0.430),    # forearm R
    (L.LEFT_WRIST, L.LEFT_INDEX, 0.006, 0.506),      # hand L
    (L.RIGHT_WRIST, L.RIGHT_INDEX, 0.006, 0.506),    # hand R
    (L.LEFT_HIP, L.LEFT_KNEE, 0.100, 0.433),         # thigh L
    (L.RIGHT_HIP, L.RIGHT_KNEE, 0.100, 0.433),       # thigh R
    (L.LEFT_KNEE, L.LEFT_ANKLE, 0.0465, 0.433),      # shank L
    (L.RIGHT_KNEE, L.RIGHT_ANKLE, 0.0465, 0.433),    # shank R
    (L.LEFT_HEEL, L.LEFT_FOOT_INDEX, 0.0145, 0.50),  # foot L
    (L.RIGHT_HEEL, L.RIGHT_FOOT_INDEX, 0.0145, 0.50),# foot R
]


def _point(lm: np.ndarray, ref) -> np.ndarray:
    if isinstance(ref, tuple):
        return (lm[ref[0], :2] + lm[ref[1], :2]) / 2.0
    return lm[ref, :2]


def center_of_gravity(lm: np.ndarray) -> tuple[float, float]:
    """Return the mass-weighted COG (x, y) in normalized coordinates."""
    acc = _point(lm, (L.LEFT_EAR, L.RIGHT_EAR)) * HEAD_MASS
    for proximal, distal, mass, com in MASS_TABLE:
        p = _point(lm, proximal)
        d = _point(lm, distal)
        acc = acc + (p + com * (d - p)) * mass
    return float(acc[0]), float(acc[1])
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_cog.py`
Expected: PASS (3 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/cog.py tests/test_cog.py
git commit -m "feat: add center-of-gravity computation (Dempster segments)"
```

---

## Task 5: One-Euro smoothing filter

**Files:**
- Create: `src/climb_friend/smoothing.py`
- Test: `tests/test_smoothing.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_smoothing.py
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
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_smoothing.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.smoothing`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/smoothing.py
"""One-Euro filter (Casiez et al.) for jitter-free 1-D signals at fixed fps."""

import math


def _alpha(cutoff: float, dt: float) -> float:
    tau = 1.0 / (2.0 * math.pi * cutoff)
    return 1.0 / (1.0 + tau / dt)


class OneEuroFilter:
    def __init__(
        self,
        freq: float,
        min_cutoff: float = 1.0,
        beta: float = 0.0,
        d_cutoff: float = 1.0,
    ) -> None:
        self.freq = freq
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self._x_prev: float | None = None
        self._dx_prev = 0.0

    def __call__(self, x: float) -> float:
        dt = 1.0 / self.freq
        if self._x_prev is None:
            self._x_prev = x
            return x
        dx = (x - self._x_prev) * self.freq
        a_d = _alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1.0 - a_d) * self._dx_prev
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = _alpha(cutoff, dt)
        x_hat = a * x + (1.0 - a) * self._x_prev
        self._x_prev = x_hat
        self._dx_prev = dx_hat
        return x_hat
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_smoothing.py`
Expected: PASS (3 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/smoothing.py tests/test_smoothing.py
git commit -m "feat: add One-Euro smoothing filter"
```

---

## Task 6: Motion-based contact detection

**Depends on:** Task 1

**Files:**
- Create: `src/climb_friend/contacts.py`
- Test: `tests/test_contacts.py`

`points` is a per-frame list of `(x, y)` tuples or `None`. `body_scales` is a
per-frame list of floats or `None`. Speed is `distance * fps / body_scale`.

- [ ] Step 1: Write the failing test

```python
# tests/test_contacts.py
from climb_friend.contacts import detect_planted


def test_stationary_then_moving():
    # 6 frames stationary, then 6 frames jumping by 0.2 each frame
    pts = [(0.5, 0.9)] * 6 + [(0.5 + 0.2 * i, 0.9) for i in range(1, 7)]
    scales = [0.4] * len(pts)
    planted = detect_planted(pts, scales, fps=30.0, speed_threshold=0.5, hysteresis_s=0.1)
    assert planted[0] is True
    assert planted[2] is True
    assert planted[-1] is False  # fast motion -> in transit


def test_missing_points_carry_state():
    pts = [(0.5, 0.9)] * 4 + [None, None] + [(0.5, 0.9)] * 4
    scales = [0.4] * len(pts)
    planted = detect_planted(pts, scales, fps=30.0, speed_threshold=0.5, hysteresis_s=0.05)
    assert all(planted)  # gaps don't flip a stationary foot to in-transit
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_contacts.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.contacts`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/contacts.py
"""Motion-based contact detection: a limb endpoint is 'planted' when slow."""

import math

from .util import debounce


def detect_planted(
    points: list[tuple[float, float] | None],
    body_scales: list[float | None],
    fps: float,
    speed_threshold: float,
    hysteresis_s: float,
) -> list[bool]:
    """Return per-frame planted flags for one limb endpoint.

    `speed_threshold` is in body-scale units per second. A frame counts as
    'slow' when its normalized speed is below the threshold; the result is then
    debounced so brief blips don't toggle the state.
    """
    n = len(points)
    if n == 0:
        return []
    slow = [True] * n
    for i in range(1, n):
        p, q = points[i], points[i - 1]
        bs = body_scales[i]
        if p is None or q is None or not bs:
            slow[i] = slow[i - 1]  # carry across gaps
            continue
        dist = math.hypot(p[0] - q[0], p[1] - q[1])
        speed = dist * fps / bs
        slow[i] = speed < speed_threshold
    slow[0] = slow[1] if n > 1 else True
    return debounce(slow, round(hysteresis_s * fps))
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_contacts.py`
Expected: PASS (2 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/contacts.py tests/test_contacts.py
git commit -m "feat: add motion-based contact detection"
```

---

## Task 7: Floor detection + climb-window segmentation

**Files:**
- Create: `src/climb_friend/floor_window.py`
- Test: `tests/test_floor_window.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_floor_window.py
from climb_friend.floor_window import detect_floor, detect_climb_window


def test_detect_floor_is_near_lowest_feet():
    # feet resting at y=0.9 (floor), rising to 0.4 mid-clip
    ys = [0.9] * 10 + [0.4] * 10 + [0.9] * 10
    floor = detect_floor(ys, percentile=95.0)
    assert 0.85 <= floor <= 0.9


def test_detect_floor_ignores_none():
    assert detect_floor([None, None, 0.9, 0.9], percentile=95.0) is not None


def test_climb_window_is_the_off_floor_span():
    left = [0.9] * 10 + [0.4] * 20 + [0.9] * 10
    right = [0.9] * 10 + [0.45] * 20 + [0.9] * 10
    window = detect_climb_window(left, right, floor_y=0.9, margin=0.1,
                                 fps=30.0, min_climb_s=0.1)
    assert window == (10, 29)


def test_no_window_when_never_off_floor():
    left = [0.9] * 20
    right = [0.9] * 20
    assert detect_climb_window(left, right, floor_y=0.9, margin=0.1,
                               fps=30.0, min_climb_s=0.1) is None


def test_mid_route_rest_does_not_end_climb():
    # feet stay off floor throughout (a hang), never returning to 0.9
    left = [0.9] * 5 + [0.4] * 5 + [0.5] * 5 + [0.4] * 5 + [0.9] * 5
    right = list(left)
    window = detect_climb_window(left, right, floor_y=0.9, margin=0.1,
                                 fps=30.0, min_climb_s=0.1)
    assert window == (5, 19)
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_floor_window.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.floor_window`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/floor_window.py
"""Detect the floor line and the active climb window from foot heights.

Normalized coords: y grows downward, so the floor is near the maximum foot-y
and a foot is 'off the floor' when its y is below `floor_y - margin`.
"""

import numpy as np


def detect_floor(foot_ys: list[float | None], percentile: float = 95.0) -> float | None:
    """Estimate the floor y as a high percentile of observed foot heights."""
    vals = [y for y in foot_ys if y is not None]
    if not vals:
        return None
    return float(np.percentile(vals, percentile))


def detect_climb_window(
    left_ys: list[float | None],
    right_ys: list[float | None],
    floor_y: float,
    margin: float,
    fps: float,
    min_climb_s: float,
) -> tuple[int, int] | None:
    """Return (start_frame, end_frame) where both feet are off the floor.

    Returns None if the climber is never clearly off the floor.
    """
    n = len(left_ys)
    threshold = floor_y - margin
    active = [
        left_ys[i] is not None and right_ys[i] is not None
        and left_ys[i] < threshold and right_ys[i] < threshold
        for i in range(n)
    ]
    # Keep only contiguous off-floor runs at least `min_climb_s` long (rejects
    # fidgets); the window spans from the first to the last kept run. Using run
    # lengths rather than a debounce keeps the run's exact frame boundaries.
    min_frames = max(1, round(min_climb_s * fps))
    runs: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if not active[i]:
            i += 1
            continue
        j = i
        while j < n and active[j]:
            j += 1
        if (j - i) >= min_frames:
            runs.append((i, j - 1))
        i = j
    if not runs:
        return None
    return runs[0][0], runs[-1][1]
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_floor_window.py`
Expected: PASS (5 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/floor_window.py tests/test_floor_window.py
git commit -m "feat: add floor detection and climb-window segmentation"
```

---

## Task 8: Base of support + balance scoring

**Files:**
- Create: `src/climb_friend/balance.py`
- Test: `tests/test_balance.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_balance.py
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
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_balance.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.balance`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/balance.py
"""Base of support and balance scoring (feet-centric, 2D)."""

Base = tuple[float, float, str]  # (x_min, x_max, kind)


def base_of_support(
    left_foot: tuple[float, float] | None,
    right_foot: tuple[float, float] | None,
    left_planted: bool,
    right_planted: bool,
) -> Base | None:
    """Horizontal support span from the planted feet, or None if none planted."""
    xs: list[float] = []
    if left_planted and left_foot is not None:
        xs.append(left_foot[0])
    if right_planted and right_foot is not None:
        xs.append(right_foot[0])
    if len(xs) == 2:
        return (min(xs), max(xs), "two_feet")
    if len(xs) == 1:
        return (xs[0], xs[0], "one_foot")
    return None


def offset_for(cog_x: float, base: Base, body_scale: float) -> float:
    """Horizontal distance from COG to the nearest base edge, normalized.

    0.0 when the COG is inside the base. A collapsed (single-foot) base has zero
    width, so any deviation registers immediately — the desired coaching signal.
    """
    x_min, x_max, _ = base
    if cog_x < x_min:
        raw = x_min - cog_x
    elif cog_x > x_max:
        raw = cog_x - x_max
    else:
        raw = 0.0
    return raw / body_scale


def classify(offset: float, yellow: float, red: float) -> str:
    """Map a normalized offset to a balance state (boundaries escalate)."""
    if offset < yellow:
        return "green"
    if offset < red:
        return "yellow"
    return "red"
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_balance.py`
Expected: PASS (6 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/balance.py tests/test_balance.py
git commit -m "feat: add base-of-support and balance scoring"
```

---

## Task 9: Params defaults

**Files:**
- Create: `src/climb_friend/params.py`
- Test: `tests/test_params.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_params.py
from climb_friend.params import Params


def test_defaults_match_spec():
    p = Params()
    assert p.contact_speed_threshold == 0.02
    assert p.contact_hysteresis_s == 0.15
    assert p.balance_thresholds == {"yellow": 0.15, "red": 0.35}
    assert p.confidence_threshold == 0.6
    assert p.floor == {"margin": 0.05, "min_climb_s": 1.0, "hysteresis_s": 0.3}
    assert p.smoothing == {"min_cutoff": 1.0, "beta": 0.007, "d_cutoff": 1.0}
    assert p.pose_model == "mediapipe_pose_heavy"


def test_as_dict_roundtrips():
    assert Params().as_dict()["balance_thresholds"]["red"] == 0.35
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_params.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.params`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/params.py
"""Analysis parameters (every knob, for reproducibility). Matches the spec."""

from dataclasses import asdict, dataclass, field


@dataclass
class Params:
    pose_model: str = "mediapipe_pose_heavy"
    contact_speed_threshold: float = 0.02  # body-scale units / second
    contact_hysteresis_s: float = 0.15
    confidence_threshold: float = 0.6
    balance_thresholds: dict = field(
        default_factory=lambda: {"yellow": 0.15, "red": 0.35}
    )
    floor: dict = field(
        default_factory=lambda: {"margin": 0.05, "min_climb_s": 1.0, "hysteresis_s": 0.3}
    )
    smoothing: dict = field(
        default_factory=lambda: {"min_cutoff": 1.0, "beta": 0.007, "d_cutoff": 1.0}
    )

    def as_dict(self) -> dict:
        return asdict(self)
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_params.py`
Expected: PASS (2 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/params.py tests/test_params.py
git commit -m "feat: add analysis Params defaults"
```

---

## Task 10: `analysis.json` schema (pydantic)

**Files:**
- Create: `src/climb_friend/schema.py`
- Test: `tests/test_schema.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_schema.py
import pytest
from pydantic import ValidationError
from climb_friend.schema import Analysis, Frame, Balance


def _min_frame(**over):
    base = dict(i=0, t=0.0, confidence=0.0, active=False,
                landmarks=[], cog=None, contacts=None,
                base_of_support=None, balance=Balance(state="no_pose"))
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
        video={"path": "video.mp4", "width": 1080, "height": 1920,
               "fps": 30, "frame_count": 1, "duration_s": 0.033},
        params={"pose_model": "mediapipe_pose_heavy"},
        floor={"y": 0.9, "auto": True},
        climb_window={"start_t": 0.0, "end_t": 0.0, "auto": True},
        frames=[_min_frame()],
    )
    dumped = a.model_dump_json()
    reparsed = Analysis.model_validate_json(dumped)
    assert reparsed.frames[0].balance.state == "no_pose"
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_schema.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.schema`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/schema.py
"""Pydantic models for analysis.json — the contract with the viewer/export."""

from typing import Literal

from pydantic import BaseModel

BalanceState = Literal[
    "green", "yellow", "red", "dynamic", "idle", "no_pose", "low_confidence"
]
BaseKind = Literal["two_feet", "one_foot", "none"]


class Landmark(BaseModel):
    name: str
    x: float
    y: float
    v: float


class Point(BaseModel):
    x: float
    y: float


class Contact(BaseModel):
    planted: bool
    x: float
    y: float


class Contacts(BaseModel):
    left_foot: Contact
    right_foot: Contact
    left_hand: Contact
    right_hand: Contact


class BaseOfSupport(BaseModel):
    x_min: float
    x_max: float
    kind: BaseKind


class Balance(BaseModel):
    state: BalanceState
    offset: float | None = None


class Frame(BaseModel):
    i: int
    t: float
    confidence: float
    active: bool
    landmarks: list[Landmark]
    cog: Point | None
    contacts: Contacts | None
    base_of_support: BaseOfSupport | None
    balance: Balance


class VideoMeta(BaseModel):
    path: str
    width: int
    height: int
    fps: float
    frame_count: int
    duration_s: float


class FloorInfo(BaseModel):
    y: float
    auto: bool = True


class ClimbWindow(BaseModel):
    start_t: float
    end_t: float
    auto: bool = True


class Analysis(BaseModel):
    version: int = 1
    video: VideoMeta
    params: dict
    floor: FloorInfo
    climb_window: ClimbWindow
    frames: list[Frame]
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_schema.py`
Expected: PASS (3 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/schema.py tests/test_schema.py
git commit -m "feat: add analysis.json pydantic schema"
```

---

## Task 11: Pure pipeline `analyze()`

**Depends on:** Tasks 2-10

This is the core. `analyze()` takes a list of per-frame landmark arrays
(`np.ndarray (33,3)` or `None`) plus video metadata + `Params`, and returns a
validated `Analysis`. No video or MediaPipe involved — fully testable with
synthetic landmark sequences.

**Files:**
- Create: `src/climb_friend/pipeline.py`  (the IO `run()` is added in Task 14)
- Test: `tests/test_pipeline_analyze.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_pipeline_analyze.py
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
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_pipeline_analyze.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.pipeline`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/pipeline.py
"""Pure analysis core: per-frame landmarks -> validated Analysis."""

import os

import numpy as np

from . import landmarks as L
from .balance import base_of_support, classify, offset_for
from .body_scale import torso_length
from .cog import center_of_gravity
from .contacts import detect_planted
from .floor_window import detect_climb_window, detect_floor
from .params import Params
from .schema import (
    Analysis,
    Balance,
    BaseOfSupport,
    ClimbWindow,
    Contact,
    Contacts,
    FloorInfo,
    Frame,
    Landmark,
    Point,
    VideoMeta,
)
from .smoothing import OneEuroFilter

# The landmark used as each limb's contact point.
_CONTACT_IDX = {
    "left_foot": L.LEFT_FOOT_INDEX,
    "right_foot": L.RIGHT_FOOT_INDEX,
    "left_hand": L.LEFT_WRIST,
    "right_hand": L.RIGHT_WRIST,
}


def _smooth_landmarks(frames, fps, sm):
    fx = [OneEuroFilter(fps, sm["min_cutoff"], sm["beta"], sm["d_cutoff"]) for _ in range(33)]
    fy = [OneEuroFilter(fps, sm["min_cutoff"], sm["beta"], sm["d_cutoff"]) for _ in range(33)]
    out = []
    for fr in frames:
        if fr is None:
            out.append(None)
            continue
        s = fr.copy()
        for j in range(33):
            s[j, 0] = fx[j](fr[j, 0])
            s[j, 1] = fy[j](fr[j, 1])
        out.append(s)
    return out


def _point(fr, idx):
    return (float(fr[idx, 0]), float(fr[idx, 1])) if fr is not None else None


def _confidence(fr):
    if fr is None:
        return 0.0
    return float(np.mean([fr[j, 2] for j in L.KEY_JOINTS]))


def analyze(frames, fps: float, width: int, height: int, params: Params) -> Analysis:
    n = len(frames)
    smoothed = _smooth_landmarks(frames, fps, params.smoothing)

    body_scales = [torso_length(fr) if fr is not None else None for fr in smoothed]
    cogs = [center_of_gravity(fr) if fr is not None else None for fr in smoothed]
    confidences = [_confidence(fr) for fr in frames]

    # Displayed contact coords come from smoothed landmarks; planted detection
    # and the floor/window run on RAW positions, so genuine stillness reads as
    # zero motion (no smoothing lag delaying the climb-window edges).
    sm_pts = {k: [_point(fr, idx) for fr in smoothed] for k, idx in _CONTACT_IDX.items()}
    raw_pts = {k: [_point(fr, idx) for fr in frames] for k, idx in _CONTACT_IDX.items()}
    planted = {
        k: detect_planted(
            raw_pts[k], body_scales, fps,
            params.contact_speed_threshold, params.contact_hysteresis_s,
        )
        for k in _CONTACT_IDX
    }

    # floor + climb window from RAW foot heights
    lf_y = [p[1] if p else None for p in raw_pts["left_foot"]]
    rf_y = [p[1] if p else None for p in raw_pts["right_foot"]]
    floor_y = detect_floor(lf_y + rf_y, percentile=95.0)
    valid_scales = [s for s in body_scales if s]
    median_scale = float(np.median(valid_scales)) if valid_scales else 0.0
    margin = params.floor["margin"] * median_scale
    window = None
    if floor_y is not None:
        window = detect_climb_window(
            lf_y, rf_y, floor_y, margin, fps, params.floor["min_climb_s"]
        )
    if window is None:  # fallback: whole clip active
        window = (0, max(0, n - 1))
    start_i, end_i = window

    # raw offsets over frames (None where not scorable), then smooth them
    raw_offset = [None] * n
    base_cache = [None] * n
    for i in range(n):
        active = start_i <= i <= end_i
        if smoothed[i] is None or confidences[i] < params.confidence_threshold or not active:
            continue
        base = base_of_support(
            sm_pts["left_foot"][i], sm_pts["right_foot"][i],
            planted["left_foot"][i], planted["right_foot"][i],
        )
        base_cache[i] = base
        if base is not None and body_scales[i]:
            raw_offset[i] = offset_for(cogs[i][0], base, body_scales[i])

    off_filter = None
    smooth_offset = [None] * n
    for i in range(n):
        if raw_offset[i] is None:
            off_filter = None
            continue
        if off_filter is None:
            sm = params.smoothing
            off_filter = OneEuroFilter(fps, sm["min_cutoff"], sm["beta"], sm["d_cutoff"])
        smooth_offset[i] = off_filter(raw_offset[i])

    y_thr = params.balance_thresholds["yellow"]
    r_thr = params.balance_thresholds["red"]

    out_frames: list[Frame] = []
    for i in range(n):
        fr = smoothed[i]
        active = start_i <= i <= end_i
        t = i / fps

        if fr is None:
            out_frames.append(Frame(
                i=i, t=t, confidence=0.0, active=active, landmarks=[],
                cog=None, contacts=None, base_of_support=None,
                balance=Balance(state="no_pose"),
            ))
            continue

        lms = [Landmark(name=L.NAMES[j], x=float(fr[j, 0]), y=float(fr[j, 1]),
                        v=float(frames[i][j, 2])) for j in range(33)]
        contacts = Contacts(**{
            k: Contact(planted=planted[k][i], x=sm_pts[k][i][0],
                       y=sm_pts[k][i][1])
            for k in _CONTACT_IDX
        })
        cog = Point(x=cogs[i][0], y=cogs[i][1])
        base = base_cache[i]
        bos = None
        if base is not None:
            bos = BaseOfSupport(x_min=base[0], x_max=base[1], kind=base[2])

        # state precedence: low_confidence -> idle -> dynamic -> g/y/r
        if confidences[i] < params.confidence_threshold:
            balance = Balance(state="low_confidence")
        elif not active:
            balance = Balance(state="idle")
        elif base is None:
            balance = Balance(state="dynamic")
        else:
            off = smooth_offset[i]
            if off is None:  # base present but body_scale was 0 -> not scorable
                balance = Balance(state="low_confidence")
            else:
                balance = Balance(state=classify(off, y_thr, r_thr), offset=off)

        out_frames.append(Frame(
            i=i, t=t, confidence=confidences[i], active=active, landmarks=lms,
            cog=cog, contacts=contacts, base_of_support=bos, balance=balance,
        ))

    return Analysis(
        version=1,
        video=VideoMeta(path="video.mp4", width=width, height=height, fps=fps,
                        frame_count=n, duration_s=n / fps),
        params=params.as_dict(),
        floor=FloorInfo(y=floor_y if floor_y is not None else 1.0, auto=True),
        climb_window=ClimbWindow(start_t=start_i / fps, end_t=end_i / fps, auto=True),
        frames=out_frames,
    )
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_pipeline_analyze.py`
Expected: PASS (4 tests)

- [ ] Step 5: Run the full suite to confirm nothing regressed

Run: `uv run pytest -q`
Expected: PASS (all tests so far)

- [ ] Step 6: Commit

```
git add src/climb_friend/pipeline.py tests/test_pipeline_analyze.py
git commit -m "feat: add pure analysis pipeline (landmarks -> Analysis)"
```

---

## Task 12: Pose provider protocol + fake + MediaPipe adapter

**Depends on:** Task 2

`FakePoseProvider` is what the pipeline tests/CLI use without MediaPipe. The
MediaPipe adapter is thin and not unit-tested (covered by manual acceptance).

**Files:**
- Create: `src/climb_friend/pose.py`
- Test: `tests/test_pose.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_pose.py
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
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_pose.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.pose`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/pose.py
"""Pose estimation behind a swappable protocol.

`estimate(frame_bgr)` returns an (33,3) array of [x, y, visibility] in
normalized image coordinates, or None if no pose was detected.
"""

from typing import Protocol

import numpy as np


class PoseProvider(Protocol):
    def estimate(self, frame_bgr: np.ndarray) -> np.ndarray | None: ...


class FakePoseProvider:
    """Yields pre-supplied landmark arrays in order (for tests/offline use)."""

    def __init__(self, frames: list[np.ndarray | None]) -> None:
        self._frames = list(frames)
        self._i = 0

    def estimate(self, frame_bgr) -> np.ndarray | None:
        if self._i >= len(self._frames):
            return None
        out = self._frames[self._i]
        self._i += 1
        return out


class MediaPipePoseProvider:
    """Adapter over MediaPipe Tasks PoseLandmarker (heavy model)."""

    def __init__(self, model_asset_path: str | None = None) -> None:
        import mediapipe as mp
        from mediapipe.tasks import python
        from mediapipe.tasks.python import vision

        base = python.BaseOptions(model_asset_path=model_asset_path) if model_asset_path \
            else python.BaseOptions(model_asset_path=_default_model_path())
        options = vision.PoseLandmarkerOptions(
            base_options=base,
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
        )
        self._mp = mp
        self._landmarker = vision.PoseLandmarker.create_from_options(options)
        self._ts = 0

    def estimate(self, frame_bgr) -> np.ndarray | None:
        import cv2

        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        self._ts += 33  # ms; monotonic, spacing is not critical in VIDEO mode
        result = self._landmarker.detect_for_video(image, self._ts)
        if not result.pose_landmarks:
            return None
        pts = result.pose_landmarks[0]
        arr = np.zeros((33, 3), dtype=float)
        for j, p in enumerate(pts):
            arr[j] = (p.x, p.y, getattr(p, "visibility", 1.0))
        return arr


def _default_model_path() -> str:
    """Path to the bundled pose_landmarker_heavy.task model."""
    import os

    return os.environ.get("CLIMB_FRIEND_POSE_MODEL", "models/pose_landmarker_heavy.task")
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_pose.py`
Expected: PASS (2 tests)

- [ ] Step 5: Download the MediaPipe heavy model (needed only for real runs)

```
mkdir -p models
curl -L -o models/pose_landmarker_heavy.task \
  https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task
```
Add `models/` to `.gitignore` (large binary):
```
echo "models/" >> .gitignore
```

- [ ] Step 6: Commit

```
git add src/climb_friend/pose.py tests/test_pose.py .gitignore
git commit -m "feat: add pose provider protocol, fake, and MediaPipe adapter"
```

---

## Task 13: Video IO (transcode / probe / iter_frames)

**Files:**
- Create: `src/climb_friend/video.py`
- Test: `tests/test_video.py`

This test synthesizes a tiny clip with ffmpeg (present on the machine) so it can
run in CI without shipping a binary fixture.

- [ ] Step 1: Write the failing test

```python
# tests/test_video.py
import shutil
import subprocess

import pytest

from climb_friend.video import iter_frames, probe, transcode

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="ffmpeg not available"
)


def _make_clip(path):
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10:duration=1",
         "-pix_fmt", "yuv420p", str(path)],
        check=True, capture_output=True,
    )


def test_probe_reads_metadata(tmp_path):
    src = tmp_path / "src.mp4"
    _make_clip(src)
    meta = probe(str(src))
    assert meta["width"] == 320
    assert meta["height"] == 240
    assert meta["fps"] == pytest.approx(10, abs=0.5)


def test_transcode_produces_constant_fps_mp4(tmp_path):
    src = tmp_path / "src.mp4"
    out = tmp_path / "out.mp4"
    _make_clip(src)
    transcode(str(src), str(out), fps=10)
    assert out.exists() and out.stat().st_size > 0
    assert probe(str(out))["width"] == 320


def test_iter_frames_yields_bgr_arrays(tmp_path):
    src = tmp_path / "src.mp4"
    _make_clip(src)
    frames = list(iter_frames(str(src)))
    assert len(frames) >= 8
    assert frames[0].ndim == 3 and frames[0].shape[2] == 3
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_video.py`
Expected: FAIL — `ModuleNotFoundError: climb_friend.video`

- [ ] Step 3: Write minimal implementation

```python
# src/climb_friend/video.py
"""Thin video IO: ffmpeg transcode, ffprobe metadata, OpenCV frame reading."""

import json
import subprocess
from collections.abc import Iterator

import numpy as np


def transcode(input_path: str, out_path: str, fps: float) -> None:
    """Normalize to web-playable H.264 mp4 at a constant fps (rotation applied)."""
    subprocess.run(
        ["ffmpeg", "-y", "-i", input_path,
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
         "-c:a", "aac", "-movflags", "+faststart", out_path],
        check=True, capture_output=True,
    )


def probe(path: str) -> dict:
    """Return {width, height, fps, frame_count, duration_s} via ffprobe."""
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-print_format", "json",
         "-show_streams", "-show_format", "-select_streams", "v:0", path],
        check=True, capture_output=True, text=True,
    ).stdout
    data = json.loads(out)
    stream = data["streams"][0]
    num, den = stream["avg_frame_rate"].split("/")
    fps = float(num) / float(den) if float(den) else 0.0
    duration = float(data["format"].get("duration", 0.0))
    frame_count = int(stream.get("nb_frames") or round(fps * duration))
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": fps,
        "frame_count": frame_count,
        "duration_s": duration,
    }


def iter_frames(path: str) -> Iterator[np.ndarray]:
    """Yield BGR frames (numpy arrays) from a video file."""
    import cv2

    cap = cv2.VideoCapture(path)
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            yield frame
    finally:
        cap.release()
```

- [ ] Step 4: Run test to verify it passes

Run: `uv run pytest -q tests/test_video.py`
Expected: PASS (3 tests)

- [ ] Step 5: Commit

```
git add src/climb_friend/video.py tests/test_video.py
git commit -m "feat: add video IO (transcode, probe, frame iteration)"
```

---

## Task 14: `run()` orchestration + CLI + end-to-end fake test

**Depends on:** Tasks 11, 12, 13

**Files:**
- Modify: `src/climb_friend/pipeline.py` (add `run()`)
- Create: `src/climb_friend/cli.py`
- Test: `tests/test_run_and_cli.py`

- [ ] Step 1: Write the failing test

```python
# tests/test_run_and_cli.py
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

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="ffmpeg not available"
)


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
        ["ffmpeg", "-y", "-f", "lavfi",
         "-i", f"testsrc=size=320x240:rate=10:duration={frames/10}",
         "-pix_fmt", "yuv420p", str(path)],
        check=True, capture_output=True,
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
    a = Analysis.model_validate(data)          # contract-valid
    assert a.video.width == 320
    assert any(f.active for f in a.frames)      # a climb was detected


def test_cli_runs_end_to_end(tmp_path):
    # The CLI uses MediaPipe by default; here we only assert arg handling errors
    result = subprocess.run(
        ["uv", "run", "climb-friend", "analyze", "/does/not/exist.mp4"],
        capture_output=True, text=True,
    )
    assert result.returncode != 0
```

- [ ] Step 2: Run test to verify it fails

Run: `uv run pytest -q tests/test_run_and_cli.py`
Expected: FAIL — `ImportError: cannot import name 'run'`

- [ ] Step 3: Add `run()` to `pipeline.py`

Append to `src/climb_friend/pipeline.py` (note: `os` is already imported at the
top of the module from Task 11 — do NOT add another `import os` here, or ruff
will flag E402):
```python
def run(input_path, out_dir, params: Params, pose_provider=None, fps: float = 30.0):
    """Full pipeline: transcode -> pose per frame -> analyze -> write outputs.

    `pose_provider` defaults to MediaPipe; inject a FakePoseProvider for tests.
    Writes `<out_dir>/video.mp4` and `<out_dir>/analysis.json`.
    """
    from .video import iter_frames, probe, transcode

    os.makedirs(out_dir, exist_ok=True)
    video_out = os.path.join(out_dir, "video.mp4")
    transcode(input_path, video_out, fps=fps)
    meta = probe(video_out)

    if pose_provider is None:
        from .pose import MediaPipePoseProvider
        pose_provider = MediaPipePoseProvider()

    frames = [pose_provider.estimate(frame) for frame in iter_frames(video_out)]
    analysis = analyze(frames, fps=meta["fps"], width=meta["width"],
                       height=meta["height"], params=params)

    with open(os.path.join(out_dir, "analysis.json"), "w") as fh:
        fh.write(analysis.model_dump_json(indent=2))
    return analysis
```

- [ ] Step 4: Create the CLI

```python
# src/climb_friend/cli.py
"""`climb-friend analyze <video>` command."""

import argparse
import sys

from .params import Params
from .pipeline import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="climb-friend")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("analyze", help="Analyze a climbing video")
    p.add_argument("video", help="Path to the input video file")
    p.add_argument("-o", "--out", default="out", help="Output directory")
    p.add_argument("--fps", type=float, default=30.0, help="Target frame rate")

    args = parser.parse_args(argv)

    if args.command == "analyze":
        import os
        if not os.path.isfile(args.video):
            print(f"error: input not found: {args.video}", file=sys.stderr)
            return 2
        analysis = run(args.video, args.out, Params(), fps=args.fps)
        active = sum(1 for f in analysis.frames if f.active)
        print(f"Wrote {args.out}/analysis.json "
              f"({len(analysis.frames)} frames, {active} in climb window)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] Step 5: Run test to verify it passes

Run: `uv run pytest -q tests/test_run_and_cli.py`
Expected: PASS (2 tests)

- [ ] Step 6: Run the full suite

Run: `uv run pytest -q`
Expected: PASS (all tests)

- [ ] Step 7: Commit

```
git add src/climb_friend/pipeline.py src/climb_friend/cli.py tests/test_run_and_cli.py
git commit -m "feat: add run() orchestration and analyze CLI"
```

---

## Task 15: Lint clean + manual acceptance run

**Files:** none (verification task)

- [ ] Step 1: Format and lint

Run:
```
uv run ruff format .
uv run ruff check --fix .
uv run pytest -q
```
Expected: ruff reports no remaining errors; all tests PASS.

- [ ] Step 2: Manual acceptance on a real clip (requires MediaPipe model from Task 12)

Run:
```
uv run climb-friend analyze /path/to/a/real/climb.mov -o out
```
Expected: prints a summary; `out/analysis.json` validates and `out/video.mp4`
plays. Eyeball a few frames of the JSON: `cog` sits between the hips vertically,
`active` is false during the standing intro/outro and true during the climb,
and `balance.state` values look plausible. This is the §2 "done" check for the
pipeline half.

- [ ] Step 3: Commit any formatting changes

```
git add -A
git commit -m "chore: ruff format/lint pass"
```

---

## Testing strategy summary

- **Pure-function unit tests** (Tasks 1, 3-11): debounce, torso length, COG
  (including mass-fraction sum + a hand-computed weighted-y case), One-Euro
  (constant/first-value/variance-reduction), contact detection (stationary vs
  moving + gap carry), floor + climb window (off-floor span, no-window fallback,
  mid-route rest), balance (base kinds, offset normalization, threshold
  boundaries), and the pure `analyze()` on a synthetic climb (window excludes
  standing, no-pose marking, valid schema, centered = not red).
- **Schema/contract validation** (Task 10 + roundtrips in Task 11/14): every
  produced `Analysis` is validated against the pydantic contract.
- **Integration tests** (Tasks 13, 14): ffmpeg-synthesized clips exercise
  transcode/probe/iter_frames and the full `run()` with a `FakePoseProvider`
  (no MediaPipe needed in CI).
- **Manual acceptance** (Task 15): a real clip through MediaPipe against the
  spec's "done" criteria.
- MediaPipe and OpenCV are only touched by `pose.py`/`video.py`; the algorithm
  is fully covered without them.

## Task dependency order

0 → (1, 2, 5, 7, 8, 9 independent) → 3, 4 (need 2) → 6 (needs 1) →
10 → 11 (needs 2-10) → 12, 13 (independent adapters) → 14 (needs 11-13) → 15.
