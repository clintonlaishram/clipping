"""Layout 2 ("aesthetic"): full-screen 9:16 crop, one elegant title, 1080p render."""

import json
import subprocess

import numpy as np
import pytest
from PIL import Image

from gtc import aesthetic


def test_title_is_one_small_centred_line(tmp_path):
    out = aesthetic.title_png("Lucia in GTA 6 🎀", tmp_path / "t.png")
    a = np.array(Image.open(out))[..., 3]
    ys, xs = np.nonzero(a > 200)
    assert out.exists() and a.shape == (1920, 1080)
    assert ys.max() < 1920 * 0.2                        # near the top only
    assert abs((xs.min() + xs.max()) / 2 - 540) < 30    # centred
    assert ys.max() - ys.min() < 150                    # one line


def test_long_title_wraps_to_two_lines(tmp_path):
    def height(text, name):
        a = np.array(Image.open(aesthetic.title_png(text, tmp_path / name)))[..., 3]
        ys, xs = np.nonzero(a > 200)
        assert xs.min() > 30 and xs.max() < 1050        # inside the frame's side margins
        return ys.max() - ys.min()
    one = height("Vice City at noon", "short.png")
    two = height("A very long sunset walk along Vice Beach in GTA 6 with Lucia 🌴", "long.png")
    assert 1.5 * one < two < 3 * one                    # two lines, not three


def _crop_offset(f: str) -> float:
    return float(f.split("crop=ih*9/16:ih:")[1].split(":")[0])


def test_crop_follows_the_subject(tmp_path):
    info = {"width": 3840, "height": 2160, "duration": 20}
    cw = 2160 * 9 / 16
    centre = aesthetic.build("x", tmp_path, 0, {"auto_subject": False})["filter"](info, 30, 6, None, src="s.mp4")
    assert _crop_offset(centre) == pytest.approx((3840 - cw) / 2, abs=1)
    left = aesthetic.build("x", tmp_path, 0, {"subject_x": 0.40})["filter"](info, 30, 6, None)
    assert _crop_offset(left) == pytest.approx(0.40 * 3840 - cw / 2, abs=1)
    edge = aesthetic.build("x", tmp_path, 0, {"subject_x": 0.01})["filter"](info, 30, 6, None)
    assert _crop_offset(edge) == 0                      # never past the frame
    f = aesthetic.build("x", tmp_path, 0, {"subject_x": 0.5})["filter"](info, 30, 6, "eq=saturation=1.2")
    assert "scale=1080:1920" in f and "eq=saturation=1.2" in f and f.endswith("[base]")


def test_subject_is_asked_once_and_cached(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(aesthetic, "subject_x", lambda *a, **k: calls.append(a) or 0.3)
    assert aesthetic._subject("clip.mp4", 2, 12, tmp_path) == 0.3
    assert aesthetic._subject("clip.mp4", 2, 12, tmp_path) == 0.3
    assert len(calls) == 1
    assert json.loads((tmp_path / "subject.json").read_text())["x"] == 0.3
    aesthetic._subject("clip.mp4", 5, 12, tmp_path)     # another segment asks again
    assert len(calls) == 2


def test_subject_x_reads_claudes_answer(tmp_path):
    src = tmp_path / "g.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src)], check=True)
    seen = {}

    def ask(system, user, schema, label, images=None):
        seen["n"] = len(images)
        return {"found": True, "x": 62}
    assert aesthetic.subject_x(src, 0, 2, ask=ask) == pytest.approx(0.62)
    assert seen["n"] == 3
    assert aesthetic.subject_x(src, 0, 2, ask=lambda *a, **k: {"found": False, "x": 0}) is None


def test_render_aesthetic_in_1080p(tmp_path):
    from gtc.render import probe, render_branded
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=3",
                    "-f", "lavfi", "-i", "sine=f=440:d=3", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    out = render_branded(src, tmp_path / "out.mp4", heading="Vice City at noon ☀️", case_no=1,
                         layout={"type": "aesthetic", "subject_x": 0.5}, work_dir=tmp_path / "work")
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920)
    assert abs(info["duration"] - 3.0) < 0.2 and info["has_audio"]
