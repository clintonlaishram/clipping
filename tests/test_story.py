"""Layout 6 ("story"): a 4:5 window between black bands, no title, our narrator + 1-3 word captions."""

import subprocess

import numpy as np
import pytest
from PIL import Image

from gtc import captions, guide, story


def test_front_is_black_bands_around_a_clear_window(tmp_path):
    a = np.array(Image.open(story.front_png(None, tmp_path / "f.png")).convert("RGBA")).astype(int)
    assert a.shape == (1920, 1080, 4)
    assert story.WIN_W / story.WIN_H == pytest.approx(4 / 5)
    assert (a[:story.WIN_Y, :, 3] == 255).all() and (a[story.WIN_Y + story.WIN_H:, :, 3] == 255).all()
    assert a[:story.WIN_Y, :, :3].max() == 0                                  # plain black, no title
    assert (a[story.WIN_Y:story.WIN_Y + story.WIN_H, :, 3] == 0).all()        # the window is see-through


def test_handle_sits_small_in_the_bottom_band(tmp_path):
    a = np.array(Image.open(story.front_png("@thegrandtheftclipper", tmp_path / "f.png")).convert("RGB")).astype(int)
    bottom = a[story.WIN_Y + story.WIN_H:]
    assert bottom.max() > 100 and a[:story.WIN_Y].max() == 0


def test_plain_caption_is_white_with_black_outline():
    img = np.array(captions._strip_plain(["$1.2", "MILLION"], 0, 1.0, "medium").convert("RGBA")).astype(int)
    white = (img[..., :3].min(axis=2) > 240) & (img[..., 3] > 200)
    black = (img[..., :3].max(axis=2) < 20) & (img[..., 3] > 200)
    assert white.sum() > 2000 and black.sum() > 1000
    cols = np.argwhere(white)[:, 1]
    assert abs((cols.min() + cols.max()) / 2 - img.shape[1] / 2) < 20          # centred


def test_render_story_window_captions_and_duck(tmp_path, monkeypatch):
    from gtc.render import probe, render_branded
    voice = tmp_path / "v.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=4", "-ac", "2", str(voice)],
                   check=True)
    words = [{"w": "Best", "s": 0.1, "e": 0.3}, {"w": "drive", "s": 0.35, "e": 0.6}, {"w": "in", "s": 0.65, "e": 0.7},
             {"w": "GTA", "s": 0.75, "e": 0.9}, {"w": "6.", "s": 0.95, "e": 1.1}, {"w": "Would", "s": 2.0, "e": 2.2},
             {"w": "you?", "s": 2.3, "e": 2.6}]
    monkeypatch.setattr(guide, "narrate", lambda script, work: {"voice": voice, "words": words, "seconds": 4.0})
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x808080:s=1920x1080:r=30:d=8",
                    "-f", "lavfi", "-i", "sine=f=440:d=8", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    out = render_branded(src, tmp_path / "out.mp4", heading="Best drive in GTA 6", case_no=1,
                         layout={"type": "story", "script": "Best drive in GTA 6. Would you?", "subject_x": 0.5},
                         work_dir=tmp_path / "work")
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    assert info["duration"] == pytest.approx(7.5, abs=0.15)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "5.5", "-i", str(out), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(int)
    assert a[20:story.WIN_Y - 20].max() < 30 and a[story.WIN_Y + story.WIN_H + 20:].max() < 30   # black bands
    assert 100 < a[story.WIN_Y + 40:story.WIN_Y + 200].mean() < 160                             # the grey gameplay
    assert any((tmp_path / "work" / "captions").glob("cap_*.png"))


def _words(text):
    return [{"w": w, "s": i * 0.4, "e": i * 0.4 + 0.3} for i, w in enumerate(text.split())]


def test_phrase_chunks_read_as_phrases():
    chunks = story.phrase_chunks(_words("This is the best drive in GTA 6, and almost nobody talks about it. "
                                        "Take the long road past the white fences. Would you take this drive?"),
                                 delay=0.3)["chunks"]
    texts = [" ".join(w["w"] for w in c["words"]) for c in chunks]
    weak = story.WEAK
    assert all(len(c["words"]) <= 4 for c in chunks) and sum(len(c["words"]) == 4 for c in chunks) <= 2
    assert not any(t.split()[-1].lower() in weak for t in texts if len(t.split()) > 1)   # never ends on "the"/"in"
    assert any("GTA 6" in t for t in texts)
    assert not any(t.endswith(",") or t.endswith(".") for t in texts)
    assert texts[-1].endswith("?")
    assert chunks[0]["start"] == pytest.approx(0.3)
    assert all(a["end"] <= b["start"] + 1e-6 for a, b in zip(chunks, chunks[1:]))
