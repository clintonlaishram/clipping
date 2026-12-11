"""Fully original carousels: Claude's slides (faked here), our drawing, one a day in the meta-pack."""

import json
from datetime import date, datetime, timezone

from PIL import Image

from gtc import carousel, publisher
from gtc.db import DB

DATA = {"topic": "Leonida regions", "cover": "5 things you missed in Leonida",
        "slides": [{"headline": f"Fact {i}", "body": "Short line about the map 💀"} for i in range(4)],
        "caption": "Which one did you know?\n#gta6", "sources": ["https://www.rockstargames.com/VI"]}


def fake_ask(calls):
    def ask(system, user, schema, label="", web=False):
        calls.append({"system": system, "user": user, "web": web})
        return json.loads(json.dumps(DATA))
    return ask


def test_write_uses_web_search_and_avoids_repeats():
    db, calls = DB(":memory:"), []
    carousel.write(db, ask=fake_ask(calls), today=date(2026, 12, 2))
    carousel.write(db, ask=fake_ask(calls), today=date(2026, 12, 3))
    assert all(c["web"] for c in calls)
    assert "2026-12-02" in calls[0]["system"]
    assert "Leonida regions" in calls[1]["user"]                 # the done topic is passed back
    assert calls[0]["user"].split("\n")[0] != calls[1]["user"].split("\n")[0]   # angle rotates


def test_render_slides_caption_and_sources(tmp_path):
    paths = carousel.render(DATA, tmp_path / "c", seed=7)
    assert [p.name for p in paths] == ["01.jpg", "02.jpg", "03.jpg", "04.jpg", "05.jpg", "06.jpg"]
    assert all(Image.open(p).size == (1080, 1350) for p in paths)
    assert "rockstargames" in (tmp_path / "c" / "sources.txt").read_text()


def test_for_day_is_made_once(tmp_path, monkeypatch):
    import gtc
    monkeypatch.setattr(gtc, "DATA", tmp_path)
    db, calls = DB(":memory:"), []
    a = carousel.for_day(db, date(2026, 12, 3), ask=fake_ask(calls))
    b = carousel.for_day(db, date(2026, 12, 3), ask=fake_ask(calls))
    assert a == b and len(calls) == 1
    def boom(*a, **k):
        raise RuntimeError("limit")
    assert carousel.for_day(db, date(2026, 12, 4), ask=boom) is None   # never blocks the meta-pack


EARLIER = datetime(2026, 12, 2, tzinfo=timezone.utc)   # plan made the day before (fixed dates stay future)


def test_carousel_time_is_evening_and_away_from_posts(monkeypatch):
    base = publisher.cfg()
    monkeypatch.setattr(publisher, "cfg", lambda: {k: v for k, v in base.items()
                                                   if k not in ("photo_time", "carousel_time")})
    def clip(i, iso):
        return {"id": i, "scheduled_at": iso, "moment_json": json.dumps({"hook_score": 5, "breakdown": "x"})}
    reel, other = clip(1, "2026-12-03T07:30:00+00:00"), clip(2, "2026-12-03T13:30:00+00:00")  # 13:00 / 19:00 IST
    at = publisher.carousel_times([reel, other], ig={1}, now=EARLIER)[date(2026, 12, 3)]
    assert at.hour == 19                                   # evening, 6 h from the reel and the 09:00 photo
    # a full day (reels 13:00 + 19:00, photo 09:00): no 4 h gap left, so 2 h apart instead
    at = publisher.carousel_times([reel, other], ig={1, 2}, now=EARLIER)[date(2026, 12, 3)]
    assert at.hour == 21


def test_carousel_every_other_day_with_fashion_taking_turns(monkeypatch):
    from datetime import date
    from gtc import carousel
    monkeypatch.setattr(carousel, "cfg", lambda: {"every_days": 2, "fashion_every": 2})
    days = [date(2026, 12, d) for d in range(3, 13)]
    on = [d for d in days if carousel.is_carousel_day(d)]
    assert len(on) == 5 and all((b - a).days == 2 for a, b in zip(on, on[1:]))
    kinds = [carousel.is_fashion_carousel(d) for d in on]
    assert all(a != b for a, b in zip(kinds, kinds[1:]))
