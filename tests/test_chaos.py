"""Layout 10 ("chaos"): a square of NPC chaos, our badge on top, a hook line, the minimap hidden, a zoom punch."""

import subprocess

import numpy as np
import pytest
from PIL import Image

from gtc import chaos


def test_front_hook_above_the_video_and_nothing_on_it(tmp_path):
    a = np.array(Image.open(chaos.front_png("she just wanted a tan 💀", tmp_path / "f.png")).convert("RGBA")).astype(int)
    assert a[chaos.SQ_Y:chaos.SQ_Y + chaos.SQ, :, 3].max() == 0                      # no badge pill on the video
    badged = np.array(Image.open(chaos.front_png(None, tmp_path / "b.png", badge=True)).convert("RGBA"))
    assert badged[chaos.BADGE_Y:chaos.BADGE_Y + 80, :, 3].max() > 200               # only when asked
    hook_rows = np.where((a[:chaos.SQ_Y, :, 3] > 200).any(axis=1))[0]
    assert len(hook_rows) and chaos.SQ_Y - 140 < hook_rows.max() < chaos.SQ_Y        # hook just above the video
    plain = np.array(Image.open(chaos.front_png(None, tmp_path / "p.png")).convert("RGBA"))
    assert plain[:chaos.SQ_Y, :, 3].max() == 0


def _render(tmp_path, layout, d=6):
    from gtc.render import render_branded
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=s=1920x1080:r=30:d={d}",
                    "-f", "lavfi", "-i", f"sine=d={d}", "-vf",
                    "geq=lum='if(mod(floor(X/8)+floor(Y/8),2),235,16)':cb=128:cr=128", "-shortest",
                    "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(src)], check=True)
    return render_branded(src, tmp_path / "out.mp4", heading="#gta6", case_no=1,
                          layout={"type": "chaos", **layout}, work_dir=tmp_path / "work")


def _frame(video, t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1920, 1080).astype(float)


def test_render_square_minimap_hidden_and_game_sound_kept(tmp_path):
    from gtc.render import probe
    out = _render(tmp_path, {"subject_x": 0.0, "hook": "she just wanted a tan",  # crop from the left: minimap in view
                             "hide": [chaos.MINIMAP]})
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    f = _frame(out, 2.0)
    assert f[chaos.SQ_Y + chaos.SQ + 20:].max() < 30                              # black below
    minimap = f[chaos.SQ_Y + 860:chaos.SQ_Y + 1060, 20:200]                       # source x<0.2, y>0.74
    middle = f[chaos.SQ_Y + 500:chaos.SQ_Y + 700, 500:700]
    assert minimap.std() < 15 and middle.std() > 60                               # minimap pixelated, rest sharp
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-ac", "1", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    assert np.abs(np.frombuffer(pcm, np.float32)).max() > 0.05                    # game sound kept


def test_zoom_punch_enlarges_the_picture_at_the_throw(tmp_path):
    out = _render(tmp_path, {"subject_x": 0.5, "punch_at": 3.0, "hide": []})

    def period(t):
        """The checkerboard's repeat length along a row (2 checks), from the autocorrelation's first peak."""
        row = _frame(out, t)[chaos.SQ_Y + 540, 100:980]
        row = row - row.mean()
        ac = np.correlate(row, row, "full")[len(row) - 1:]
        lag = 4 + int(np.argmax(ac[4:40]))
        return lag

    assert period(1.5) == pytest.approx(16, abs=1)                                # 8 px checks, no zoom
    assert period(3.0) >= period(1.5) * 1.1                                       # zoomed in at the throw
    assert period(4.5) == pytest.approx(period(1.5), abs=1)                       # and back out after


def test_nothing_hidden_by_default(tmp_path):
    out = _render(tmp_path, {"subject_x": 0.0})
    corner = _frame(out, 2.0)[chaos.SQ_Y + 860:chaos.SQ_Y + 1060, 20:200]
    assert corner.std() > 60                                                      # the HUD corner stays as it is


def test_wide_window_for_crowds(tmp_path):
    """aspect "wide": the whole 16:9 frame across the middle, hook just above it."""
    out = _render(tmp_path, {"subject_x": 0.5, "aspect": "wide", "hook": "crowd test"})
    h, y = chaos.window("wide")
    f = _frame(out, 2.0)
    assert f[y + 20:y + h - 20, 40:1040].std() > 60                              # gameplay across the full width
    assert f[y + h + 20:].max() < 30 and f[:y - 140].max() < 30                  # black around it
