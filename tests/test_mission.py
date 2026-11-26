import json
import random

import pytest

from gtc import download, mission, render, sources
from gtc.db import DB

C = {"door": "just here for the rent again",
     "anchors": ["just here for the rent again", "not getting the rent until he fixes my sink",
                 "i'm not going to jump you", "not this sink silly the kitchen sink", "so i sent the rent"],
     "daily_compare": 1, "daily_single": 2, "creators_per_video": 3, "seconds_per_creator": 4,
     "single_seconds": 6, "scan_hours": 1, "beat": "so i sent the rent", "beat_offset": -2,
     "streams_per_creator": 2, "hashtags": ["#GTA6", "#Mandy"], "title": "Mandy"}


def words(t0, text, step=0.4):
    return [(t0 + i * step, w) for i, w in enumerate(text.split())]


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setattr(mission, "cfg", lambda m="mandy": C)
    return DB(":memory:")


def test_find_scene_needs_two_lines_and_returns_the_door():
    stream = (words(100, "yo chat what is up we are so back") +
              words(5000, "would you look who it is I'm just here for the rent again") +
              words(5004, "well that's too bad because I told Brian he's not getting the rent until he fixes my sink") +
              words(5030, "don't worry I'm not gonna jump you"))
    hit = mission.find_scene(stream, C)
    assert hit and abs(hit["t"] - 5000 - 0.4 * 5) < 1          # "I'm just here…" starts the line
    assert len(hit["anchors"]) == 3                                  # "gonna" matches "going to"
    # one line alone (or lines far apart) is not enough
    assert mission.find_scene(words(10, "just here for the rent again"), C) is None
    far = words(10, "just here for the rent again") + words(4000, "so i sent the rent")
    assert mission.find_scene(far, C) is None


def test_scan_next_searches_oldest_streams_and_records_hits(db, monkeypatch, tmp_path):
    monkeypatch.setattr(sources, "watchlist", lambda: [
        {"name": "Speed", "lang": "en", "youtube": "@s"}, {"name": "Carry", "lang": "hi", "youtube": "@c"}])
    streams = {"Speed": [{"url": "u1", "title": "GTA 6 day 1", "duration": 3600, "platform": "youtube"},
                         {"url": "u2", "title": "GTA 6 day 2", "duration": 3600, "platform": "youtube"}],
               "Carry": [{"url": "c1", "title": "GTA VI", "duration": 3600, "platform": "youtube"}]}
    caps = {"u1": words(0, "nothing here"),
            "u2": words(900, "just here for the rent again") + words(905, "not getting the rent until he fixes my sink")}

    def fake_tr(path, language=None):                       # Whisper for the Hindi stream
        assert "c1" in str(path)
        return {"words": [{"w": w, "s": t, "e": t + 0.3} for t, w in
                          words(30, "bhai just here for the rent again") + words(40, "so I sent the rent")]}
    monkeypatch.setattr(download, "download_audio",
                        lambda url, a, b, name: download.Segment(tmp_path / f"{name}.m4a", a))

    kw = dict(list_fn=lambda s, n: streams[s["name"]], captions_fn=lambda url, lang: caps[url], tr=fake_tr)
    assert mission.scan_next(db, **kw) is None                 # Speed's first stream: not there
    assert "Speed" in mission.scan_next(db, **kw)              # second stream: found
    assert "Carry" in mission.scan_next(db, **kw)              # Hindi → Whisper route
    hits = {h["streamer"]: h for h in db.conn.execute("SELECT * FROM mission_hits")}
    assert hits["Speed"]["method"] == "captions" and hits["Speed"]["t_anchor"] == pytest.approx(900, abs=1)
    assert hits["Carry"]["method"] == "whisper"
    assert mission.scan_next(db, **kw) is None                 # everyone found → nothing to do
    assert "2 creators found" in mission.status_text(db)


def _hit(db, name, lang="en"):
    db.conn.execute("INSERT INTO mission_hits (mission, streamer, lang, platform, url, t_anchor, at) "
                    "VALUES ('mandy', ?, ?, 'youtube', ?, 20, 'x')", (name, lang, f"https://x/{name}"))
    db.conn.commit()


