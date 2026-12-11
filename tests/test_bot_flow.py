"""End-to-end bot flow with a fake Telegram: render → send for review → button approve."""

import asyncio
from types import SimpleNamespace

import pytest

from gtc import bot, config
from gtc.db import DB
from gtc.render import make_test_source, probe

CHAT, USER = -100123, 42


class FakeBot:
    def __init__(self):
        self.videos, self.messages = [], []

    async def send_video(self, chat_id, video, caption, **kw):
        self.videos.append((chat_id, caption, kw["reply_markup"]))
        return SimpleNamespace(message_id=len(self.videos))

    async def send_message(self, chat_id, text, **kw):
        self.messages.append(text)


class FakeQuery:
    def __init__(self, data):
        self.data, self.answers, self.edits = data, [], []
        self.message = SimpleNamespace(reply_text=self._reply)

    async def answer(self, text=None, show_alert=False):
        self.answers.append(text)

    async def edit_message_caption(self, caption, **kw):
        self.edits.append(caption)

    async def _reply(self, text):
        self.answers.append(text)


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "secrets", lambda: config.Secrets(
        telegram_token="x", review_chat_id=CHAT, allowed_user_ids={USER}))
    monkeypatch.setattr(bot, "secrets", config.secrets)
    monkeypatch.setattr(bot, "DATA", tmp_path)
    import gtc.edit, gtc.render, gtc.ranker
    from tests.test_qa import CLEAN
    monkeypatch.setattr(gtc.edit, "DATA", tmp_path)
    monkeypatch.setattr(gtc.render, "DATA", tmp_path)
    # never call the real Claude from tests
    monkeypatch.setattr(gtc.ranker, "ask", lambda *a, **k: dict(CLEAN, phrases=[]))
    db = DB(tmp_path / "t.sqlite3")
    src = make_test_source(tmp_path / "src.mp4", 6)
    cid = db.add_clip(status="rerender", streamer="TEST", raw_path=str(src),
                      heading="Test heading", spice=4, bleeps_json=[[1.0, 1.4]])
    fb = FakeBot()
    ctx = SimpleNamespace(bot=fb, bot_data={"db": db})
    return db, cid, fb, ctx


def update(user_id, chat_id, query=None):
    return SimpleNamespace(effective_user=SimpleNamespace(id=user_id),
                           effective_chat=SimpleNamespace(id=chat_id),
                           callback_query=query)


def test_render_send_and_approve(env):
    db, cid, fb, ctx = env
    asyncio.run(bot.tick(ctx))
    clip = db.get_clip(cid)
    assert clip["status"] == "in_review"
    info = probe(clip["video_path"])
    assert (info["width"], info["height"]) == (1080, 1920)
    assert len(fb.videos) == 1 and "Case #" in fb.videos[0][1]

    q = FakeQuery(f"ap:{cid}:yt")
    asyncio.run(bot.on_button(update(USER, CHAT, q), ctx))
    assert db.get_clip(cid)["status"] == "scheduled"
    assert db.get_clip(cid)["platforms"] == "yt"
    assert "approved" in q.edits[0]


def test_stranger_cannot_approve(env):
    db, cid, fb, ctx = env
    asyncio.run(bot.tick(ctx))
    q = FakeQuery(f"ap:{cid}:all")
    asyncio.run(bot.on_button(update(999, CHAT, q), ctx))
    assert db.get_clip(cid)["status"] == "in_review"
    assert q.answers == ["Not allowed"]


def test_paused_pipeline_sends_nothing(env):
    db, cid, fb, ctx = env
    db.set("paused", "1")
    asyncio.run(bot.tick(ctx))
    assert db.get_clip(cid)["status"] == "ready"  # rendered, but held back
    assert fb.videos == []


def test_no_new_clips_while_a_days_worth_waits(monkeypatch):
    import copy
    from gtc import bot
    from gtc.config import settings
    from gtc.db import DB
    cfg = copy.deepcopy(settings())
    cfg["moments"].pop("fill_until", None)          # the default "next 24 h" mode, whatever the live config says
    monkeypatch.setattr(bot, "settings", lambda: cfg)
    db = DB(":memory:")
    n = len(settings()["schedule"]["slots"])
    for _ in range(n - 1):
        db.add_clip(status="in_review", streamer="X", heading="h")
    assert not bot.backlog_full(db)
    from datetime import datetime, timedelta, timezone
    for _ in range(n + 3):                                   # planned layout videos have their own slots
        db.add_clip(status="in_review", streamer="X", heading="h", format="layout")
        db.add_clip(status="scheduled", streamer="X", heading="h", format="layout",
                    scheduled_at=(datetime.now(timezone.utc) + timedelta(hours=2)).isoformat())
    assert not bot.backlog_full(db)
    db.add_clip(status="scheduled", streamer="X", heading="h", scheduled_at="2000-01-01T09:00:00+05:30")
    assert not bot.backlog_full(db)                          # already posted time → doesn't count
    db.add_clip(status="scheduled", streamer="X", heading="h", scheduled_at="2999-01-01T09:00:00+05:30")
    assert not bot.backlog_full(db)                          # beyond the next 24h → doesn't count
    from datetime import datetime, timedelta, timezone
    soon = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
    db.add_clip(status="scheduled", streamer="X", heading="h", scheduled_at=soon)
    assert bot.backlog_full(db)
