from datetime import datetime, timezone

import gtc.bot as bot


def _cfg(until=None):
    return {"schedule": {"slots": ["01:30", "13:00", "23:30"], "timezone": "Asia/Kolkata"},
            "moments": {"fill_until": until} if until else {}}


def test_default_is_next_24h(monkeypatch):
    monkeypatch.setattr(bot, "settings", lambda: _cfg())
    now = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    horizon, need = bot.fill_horizon(now)
    assert need == 3 and (horizon - now).total_seconds() == 24 * 3600


def test_fill_until_counts_every_slot_to_that_day(monkeypatch):
    monkeypatch.setattr(bot, "settings", lambda: _cfg("2026-12-03"))
    now = datetime(2026, 11, 30, 19, 0, tzinfo=timezone.utc)      # Tue 01 Dec 00:30 IST
    horizon, need = bot.fill_horizon(now)
    assert need == 9                                               # 3 slots × Tue, Wed, Thu
    assert horizon.date().isoformat() == "2026-12-03"


def test_fill_until_in_the_past_falls_back(monkeypatch):
    monkeypatch.setattr(bot, "settings", lambda: _cfg("2026-11-01"))
    now = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    assert bot.fill_horizon(now)[1] == 3
