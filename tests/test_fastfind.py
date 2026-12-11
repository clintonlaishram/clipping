"""Layout 4 ("fast find"): 2-line hook title, one key word at a time, the location card near the end."""

import subprocess

import numpy as np
import pytest
from PIL import Image

from gtc import fastfind, guide


def test_title_lines_split_and_keep_gta_6_together():
    assert fastfind.title_lines("This whale in GTA 6 | is a loot box") == ("This whale in GTA 6", "is a loot box")
    a, b = fastfind.title_lines("Hidden spring in GTA 6 nobody found")
    assert "GTA 6" in a or "GTA 6" in b
    assert not a.endswith("GTA") and not b.startswith("6")
    assert fastfind.title_lines("Secret") == ("Secret", "")


def test_front_has_white_line_then_pink_line(tmp_path):
    out = fastfind.front_png("Hidden spring | in GTA 6", tmp_path / "front.png")
    a = np.array(Image.open(out).convert("RGBA")).astype(int)
    assert a.shape == (1920, 1080, 4)
    top = a[fastfind.SAFE_TOP:fastfind.SAFE_TOP + 300]
    white = (top[..., 0] > 230) & (top[..., 1] > 230) & (top[..., 2] > 230) & (top[..., 3] > 200)
    pinkish = (top[..., 0] > 200) & (top[..., 1] < 150) & (top[..., 3] > 200)
    assert white.sum() > 1000 and pinkish.sum() > 1000
    assert np.argwhere(white)[:, 0].mean() < np.argwhere(pinkish)[:, 0].mean()   # pink line is under the white
    assert a[900:1700, :, 3].max() == 0                                          # the middle stays clear


def test_card_has_yellow_name(tmp_path):
    out = fastfind.card_png("Emerald Springs", "Leonida Keys", tmp_path / "card.png")
    a = np.array(Image.open(out).convert("RGBA")).astype(int)
    assert a.shape == (260, 1080, 4)
    yellow = (a[..., 0] > 220) & (a[..., 1] > 180) & (a[..., 2] < 120)
    assert yellow.sum() > 1000


def test_key_words_skip_fillers_and_keep_gta_6():
    words = [{"w": "This", "s": 0.0, "e": 0.2}, {"w": "is", "s": 0.25, "e": 0.3},
             {"w": "the", "s": 0.32, "e": 0.4}, {"w": "quietest", "s": 0.45, "e": 0.9},
             {"w": "spring", "s": 0.95, "e": 1.3}, {"w": "in", "s": 1.35, "e": 1.4},
             {"w": "GTA", "s": 1.45, "e": 1.7}, {"w": "6.", "s": 1.72, "e": 1.9}]
    chunks = fastfind.key_words(words, delay=0.3)["chunks"]
    texts = [c["words"][0]["w"] for c in chunks]
    assert texts == ["QUIETEST", "SPRING", "GTA 6"]
    assert chunks[0]["start"] == pytest.approx(0.75)
    assert chunks[0]["end"] == pytest.approx(chunks[1]["start"])                 # each word stays until the next


def test_render_fastfind_with_narrator_and_card(tmp_path, monkeypatch):
    from gtc.render import probe, render_branded
    voice = tmp_path / "v.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=4", "-ac", "2", str(voice)],
                   check=True)
    words = [{"w": "Hidden", "s": 0.1, "e": 0.4}, {"w": "spring", "s": 0.45, "e": 0.8},
             {"w": "right", "s": 0.85, "e": 1.0}, {"w": "here.", "s": 1.05, "e": 1.4}]
    monkeypatch.setattr(guide, "narrate", lambda script, work: {"voice": voice, "words": words, "seconds": 4.0})
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=8",
                    "-f", "lavfi", "-i", "sine=f=440:d=8", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    out = render_branded(src, tmp_path / "out.mp4", heading="Hidden spring | in GTA 6", case_no=1,
                         layout={"type": "fastfind", "script": "Hidden spring right here.", "subject_x": 0.5,
                                 "location": {"name": "Test Spot", "area": "Test area", "at": 3.0}},
                         work_dir=tmp_path / "work")
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    assert info["duration"] == pytest.approx(7.5, abs=0.15)                  # 8 s, looped
    assert any((tmp_path / "work" / "captions").glob("cap_*.png"))           # the key words
    assert (tmp_path / "work" / "location.png").exists()
