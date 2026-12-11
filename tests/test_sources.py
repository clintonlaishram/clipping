"""Source finder with fake yt-dlp responses (no network)."""

import json

import pytest

from gtc import review as rv
from gtc import sources as src
from gtc.db import DB

WATCH = [
    {"name": "Speedy", "lang": "en", "permission": "unknown", "youtube": "@speedy"},
    {"name": "Kai", "lang": "en", "permission": "campaign", "twitch": "kai"},
    {"name": "Blocky", "lang": "en", "permission": "blocked", "twitch": "blocky"},
]


class Fake:
    def __init__(self):
        self.lists, self.infos, self.calls = {}, {}, []

    def flat_list(self, url, limit):
        self.calls.append(url)
        for k, v in self.lists.items():
            if k in url:
                return v[:limit]
        return []

    def info(self, url, timeout=120):
        self.calls.append(url)
        for k, v in self.infos.items():
            if url.endswith(k):
                if isinstance(v, Exception):
                    raise v
                return v
        raise src.ytdlp.YtdlpError("not live")


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setattr(src, "watchlist", lambda: WATCH)
    db = DB(":memory:")
    f = Fake()
    f.lists = {
        "@speedy/streams": [
            {"id": "yt1", "title": "🔴 PLAYING GTA 6 RIGHT NOW", "duration": 7200, "live_status": "was_live"},
            {"id": "yt2", "title": "Minecraft hardcore", "duration": 3600, "live_status": "was_live"},
            {"id": "yt3", "title": "GTA VI live!!", "live_status": "is_live"},
        ],
        "kai/videos": [{"id": "v100", "title": "LOSING MY MIND"}, {"id": "v99", "title": "just chatting"}],
        "kai/clips": [{"id": "c1", "url": "https://twitch.tv/kai/clip/c1"},
                      {"id": "c2", "url": "https://twitch.tv/kai/clip/c2"},
                      {"id": "c3", "url": "https://twitch.tv/kai/clip/c3"}],
    }
    f.infos = {
        "videos/100": {"title": "LOSING MY MIND", "duration": 20000, "chapters": [
            {"title": "Just Chatting", "start_time": 0, "end_time": 3000},
            {"title": "Grand Theft Auto VI", "start_time": 3000, "end_time": 15000},
            {"title": "UNO", "start_time": 15000, "end_time": 20000}]},
        "videos/99": {"title": "just chatting", "duration": 5000,
                      "chapters": [{"title": "Just Chatting", "start_time": 0, "end_time": 5000}]},
        "clip/c1": {"title": "KAI GOT MOTION", "categories": ["Grand Theft Auto VI"], "view_count": 14000,
                    "duration": 30, "webpage_url": "https://twitch.tv/kai/clip/c1"},
        "clip/c2": {"title": "lol", "categories": ["Just Chatting"], "view_count": 90000, "duration": 20},
        "clip/c3": {"title": "tiny", "categories": ["Grand Theft Auto VI"], "view_count": 10, "duration": 20},
    }
    return db, f


def rows(db):
    return {r["item_id"]: r for r in db.conn.execute("SELECT * FROM sources")}


def test_scan_finds_only_gta(env):
    db, f = env
    res = src.scan(db, f.flat_list, f.info)
    r = rows(db)
    assert "yt2" not in r                                    # Minecraft ignored
    assert r["yt1"]["status"] == "new" and r["yt1"]["kind"] == "vod"
    assert r["yt3"]["status"] == "live"
    assert json.loads(r["v100"]["segments_json"]) == [[3000.0, 15000.0]]   # only the GTA chapter
    assert r["v99"]["status"] == "skipped"
    assert r["clip:c1"]["status"] == "new"
    assert r["clip:c2"]["skip_reason"] == "not GTA VI"
    assert r["clip:c3"]["skip_reason"] == "too few views"
    assert not any("blocky" in c for c in f.calls)           # blocked streamer never fetched
    assert {x["item_id"] for x in res.new} == {"yt1", "yt3", "v100", "clip:c1"}


def test_rescan_is_deduplicated(env):
    db, f = env
    src.scan(db, f.flat_list, f.info)
    f.calls.clear()
    res = src.scan(db, f.flat_list, f.info)
    assert res.new == []
    assert not any("clip/" in c for c in f.calls)            # known clips not re-fetched


def test_live_stream_becomes_new_when_it_ends(env):
    db, f = env
    src.scan(db, f.flat_list, f.info)
    f.lists["@speedy/streams"][2] = {"id": "yt3", "title": "GTA VI live!!", "duration": 9000,
                                    "live_status": "was_live"}
    res = src.scan(db, f.flat_list, f.info)
    r = rows(db)["yt3"]
    assert r["status"] == "new" and r["kind"] == "vod" and r["duration"] == 9000
    assert len(res.ended) == 1


