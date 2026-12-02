"""Phase 6: posting with fake YouTube / Meta (no network)."""

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from gtc import meta, publisher, review, youtube
from gtc.db import DB

UTC = timezone.utc


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(youtube, "connected", lambda: True)
    monkeypatch.setattr(meta, "connected", lambda: True)
    d = DB(":memory:")
    video = tmp_path / "final.mp4"
    video.write_bytes(b"\x00" * 1000)
    when = (datetime.now(UTC) - timedelta(minutes=30)).isoformat()
    d.add_clip(status="scheduled", streamer="Kai Cenat", heading="KAI LOST IT 💀",
               caption="Kai lost it 😭\n\n#GTA6 #KaiCenat", video_path=str(video),
               source_url="https://twitch.tv/videos/1?t=1h0m0s", scheduled_at=when)
    d.queue_posts(1, ["yt", "ig", "fb"])
    return d


def ok_uploaders(calls):
    def yt(video, title, desc, tags):
        calls.append(("yt", title, desc, tags))
        return {"id": "Y1", "url": "https://youtube.com/shorts/Y1", "privacy": "public"}

    def ig(video, caption):
        calls.append(("ig", caption))
        return {"id": "I1", "url": "https://instagram.com/reel/I1"}

    def fb(video, desc):
        calls.append(("fb", desc))
        return {"id": "F1", "url": "https://facebook.com/reel/F1"}
    return {"yt": yt, "ig": ig, "fb": fb}


def test_texts_per_platform(db):
    t = publisher.texts(db.get_clip(1))
    assert t["yt"]["title"] == "KAI LOST IT 💀 | Kai Cenat GTA 6 #Shorts #GTA6"
    assert "Credit: Kai Cenat" in t["yt"]["description"] and "twitch.tv" in t["yt"]["description"]
    assert t["yt"]["tags"][:2] == ["#GTA6", "#KaiCenat"]
    assert "Credit: Kai Cenat" in t["ig"]["caption"] and "twitch.tv" not in t["ig"]["caption"]


def test_staggered_posting_and_summary(db):
    calls = []
    now = datetime.now(UTC)
    # slot was 30 min ago: yt (0), ig (+7), fb (+15) are all due
    msgs = publisher.run_due(db, ok_uploaders(calls), at=now)
    assert [c[0] for c in calls] == ["fb", "ig", "yt"] or {c[0] for c in calls} == {"yt", "ig", "fb"}
    assert db.get_clip(1)["status"] == "posted"
    assert "youtube.com/shorts/Y1" in msgs[0] and "facebook.com/reel/F1" in msgs[0]


def test_only_due_platforms_post(db):
    calls = []
    slot = datetime.now(UTC)
    db.update_clip(1, scheduled_at=slot.isoformat())
    publisher.run_due(db, ok_uploaders(calls), at=slot + timedelta(minutes=8))
    assert sorted(c[0] for c in calls) == ["ig", "yt"]          # fb waits until +15 min
    assert db.get_clip(1)["status"] == "scheduled"


def test_failures_retry_then_give_up(db):
    calls = []
    up = ok_uploaders(calls)

    def bad_ig(video, caption):
        raise meta.MetaError("Meta error 9004: media download failed")
    up["ig"] = bad_ig
    t = datetime.now(UTC)
    for i in range(3):
        publisher.run_due(db, up, at=t + timedelta(hours=i + 1))
    ig = [p for p in db.posts_for(1) if p["platform"] == "ig"][0]
    assert ig["status"] == "failed" and ig["attempts"] == 3 and "9004" in ig["error"]
    assert db.get_clip(1)["status"] == "posted"                  # yt + fb still went out


def test_no_internet_never_gives_up(db):
    calls = []
    up = ok_uploaders(calls)

    def offline_yt(*a, **k):
        raise ConnectionError("HTTPSConnectionPool(host='oauth2.googleapis.com', port=443): "
                              "Max retries exceeded with url: /token (Caused by NameResolutionError)")
    up["yt"] = offline_yt
    t = datetime.now(UTC)
    for i in range(5):
        publisher.run_due(db, up, at=t + timedelta(hours=i + 1))
    yt = [p for p in db.posts_for(1) if p["platform"] == "yt"][0]
    assert yt["status"] == "retry" and yt["attempts"] == 0
    assert db.get_clip(1)["status"] == "scheduled"


def test_unconnected_platform_waits_and_warns_once(db, monkeypatch):
    monkeypatch.setattr(youtube, "connected", lambda: False)
    calls = []
    up = ok_uploaders(calls)
    del up["yt"]
    msgs = publisher.run_due(db, up)
    assert any("waiting for YouTube" in m for m in msgs)
    yt = [p for p in db.posts_for(1) if p["platform"] == "yt"][0]
    assert yt["status"] == "queued"                              # not failed
    assert not any("waiting" in m for m in publisher.run_due(db, up))   # no spam


