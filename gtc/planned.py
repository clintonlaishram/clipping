"""Planned videos from CONTENT_PLAN.md (the new layouts): one case per video, rendered into
data/renders/<mon>_<dd>/case_<id>/ (e.g. dec_13/case_101/final.mp4) and handed to the bot as
"ready", so it goes to Telegram for approval like every clip. The planned time rides along in
scheduled_at; approving keeps it (review.approve).
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from . import DATA
from .db import DB
from .review import tz


def day_folder(d: date) -> Path:
    """data/renders/dec_13 (month short name, lower case, 2-digit day)."""
    return DATA / "renders" / f"{d.strftime('%b').lower()}_{d.day:02d}"


def make(d: date, slot: str, *, src: Path, start: float, end: float, heading: str, caption: str,
         credit: str, source_url: str, layout: dict, note: str = "", spice: int = 2,
         platforms: str = "yt,fb,ig", hold: bool = True, db: DB | None = None) -> int:
    """Renders one planned video. hold=True (default) parks it as "held" so its frames can be
    checked first; release() then sends it to Telegram. Returns the case number."""
    from .render import render_branded
    db = db or DB()
    h, m = map(int, slot.split(":"))
    when = datetime(d.year, d.month, d.day, h, m, tzinfo=tz())
    cid = db.add_clip(status="making", streamer=credit, heading=heading, caption=caption, spice=spice,
                      risk_level="low", platforms=platforms, source_url=source_url, format="layout",
                      layout_json=json.dumps(layout), scheduled_at=when.isoformat(),
                      checks_json={"content": {"ok": True, "note": note or f"planned: {layout.get('type')} layout"}})
    work = day_folder(d) / f"case_{cid}"
    try:
        out = render_branded(src, work / "final.mp4", heading=heading, case_no=cid, layout=layout,
                             start=start, end=end, work_dir=work)
    except Exception as e:
        db.update_clip(cid, status="failed")
        db.log(cid, "render_failed", str(e)[:500])
        raise
    db.update_clip(cid, video_path=str(out), raw_path=str(src), raw_start=start, raw_end=end,
                   status="held" if hold else "ready")
    db.log(cid, "planned_rendered", f"{layout.get('type')} for {when.isoformat()}" + (" (held for a check)" if hold else " → Telegram review"))
    return cid


def release(cid: int, db: DB | None = None) -> None:
    """Checked: hand the held video to the bot, which sends it to Telegram for approval."""
    db = db or DB()
    if db.get_clip(cid)["status"] == "held":
        db.update_clip(cid, status="ready")
        db.log(cid, "planned_ready", "checked → Telegram review")


# ---------- the best-moment picker ------------------------------------------------------

PICK_SYSTEM = """You pick the single best moment of a GTA 6 gameplay video for an Instagram / YouTube Shorts reel.
You see contact sheets: numbered frames, each stamped with its time (mm:ss) in the video.
The bar is the viral GTA 6 reels: a HOOK in the first second (something surprising, beautiful,
funny, valuable or about to happen) and a PAYOFF before the end (a reveal, a reaction, a result,
a number). Boring walking, menus, maps, loading screens, black frames and talking-head facecams
are bad. Prefer moments that match the reel's topic. Be honest in the score: 4–6 is ordinary,
8+ only for genuinely great moments."""

LAYOUT_RULES = """Then choose the reel's LAYOUT for that moment (the user's rules, 10 Dec):
- "chaos_wide" (Layout 10, the whole 16:9 frame across the middle, game sound): walking through crowds,
  walk-throughs, messing with NPCs, pushing / carrying / throwing NPCs, any scene where several people
  or the wide surroundings must be seen.
- "aesthetic" (Layout 2, full-screen portrait crop on the character): realistic / "DLSS"-looking
  footage, close-ups of one character, fashion, beauty shots.
- "desk" (Layout 1, the gameplay on a monitor in a gaming room): driving, flying, landscape scenery
  with no people to show up close.
