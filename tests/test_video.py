import shutil
import subprocess

import pytest

from climb_friend.video import VideoError, iter_frames, probe, transcode

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not available")


def _make_clip(path):
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=320x240:rate=10:duration=1",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
        capture_output=True,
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


def test_transcode_raises_clear_error_on_bad_input(tmp_path):
    bad = tmp_path / "not_a_video.mp4"
    bad.write_text("this is not a video")
    out = tmp_path / "out.mp4"
    with pytest.raises(VideoError) as exc:
        transcode(str(bad), str(out), fps=10)
    assert str(bad) in str(exc.value)


def test_probe_raises_clear_error_on_bad_input(tmp_path):
    bad = tmp_path / "not_a_video.mp4"
    bad.write_text("this is not a video")
    with pytest.raises(VideoError):
        probe(str(bad))


def test_iter_frames_yields_bgr_arrays(tmp_path):
    src = tmp_path / "src.mp4"
    _make_clip(src)
    frames = list(iter_frames(str(src)))
    assert len(frames) >= 8
    assert frames[0].ndim == 3 and frames[0].shape[2] == 3
