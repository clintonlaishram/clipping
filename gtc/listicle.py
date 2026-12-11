"""Layout 7 — "music-only numbered list": a square of gameplay, plain lowercase text, a daily series.

    ┌──────────────────────┐
    │                      │  black
    │┌────────────────────┐│
    ││                    ││
    ││ part 1: 3 calm     ││  plain lowercase text (TikTok style: white, soft shadow), one at a time:
    ││ spots in gta 6     ││  the title in the middle of the square first, then "1. …", "2. …", "3. …"
    ││                    ││  and "part 2 tomorrow?" just above the video
    │└────────────────────┘│  1080×1080 square, centred on the player/car
    │                      │  black
    └──────────────────────┘

NO SOUND: the reel is exported with a silent audio track; the music is added in the Instagram app
(on YouTube/Facebook only music we're allowed to use). No game sound, no narrator.
Always a series: layout["part"] = N puts "part N: " before the title and ends on "part N+1 tomorrow?".

layout: title, items (["1. emerald springs boardwalk", ...] or [{"text": ..., "at": s}]), part,
outro (default "part N+1 tomorrow?"), title_for (seconds of title, default 5), outro_for (default 4),
subject_x / auto_subject. Items without "at" share the time between the title and the outro.
join() makes one source from several clips (one per item) and gives each item's start.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
SQ = 1080
SQ_Y = (H - SQ) // 2                       # 420 px black above and below
TEXT_Y = SQ_Y + SQ // 2                    # the title's centre line (middle of the square)
ABOVE_GAP = 28                             # the list lines + outro sit just above the video (user, 9 Dec)
PNG_H, BOTTOM_PAD = 420, 40                # text pngs; bottom-anchored text ends BOTTOM_PAD above the png's edge
FONT = "/System/Library/Fonts/HelveticaNeue.ttc"
FONT_INDEX = 10                            # Helvetica Neue Medium (close to TikTok's default text)
SIZE = 50
TITLE_FOR, OUTRO_FOR = 5.0, 4.0


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT, size, index=FONT_INDEX)


def _wrap(d: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        t = f"{cur} {word}".strip()
        if cur and d.textlength(t, font=font) > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = t
    return lines + ([cur] if cur else [])


def _balanced(d: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    """Wrapped to as few lines as fit, then evened out (no lone last word): the narrowest width
    that still needs the same number of lines."""
    lines = _wrap(d, text, font, max_w)
    lo, hi = 1, max_w
    while lo < hi:
        mid = (lo + hi) // 2
        if len(_wrap(d, text, font, mid)) <= len(lines):
            hi = mid
        else:
            lo = mid + 1
    return _wrap(d, text, font, hi)


def text_png(text: str, out: Path, anchor: str = "middle") -> Path:
    """Plain lowercase text, white with a soft dark shadow, centred, wrapped to the square.
    anchor "middle": the lines are centred in the png; "bottom": they end BOTTOM_PAD above its bottom edge."""
    text = text.lower()
    img = Image.new("RGBA", (W, PNG_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    size = SIZE
    lines = _balanced(d, text, _font(size), W - 220)
    while len(lines) > 3 and size > 36:
        size -= 4
        lines = _balanced(d, text, _font(size), W - 220)
    f = _font(size)
    lh = int(size * 1.22)
    y0 = (img.height - lh * len(lines)) // 2 if anchor == "middle" else img.height - BOTTOM_PAD - lh * len(lines)
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for i, ln in enumerate(lines):
        x = (W - d.textlength(ln, font=f)) / 2
        sd.text((x + 2, y0 + i * lh + 3), ln, font=f, fill=(0, 0, 0, 200))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(3)))
    for i, ln in enumerate(lines):
        x = (W - d.textlength(ln, font=f)) / 2
        d.text((x, y0 + i * lh), ln, font=f, fill=(255, 255, 255, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def timeline(layout: dict, dur: float) -> list[tuple[str, float, float]]:
    """(text, from, to) for every line of text: the title, each item, the "part N+1 tomorrow?" outro."""
    part = layout.get("part")
    title = layout.get("title", "")
    if part and title and not title.lower().startswith("part"):
        title = f"part {part}: {title}"
    outro = layout.get("outro", f"part {int(part) + 1} tomorrow?" if part else "")
    items = [it if isinstance(it, dict) else {"text": it} for it in layout.get("items", [])]
    t_title = float(layout.get("title_for", TITLE_FOR)) if title else 0.0
    t_outro = dur - float(layout.get("outro_for", OUTRO_FOR)) if outro else dur
    starts = [it.get("at") for it in items]
    free = [i for i, s in enumerate(starts) if s is None]
    if free:
        span = (t_outro - t_title) / max(1, len(items))
        for i in free:
            starts[i] = t_title + i * span
    out = []
    if title:
        out.append((title, 0.0, float(starts[0]) if items else t_outro))
    for i, it in enumerate(items):
        end = float(starts[i + 1]) if i + 1 < len(items) else t_outro
        out.append((it["text"], float(starts[i]), end))
    if outro:
        out.append((outro, t_outro, dur))
    return [(t, round(a, 3), round(b, 3)) for t, a, b in out if b > a]


def join(segments: list[tuple[Path, float, float]], out: Path, height: int = 1080) -> tuple[Path, list[float]]:
    """One source from several clips (src, start, end), all scaled to 16:9 at `height`, no sound.
    Returns the joined file and each segment's start in it (use them as the items' "at")."""
    args, parts, starts, t = [], [], [], 0.0
    for i, (src, a, b) in enumerate(segments):
        args += ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(src)]
        parts.append(f"[{i}:v]fps=30,scale=-2:{height}:flags=lanczos,crop={height * 16 // 9}:{height},"
                     f"setsar=1,format=yuv420p[v{i}]")
        starts.append(round(t, 3))
        t += b - a
    graph = ";".join(parts) + ";" + "".join(f"[v{i}]" for i in range(len(segments))) + \
        f"concat=n={len(segments)}:v=1:a=0[v]"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error"] + args + ["-filter_complex", graph, "-map", "[v]", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", str(out)],
                   check=True, stdin=subprocess.DEVNULL)
    return out, starts


def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs. `heading` isn't drawn (it's the post's caption)."""
    from .aesthetic import _subject
    front = work / "overlay.png"
    front.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(front)   # nothing on top: the black space is the pad, so text shows there
    state: dict = {}

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, src=None, start=0.0, end=None) -> str:
        from .guide import _crop
        sx = layout.get("subject_x")
        if sx is None and layout.get("auto_subject", True) and src is not None:
            sx = _subject(src, start, end if end is not None else info["duration"], work)
        f = (f"[0:v]fps={fps},{_crop(info, 1.0, sx)},scale={SQ}:{SQ}:flags=lanczos+accurate_rnd+full_chroma_int"
             + (f",{grade}" if grade else "") + f",pad={W}:{H}:0:{SQ_Y}:black[t0]")
        last = "t0"
        for i, (text, a, b) in enumerate(state["lines"]):
            y = TEXT_Y - PNG_H // 2 if _is_title(i) else SQ_Y - ABOVE_GAP - (PNG_H - BOTTOM_PAD)
            f += (f";[{first_input + i}:v]format=rgba[x{i}];[{last}][x{i}]overlay=0:{y}:"
                  f"enable='between(t,{a:.3f},{b:.3f})'[t{i + 1}]")
            last = f"t{i + 1}"
        return f + f";[{last}]format=yuv420p[base]"

    state["lines"] = timeline(layout, float(layout.get("clip_seconds", 36.0)))   # render_branded passes the length
    titled = bool(layout.get("title"))

    def _is_title(i: int) -> bool:          # the title in the middle of the video; the rest just above it
        return i == 0 and titled

    inputs = []
    for i, (text, *_ ) in enumerate(state["lines"]):
        png = text_png(text, work / f"text_{i}.png", "middle" if _is_title(i) else "bottom")
        inputs += ["-loop", "1", "-i", str(png)]
    return {"size": (W, H), "front": front, "inputs": inputs, "filter": filter_, "caption_y": TEXT_Y,
            "header_bottom": SQ_Y, "watermark_y": H, "audio_gain": 0.0, "lines": state["lines"]}
