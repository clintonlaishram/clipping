"""Planned videos: day folders, hold-and-release, and the moment + layout agent."""

import subprocess
from datetime import date

from gtc import planned


def test_day_folder_names():
    assert planned.day_folder(date(2026, 12, 13)).name == "dec_13"
    assert planned.day_folder(date(2027, 1, 5)).name == "jan_05"


def test_pick_moment_returns_a_layout(tmp_path):
    src = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=10:d=60",
                    "-pix_fmt", "yuv420p", str(src)], check=True)
    seen = {}

    def fake_ask(system, user, schema, label, images):
        seen.update(system=system, images=images, schema=schema)
        return {"start": 10, "end": 70, "hook": "h", "payoff": "p", "why": "w", "score": 7,
                "layout": "chaos_wide", "layout_why": "a crowd walk-through"}

    r = planned.pick_moment(src, "walking through a crowd", tmp_path / "pick", ask=fake_ask)
    assert r["layout_dict"] == {"type": "chaos", "aspect": "wide"}
    assert r["end"] == 50                                      # capped at 40 s
    assert "walking through crowds" in seen["system"] and "layout" in seen["schema"]["required"]
    assert seen["images"] and all(p.exists() for p in seen["images"])


def test_mmss_digits_are_read_as_minutes():
    from gtc.planned import _fix_mmss
    assert _fix_mmss(705, 745, 502) == (425.0, 465.0)       # 07:05–07:45 in an 8:22 video
    assert _fix_mmss(100, 140, 502) == (100, 140)            # real seconds stay as they are
