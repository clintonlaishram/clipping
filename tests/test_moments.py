"""Moment finder with fake downloads / Whisper / Claude (no network, no GPU)."""

import json
from pathlib import Path

import numpy as np
import pytest

from gtc import download, moments, ranker, signals, sources, transcribe
from gtc.config import settings
from gtc.db import DB


# ---------- signals ----------------------------------------------------

def test_hype_peaks_found_in_noise():
    rng = np.random.default_rng(1)
    loud = -40 + rng.normal(0, 1.5, 3600)
    loud[1000:1008] += 18          # a scream
    loud[2500:2510] += 14          # a big laugh
    loud[2520:2525] += 12          # same moment — must merge
    wins = signals.pick_windows(signals.hype_curve(loud), n=5)
    peaks = [s + 40 for s, e, _ in wins]
    assert len(wins) == 2
    assert abs(peaks[0] - 1004) <= 6 and abs(peaks[1] - 2508) <= 15


def test_chat_spike_boosts_quiet_moment(tmp_path):
    loud = np.full(600, -35.0)
    chat = tmp_path / "c.live_chat.json"
    lines = [json.dumps({"replayChatItemAction": {"videoOffsetTimeMsec": str(int((300 + i * 0.1) * 1000))}})
             for i in range(150)]
    lines += [json.dumps({"replayChatItemAction": {"videoOffsetTimeMsec": str(t * 1000)}})
              for t in range(0, 600, 7)]
    chat.write_text("\n".join(lines))
    rate = signals.chat_rate_per_second(chat, 600)
    wins = signals.pick_windows(signals.hype_curve(loud, rate), n=3)
    assert wins and any(s <= 300 <= e for s, e, _ in wins)


def test_timed_lines_break_on_pauses():
    words = [{"w": "no", "s": 0.0, "e": 0.3}, {"w": "way", "s": 0.35, "e": 0.6},
             {"w": "bro", "s": 3.0, "e": 3.3}]
    assert transcribe.timed_lines(words) == ["[0.0] no way", "[3.0] bro"]


def test_trim_segments_caps_hours():
    assert moments.trim_segments([[0, 3600], [5000, 20000]], 2) == [[0, 3600], [5000, 8600]]


def test_ranker_prompt_contains_candidates():
    msg = ranker.build_user_message({"streamer": "Kai", "lang": "en", "kind": "vod", "title": "GTA"},
                                    [{"id": 3, "length": 60, "hype": 4.2, "language": "en",
                                      "lines": ["[1.0] NO WAY"]}], "spicy")
    assert 'id="3"' in msg and "[1.0] NO WAY" in msg and "SPICY" in msg


# ---------- end-to-end with fakes -------------------------------------

WORDS = [{"w": w, "s": float(i), "e": float(i) + 0.8} for i, w in enumerate(
    "bro the cops are on me no no no NO WAY he crashed the car into the ocean chat what is this game".split())]


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(moments, "DATA", tmp_path)
    monkeypatch.setattr(sources, "watchlist", lambda: [
        {"name": "Kai", "lang": "en", "permission": "campaign", "twitch": "kai"}])
    db = DB(":memory:")
    db.conn.execute(
        "INSERT INTO sources (platform, item_id, streamer, lang, kind, title, url, duration, "
        "segments_json, status, priority, first_seen, updated_at) VALUES "
        "('twitch','v1','Kai','en','vod','GTA 6 day 1','https://www.twitch.tv/videos/1',7200,"
        "'[[600, 4200]]','new',120,'x','x')")
    db.conn.commit()

    audio = tmp_path / "a.m4a"; audio.write_bytes(b"x")
    video = tmp_path / "v.mp4"; video.write_bytes(b"x")
    calls = {"sections": []}

    def fake_audio(url, a, b, name, out_dir=None):
        return download.Segment(audio, a)

    def fake_section(url, s, e, name, pad=3.0, out_dir=None):
        calls["sections"].append((s, e))
        return download.Segment(video, s - pad)

    monkeypatch.setattr(download, "download_audio", fake_audio)
    monkeypatch.setattr(download, "download_section", fake_section)
    monkeypatch.setattr(download, "download_chat", lambda *a, **k: None)
    loud = np.full(3600, -40.0); loud[1200:1206] = -15; loud[3000:3006] = -18
    monkeypatch.setattr(signals, "loudness_per_second", lambda p: loud)
    monkeypatch.setattr(transcribe, "transcribe",
                        lambda p, start=0.0, end=None, language=None:
                        {"language": "en", "words": WORDS, "text": "x"})
    return db, calls


