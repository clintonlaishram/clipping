"""Phase 5: quality & safety gate (fake Claude, real ffmpeg)."""

import json

import pytest

from gtc import qa, review, sources
from gtc.db import DB
from gtc.render import make_test_source, render_branded

CLEAN = {"nudity": False, "gore": False, "minors": False, "hate": False, "personal_info": False,
         "bystander_mocking": False, "official_footage": False, "music": False,
         "misleading_heading": False, "heading_visible": True, "captions_ok": True,
         "layout_ok": True, "note": ""}


def fake(**over):
    seen = {}

    def ask(system, user, schema, label="", images=None):
        seen["images"], seen["user"] = images, user
        return CLEAN | over
    ask.seen = seen
    return ask


@pytest.fixture
def env(tmp_path, monkeypatch):
    import gtc.render as r
    monkeypatch.setattr(r, "DATA", tmp_path)
    monkeypatch.setattr(sources, "watchlist", lambda: [
        {"name": "Kai", "permission": "campaign"}, {"name": "Rando", "permission": "unknown"}])
    db = DB(":memory:")
    src = make_test_source(tmp_path / "s.mp4", 14)
    video = render_branded(src, tmp_path / "final.mp4", heading="Test", case_no=1)
    return db, video


def add(db, streamer="Kai", **kw):
    return db.add_clip(status="rerender", streamer=streamer, heading="KAI LOST IT 💀",
                       caption="Kai lost it 😭 #GTA6 #KaiCenat", **kw)


def test_clean_clip_passes_with_metrics(env):
    db, video = env
    cid = add(db)
    ask = fake()
    res = qa.check(db, cid, video, ask=ask)
    assert res["verdict"] == "pass"
    clip = db.get_clip(cid)
    checks = json.loads(clip["checks_json"])
    assert clip["risk_level"] == "low" and clip["checked"] == 1
    assert checks["metrics"]["size"] == "1080x1920"
    assert -18 <= checks["metrics"]["lufs"] <= -9
    assert ask.seen["images"] and ask.seen["images"][0].exists()     # contact sheet sent
    assert "KAI LOST IT" in ask.seen["user"]


@pytest.mark.parametrize("flag", ["nudity", "gore", "minors", "hate", "personal_info"])
def test_hard_content_is_flagged_and_needs_confirm(env, flag):
    """You decide: hard flags still reach review, but approving needs 'confirm'."""
    db, video = env
    cid = add(db)
    res = qa.check(db, cid, video, ask=fake(**{flag: True}))
    assert res["verdict"] == "drop"
    db.update_clip(cid, status="dropped")
    review.handle_command(db, "/force", [str(cid)])
    assert db.get_clip(cid)["status"] == "ready"
    with pytest.raises(review.ReviewError, match="confirm"):
        review.handle_command(db, "/approve", [str(cid)])
    assert "approved" in review.handle_command(db, "/approve", [str(cid), "confirm"])


def test_risk_points_add_up_to_high(env):
    db, video = env
    cid = add(db, streamer="Rando")                        # unknown permission: +1
    res = qa.check(db, cid, video, ask=fake(music=True))   # music: +2 → 3 = HIGH
    assert res["verdict"] == "drop" and "risk HIGH" in res["reasons"][0]
    db.update_clip(cid, status="dropped")
    assert "sent for review" in review.handle_command(db, "/force", [str(cid)])
    assert db.get_clip(cid)["status"] == "ready"


def test_medium_risk_still_reaches_review(env):
    db, video = env
    cid = add(db, streamer="Rando")
    assert qa.check(db, cid, video, ask=fake())["verdict"] == "pass"
    assert db.get_clip(cid)["risk_level"] == "medium"


def test_past_claims_raise_risk(env):
    db, video = env
    db.log(None, "claim", "Kai: Content ID claim on Case #2")
    cid = add(db)
    pts, reasons = qa.risk(db, db.get_clip(cid), CLEAN)
    assert pts == 2 and "past claim" in reasons[0]


def test_slurs_drop_the_clip(env):
    db, video = env
    caps = {"chunks": [], "bleeps": [{"s": i, "e": i + .3, "sev": "slur"} for i in range(3)]}
    cid = add(db, captions_json=json.dumps(caps))
    assert qa.check(db, cid, video, ask=fake())["verdict"] == "drop"


def test_visual_problem_gets_one_fix_then_passes_with_warning(env):
    db, video = env
    cid = add(db)
    assert qa.check(db, cid, video, ask=fake(heading_visible=False))["verdict"] == "fix"
    db.update_clip(cid, fix_attempts=1)
    res = qa.check(db, cid, video, ask=fake(heading_visible=False))
    assert res["verdict"] == "pass" and "title not visible" in res["reasons"]
    assert not json.loads(db.get_clip(cid)["checks_json"])["quality"]["ok"]


def test_rerender_after_edit_skips_ai_review(env):
    db, video = env
    cid = add(db)
    qa.check(db, cid, video, ask=fake())
    res = qa.check(db, cid, video, ask=lambda *a, **k: pytest.fail("AI called again"), full=False)
    assert res["verdict"] == "pass"


def test_metadata_limits(env):
    db, video = env
    cid = add(db)
    db.update_clip(cid, caption=" ".join(f"#tag{i}" for i in range(20)))
    issues, _ = qa.technical(video, db.get_clip(cid))
    assert any("hashtags" in i for i in issues)


def test_dropped_command_lists_reasons(env):
    db, video = env
    cid = add(db)
    db.update_clip(cid, status="dropped", reject_reason="auto: nudity / sexual content")
    assert "nudity" in review.handle_command(db, "/dropped", [])


def test_missing_captions_trigger_a_caption_fix(env):
    db, video = env
    words = [{"w": f"w{i}", "s": i * 0.5, "e": i * 0.5 + 0.4} for i in range(10)]
    cid = add(db, transcript_json=json.dumps(words), captions_json=json.dumps({"chunks": [], "bleeps": []}))
    ask = fake()
    res = qa.check(db, cid, video, ask=ask)
    assert res["verdict"] == "fix" and "speech but no captions" in res["reasons"]
    assert "Per frame:" in ask.seen["user"]          # Claude gets speech/silence context
