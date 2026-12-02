"""Phase 4: captions, bleeps, layouts and rendering (fake Claude, real ffmpeg)."""

import json
from pathlib import Path

import pytest

from gtc import captions, layout, review
from gtc.db import DB
from gtc.render import make_test_source, probe, render_branded


def w(text, s):
    return {"w": text, "s": s, "e": s + 0.4}


# ---------- swear detection / censoring -------------------------------

@pytest.mark.parametrize("word,sev", [
    ("fucking", "strong"), ("Fuck!", "strong"), ("SHIT", "mild"), ("assassin", None),
    ("ass", "mild"), ("cabrón", "mild"), ("bhenchod", "strong"), ("hello", None), ("bc", "strong"),
])
def test_severity(word, sev):
    assert captions.severity(word) == sev


def test_custom_words_count_as_strong():
    assert captions.severity("bkl") is None
    assert captions.severity("bkl", {"bkl"}) == "strong"


def test_censor_keeps_first_letter_and_punctuation():
    assert captions.censor("fucking!") == "f******!"
    assert captions.censor("a") == "a"


def test_chunking_breaks_on_pauses_and_punctuation():
    words = [w("no", 0), w("no", 0.5), w("NO!", 1.0), w("bro", 3.0), w("what", 3.5)]
    chunks = captions.chunk_words(words)
    assert [" ".join(x["w"] for x in c["words"]) for c in chunks] == ["no no NO!", "bro what"]


def test_english_prepare_and_levels():
    words = [w("what", 0), w("the", 0.5), w("fuck", 1.0), w("damn", 1.5)]
    p = captions.prepare(words, "en", ask=lambda *a, **k: pytest.fail("no Claude for English"))
    assert p["lang"] == "en"
    assert captions.bleep_windows(p, "light") == []
    assert captions.bleep_windows(p, "medium") == [[1.0, 1.4]]
    assert len(captions.bleep_windows(p, "strict")) == 2


def test_translated_prepare_uses_claude_and_spreads_timing():
    words = [w("¡No", 0), w("el", 0.4), w("coche!", 0.8), w("hijo", 3.0), w("de", 3.4), w("puta", 3.8)]

    def fake_ask(system, user, schema, label=""):
        assert "English" in system and '<phrase i="0"' in user
        return {"phrases": [
            {"i": 0, "text": "NOT THE CAR!", "bad": []},
            {"i": 1, "text": "son of a bitch", "bad": [{"word": 0, "severity": "strong"},
                                                       {"word": 2, "severity": "strong"}]}]}

    p = captions.prepare(words, "es", ask=fake_ask)
    texts = [" ".join(x["w"] for x in c["words"]) for c in p["chunks"]]
    assert texts[0] == "NOT THE CAR!"
    shown = [x for c in p["chunks"] for x in c["words"]]
    assert all(0 <= x["s"] < 4.3 for x in shown)
    assert any(x["w"] == "bitch" and x["sev"] == "strong" for x in shown)
    assert [3.0, 3.4] in captions.bleep_windows(p, "medium")      # "hijo"
    assert [3.8, 4.2] in captions.bleep_windows(p, "medium")      # "puta" (list + Claude)


def test_hindi_targets_hinglish():
    seen = {}

    def fake_ask(system, user, schema, label=""):
        seen["system"] = system
        return {"phrases": [{"i": 0, "text": "bhai kya kar raha hai", "bad": []}]}

    p = captions.prepare([w("भाई", 0), w("क्या", 0.5)], "hi", ask=fake_ask)
    assert "Hinglish" in seen["system"] and p["lang"] == "hinglish"


def test_caption_sequence_covers_whole_clip(tmp_path):
    p = captions.prepare([w("no", 0.5), w("way", 1.0), w("bro", 3.0)], "en")
    lst = captions.render_sequence(p, 6.0, tmp_path)
    durs = [float(l.split()[1]) for l in lst.read_text().splitlines() if l.startswith("duration")]
    assert sum(durs) == pytest.approx(6.0, abs=0.02)
    assert len(list(tmp_path.glob("cap_*.png"))) >= 4