def moment(cand, hook=9, start=3.0, end=20.0, flags=()):
    return {"candidate": cand, "start": start, "end": end, "heading": "Kai CRASHED into the ocean 💀",
            "caption": "Kai did NOT see that coming 😭 🎥 @Kai", "hashtags": ["#GTA6", "KaiCenat"],
            "spice": 5, "hook_score": hook, "quote": "NO WAY", "quote_en": "NO WAY",
            "why": "pure panic", "risk_flags": list(flags)}


def test_vod_to_review_clips(env):
    db, calls = env
    seen = {}

    def fake_rank(source, cands, mode):
        seen["cands"], seen["mode"] = cands, mode
        return [moment(0), moment(1, hook=5)]       # second one is below the hook bar

    row, ids = moments.process_next(db, fake_rank)
    assert len(seen["cands"]) == 2 and seen["mode"] == "normal"
    assert len(ids) == 1
    clip = db.get_clip(ids[0])
    cand0 = seen["cands"][0]
    assert clip["status"] == "rerender"
    assert clip["source_start"] == pytest.approx(cand0["abs_start"] + 3.0)
    assert clip["raw_start"] == pytest.approx(3.0)                  # pad inside downloaded file
    assert clip["raw_end"] - clip["raw_start"] == pytest.approx(max(17.0, settings()["moments"]["min_seconds"]))
    assert clip["risk_level"] == "low"                               # campaign streamer
    assert "#GTA6 #KaiCenat" in clip["caption"]
    assert "?t=" in clip["source_url"]
    words = json.loads(clip["transcript_json"])
    assert words[0]["s"] == pytest.approx(0.0)                       # re-based to clip start
    src = db.conn.execute("SELECT status FROM sources WHERE id=?", (row["id"],)).fetchone()
    assert src["status"] == "done"


def test_plain_reaction_needs_a_higher_score(env):
    db, _ = env
    bar = settings()["moments"]["min_hook_score"]
    react = {**moment(0, hook=bar), "style": "reaction"}       # English reaction at the bar: repost-like
    gameplay = {**moment(1, hook=bar), "style": "gameplay"}   # our own meme/tip edit at the bar: kept
    _, ids = moments.process_next(db, lambda s, c, m: [react, gameplay])
    assert len(ids) == 1 and json.loads(db.get_clip(ids[0])["moment_json"])["style"] == "gameplay"


def test_best_seven_used_when_nothing_reaches_eight(env):
    db, _ = env
    cfg = settings()["moments"]
    bar, floor = cfg["min_hook_score"], cfg["min_hook_score_fallback"]
    seven = {**moment(0, hook=floor), "heading": "Kai finds the hidden beach"}
    other = {**moment(1, hook=floor), "heading": "Kai loses the cops in the swamp"}
    low = {**moment(1, hook=floor - 1), "heading": "Kai buys a hat"}
    assert floor < bar
    _, ids = moments.process_next(db, lambda s, c, m: [low, seven, other])
    assert len(ids) == 1                                       # only the single best fallback moment
    assert db.get_clip(ids[0])["heading"] == "Kai finds the hidden beach"


def test_nothing_made_below_the_fallback(env):
    db, _ = env
    floor = settings()["moments"]["min_hook_score_fallback"]
    _, ids = moments.process_next(db, lambda s, c, m: [moment(0, hook=floor - 1)])
    assert ids == []