def test_pick_combo_never_repeats_a_trio_and_mixes_regions(db):
    for n, lang in [("A", "en"), ("B", "en"), ("C", "en"), ("D", "hi")]:
        _hit(db, n, lang)
    rng = random.Random(1)
    seen = set()
    for _ in range(4):                                         # C(4,3) = 4 trios
        combo = mission.pick_combo(db, "mandy", 3, rng)
        names = frozenset(h["streamer"] for h in combo)
        assert names not in seen
        seen.add(names)
        if len(seen) == 1:
            assert "D" in names                                # Indian + global first
        db.set("mission_mandy_compare_combos", json.dumps([sorted(x) for x in seen]))
    assert mission.pick_combo(db, "mandy", 3, rng) is None


def test_build_and_render_a_comparison(db, tmp_path, monkeypatch):
    for n in ("Speed", "Kai", "Carry"):
        _hit(db, n, "hi" if n == "Carry" else "en")
    src = render.make_test_source(tmp_path / "src.mp4", seconds=40)

    def fake_section(url, a, b, name):
        return download.Segment(src, a)

    def fake_tr(path, start=0.0, end=None, language=None):
        return {"language": language or "hi", "text": "bro what",
                "words": [{"w": "bro", "s": 0.5, "e": 0.9}, {"w": "what", "s": 1.0, "e": 1.4}]}

    def fake_ask(system, user, schema, label, images=None):
        return {"heading": "3 STREAMERS MEET MANDY 😳", "caption": "who did it best?", "spice": 4} \
            if label == "mission-title" else {"phrases": []}
    monkeypatch.setattr("gtc.captions.prepare",
                        lambda w, lang, extra_words=frozenset(), ask=None: {"lang": "en", "chunks": []})
    beat = lambda db, h, c: 20.0                               # noqa: E731
    cid = mission.build(db, "mandy", ask=fake_ask, section_fn=fake_section, tr=fake_tr,
                        layout_fn=lambda p, a, b: {"type": "fit"}, rng=random.Random(0), beat_fn=beat)
    clip = db.get_clip(cid)
    m = json.loads(clip["moment_json"])
    assert clip["format"] == "compare" and clip["status"] == "rerender"
    assert [s["tag"] for s in m["segments"]][0] and len(m["segments"]) == 3
    assert "🇮🇳 Carry" in [s["tag"] for s in m["segments"]]
    assert clip["heading"] == "3 STREAMERS MEET MANDY 😳"
    words_all = json.loads(clip["transcript_json"])
    assert words_all[-1]["s"] > 8                              # later pieces are offset in time
    assert mission.build(db, "mandy", ask=fake_ask, section_fn=fake_section, tr=fake_tr, beat_fn=beat,
                         layout_fn=lambda p, a, b: {"type": "fit"}) is None   # only one trio exists
    # singles: one creator each, their own daily count, no name tag for English creators
    sid = mission.build(db, "mandy", ask=fake_ask, section_fn=fake_section, tr=fake_tr, beat_fn=beat,
                        layout_fn=lambda p, a, b: {"type": "fit"}, kind="single")
    sm = json.loads(db.get_clip(sid)["moment_json"])
    assert sm["kind"] == "single" and len(sm["segments"]) == 1
    assert sm["segments"][0]["end"] - sm["segments"][0]["start"] == pytest.approx(6)
    assert mission.built_today(db, "mandy", "single") == 1 and mission.built_today(db, "mandy", "compare") == 1

    monkeypatch.setattr("gtc.mission.DATA", tmp_path)
    out = mission.render_compare(db, cid)
    assert render.probe(out)["duration"] == pytest.approx(12, abs=0.5)


def test_publisher_credits_every_creator(db):
    from gtc import publisher
    for n in ("Speed", "Kai"):
        _hit(db, n)
    cid = db.add_clip(status="ready", streamer="Speed vs Kai", heading="H", caption="c #GTA6",
                      format="compare", moment_json=json.dumps({"type": "compare", "segments": [
                          {"streamer": "Speed", "url": "https://a"}, {"streamer": "Kai", "url": "https://b"}]}))
    t = publisher.texts(db.get_clip(cid))
    assert "Credits: Speed, Kai" in t["yt"]["description"] and "https://b" in t["yt"]["description"]


def test_find_scene_reports_the_beat_line():
    stream = (words(100, "I'm just here for the rent again") +
              words(105, "not getting the rent until he fixes my sink") + words(300, "so I sent the rent"))
    hit = mission.find_scene(stream, {**C, "beat": "so i sent the rent"})
    assert hit["beat"] == pytest.approx(300, abs=1)