# ---------- layout + render -------------------------------------------

def test_layout_fit_without_faces(tmp_path):
    src = make_test_source(tmp_path / "s.mp4", 4)
    assert layout.decide(src, 0, 4)["type"] == "fit"


@pytest.mark.parametrize("lay", [
    {"type": "fit"},
    {"type": "split", "cam": [0, 400, 480, 320], "src": [1920, 1080]},
    {"type": "crop", "face_cx": 1500, "src": [1920, 1080]},
    {"type": "gameplay", "cam": [0, 400, 480, 320], "src": [1920, 1080]},
    {"type": "gameplay"},
    {"type": "bubble", "cam": [1400, 600, 480, 320], "src": [1920, 1080]},
])
def test_render_layouts_with_captions_and_punch(tmp_path, monkeypatch, lay):
    import gtc.render as r
    monkeypatch.setattr(r, "DATA", tmp_path)
    src = make_test_source(tmp_path / "s.mp4", 6)
    p = captions.prepare([w("no", 0.5), w("WAY", 1.0), w("fuck", 2.0)], "en")
    out = render_branded(src, tmp_path / "o.mp4", heading="Test 💀", case_no=9, spice=3,
                         bleeps=captions.bleep_windows(p, "medium"), layout=lay, captions=p,
                         punch_at=1.5)
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920)
    assert info["duration"] == pytest.approx(6.0, abs=0.15)


CAM = {"type": "split", "cam": [1400, 600, 480, 320], "src": [1920, 1080], "face": None}


@pytest.mark.parametrize("style,face,cam,want,caps", [
    ("gameplay", None, CAM, "bubble", False),           # gameplay moment + webcam → face bubble
    ("gameplay", None, None, "gameplay", False),        # gameplay moment, no webcam → full gameplay
    ("reaction", "split", None, "split", False),        # reaction + facecam → split
    ("reaction", None, CAM, "split", False),            # reaction, webcam only found by vision → split
    ("reaction", None, None, "gameplay", True),         # reaction, no webcam → full gameplay + captions
])
def test_choose_layout_by_moment(monkeypatch, style, face, cam, want, caps):
    from gtc import edit
    monkeypatch.setattr(layout, "decide", lambda *a: dict(CAM) if face else {"type": "fit", "src": [1920, 1080]})
    monkeypatch.setattr(layout, "find_webcam", lambda *a, **k: dict(cam) if cam else None)
    lay = edit.choose_layout("x.mp4", 0, 10, style)
    assert lay["type"] == want and lay["type"] != "fit"
    assert bool(lay.get("captions")) is caps


# ---------- review commands -------------------------------------------

def test_layout_and_caption_commands():
    db = DB(":memory:")
    db.add_clip(status="in_review", heading="x", layout_json=json.dumps(
        {"type": "split", "cam": [0, 0, 10, 10], "face": [100, 0, 50, 50], "src": [1920, 1080]}))
    db.add_clip(status="in_review", heading="y", layout_json=json.dumps({"type": "fit"}))
    assert "crop" in review.handle_command(db, "/layout", ["1", "crop"])
    assert json.loads(db.get_clip(1)["layout_json"])["face_cx"] == 125
    assert db.get_clip(1)["status"] == "rerender"
    with pytest.raises(review.ReviewError):
        review.handle_command(db, "/layout", ["2", "split"])     # no facecam found
    review.handle_command(db, "/layout", ["2", "auto"])
    assert db.get_clip(2)["prepared"] == 0
    review.handle_command(db, "/captions", ["off"])
    assert db.get("captions") == "off"
    review.handle_command(db, "/bleeplevel", ["strict"])
    assert db.get("bleep_level") == "strict"
