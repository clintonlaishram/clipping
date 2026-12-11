"""Layout 7 ("listicle"): a square of gameplay, plain lowercase list text, silent for music on upload."""

import subprocess

import numpy as np
import pytest
from PIL import Image

from gtc import listicle


def test_timeline_title_items_outro():
    lines = listicle.timeline({"part": 2, "title": "3 free supercars most players missed",
                               "items": ["1. one", "2. two", "3. three"]}, 36.0)
    texts = [t for t, *_ in lines]
    assert texts == ["part 2: 3 free supercars most players missed", "1. one", "2. two", "3. three",
                     "part 3 tomorrow?"]
    assert lines[0][1] == 0 and lines[-1][2] == 36.0
    assert all(a[2] == pytest.approx(b[1]) for a, b in zip(lines, lines[1:]))       # back to back, no gaps
    assert lines[1][1] == listicle.TITLE_FOR and lines[-1][1] == 36.0 - listicle.OUTRO_FOR


def test_timeline_uses_given_item_starts():
    lines = listicle.timeline({"title": "list", "items": [{"text": "1. a", "at": 3}, {"text": "2. b", "at": 20}]}, 30)
    assert [(t, a, b) for t, a, b in lines] == [("list", 0, 3), ("1. a", 3, 20), ("2. b", 20, 30)]


def test_text_is_plain_lowercase_white_centred(tmp_path):
    png = listicle.text_png("PART 1: Calm SPOTS", tmp_path / "t.png")
    a = np.array(Image.open(png).convert("RGBA")).astype(int)
    white = (a[..., :3].min(axis=2) > 240) & (a[..., 3] > 240)
    assert white.sum() > 500
    cols = np.argwhere(white)[:, 1]
    assert abs((cols.min() + cols.max()) / 2 - listicle.W / 2) < 25
    caps = listicle.text_png("PART 1: CALM SPOTS", tmp_path / "c.png")
    assert np.array_equal(np.array(Image.open(caps)), np.array(Image.open(png)))      # always lowercase


def test_join_makes_one_silent_source(tmp_path):
    from gtc.render import probe
    clips = []
    for i, c in enumerate(("red", "blue")):
        p = tmp_path / f"{c}.mp4"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={c}:s=1280x720:r=30:d=4",
                        "-f", "lavfi", "-i", "sine=d=4", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        str(p)], check=True)
        clips.append((p, 1.0, 3.5))
    out, starts = listicle.join(clips, tmp_path / "joined.mp4", height=720)
    info = probe(out)
    assert starts == [0.0, 2.5]
    assert info["duration"] == pytest.approx(5.0, abs=0.1) and not info["has_audio"]
    assert (info["width"], info["height"]) == (1280, 720)


def test_render_listicle_square_text_and_silence(tmp_path):
    from gtc.render import probe, render_branded
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x808080:s=1920x1080:r=30:d=12",
                    "-f", "lavfi", "-i", "sine=f=440:d=12", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    out = render_branded(src, tmp_path / "out.mp4", heading="calm spots", case_no=1,
                         layout={"type": "listicle", "part": 1, "title": "calm spots", "items": ["1. a", "2. b"],
                                 "subject_x": 0.5, "title_for": 3, "outro_for": 3},
                         work_dir=tmp_path / "work")
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    assert info["duration"] == pytest.approx(11.5, abs=0.15)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "4", "-i", str(out), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(int)
    assert a[listicle.SQ_Y + listicle.SQ + 20:].max() < 30                         # black below
    assert np.median(a[20:listicle.SQ_Y - 20]) < 30                                 # black on top (but the text)
    square = a[listicle.SQ_Y + 20:listicle.SQ_Y + listicle.SQ - 20]
    assert (square.min(axis=2) > 240).sum() < 50                                    # item text isn't on the gameplay
    white_rows = np.where((a[:listicle.SQ_Y].min(axis=2) > 240).any(axis=1))[0]
    assert len(white_rows) and listicle.SQ_Y - 80 < white_rows.max() < listicle.SQ_Y   # just above the video
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.5", "-i", str(out), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(int)
    middle = a[listicle.TEXT_Y - 150:listicle.TEXT_Y + 150]
    assert (middle.min(axis=2) > 240).sum() > 300 and (a[:listicle.SQ_Y].min(axis=2) > 240).sum() < 50   # title: middle
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-ac", "1", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    assert np.abs(np.frombuffer(pcm, np.float32)).max() < 1e-3                      # silent: music goes on in the app


def test_wrap_is_balanced_no_lone_word():
    from PIL import ImageDraw
    d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    f = listicle._font(listicle.SIZE)
    lines = listicle._balanced(d, "part 1: 3 calm places in gta 6 to just vibe", f, listicle.W - 220)
    assert len(lines) == 2 and min(len(ln.split()) for ln in lines) >= 3
