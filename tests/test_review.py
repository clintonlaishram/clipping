import json
from datetime import datetime

import pytest

from gtc import review as rv
from gtc.db import DB

NOW = datetime(2026, 11, 26, 14, 0, tzinfo=rv.tz())  # Thu 14:00 IST


@pytest.fixture(autouse=True)
def no_start_date(monkeypatch):
    """These tests run on fixed dates; schedule.start_date (the real one) is tested on its own."""
    monkeypatch.setitem(rv.settings()["schedule"], "start_date", None)


@pytest.fixture
def db():
    d = DB(":memory:")
    d.add_clip(status="in_review", streamer="IShowSpeed", heading="Speed LOST IT",
               caption="cap", spice=5, bleeps_json=[[3.0, 3.5]])
    return d


def run(db, text):
    cmd, *args = text.split()
    return rv.handle_command(db, cmd, args, now=NOW)


def test_approve_all_goes_to_next_slot(db):
    out = run(db, "/approve 1")
    clip = db.get_clip(1)
    assert clip["status"] == "scheduled"
    no_ig = [p for p in rv.settings()["platforms"] if p != "ig"]        # a streamer clip: never Instagram
    assert clip["platforms"] == ",".join(no_ig)
    assert datetime.fromisoformat(clip["scheduled_at"]).strftime("%H:%M") == [t for t in rv.slots_for("global") if t > "14:00"][0]
    assert {p["platform"] for p in db.posts_for(1)} == set(no_ig)
    assert "approved" in out


def test_slots_do_not_collide(db):
    db.add_clip(status="in_review", heading="second")
    run(db, "/approve 1")
    run(db, "/approve 2")
    times = [db.get_clip(i)["scheduled_at"] for i in (1, 2)]
    assert len(set(times)) == 2
    g = rv.slots_for("global")
    assert {t[11:16] for t in times} == set(([t for t in g if t > "14:00"] + g)[:2])


def test_indian_creators_post_in_indian_prime_time(db):
    db.add_clip(status="in_review", streamer="CarryMinati", heading="carry", lang="hi")
    run(db, "/approve 2")
    assert db.get_clip(2)["scheduled_at"][11:16] == [t for t in rv.slots_for("india") if t > "14:00"][0]
    assert rv.audience_of(db.get_clip(1)) == "global"


def test_approve_selected_platforms_and_now(db):
    run(db, "/approve #1 youtube insta now")
    clip = db.get_clip(1)
    assert clip["platforms"] == "yt"                     # asked yt + ig: a streamer clip never goes to Instagram
    assert clip["scheduled_at"] == NOW.isoformat()


def test_reject_clears_queue(db):
    run(db, "/approve 1")
    out = run(db, "/reject 1 too boring")
    assert db.get_clip(1)["status"] == "rejected"
    assert db.get_clip(1)["reject_reason"] == "too boring"
    assert db.posts_for(1) == []
    assert "too boring" in out


def test_title_triggers_rerender(db):
    run(db, "/title 1 Speed got WRECKED 💀")
    clip = db.get_clip(1)
    assert clip["heading"] == "Speed got WRECKED 💀"
    assert clip["status"] == "rerender"
    with pytest.raises(rv.ReviewError):
        run(db, "/approve 1")  # can't approve until new render arrives


def test_bleep_and_unbleep(db):
    run(db, "/bleep 1 0:12.5")
    assert json.loads(db.get_clip(1)["bleeps_json"]) == [[3.0, 3.5], [12.5, 13.0]]
    run(db, "/unbleep 1 3.2")
    assert json.loads(db.get_clip(1)["bleeps_json"]) == [[12.5, 13.0]]
    with pytest.raises(rv.ReviewError):
        run(db, "/unbleep 1 40")


def test_schedule_past_time_rolls_to_tomorrow(db):
    run(db, "/schedule 1 09:15")
    when = datetime.fromisoformat(db.get_clip(1)["scheduled_at"])
    assert (when.day, when.hour, when.minute) == (27, 9, 15)


def test_pause_resume_and_settings(db):
    run(db, "/pause")
    assert rv.is_paused(db)
    assert "PAUSED" in run(db, "/queue")
    run(db, "/resume")
    assert not rv.is_paused(db)
    run(db, "/spicy")
    assert db.get("mode") == "spicy"
    run(db, "/bleepstyle mute")
    assert db.get("bleep_style") == "mute"
    run(db, "/addword BKL")
    assert db.words() == ["bkl"]


@pytest.mark.parametrize("text", ["/approve", "/approve abc", "/approve 99",
                                  "/approve 1 tiktok", "/schedule 1 later", "/nope"])
def test_bad_input_gives_friendly_error(db, text):
    with pytest.raises(rv.ReviewError):
        run(db, text)


def test_posted_clip_is_locked(db):
    db.update_clip(1, status="posted")
    with pytest.raises(rv.ReviewError):
        run(db, "/title 1 x")


