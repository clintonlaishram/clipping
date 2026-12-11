"""Layout 10 — "chaos square": messing with NPCs (carry & throw into the ocean, pushes, pranks).

    ┌──────────────────────┐
    │                      │  black
    │ she just wanted a tan│  optional hook line (bold white), in the black space above the video
    │┌────────────────────┐│  nothing on the video itself (user, 9 Dec: no badge pill, no HUD block)
    ││                    ││
    ││ gameplay, 1:1      ││  centred on the player; a quick zoom punch at the throw (punch_at)
    ││                    ││
    │└────────────────────┘│
    │                      │  black
    └──────────────────────┘

Reference: byrd1988ofc's carry-and-throw reel (1,760 shares, more shares than likes).
Sound: the game sound stays (our rule: chaos = game sound); music can be added on top in the app.
Framing tip from the research: frame the carry from the side or front-wide, not stuck on her backside
(suggestive framing gets less reach to non-followers).

layout: hook (text in the top band, optional), punch_at (seconds from the clip start; a 1.2 s zoom
in-and-out), badge (True = our badge on the top of the video; off by default), hide (boxes to pixelate,
source fractions; none by default — the user wants the game's HUD left as it is), subject_x / auto_subject.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from .brand import SIDE, _font, draw_rich, measure

W, H = 1080, 1920
SQ = 1080
SQ_Y = (H - SQ) // 2                      # 420 px black above and below
BADGE_Y = SQ_Y + 26                       # stamped on the top of the video
HOOK_GAP = 34                             # the hook ends this far above the video
PUNCH = 0.14                              # zoom amount at the throw
MINIMAP = [0.0, 0.74, 0.2, 0.26]          # GTA 6's minimap corner (source fractions), for layout["hide"] if wanted
OUTLINE = (10, 6, 22, 255)


WIDE_H = 608                              # 16:9 at full width (aspect "wide", user 10 Dec: crowds / NPC videos need the whole frame)


def window(aspect: str | None) -> tuple[int, int]:
    """(height, top) of the gameplay window: the square by default, or full-width 16:9 ("wide")."""
    h = WIDE_H if aspect == "wide" else SQ
    return h, (H - h) // 2


def front_png(hook: str | None, out: Path, badge: bool = False, aspect: str | None = None) -> Path:
    """The optional hook line just above the video (and our badge on the video, only if asked)."""
    from .guide import _badge
    win_h, win_y = window(aspect)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if badge:
        _badge(img, win_y + 26)
    if hook:
        d = ImageDraw.Draw(img)
        size = 64
        while size > 40 and measure(d, hook, _font("heading", size)) > W - 2 * SIDE:
            size -= 4
        f = _font("heading", size)
        tw = measure(d, hook, f)
        draw_rich(img, ((W - tw) / 2, win_y - HOOK_GAP - size), hook, f, (255, 255, 255, 255), stroke=5,
                  stroke_fill=OUTLINE)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def punch_filter(at: float | None, fps: int, h: int = SQ) -> str:
    """A zoom punch on the window at `at` s (in and out over 1.2 s, up to 1+PUNCH), or nothing."""
    if at is None:
        return ""
    z = f"1+{PUNCH}*max(0,1-abs(in/{fps}-{at:.3f})/0.6)"
    return (f",zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{h}:fps={fps}")


def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs. `heading` isn't drawn (it's the post's caption)."""
    from .aesthetic import _subject
    from .glitch import censor_chain
    from .guide import _crop
    aspect = layout.get("aspect")
    win_h, win_y = window(aspect)
    front = front_png(layout.get("hook"), work / "overlay.png", bool(layout.get("badge", False)), aspect)
    hide = layout.get("hide") or []

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, src=None, start=0.0, end=None) -> str:
        sx = layout.get("subject_x")
        if sx is None and layout.get("auto_subject", True) and src is not None:
            sx = _subject(src, start, end if end is not None else info["duration"], work)
        dur = (end if end is not None else info["duration"]) - start
        spans = [{"from": 0, "to": dur + 1, "box": b} for b in hide]
        g = f",{grade}" if grade else ""
        return (f"[0:v]fps={fps}[raw];" + censor_chain(spans, info["width"], info["height"], "raw", "hud", pad=0.0)
                + f";[hud]{_crop(info, W / win_h, sx)},scale={W}:{win_h}:flags=lanczos+accurate_rnd+full_chroma_int{g}"
                + punch_filter(layout.get("punch_at"), fps, win_h) +
                f",pad={W}:{H}:0:{win_y}:black,format=yuv420p[base]")

    return {"size": (W, H), "front": front, "inputs": [], "filter": filter_, "caption_y": SQ_Y + SQ - 200,
            "header_bottom": SQ_Y, "watermark_y": H, "audio_gain": float(layout.get("audio_gain", 1.0))}
