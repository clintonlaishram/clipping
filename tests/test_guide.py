"""Layout 3 ("guide"): title card with one coloured word, gameplay window, our narrator's subtitles."""

import subprocess

import numpy as np
import pytest
from PIL import Image

from gtc import guide


def test_key_word_markup_then_given_then_longest():
    assert guide.key_word("Matching *mermaid* outfit in GTA 6") == ("Matching mermaid outfit in GTA 6", "MERMAID")
    assert guide.key_word("Free supercar in GTA 6", highlight="supercar")[1] == "SUPERCAR"
    assert guide.key_word("How to get the secret Bugatti in GTA 6")[1] == "BUGATTI"    # the longest word that isn't filler
    assert guide.key_word("GTA 6")[1] is None


def test_card_has_title_window_hole_and_badge(tmp_path):
    out = guide.card_png("Matching *mermaid* outfit 🧜‍♀️", tmp_path / "card.png")
    a = np.array(Image.open(out).convert("RGB")).astype(int)
    assert a.shape == (1920, 1080, 3)
    title = a[guide.SAFE_TOP:guide.WIN_Y]
    cyan = (title[..., 1] > 180) & (title[..., 2] > 180) & (title[..., 0] < 80)
    assert cyan.sum() > 500                              # the key word is coloured
    assert a[guide.WIN_Y + 10:guide.WIN_Y + guide.WIN_H - 10].max() == 0   # the window area stays black
    badge = a[guide.BADGE_Y:guide.BADGE_Y + 80]
    assert badge.max() > 200                             # the badge is drawn under the window


def test_caption_chunks_keep_numbers_with_their_word():
    words = [{"w": "in", "s": 0.0, "e": 0.2}, {"w": "GTA", "s": 0.25, "e": 0.5}, {"w": "6.", "s": 0.55, "e": 0.7},
             {"w": "It", "s": 1.2, "e": 1.3}, {"w": "costs", "s": 1.35, "e": 1.6}, {"w": "$70,000.", "s": 1.65, "e": 2.2}]
    chunks = guide.caption_chunks(words, delay=0.35)["chunks"]
    texts = [" ".join(w["w"] for w in c["words"]) for c in chunks]
    assert "GTA 6." in " | ".join(texts) and not any(t == "6." for t in texts)
    assert chunks[0]["start"] == pytest.approx(0.35)    # shifted to when the voice starts


def test_render_guide_with_narrator(tmp_path, monkeypatch):
    from gtc.render import probe, render_branded
    voice = tmp_path / "v.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=4", "-ac", "2", str(voice)],
                   check=True)
    words = [{"w": "This", "s": 0.1, "e": 0.4}, {"w": "is", "s": 0.45, "e": 0.6}, {"w": "a", "s": 0.62, "e": 0.7},
             {"w": "guide.", "s": 0.75, "e": 1.2}]
    monkeypatch.setattr(guide, "narrate", lambda script, work: {"voice": voice, "words": words, "seconds": 4.0})
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=8",
                    "-f", "lavfi", "-i", "sine=f=440:d=8", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    out = render_branded(src, tmp_path / "out.mp4", heading="A *test* guide in GTA 6", case_no=1,
                         layout={"type": "guide", "script": "This is a guide.", "subject_x": 0.5},
                         work_dir=tmp_path / "work")
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    assert info["duration"] == pytest.approx(7.5, abs=0.15)                  # 8 s, looped
    assert any((tmp_path / "work" / "captions").glob("cap_*.png"))           # the narrator's subtitles
