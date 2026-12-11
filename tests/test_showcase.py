"""Layout 5 ("labelled showcase"): labels pop in around the character as our narrator reads them."""

import subprocess

import numpy as np
import pytest
from PIL import Image

from gtc import guide, showcase

LABELS = [{"part": "Top", "item": "Black racerback tank", "y": 0.47, "side": "left"},
          {"part": "Phone", "item": "Always in hand", "y": 0.70, "side": "right"},
          {"part": "Shoes", "item": "White sneakers", "y": 0.88}]


def test_place_alternates_sides_and_spreads_down():
    placed = showcase.place([{"part": "A", "item": "a"}, {"part": "B", "item": "b"}, {"part": "C", "item": "c"}])
    assert [p["side"] for p in placed] == ["left", "right", "left"]
    assert placed[0]["y"] < placed[1]["y"] < placed[2]["y"]
    assert placed[0]["x"] < 0.5 < placed[1]["x"]
    assert showcase.place([{"part": "A", "item": "a", "y": 0.2, "x": 0.4}])[0]["y"] == 0.2


def test_label_png_puts_text_away_from_the_body(tmp_path):
    for side in ("left", "right"):
        png, w, dot_y = showcase.label_png("Top", "Black racerback tank", side, tmp_path / f"{side}.png")
        a = np.array(Image.open(png).convert("RGBA")).astype(int)
        yellow = (a[..., 0] > 220) & (a[..., 1] > 180) & (a[..., 2] < 120) & (a[..., 3] > 200)
        white = (a[..., :3].min(axis=2) > 230) & (a[..., 3] > 200)
        assert yellow.sum() > 200 and white.sum() > 500
        text_x = np.argwhere(white)[:, 1].mean()
        dot_x = np.argwhere(yellow[max(0, dot_y - 5):dot_y + 5])[:, 1]
        dot_x = dot_x.max() if side == "left" else dot_x.min()             # the dot on the inner edge
        assert (text_x < dot_x) if side == "left" else (text_x > dot_x)
        assert w <= showcase.W // 2


def test_long_item_shrinks_instead_of_losing_words(tmp_path):
    png, *_ = showcase.label_png("Top", "Black racerback tank with silver chain", "right", tmp_path / "long.png")
    short, *_ = showcase.label_png("Top", "Black tank", "right", tmp_path / "short.png")
    a = np.array(Image.open(png).convert("RGBA"))
    white_rows = np.where(((a[..., :3].min(axis=2) > 230) & (a[..., 3] > 200)).any(axis=1))[0]
    assert white_rows.max() - white_rows.min() < 2.5 * showcase.ITEM_SIZE     # still 2 lines at most
    assert Image.open(png).height <= Image.open(short).height + showcase.ITEM_SIZE + 10


def test_script_reads_intro_labels_outro():
    s = showcase.script({"intro": "Full fit.", "labels": [{"part": "Face & neck", "item": "Black Spot"},
                                                          {"part": "Hat", "item": "x", "say": "And the hat."}],
                         "outro": "Save it."})
    assert s == "Full fit. Face and neck: Black Spot. And the hat. Save it."


def test_label_times_follow_the_voice():
    words = [{"w": w, "s": i * 0.5, "e": i * 0.5 + 0.4} for i, w in
             enumerate("Full fit. Top: black racerback tank. Phone: always in hand. Shoes: white sneakers.".split())]
    t = showcase.label_times(showcase.place(LABELS), words, delay=0.4)
    assert t == [pytest.approx(1.4), pytest.approx(3.4), pytest.approx(5.4)]
    assert showcase.label_times(LABELS, None, 0.4) == [1.5, 2.8, 4.1]   # no narrator: on a beat
    missing = [{"w": "Top", "s": 1.0, "e": 1.2}]
    assert showcase.label_times(LABELS, missing, 0.0) == [1.0, 2.0, 3.0]


def test_render_showcase_labels_appear_and_stay(tmp_path, monkeypatch):
    from gtc.render import probe, render_branded
    voice = tmp_path / "v.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=4", "-ac", "2", str(voice)],
                   check=True)
    words = [{"w": "Top:", "s": 1.6, "e": 1.8}, {"w": "black", "s": 1.9, "e": 2.1},
             {"w": "Phone:", "s": 2.6, "e": 2.9}, {"w": "Shoes:", "s": 3.4, "e": 3.7}]
    monkeypatch.setattr(guide, "narrate", lambda script, work: {"voice": voice, "words": words, "seconds": 4.0})
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x202020:s=1920x1080:r=30:d=8",
                    "-f", "lavfi", "-i", "sine=f=440:d=8", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    out = render_branded(src, tmp_path / "out.mp4", heading="Summer fit in GTA 6", case_no=1,
                         layout={"type": "showcase", "labels": LABELS, "subject_x": 0.5},
                         work_dir=tmp_path / "work")
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    assert info["duration"] == pytest.approx(7.5, abs=0.15)

    def frame(t):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(int)

    def yellow_in(a, y):
        band = a[int(y * 1920) - 40:int(y * 1920) + 40]
        return ((band[..., 0] > 200) & (band[..., 1] > 170) & (band[..., 2] < 120)).sum()

    early, late = frame(1.2), frame(5.0)                  # (the first 0.5 s is the loop's dissolve)
    assert yellow_in(early, 0.47) < 50                                   # not said yet
    assert all(yellow_in(late, y) > 200 for y in (0.47, 0.70, 0.88))     # all said, all still on screen


def test_game_sound_drops_while_the_narrator_talks(tmp_path, monkeypatch):
    from gtc.render import render_branded
    voice = tmp_path / "silent.wav"                      # a silent narrator: what's left is only the game
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "3",
                    str(voice)], check=True)
    monkeypatch.setattr(guide, "narrate", lambda script, work: {
        "voice": voice, "words": [{"w": "Top:", "s": 0.1, "e": 0.3}], "seconds": 3.0})
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x202020:s=1920x1080:r=30:d=8",
                    "-f", "lavfi", "-i", "sine=f=440:d=8", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    out = render_branded(src, tmp_path / "out.mp4", heading="Fit in GTA 6", case_no=1,
                         layout={"type": "showcase", "labels": LABELS[:1], "subject_x": 0.5},
                         work_dir=tmp_path / "work")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.float32)

    def rms(t0, t1):
        return float(np.sqrt(np.mean(a[int(t0 * 8000):int(t1 * 8000)] ** 2)))

    talking, after = rms(1.2, 3.0), rms(4.8, 6.8)        # narration 0.4–3.4 s
    assert talking < 0.45 * after                        # the game is well under the voice
    assert after > 0.01                                  # and back up once the narrator stops
