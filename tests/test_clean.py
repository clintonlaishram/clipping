"""Layout 11 ("clean"): Layout 6's 4:5 window between black bands, no text, silent for trending music."""

import subprocess

import numpy as np
import pytest


def test_render_clean_window_no_text_silent(tmp_path):
    from gtc import clean
    from gtc.render import probe, render_branded
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x808080:s=1920x1080:r=30:d=8",
                    "-f", "lavfi", "-i", "sine=f=440:d=8", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    out = render_branded(src, tmp_path / "out.mp4", heading="best drive in GTA 6", case_no=1,
                         layout={"type": "clean", "subject_x": 0.5}, work_dir=tmp_path / "work")
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    assert info["duration"] == pytest.approx(7.5, abs=0.15)                       # loops
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "3", "-i", str(out), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(int)
    assert a[:clean.WIN_Y - 4].max() < 30 and a[clean.WIN_Y + clean.WIN_H + 4:].max() < 30   # black bands, no text
    win = a[clean.WIN_Y + 10:clean.WIN_Y + clean.WIN_H - 10]
    assert 100 < win.mean() < 170 and win.std() < 8                                 # the (graded) gameplay, nothing drawn on it
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-ac", "1", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    assert np.abs(np.frombuffer(pcm, np.float32)).max() < 1e-3                      # silent: music goes on in the app