def test_youtube_private_lock_is_reported(db):
    calls = []
    up = ok_uploaders(calls)
    up["yt"] = lambda *a: {"id": "Y2", "url": "https://youtube.com/shorts/Y2", "privacy": "private"}
    msgs = publisher.run_due(db, up)
    assert "PRIVATE" in msgs[0]


class FakeYT:
    def __init__(self, items):
        self.items = items

    def videos(self):
        return self

    def list(self, **kw):
        return self

    def execute(self):
        return {"items": self.items}


def test_monitor_records_claims(db):
    publisher.run_due(db, ok_uploaders([]))
    fake = FakeYT([{"id": "Y1", "status": {"uploadStatus": "rejected", "rejectionReason": "copyright"},
                    "contentDetails": {}}])
    msgs = publisher.monitor_youtube(db, service=fake)
    assert "rejected: copyright" in msgs[0]
    assert db.conn.execute("SELECT COUNT(*) FROM events WHERE kind='claim'").fetchone()[0] == 1
    assert publisher.monitor_youtube(db, service=fake) == []     # reported once


def test_claim_command_and_delete(db):
    publisher.run_due(db, ok_uploaders([]))
    out = review.handle_command(db, "/claim", ["1", "ig", "notice", "from", "team"])
    assert "Kai Cenat has 1 claim" in out
    deleted = []
    res = publisher.delete_everywhere(db, 1, {"yt": deleted.append, "fb": deleted.append})
    assert deleted == ["Y1", "F1"] or sorted(deleted) == ["F1", "Y1"]
    assert any("Instagram" in r and "can't delete" in r for r in res)


# ---------- Meta API flows over a fake HTTP server ---------------------

def fake_meta(handler_log):
    def handler(req: httpx.Request) -> httpx.Response:
        handler_log.append((req.method, req.url.path, req.url.host))
        p = req.url.path
        if p.endswith("/oauth/access_token"):
            return httpx.Response(200, json={"access_token": "LONG"})
        if p.endswith("/me/accounts"):
            return httpx.Response(200, json={"data": [{"id": "P1", "name": "GrandTheftClipper",
                "access_token": "PAGETOK", "instagram_business_account": {"id": "IG1", "username": "grandtheftclipper"}}]})
        if p.endswith("/IG1/media"):
            return httpx.Response(200, json={"id": "C1", "uri": "https://rupload.facebook.com/ig-api-upload/v23.0/C1"})
        if req.url.host == "rupload.facebook.com":
            assert req.headers["Authorization"] == "OAuth PAGETOK" and req.headers["offset"] == "0"
            return httpx.Response(200, json={"success": True})
        if p.endswith("/C1"):
            return httpx.Response(200, json={"status_code": "FINISHED"})
        if p.endswith("/IG1/media_publish"):
            return httpx.Response(200, json={"id": "M1"})
        if p.endswith("/M1"):
            return httpx.Response(200, json={"permalink": "https://instagram.com/reel/M1"})
        if p.endswith("/P1/video_reels"):
            body = req.content.decode()
            if "upload_phase=start" in body:
                return httpx.Response(200, json={"video_id": "V1",
                                                 "upload_url": "https://rupload.facebook.com/video-upload/v23.0/V1"})
            assert "video_state=PUBLISHED" in body
            return httpx.Response(200, json={"success": True})
        return httpx.Response(400, json={"error": {"code": 100, "message": f"unexpected {p}"}})
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_meta_login_and_posting(tmp_path, monkeypatch):
    monkeypatch.setattr(meta, "TOKENS", tmp_path / "meta.json")
    monkeypatch.setenv("META_APP_ID", "1")
    monkeypatch.setenv("META_APP_SECRET", "s")
    monkeypatch.setenv("META_USER_TOKEN", "SHORT")
    monkeypatch.setenv("META_PAGE_ID", "")
    log = []
    c = fake_meta(log)
    info = meta.login(client=c)
    assert info == {"page_id": "P1", "page_name": "GrandTheftClipper", "ig_user_id": "IG1",
                    "ig_username": "grandtheftclipper"}
    assert "PAGETOK" in (tmp_path / "meta.json").read_text()
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x" * 10)
    assert meta.post_instagram(video, "cap", client=c, wait=0)["url"] == "https://instagram.com/reel/M1"
    assert meta.post_facebook(video, "desc", client=c)["url"] == "https://www.facebook.com/reel/V1"
    assert any(h == "rupload.facebook.com" for _, _, h in log)


