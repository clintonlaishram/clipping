"""Brand kit: renders the GrandTheftClipper overlays as transparent PNGs.

Homebrew's ffmpeg has no drawtext/libass, so all text and graphics are drawn
with Pillow and laid over the video with ffmpeg's `overlay` filter.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import settings

# Layout constants (1080×1920 canvas). Kept away from the platform UI:
# top ~120px (status bar / Shorts header), right ~160px (like/comment
# buttons) and bottom ~380px (caption text + audio label).
SAFE_TOP = 130
SAFE_BOTTOM = 380
SAFE_RIGHT = 160
SIDE = 60


def _hex(c: str, alpha: int = 255) -> tuple[int, int, int, int]:
    c = c.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def _font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(settings()["brand"]["fonts"][kind], size)


# ---------- emoji-aware text (Impact/Arial have no emoji) ---------------

EMOJI_FONT = "/System/Library/Fonts/Apple Color Emoji.ttc"
_EMOJI_RANGES = ((0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF), (0x1F900, 0x1F9FF))


def _is_emoji_char(ch: str) -> bool:
    o = ord(ch)
    return any(a <= o <= b for a, b in _EMOJI_RANGES) or o in (0xFE0F, 0x200D)


def runs(text: str) -> list[tuple[bool, str]]:
    """Splits text into (is_emoji, chunk) runs."""
    out: list[tuple[bool, str]] = []
    for ch in text:
        e = _is_emoji_char(ch)
        if out and out[-1][0] == e:
            out[-1] = (e, out[-1][1] + ch)
        else:
            out.append((e, ch))
    return out


def strip_emoji(text: str) -> str:
    return " ".join("".join(c for e, c in runs(text) if not e).split())


def _emoji_img(seq: str, size: int) -> Image.Image | None:
    try:
        f = ImageFont.truetype(EMOJI_FONT, 160)   # Apple emoji only exists at bitmap sizes
    except OSError:
        return None
    seq = seq.replace("‍", "").replace("️", "")
    if not seq:
        return None
    im = Image.new("RGBA", (180 * len(seq), 200), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((0, 0), seq, font=f, embedded_color=True)
    bbox = im.getbbox()
    if not bbox:
        return None
    im = im.crop(bbox)
    return im.resize((max(1, int(im.width * size / im.height)), size), Image.LANCZOS)


def measure(draw, text: str, font) -> float:
    total = 0.0
    for is_e, chunk in runs(text):
        if is_e:
            n = len(chunk.replace("‍", "").replace("️", ""))
            total += n * font.size * 1.05
        else:
            total += draw.textlength(chunk, font=font)
    return total


def draw_rich(img: Image.Image, xy, text: str, font, fill, shadow=None, stroke=0,
              stroke_fill=None) -> None:
    """Draws text with inline colour emoji."""
    d = ImageDraw.Draw(img)
    x, y = xy
    for is_e, chunk in runs(text):
        if is_e:
            em = _emoji_img(chunk, int(font.size * 0.95))
            if em:
                img.alpha_composite(em, (int(x), int(y + font.size * 0.08)))
                x += em.width + font.size * 0.1
            continue
        if shadow:
            d.text((x + 4, y + 4), chunk, font=font, fill=shadow)
        d.text((x, y), chunk, font=font, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
        x += d.textlength(chunk, font=font)


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    words, lines, line = text.split(), [], ""
    for w in words:
        trial = f"{line} {w}".strip()
        if measure(draw, trial, font) <= max_w:
            line = trial
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def _fit_heading(draw, text: str, max_w: int, max_lines: int = 3):
    """Largest font size (96 → 52) at which the heading fits in max_lines."""
    for size in range(96, 50, -4):
        font = _font("heading", size)
        lines = _wrap(draw, text, font, max_w)
        if len(lines) <= max_lines and all(
            measure(draw, l, font) <= max_w for l in lines
        ):
            return font, lines
    font = _font("heading", 52)
    return font, _wrap(draw, text, font, max_w)[:max_lines]


def _star(cx: float, cy: float, r_out: float, r_in: float) -> list[tuple[float, float]]:
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def draw_stars(draw, x: int, y: int, level: int, size: int = 34, gap: int = 12) -> int:
    """Draws the 6-star Wanted Level meter. Returns total width."""
    c = settings()["brand"]["colors"]
    for i in range(6):
        cx = x + size + i * (2 * size + gap)
        pts = _star(cx, y + size, size, size * 0.45)
        if i < level:
            draw.polygon(pts, fill=_hex(c["orange"]), outline=_hex(c["white"]))
        else:
            draw.polygon(pts, fill=(0, 0, 0, 120), outline=_hex(c["white"], 160))
    return 6 * (2 * size) + 5 * gap


def _glow_box(img: Image.Image, box, color, radius: int = 28, blur: int = 18) -> None:
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle(box, radius=radius, outline=color, width=10)
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(blur)))


def make_overlay(heading: str, case_no: int, spice: int, out: Path,
                 watermark_y: int | None = None, tag: str | None = None) -> dict:
    """Top heading block + Wanted Level + watermark. (case_no is no longer drawn —
    the "CASE #" pill was removed; it stays in the signature for callers.)

    Returns the layout so the renderer knows where the video area is.
    """
    s = settings()
    W, H = s["video"]["width"], s["video"]["height"]
    c = s["brand"]["colors"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Optional name tag pill (e.g. the streamer in a reaction comparison), then the
    # Wanted Level stars
    stars_x = SIDE
    if tag:
        tag_font = _font("body", 34)
        tw = int(measure(d, tag, tag_font))
        tag_box = (SIDE, SAFE_TOP, SIDE + tw + 48, SAFE_TOP + 62)
        d.rounded_rectangle(tag_box, radius=31, fill=_hex(c["cyan"]))
        draw_rich(img, (SIDE + 24, SAFE_TOP + 9), tag, tag_font, _hex(c["dark"]))
        d = ImageDraw.Draw(img)
        stars_x = tag_box[2] + 24
    draw_stars(d, stars_x, SAFE_TOP - 3, max(1, min(6, spice)), size=32, gap=10)

    # Heading box
    max_w = W - 2 * SIDE - 60
    font, lines = _fit_heading(d, heading.upper(), max_w)
    line_h = int(font.size * 1.12)
    top = SAFE_TOP + 62 + 26
    box = (SIDE, top, W - SIDE, top + 40 + line_h * len(lines))
    _glow_box(img, box, _hex(c["pink"], 220))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, radius=28, fill=_hex(c["dark"], 235), outline=_hex(c["pink"]), width=6)
    y = top + 20
    for line in lines:
        lw = measure(d, line, font)
        draw_rich(img, ((W - lw) / 2, y), line, font, _hex(c["white"]), shadow=(0, 0, 0, 200))
        y += line_h

    # Watermark (left side, above the bottom UI zone)
    wm_font = _font("body", 32)
    handle = s["brand"]["handle"]
    wm_y = watermark_y if watermark_y is not None else H - SAFE_BOTTOM - 150
    d.text((SIDE + 2, wm_y + 2), handle, font=wm_font, fill=(0, 0, 0, 140))
    d.text((SIDE, wm_y), handle, font=wm_font, fill=_hex(c["white"], 190))

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return {"header_bottom": box[3], "watermark_y": wm_y}


def make_end_card(out: Path) -> None:
    s = settings()
    W, H = s["video"]["width"], s["video"]["height"]
    c = s["brand"]["colors"]
    img = Image.new("RGBA", (W, H), _hex(c["dark"], 238))
    d = ImageDraw.Draw(img)

    name_font = _font("heading", 120)
    for i, word in enumerate(s["brand"]["name"].split()):
        color = [c["pink"], c["cyan"], c["orange"]][i % 3]
        w = d.textlength(word, font=name_font)
        d.text(((W - w) / 2, 560 + i * 140), word, font=name_font, fill=_hex(color))

    sw = 6 * 80 + 5 * 14  # width of draw_stars(size=40, gap=14)
    img2 = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_stars(ImageDraw.Draw(img2), int((W - sw) / 2), 1020, 6, size=40, gap=14)
    img.alpha_composite(img2)
    d = ImageDraw.Draw(img)

    cta_font = _font("body", 52)
    cta = s["brand"]["end_card_text"]
    w = d.textlength(cta, font=cta_font)
    d.text(((W - w) / 2, 1160), cta, font=cta_font, fill=_hex(c["white"]))
    h_font = _font("body", 44)
    w = d.textlength(s["brand"]["handle"], font=h_font)
    d.text(((W - w) / 2, 1250), s["brand"]["handle"], font=h_font, fill=_hex(c["cyan"]))

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