- "fastfind" (Layout 4): a secret, easter egg or hidden item with a place on the map.
- "guide" (Layout 3) or "story" (Layout 6): a step-by-step "how to get X" with a payoff.
- "showcase" (Layout 5): one character or object whose pieces get labelled (outfits, tattoos, car mods).
- "listicle" (Layout 7): several items in a numbered top-3.
- "clean" (Layout 11, silent 4:5 window): pure vibes (sunsets, storms, night drives) for trending music.
- "glitch" (Layout 8): ONLY when nudity must be pixelated.
If the topic names a layout, keep it unless the footage clearly needs another (say why)."""

PICK_SCHEMA = {"type": "object", "additionalProperties": False,
               "required": ["start", "end", "hook", "payoff", "why", "score", "layout", "layout_why"],
               "properties": {"start": {"type": "number", "description": "seconds"},
                              "end": {"type": "number", "description": "seconds, 30-40 s after start"},
                              "hook": {"type": "string", "description": "a short on-screen hook title, true to the footage"},
                              "payoff": {"type": "string"}, "why": {"type": "string"},
                              "score": {"type": "integer", "description": "1-10 viral potential"},
                              "layout": {"type": "string", "enum": ["chaos_wide", "aesthetic", "desk", "fastfind", "guide",
                                                                     "story", "showcase", "listicle", "clean", "glitch"]},
                              "layout_why": {"type": "string"}}}

LAYOUT_DICT = {"chaos_wide": {"type": "chaos", "aspect": "wide"}, "aesthetic": {"type": "aesthetic"},
               "desk": {"type": "desk"}, "fastfind": {"type": "fastfind"}, "guide": {"type": "guide"},
               "story": {"type": "story"}, "showcase": {"type": "showcase"}, "listicle": {"type": "listicle"},
               "clean": {"type": "clean"}, "glitch": {"type": "glitch"}}


def contact_sheets(video: Path, out_dir: Path, max_frames: int = 150, cols: int = 6, rows: int = 5) -> list[Path]:
    """Frames every few seconds (≤ max_frames), 30 per sheet, each stamped with its time."""
    import subprocess
    from PIL import Image, ImageDraw
    from .brand import _font
    from .render import probe
    dur = probe(video)["duration"]
    every = max(3.0, dur / max_frames)
    out_dir.mkdir(parents=True, exist_ok=True)
    for f in out_dir.glob("f_*.jpg"):
        f.unlink()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"fps=1/{every:.3f},scale=320:-2",
                    str(out_dir / "f_%04d.jpg")], check=True, stdin=subprocess.DEVNULL)
    frames = sorted(out_dir.glob("f_*.jpg"))
    sheets, font = [], _font("body", 22)
    per = cols * rows
    for k in range(0, len(frames), per):
        tiles = frames[k:k + per]
        w, h = Image.open(tiles[0]).size
        sheet = Image.new("RGB", (cols * w, rows * h))
        d = ImageDraw.Draw(sheet)
        for n, f in enumerate(tiles):
            x, y = (n % cols) * w, (n // cols) * h
            sheet.paste(Image.open(f), (x, y))
            t = (k + n) * every
            d.rectangle((x, y, x + 86, y + 28), fill=(0, 0, 0))
            d.text((x + 5, y + 2), f"{int(t // 60):02d}:{int(t % 60):02d}", font=font, fill=(255, 255, 0))
        p = out_dir / f"sheet_{k // per + 1}.jpg"
        sheet.save(p, quality=85)
        sheets.append(p)
    return sheets


def probe_duration(video: Path) -> float:
    from .render import probe
    return probe(video)["duration"]


def _fix_mmss(start: float, end: float, dur: float) -> tuple[float, float]:
    """Claude sometimes writes 07:05 as 705: past the end of the video, read the digits as mm:ss."""
    def conv(v):
        v = int(round(v))
        return (v // 100) * 60 + v % 100 if v % 100 < 60 else v
    if start >= dur or end > dur + 2:
        s2, e2 = conv(start), conv(end)
        if s2 < dur and e2 <= dur + 2 and e2 > s2:
            return float(s2), float(e2)
    return start, end


def pick_moment(low_video: Path, topic: str, work: Path, ask=None) -> dict:
    """Claude picks the best 30-40 s window for the topic from a low-res copy of the source."""
    from . import ranker
    sheets = contact_sheets(low_video, work)
    user = (f"Reel topic: {topic}\nPick the best 30–40 s window for it (or the strongest moment in the video "
            "if nothing fits the topic, and say so in 'why'). Frames are a few seconds apart; use the stamped times. "
            "Give start/end in SECONDS from the start of the video (07:05 → 425), never as mmss digits.")
    res = (ask or ranker.ask)(PICK_SYSTEM + "\n\n" + LAYOUT_RULES, user, PICK_SCHEMA, label="pick_moment", images=sheets)
    if not res:
        raise RuntimeError("Claude gave no pick")
    res["start"], res["end"] = _fix_mmss(res["start"], res["end"], probe_duration(low_video))
    res["end"] = min(res["end"], res["start"] + 40)
    res["layout_dict"] = dict(LAYOUT_DICT.get(res.get("layout"), {"type": "aesthetic"}))
    return res