def test_meta_errors_are_readable(tmp_path, monkeypatch):
    monkeypatch.setattr(meta, "TOKENS", tmp_path / "meta.json")
    (tmp_path / "meta.json").write_text(json.dumps({"page_id": "P1", "page_token": "T", "ig_user_id": "IG1"}))
    c = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(400, json={"error": {"code": 190, "message": "token expired"}})))
    with pytest.raises(meta.MetaError, match="190: token expired"):
        meta.post_facebook(tmp_path, "x", client=c)


def test_expired_youtube_login_disconnects(tmp_path, monkeypatch):
    """Testing-mode Google logins die after 7 days: drop the token so posts wait for a re-login."""
    from google.auth.exceptions import RefreshError
    from google.oauth2.credentials import Credentials

    token = tmp_path / "youtube_token.json"
    token.write_text(json.dumps({"token": "x", "refresh_token": "r", "client_id": "c",
                                 "client_secret": "s", "expiry": "2020-01-01T00:00:00Z"}))
    monkeypatch.setattr(youtube, "TOKEN", token)

    def dead(self, request):
        raise RefreshError("invalid_grant: Token has been expired or revoked.")
    monkeypatch.setattr(Credentials, "refresh", dead)

    with pytest.raises(youtube.YouTubeError, match="login expired"):
        youtube._service()
    assert not token.exists()
    assert not youtube.connected()


class FakePlaylistsYT:
    """playlists().list/insert + playlistItems().insert, recorded."""
    def __init__(self, existing=None):
        self.lists = list(existing or [])
        self.made, self.added = [], []

    def playlists(self):
        yt = self

        class P:
            def list(self, **kw):
                return type("R", (), {"execute": lambda s: {"items": yt.lists}})()

            def list_next(self, req, resp):
                return None

            def insert(self, part, body):
                pid = f"PL{len(yt.made) + 1}"
                yt.made.append(body["snippet"]["title"])
                yt.lists.append({"id": pid, "snippet": {"title": body["snippet"]["title"]}})
                return type("R", (), {"execute": lambda s: {"id": pid}})()
        return P()

    def playlistItems(self):
        yt = self

        class I:
            def insert(self, part, body):
                s = body["snippet"]
                yt.added.append((s["playlistId"], s["resourceId"]["videoId"]))
                return type("R", (), {"execute": lambda s: {}})()
        return I()


def test_single_clip_goes_to_streamer_playlist(db):
    fake = FakePlaylistsYT(existing=[{"id": "PLkai", "snippet": {"title": "Kai Cenat GTA 6 Funniest Moments"}}])
    done = publisher.add_to_playlists(db, db.get_clip(1), "VID1", service=fake)
    assert done == ["Kai Cenat GTA 6 Funniest Moments"]
    assert fake.made == [] and fake.added == [("PLkai", "VID1")]
    publisher.add_to_playlists(db, db.get_clip(1), "VID2", service=fake)   # id remembered
    assert fake.added[-1] == ("PLkai", "VID2")


def test_compare_clip_goes_to_mission_and_each_streamer(db):
    db.update_clip(1, moment_json=json.dumps({"type": "compare", "mission": "mandy", "segments": [
        {"streamer": "IShowSpeed"}, {"streamer": "Kai Cenat"}, {"streamer": "IShowSpeed"}]}))
    fake = FakePlaylistsYT()
    done = publisher.add_to_playlists(db, db.get_clip(1), "VID9", service=fake)
    assert done == ["GTA 6 Mandy — Every Streamer's Reaction",
                    "IShowSpeed GTA 6 Funniest Moments", "Kai Cenat GTA 6 Funniest Moments"]
    assert len(fake.made) == 3 and [v for _, v in fake.added] == ["VID9"] * 3


def test_ig_picks_max_spaced_compare_first():
    def clip(i, ist_hhmm, kind="single", hook=5):
        h, m = map(int, ist_hhmm.split(":"))
        utc = datetime(2026, 12, 1, h, m, tzinfo=timezone(timedelta(hours=5, minutes=30))).astimezone(timezone.utc)
        return {"id": i, "scheduled_at": utc.isoformat(),
                "moment_json": json.dumps({"type": kind, "hook_score": hook})}
    clips = [clip(1, "01:30", hook=9), clip(2, "04:30", "compare"), clip(3, "06:30", hook=8),
             clip(4, "13:00", "compare"), clip(5, "19:30", hook=2), clip(6, "23:30", hook=7)]
    picks = publisher.ig_picks(clips, max_per_day=3, min_gap_h=4)
    # both comparisons first (04:30, 13:00), then the best hook ≥4 h from them: 23:30 (01:30 is 3 h off)
    assert picks == {2, 4, 6}
    assert publisher.ig_picks(clips, max_per_day=1, min_gap_h=4) == {2}