def test_priority_campaign_first_and_telegram_overrides(env):
    db, f = env
    src.scan(db, f.flat_list, f.info)
    top = src.pending(db, 10)
    assert top[0]["streamer"] == "Kai"                       # campaign beats unknown
    assert top[-1]["status"] == "live"                       # live streams wait at the end
    out = rv.handle_command(db, "/block", ["kai"])
    assert "blocked" in out
    assert all(r["streamer"] != "Kai" for r in src.pending(db, 10))
    out = rv.handle_command(db, "/campaign", ["Speedy"])
    assert src.pending(db, 1)[0]["streamer"] == "Speedy"
    with pytest.raises(rv.ReviewError):
        rv.handle_command(db, "/allow", ["nobody"])


def test_errors_do_not_stop_the_scan(env):
    db, f = env
    f.infos["clip/c1"] = src.ytdlp.YtdlpError("HTTP 500")
    res = src.scan(db, f.flat_list, f.info)
    assert any("HTTP 500" in e for e in res.errors)
    assert "yt1" in rows(db)                                 # other sources still recorded


def test_sources_command_and_summary(env):
    db, f = env
    res = src.scan(db, f.flat_list, f.info)
    text = src.summary_text(res, db)
    assert "4 new GTA VI sources" in text
    assert "Kai" in rv.handle_command(db, "/sources", [])
    assert "Blocky" in rv.handle_command(db, "/watchlist", [])


def test_is_gta_only_matches_gta_vi():
    yes = ["🔴PLAYING GTA 6 RIGHT NOW", "CARRYMINATI PLAYS GTA VI", "BEM VINDO A LEONIDA!", "Grand Theft Auto VI"]
    no = ["GTA V MARATHON STREAM", "WE BOUGHT A HOUSE | GTA 5 GAMEPLAY #172", "Grand Theft Auto V",
          "GTA 5 RP NOW", "GTA ONLINE heist", "Minecraft"]
    assert all(src.is_gta(t) for t in yes)
    assert not any(src.is_gta(t) for t in no)


def test_is_gta_skips_the_old_games():
    assert not src.is_gta("🎮PLAYING EVERY GTA UNTIL I BEAT IT: Grand Theft Auto: Vice City")
    assert not src.is_gta("GTA Vice City Definitive Edition")
    assert not src.is_gta("Grand Theft Auto: San Andreas part 3")
    assert src.is_gta("Welcome to Vice City! GTA 6 LIVE")
    assert src.is_gta("Welcome to Vice City!")


def test_search_finds_full_gameplay_from_any_channel(env, monkeypatch):
    import copy
    db, f = env
    cfg = copy.deepcopy(src.settings())                  # the search itself, whatever the live config says
    cfg["sources"]["search"]["queries"] = ["GTA 6 full gameplay"]
    monkeypatch.setattr(src, "settings", lambda: cfg)
    f.lists["results?search_query="] = [
        {"id": "s1", "title": "GTA 6 Walkthrough Part 3 - HEIST", "duration": 3600, "view_count": 900000,
         "channel": "SomeLetsPlayer"},
        {"id": "s2", "title": "GTA 6 Full Game Walkthrough No Commentary", "duration": 90000,
         "view_count": 2000000, "channel": "Quiet"},
        {"id": "s3", "title": "GTA 6 in 60 seconds", "duration": 60, "view_count": 5000000, "channel": "Edits"},
        {"id": "s4", "title": "GTA 6 gameplay", "duration": 4000, "view_count": 100, "channel": "Tiny"},
        {"id": "s5", "title": "GTA 6 LIVE", "live_status": "is_live", "view_count": 9e6, "channel": "Live"},
        {"id": "s6", "title": "GTA 5 RP funny", "duration": 4000, "view_count": 9e6, "channel": "Old"},
    ]
    res = src.scan(db, f.flat_list, f.info)
    r = rows(db)
    assert "s1" in r and r["s1"]["status"] == "new" and r["s1"]["streamer"] == "SomeLetsPlayer"
    assert not {"s2", "s3", "s4", "s5", "s6"} & set(r)
    assert any(x["item_id"] == "s1" for x in res.new)
    src.scan(db, f.flat_list, f.info)              # no duplicates on rescan
    assert db.conn.execute("SELECT COUNT(*) FROM sources WHERE item_id='s1'").fetchone()[0] == 1
