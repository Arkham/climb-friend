"""Thin video IO: ffmpeg transcode, ffprobe metadata, OpenCV frame reading."""

import json
import subprocess
from collections.abc import Iterator

import numpy as np


def transcode(input_path: str, out_path: str, fps: float) -> None:
    """Normalize to web-playable H.264 mp4 at a constant fps (rotation applied)."""
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            input_path,
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(fps),
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            out_path,
        ],
        check=True,
        capture_output=True,
    )


def probe(path: str) -> dict:
    """Return {width, height, fps, frame_count, duration_s} via ffprobe."""
    out = subprocess.run(
        [
            "ffprobe",
            "-v",
            "quiet",
            "-print_format",
            "json",
            "-show_streams",
            "-show_format",
            "-select_streams",
            "v:0",
            path,
        ],
        check=True,
        capture_output=True,
        text=True,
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
