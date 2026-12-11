"""Every reel loops seamlessly: no end card, the last moments dissolve into the first frames."""

import subprocess

import numpy as np

from gtc.render import loop_video, make_test_source, probe, render_branded


def _frame(path, t, w=270, h=480):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                          "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).astype(float)


def _seam(path):
    """How different the last frame is from the first (what the viewer sees when it replays),
    next to how different two frames 2 s apart are."""
    d = probe(path)["duration"]
    first, last = _frame(path, 0), _frame(path, d - 0.04)
    return np.abs(first - last).mean(), np.abs(_frame(path, 1) - _frame(path, 3)).mean()


def test_render_loops_without_an_end_card(tmp_path):
    src = make_test_source(tmp_path / "s.mp4", 10)
    out = render_branded(src, tmp_path / "out.mp4", heading="Loop test", case_no=1, layout={"type": "fit"},
                         work_dir=tmp_path / "w")
    info = probe(out)
    assert abs(info["duration"] - 9.5) < 0.15 and info["has_audio"]       # 0.5 s went into the dissolve
    seam, motion = _seam(out)
    assert seam < motion / 3                            # the replay seam is far smaller than normal motion


def test_pieces_dont_loop_but_the_joined_video_does(tmp_path):
    src = make_test_source(tmp_path / "s.mp4", 8)
    piece = render_branded(src, tmp_path / "p.mp4", heading="Piece", case_no=1, layout={"type": "fit"},
                           work_dir=tmp_path / "w", loop=False)
    assert abs(probe(piece)["duration"] - 8.0) < 0.15
    looped = loop_video(piece, tmp_path / "looped.mp4")
    assert abs(probe(looped)["duration"] - 7.5) < 0.15
    seam, motion = _seam(looped)
    assert seam < motion / 3


def test_short_clips_are_left_alone(tmp_path):
    src = make_test_source(tmp_path / "s.mp4", 3)
    out = render_branded(src, tmp_path / "out.mp4", heading="Short", case_no=1, layout={"type": "fit"},
                         work_dir=tmp_path / "w")
    assert abs(probe(out)["duration"] - 3.0) < 0.15
