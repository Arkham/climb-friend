"""Pure analysis core: per-frame landmarks -> validated Analysis."""

import json
import os

import numpy as np

from . import landmarks as L
from .balance import Base, base_of_support, classify, offset_for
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

    # Displayed contact coords AND planted detection use smoothed landmarks:
    # raw keypoint jitter is far too noisy for the speed threshold, so real
    # planted feet never register. The floor/window still use RAW foot heights
    # (below), where exact edges matter more than jitter.
    sm_pts = {k: [_point(fr, idx) for fr in smoothed] for k, idx in _CONTACT_IDX.items()}
    raw_pts = {k: [_point(fr, idx) for fr in frames] for k, idx in _CONTACT_IDX.items()}
    planted = {
        k: detect_planted(
            sm_pts[k],
            body_scales,
            fps,
            params.contact_speed_threshold,
            params.contact_hysteresis_s,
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
        window = detect_climb_window(lf_y, rf_y, floor_y, margin, fps, params.floor["min_climb_s"])
    if window is None:  # fallback: whole clip active
        window = (0, max(0, n - 1))
    start_i, end_i = window

    # Per-frame offset, derived directly from the (already smoothed) COG + base.
    # We deliberately do NOT run a separate smoothing pass on the offset: the
    # base geometry changes discretely when a foot plants/lifts, and a lagging
    # filter would report an offset inconsistent with the base the overlay draws
    # (e.g. red while the COG sits inside a two-foot base). The smoothed COG keeps
    # this stable frame to frame.
    frame_offset: list[float | None] = [None] * n
    base_cache: list[Base | None] = [None] * n
    for i in range(n):
        active = start_i <= i <= end_i
        if smoothed[i] is None or confidences[i] < params.confidence_threshold or not active:
            continue
        base = base_of_support(
            sm_pts["left_foot"][i],
            sm_pts["right_foot"][i],
            planted["left_foot"][i],
            planted["right_foot"][i],
        )
        base_cache[i] = base
        cog_i = cogs[i]
        bs = body_scales[i]
        if base is not None and cog_i is not None and bs:
            frame_offset[i] = offset_for(cog_i[0], base, bs)

    y_thr = params.balance_thresholds["yellow"]
    r_thr = params.balance_thresholds["red"]

    out_frames: list[Frame] = []
    for i in range(n):
        fr = smoothed[i]
        active = start_i <= i <= end_i
        t = i / fps

        if fr is None:
            out_frames.append(
                Frame(
                    i=i,
                    t=t,
                    confidence=0.0,
                    active=active,
                    landmarks=[],
                    cog=None,
                    contacts=None,
                    base_of_support=None,
                    balance=Balance(state="no_pose"),
                )
            )
            continue

        lms = [(float(fr[j, 0]), float(fr[j, 1])) for j in range(33)]
        contacts = Contacts(
            **{
                k: Contact(planted=planted[k][i], x=sm_pts[k][i][0], y=sm_pts[k][i][1])
                for k in _CONTACT_IDX
            }
        )
        cg = cogs[i]
        cog = Point(x=cg[0], y=cg[1]) if cg is not None else None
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
            off = frame_offset[i]
            if off is None:  # base present but body_scale was 0 -> not scorable
                balance = Balance(state="low_confidence")
            else:
                balance = Balance(state=classify(off, y_thr, r_thr), offset=off)

        out_frames.append(
            Frame(
                i=i,
                t=t,
                confidence=confidences[i],
                active=active,
                landmarks=lms,
                cog=cog,
                contacts=contacts,
                base_of_support=bos,
                balance=balance,
            )
        )

    return Analysis(
        version=1,
        video=VideoMeta(
            path="video.mp4", width=width, height=height, fps=fps, frame_count=n, duration_s=n / fps
        ),
        params=params.as_dict(),
        landmark_names=list(L.NAMES),
        floor=FloorInfo(y=floor_y if floor_y is not None else 1.0, auto=True),
        climb_window=ClimbWindow(start_t=start_i / fps, end_t=end_i / fps, auto=True),
        frames=out_frames,
    )


def _round_floats(obj: object, ndigits: int) -> object:
    if isinstance(obj, float):
        return round(obj, ndigits)
    if isinstance(obj, dict):
        return {k: _round_floats(v, ndigits) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_round_floats(v, ndigits) for v in obj]
    return obj


def serialize_analysis(analysis: Analysis, ndigits: int = 5) -> str:
    """Serialize to compact JSON for the viewer to download and parse.

    The browser fetches and parses this on every load, so it is kept small:
    17-digit floats are rounded to 5 dp (sub-pixel at 1080p), pretty-print
    whitespace is dropped, and landmarks are flat [x, y] pairs whose meaning
    comes from the single top-level `landmark_names` list rather than a `name`
    repeated on every one. Together this is ~84% smaller than the pretty form.
    """
    return json.dumps(_round_floats(analysis.model_dump(), ndigits), separators=(",", ":"))


def run(input_path, out_dir, params: Params, pose_provider=None, fps: float = 30.0, progress=False):
    """Full pipeline: transcode -> pose per frame -> analyze -> write outputs.

    `pose_provider` defaults to MediaPipe; inject a FakePoseProvider for tests.
    `progress=True` prints per-frame pose progress to stderr (long clips look
    otherwise hung during the heavy CV loop). Writes `<out_dir>/video.mp4` and
    `<out_dir>/analysis.json`.
    """
    import sys

    from .video import iter_frames, probe, transcode

    os.makedirs(out_dir, exist_ok=True)
    video_out = os.path.join(out_dir, "video.mp4")
    transcode(input_path, video_out, fps=fps)
    meta = probe(video_out)

    if pose_provider is None:
        from .pose import MediaPipePoseProvider

        pose_provider = MediaPipePoseProvider()

    # ffprobe's count is only an estimate for the progress bar; the authoritative
    # frame_count is len(frames) below, from what OpenCV actually decodes.
    total = meta["frame_count"] or 0
    frames = []
    for idx, frame in enumerate(iter_frames(video_out)):
        frames.append(pose_provider.estimate(frame))
        if progress and (idx % 15 == 0 or idx + 1 == total):
            suffix = f"/{total}" if total else ""
            pct = f" ({100 * (idx + 1) / total:.0f}%)" if total else ""
            print(f"\rPose estimation: {idx + 1}{suffix}{pct}", end="", file=sys.stderr, flush=True)
    if progress:
        print(file=sys.stderr)
    analysis = analyze(
        frames, fps=meta["fps"], width=meta["width"], height=meta["height"], params=params
    )

    with open(os.path.join(out_dir, "analysis.json"), "w") as fh:
        fh.write(serialize_analysis(analysis))
    return analysis
