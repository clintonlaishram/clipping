"""Layout 2 — "aesthetic": the gameplay fills the whole phone screen, one small elegant title.

    ┌──────────────────┐
    │  Lucia in GTA 6 🎀│  one short line, thin serif italic, soft shadow, fixed for the whole reel
    │                  │
    │   full-screen    │  a 9:16 crop of the 16:9 gameplay. GTA keeps the character in the
    │    gameplay      │  middle of the frame, so a centre crop keeps them in view (crop_x moves it)
    │                  │
    └──────────────────┘

Nothing else on screen: no captions, no logo. Like every reel, it loops seamlessly.
For vibes / beach / fashion / swimwear / "looks like real life" walks. Sound: the game's own
ambience, turned down, so music added in the Instagram app sits on top.
Rendered in 1080p (1080×1920; chosen 9 Dec): the 9:16 crop of a 4K source is ~1215 px wide, so
1080p keeps all its detail and renders ~4× faster than 4K. Instagram/Facebook show 1080p anyway;
YouTube gets the usual 4K upscale (make_master_4k).
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .brand import SAFE_TOP, _wrap, draw_rich, measure
from .config import settings

W, H = 1080, 1920
K = W / 1080                                  # brand sizes are given for 1080 wide
TITLE_FONT = ("/System/Library/Fonts/Supplemental/Didot.ttc", 1)    # Didot Italic
TITLE_SIZE = 74                               # at 1080 wide
AMBIENT = 0.35                                # game sound level (music gets added in the app)

log = logging.getLogger("gtc.aesthetic")

SUBJECT_SYSTEM = (
    "You see frames from ONE short GTA 6 gameplay clip. It will be cropped to a tall 9:16 phone frame "
    "with a fixed horizontal position. Find the main subject the viewer follows: the character the "
    "player controls (third-person, often walking away from the camera), or their vehicle if they are "
    "driving. Give the horizontal centre of that subject as a percentage of the frame width (0 = left "
    "edge, 100 = right edge), one value that keeps it in view across all the frames.")
SUBJECT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["found", "x"],
                  "properties": {"found": {"type": "boolean"}, "x": {"type": "number"}}}


def _cfg() -> dict:
    return (settings().get("layouts") or {}).get("aesthetic") or {}


def _font(size: int) -> ImageFont.FreeTypeFont:
    path, index = _cfg().get("title_font") or TITLE_FONT
    return ImageFont.truetype(path, size, index=index)


def title_png(heading: str, out: Path) -> Path:
    """The one title: centred near the top, white thin serif italic with a soft shadow; long
    titles wrap to two lines and shrink a little. A closing emoji stays on the last line."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    text = re.sub(r" (?=[^\w\s]+$)", "\x00", heading.strip()).replace("GTA 6", "GTA\x006")
    max_w = int(W - 2 * 90 * K)
    size = int(TITLE_SIZE * K)
    while True:
        font = _font(size)
        lines = [ln.replace("\x00", " ") for ln in _wrap(d, text, font, max_w)]
        if (len(lines) <= 2 and all(measure(d, ln, font) <= max_w for ln in lines)) or size <= 44 * K:
            break
        size -= int(4 * K)
    lines = lines[:2]
    line_h = int(font.size * 1.18)
    y = int((SAFE_TOP + 60) * K)
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    yy = y
    for ln in lines:
        lw = measure(d, ln, font)
        draw_rich(shadow, ((W - lw) / 2, yy + 3 * K), ln, font, (0, 0, 0, 210))
        yy += line_h
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(7 * K)))
    for ln in lines:
        lw = measure(d, ln, font)
        draw_rich(img, ((W - lw) / 2, y), ln, font, (255, 255, 255, 255))
        y += line_h
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def subject_x(src: Path | str, start: float, end: float, ask=None) -> float | None:
    """Where the player's character (or car) is across the clip, 0-1 of the width, from one look by
    Claude at three frames. None if it can't tell (the crop then stays centred)."""
    if ask is None:
        from .ranker import ask
    span = max(end - start, 0.5)
    with tempfile.TemporaryDirectory() as tmp:
        frames = []
        for i, f in enumerate((0.2, 0.5, 0.8)):
            jpg = Path(tmp) / f"f{i}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start + span * f:.2f}", "-i", str(src),
                            "-frames:v", "1", "-vf", "scale=960:-2", "-q:v", "4", str(jpg)], capture_output=True)
            if jpg.exists():
                frames.append(jpg)
        if not frames:
            return None
        r = ask(SUBJECT_SYSTEM, "Where is the main subject horizontally?", SUBJECT_SCHEMA, "subject", images=frames)
    if not r or not r.get("found"):
        return None
    return min(max(float(r["x"]) / 100, 0.0), 1.0)


def _subject(src, start: float, end: float, work: Path) -> float | None:
    """subject_x, cached in the clip's work folder so re-renders don't ask again."""
    cache = work / "subject.json"
    key = f"{Path(src).name}:{start:.2f}:{end:.2f}"
    if cache.exists():
        data = json.loads(cache.read_text())
        if data.get("key") == key:
            return data.get("x")
    try:
        x = subject_x(src, start, end)
    except Exception as e:  # noqa: BLE001 — no answer: centre crop
        log.warning("subject finder failed (%s), centre crop", e)
        return None
    work.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"key": key, "x": x}))
    return x


def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs for this layout. layout: subject_x (0-1, where the character
    is) or crop_x (0 = left edge … 1 = right edge of the crop range); without either, Claude finds
    the character once per clip (set auto_subject: false to just centre)."""
    front = title_png(heading, work / "overlay.png")

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, src=None, start=0.0, end=None) -> str:
        sw, sh = info["width"], info["height"]
        if sw * 16 >= sh * 9:                           # wider than 9:16: crop the sides
            cw = sh * 9 / 16
            sx = layout.get("subject_x")
            if sx is None and "crop_x" not in layout and layout.get("auto_subject", True) and src is not None:
                sx = _subject(src, start, end if end is not None else info["duration"], work)
            if sx is not None:                          # centre the crop on the character
                off = min(max(float(sx) * sw - cw / 2, 0), sw - cw)
            else:
                off = (sw - cw) * min(max(float(layout.get("crop_x", 0.5)), 0.0), 1.0)
            crop = f"crop=ih*9/16:ih:{off:.1f}:0"
        else:                                           # taller: crop top and bottom
            crop = "crop=iw:iw*16/9:0:(ih-iw*16/9)/2"
        return (f"[0:v]fps={fps},{crop},scale={W}:{H}:flags=lanczos+accurate_rnd+full_chroma_int"
                + (f",{grade}" if grade else "") + ",format=yuv420p[base]")

    return {"size": (W, H), "front": front, "inputs": [], "filter": filter_,
            "caption_y": int(H * 0.72), "header_bottom": int((SAFE_TOP + 60) * K), "watermark_y": H,
            "audio_gain": float(layout.get("audio_gain", _cfg().get("audio_gain", AMBIENT)))}
