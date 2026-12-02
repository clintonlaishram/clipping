"""View tracker: snapshots at 1/6/24/72 h and the fair /views report."""

from datetime import datetime, timedelta, timezone

from gtc import views
from gtc.db import DB

UTC = timezone.utc
NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


class FakeYT:
    def __init__(self, items):
        self.items = items

    def videos(self):
        yt = self

        class V:
            def list(self, part, id):
                want = id.split(",")
                return type("R", (), {"execute": lambda s: {"items": [i for i in yt.items if i["id"] in want]}})()
        return V()


def item(vid, pub, views_, privacy="public"):
    return {"id": vid, "status": {"privacyStatus": privacy},
            "snippet": {"publishedAt": pub.isoformat().replace("+00:00", "Z")},
            "statistics": {"viewCount": str(views_), "likeCount": "1", "commentCount": "0"}}


def make(db, streamer, slot_utc, vid):
    cid = db.add_clip(status="posted", streamer=streamer, heading="H", caption="c",
                      scheduled_at=slot_utc.isoformat())
    db.queue_posts(cid, ["yt"])
    db.conn.execute("UPDATE posts SET status='posted', remote_id=?, posted_at=? WHERE clip_id=?",
                    (vid, slot_utc.isoformat(), cid))
    db.conn.commit()
    return cid


def test_snapshots_are_taken_once_per_checkpoint_and_skip_private():
    db = DB(":memory:")
    t1 = NOW - timedelta(hours=7)               # 7 h old → 1 h and 6 h due
    make(db, "Kai Cenat", t1, "A")
    make(db, "CaseOh", NOW + timedelta(hours=5), "B")   # still scheduled (private)
    fake = FakeYT([item("A", t1, 40), item("B", NOW, 0, "private")])
    assert views.snapshot(db, service=fake, now=NOW) == 2
    assert views.snapshot(db, service=fake, now=NOW) == 0          # not again
    hours = [r[0] for r in db.conn.execute("SELECT hours FROM yt_views ORDER BY hours")]
    assert hours == [1, 6]


def test_report_compares_at_same_age_and_drops_late_snapshots():
    db = DB(":memory:")
    a = NOW - timedelta(hours=25)       # 23:30 IST slot = 18:00 UTC
    make(db, "Kai Cenat", a.replace(hour=18, minute=0), "A")
    make(db, "CarryMinati", a.replace(hour=7, minute=30), "B")    # 13:00 IST
    fake = FakeYT([item("A", NOW - timedelta(hours=25), 60), item("B", NOW - timedelta(hours=25), 6)])
    views.snapshot(db, service=fake, now=NOW)
    rows = {r["streamer"]: r for r in views.table(db, 24)}
    assert rows["Kai Cenat"]["slot"] == "23:30" and rows["Kai Cenat"]["views"] == 60
    assert views.table(db, 1) == []        # 1 h snapshot taken at 25 h is too late to count
    text = views.report(db)
    assert "24 h after going public — 2 Shorts" in text and "23:30: 60 views" in text
