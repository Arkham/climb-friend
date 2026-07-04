"""Thin video IO: ffmpeg transcode, ffprobe metadata, OpenCV frame reading."""

import json
import subprocess
from collections.abc import Iterator

import numpy as np


class VideoError(RuntimeError):
    """Raised when ffmpeg/ffprobe cannot read or transcode the input."""


def _run(cmd: list[str], what: str, path: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError as e:
        raise VideoError(f"{cmd[0]} not found on PATH; install ffmpeg to {what}") from e
    except subprocess.CalledProcessError as e:
        tail = "\n".join((e.stderr or "").strip().splitlines()[-4:])
        raise VideoError(f"failed to {what} {path}:\n{tail}") from e


def transcode(input_path: str, out_path: str, fps: float) -> None:
    """Normalize to web-playable H.264 mp4 at a constant fps (rotation applied)."""
    _run(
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
        "transcode",
        input_path,
    )


def probe(path: str) -> dict:
    """Return {width, height, fps, frame_count, duration_s} via ffprobe."""
    out = _run(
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
        "probe",
        path,
    ).stdout
    data = json.loads(out)
    if not data.get("streams"):
        raise VideoError(f"no video stream found in {path}")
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