def test_short_moment_is_extended_and_long_one_capped(env):
    db, calls = env
    moments.process_next(db, lambda s, c, m: [moment(0, start=2, end=5), moment(1, start=0, end=59)])
    durs = sorted(e - s for s, e in calls["sections"])
    assert durs[0] >= 12 - 0.01 and durs[-1] <= 58 + 0.01


def test_failure_requeues_then_gives_up(env):
    db, _ = env
    def boom(*a):
        raise ranker.RankerError("Claude API error 500")
    for _ in range(3):
        with pytest.raises(ranker.RankerError):
            moments.process_next(db, boom)
    assert moments.next_source(db) is None                           # 3 attempts → stop retrying


def test_daily_cap(env, monkeypatch):
    db, _ = env
    monkeypatch.setattr(moments, "clips_today", lambda db: 999)
    assert moments.process_next(db, lambda *a: []) is None


def test_topic_hits_find_easter_eggs_and_money_tips():
    from gtc.moments import topic_hits
    w = [(100, "yo"), (101, "is"), (102, "that"), (103, "an"), (104, "easter"), (105, "egg"),
         (130, "secret"), (300, "you"), (301, "can"), (302, "make"), (303, "money"), (9000, "money")]
    hits = topic_hits(w, [[0, 5000]])
    assert [h[1] for h in hits] == ["easter egg", "money tip"]   # 130 too close, 9000 outside GTA part


def test_is_repeat_catches_same_joke():
    from gtc.moments import is_repeat
    recent = ["WHO CLOCKED VICKI'S SCAM FIRST? 💊 — three streamers", "Jason had ONE job: open the gate 💀"]
    assert is_repeat("Who clocked Vicki's scam first? 👀", recent)
    assert is_repeat("Jason had one job: open the gate", recent)
    assert not is_repeat("Who is this NPC? 😭", recent)
    assert not is_repeat("5 stars in 10 seconds 🚨", [])


def test_ranker_message_lists_already_made():
    from gtc.ranker import build_user_message
    src = {"streamer": "x", "lang": "en", "kind": "vod", "title": "t", "already_made": ["Old joke 💀"]}
    msg = build_user_message(src, [], "normal")
    assert "ALREADY MADE" in msg and "- Old joke 💀" in msg


def test_audio_only_download_is_not_ready(tmp_path):
    import subprocess
    import pytest
    from gtc.download import DownloadIncomplete, _check_video
    f = tmp_path / "stub.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc", "-t", "0.05", str(f)], check=True)
    with pytest.raises(DownloadIncomplete):
        _check_video(f, 30)
    assert not f.exists()


def test_not_ready_source_waits(tmp_path):
    from gtc.db import DB, now
    from gtc.moments import next_source
    db = DB(tmp_path / "t.sqlite3")
    db.conn.execute("INSERT INTO sources (platform,item_id,streamer,kind,url,status,error,updated_at,first_seen) "
                    "VALUES ('yt','a','x','vod','u','new','not ready: 0s',?,?)", (now(), now()))
    db.conn.commit()
    assert next_source(db) is None
    db.conn.execute("UPDATE sources SET updated_at='2000-01-01T00:00:00+00:00'")
    assert next_source(db) is not None


def test_post_captions_always_english():
    # 2 Dec: post captions are English for every streamer, Hindi ones included
    s = ranker.SYSTEM
    cap = s[s.index("- caption:"):s.index("- hashtags:")]
    assert "English" in cap and "never Hindi or Hinglish" in cap
    assert "ALWAYS write it in Hinglish" not in s


def test_layout_videos_do_not_use_the_daily_cap(env):
    db, _ = env
    for _ in range(settings()["moments"]["max_clips_per_day"] + 2):
        cid = db.add_clip(status="held", streamer="X", heading="h", format="layout")
        db.log(cid, "created", "planned")
    assert moments.clips_today(db) == 0