def test_review_caption_escapes_html(db):
    db.update_clip(1, heading="<b>bad</b> & co")
    cap = rv.review_caption(db.get_clip(1))
    assert "&lt;b&gt;bad&lt;/b&gt; &amp; co" in cap
    assert len(cap) <= 1024


def test_gate_flagged_clip_needs_confirm(db):
    cid = db.add_clip(status="in_review", streamer="X", heading="H",
                      checks_json={"gate_drop": ["nudity / sexual content"]})
    with pytest.raises(rv.ReviewError, match="confirm"):
        rv.handle_command(db, "approve", [str(cid)], now=NOW)
    assert "approved" in rv.handle_command(db, "approve", [str(cid), "confirm"], now=NOW)
    assert "SAFETY GATE" in rv.review_caption(db.get_clip(cid))


def test_review_caption_stays_valid_html_when_long(db):
    import re
    cid = db.add_clip(status="ready", streamer="A vs B vs C", heading="H" * 80, caption="cap & more " * 120,
                      checks_json={"gate_drop": ["risk HIGH (3 pts): " + "x" * 200],
                                   "content": {"ok": True, "note": "n" * 150}})
    text = rv.review_caption(db.get_clip(cid))
    assert len(text) <= 1024
    for tag in ("b", "i"):
        assert len(re.findall(f"<{tag}>", text)) == len(re.findall(f"</{tag}>", text))


def test_approve_keeps_a_planned_slot():
    """New-layout videos from CONTENT_PLAN.md arrive with their planned time; approving keeps it."""
    from datetime import datetime, timedelta
    from gtc import review
    from gtc.db import DB
    db = DB(":memory:")
    planned = (datetime.now(review.tz()) + timedelta(days=2)).replace(hour=7, minute=30, second=0, microsecond=0)
    cid = db.add_clip(status="in_review", streamer="Munoa", heading="the calmest place in GTA 6",
                      risk_level="low", scheduled_at=planned.isoformat(), video_path="x.mp4")
    assert "Planned:" in review.review_caption(db.get_clip(cid))
    review.approve(db, cid, ["yt"])
    assert db.get_clip(cid)["scheduled_at"] == planned.isoformat()
    past = db.add_clip(status="in_review", streamer="X", heading="h", risk_level="low",
                       scheduled_at="2000-01-01T07:30:00+05:30", video_path="x.mp4")
    review.approve(db, past, ["yt"])
    assert db.get_clip(past)["scheduled_at"] != "2000-01-01T07:30:00+05:30"     # a past plan → next free slot


def test_streamer_clips_never_go_to_instagram():
    from gtc import review
    from gtc.db import DB
    db = DB(":memory:")
    stream = db.add_clip(status="in_review", streamer="CaseOh", heading="h", risk_level="low", video_path="x.mp4", format="single")
    review.approve(db, stream, ["yt", "fb", "ig"])
    assert db.get_clip(stream)["platforms"] == "yt,fb"
    new = db.add_clip(status="in_review", streamer="Munoa", heading="h", risk_level="low", video_path="x.mp4", format="layout")
    review.approve(db, new, ["yt", "fb", "ig"])
    assert db.get_clip(new)["platforms"] == "yt,fb,ig"


def test_streamer_clips_wait_for_the_start_date(db, monkeypatch):
    """schedule.start_date: approved streamer clips don't take slots before it (user, 10 Dec: from 13 Dec)."""
    monkeypatch.setitem(rv.settings()["schedule"], "start_date", "2026-11-29")
    run(db, "/approve 1")
    when = datetime.fromisoformat(db.get_clip(1)["scheduled_at"])
    assert when.date().isoformat() == "2026-11-29"
    assert when.strftime("%H:%M") == rv.slots_for("global")[0]               # its preferred slot that day


def test_silent_layouts_are_manual_uploads(db, monkeypatch):
    """posting.manual_layouts (user, 10 Dec): List / Clean videos are uploaded by hand in the browser
    with music picked in the app, so approving one schedules it but queues nothing for the bot."""
    monkeypatch.setitem(rv.settings()["posting"], "manual_layouts", ["listicle", "clean"])
    db.add_clip(status="in_review", heading="part 1", format="layout",
                layout_json=json.dumps({"type": "listicle"}), scheduled_at="2026-11-27T17:30:00+05:30")
    db.add_clip(status="in_review", heading="story", format="layout",
                layout_json=json.dumps({"type": "story"}), scheduled_at="2026-11-27T13:00:00+05:30")
    out = run(db, "/approve 2")
    assert db.get_clip(2)["status"] == "scheduled" and db.posts_for(2) == []
    assert "manual upload" in out
    run(db, "/approve 3")
    assert {p["platform"] for p in db.posts_for(3)} == {"yt", "fb", "ig"}
