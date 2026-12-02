"""mission_limits: one comparison a day across all missions, missions taking turns."""
from gtc import bot, mission


def _setup(monkeypatch, built, fail=()):
    made = []
    monkeypatch.setattr(bot, "DB", lambda: None)
    monkeypatch.setattr(mission, "active", lambda: ["mandy", "vicki"])
    monkeypatch.setattr(mission, "daily_target", lambda m, k: 1 if k == "compare" else 0)
    monkeypatch.setattr(mission, "built_today", lambda db, m, k="compare": built.get((m, k), 0))

    def build(db, m, kind="compare"):
        if m in fail:
            return None
        built[(m, kind)] = built.get((m, kind), 0) + 1
        made.append(m)
        return 100 + len(made)
    monkeypatch.setattr(mission, "build", build)
    real = bot.settings
    monkeypatch.setattr(bot, "settings", lambda: {**real(), "mission_limits": {"compare_per_day": 1}})
    return made


def test_only_one_comparison_a_day(monkeypatch):
    made = _setup(monkeypatch, {})
    assert len(bot._mission_build_blocking()) == 1
    assert bot._mission_build_blocking() == []           # cap reached: nothing more today
    assert len(made) == 1


def test_other_mission_steps_in_when_todays_cannot_build(monkeypatch):
    from datetime import date
    today = ["mandy", "vicki"][date.today().toordinal() % 2]
    other = "vicki" if today == "mandy" else "mandy"
    made = _setup(monkeypatch, {}, fail=(today,))
    assert [m for m, _ in bot._mission_build_blocking()] == [other]
