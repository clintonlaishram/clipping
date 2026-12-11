"""The dashboard Planner: plan parsing, slot ↔ case matching, approve / reject, and video seeking."""

import json
import subprocess
import threading
import urllib.request
from datetime import datetime, timedelta

import pytest

from gtc import planner_web as pw

PLAN = """# x
## Day by day

### Sun 13 Dec

| Time | Layout | Title / hook | Source | Notes | Created | Approved |
|---|---|---|---|---|---|---|
| 03:30 | 9 Streamer | 🔎 new clip from the finder | | YT · FB | [ ] | [ ] |
| 07:30 · 08:00 | 2 Aesthetic | A hidden cave in GTA 6 👀 | #114 | **case #ID** · the cave | [x] | [ ] |

## Layout 7 series tracker
"""


@pytest.fixture
def env(tmp_path, monkeypatch):
    from gtc.db import DB
    db = DB(str(tmp_path / "t.sqlite3"))
    vid = tmp_path / "final.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=10:d=6",
                    "-pix_fmt", "yuv420p", str(vid)], check=True)
    when = datetime(2026, 12, 13, 7, 30).astimezone().replace(year=2026).isoformat()
    from gtc.review import tz
    when = datetime(2026, 12, 13, 7, 30, tzinfo=tz()).isoformat()
    cid = db.add_clip(status="in_review", streamer="Munoa", heading="A hidden cave in GTA 6 👀", risk_level="low",
                      scheduled_at=when, video_path=str(vid), platforms="yt", layout_json=json.dumps({"type": "aesthetic"}))
    plan = tmp_path / "CONTENT_PLAN.md"
    plan.write_text(PLAN.replace("#ID", f"#{cid}"))
    monkeypatch.setattr(pw, "PLAN", plan)
    monkeypatch.setattr(pw, "DB", lambda: db)
    return db, cid, plan, vid


def test_parse_and_match(env):
    db, cid, plan, vid = env
    days = pw.parse_plan()
    assert days[0]["date"] == "2026-12-13" and [s["time"] for s in days[0]["slots"]] == ["03:30", "07:30"]
    data = pw.planner(db)
    s = data["days"][0]["slots"][1]
    assert s["case"]["id"] == cid and s["case"]["has_video"] and data["stats"]["review"] == 1
    assert data["days"][0]["slots"][0]["case"] is None


def test_approve_keeps_slot_and_ticks_plan(env, monkeypatch):
    from datetime import date
    db, cid, plan, vid = env
    import gtc.review as review
    monkeypatch.setattr(review, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: datetime(2026, 12, 10, tzinfo=tz)),
                                                          "fromisoformat": staticmethod(datetime.fromisoformat)}))
    pw.approve(cid, db)
    c = db.get_clip(cid)
    assert c["status"] == "scheduled" and c["scheduled_at"].startswith("2026-12-13T07:30")
    assert f"case #{cid}** · the cave | [x] | [x] |" in plan.read_text()
    pw.reject(cid, "test", db)
    assert db.get_clip(cid)["status"] == "rejected" and "| [x] | [ ] |" in plan.read_text()


def test_video_range_requests(env):
    from http.server import ThreadingHTTPServer
    from gtc.dashboard import _Handler
    db, cid, plan, vid = env
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        req = urllib.request.Request(f"{base}/media/{cid}/video.mp4", headers={"Range": "bytes=0-99"})
        with urllib.request.urlopen(req) as r:
            assert r.status == 206 and len(r.read()) == 100 and r.headers["Content-Range"].endswith(f"/{vid.stat().st_size}")
        with urllib.request.urlopen(f"{base}/planner") as r:
            assert b"Planner" in r.read()
        with urllib.request.urlopen(f"{base}/api/planner") as r:
            assert json.loads(r.read())["days"][0]["slots"][1]["case"]["id"] == cid
        with urllib.request.urlopen(f"{base}/media/{cid}/thumb.jpg") as r:
            assert r.headers["Content-Type"] == "image/jpeg" and len(r.read()) > 500
    finally:
        srv.shutdown()
