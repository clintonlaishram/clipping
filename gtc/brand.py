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


def _soft_shadow(img: Image.Image, box, radius: int, alpha: int = 110, blur: int = 14,
                 dy: int = 8) -> None:
    """A soft drop shadow under a card/label so it lifts off busy gameplay."""
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    x0, y0, x1, y1 = box
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + dy, x1, y1 + dy), radius=radius,
                                         fill=(0, 0, 0, alpha))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))


TITLE_STYLES = ("box", "plain", "outline", "label")


def _plain_font(size: int) -> ImageFont.FreeTypeFont:
    path = settings()["brand"]["fonts"].get("plain", "/System/Library/Fonts/HelveticaNeue.ttc")
    try:
        return ImageFont.truetype(path, size, index=1)          # Helvetica Neue Bold
    except Exception:  # noqa: BLE001
        return ImageFont.truetype(path, size)


def _title_plain(img: Image.Image, heading: str, top: int) -> int:
    """Meme-page title: normal font, sentence case, white on a dark strip. Returns its bottom."""
    W = img.width
    d = ImageDraw.Draw(img)
    for size in range(60, 38, -4):
        font = _plain_font(size)
        lines = _wrap(d, heading, font, W - 2 * SIDE)
        if len(lines) <= 3:
            break
    line_h = int(font.size * 1.25)
    bottom = top + 44 + line_h * len(lines)
    strip = Image.new("RGBA", (W, bottom - top + 20), (0, 0, 0, 215))
    img.alpha_composite(strip, (0, top - 20))
    y = top + 18
    for line in lines:
        draw_rich(img, (SIDE, y), line, font, (255, 255, 255, 255))
        y += line_h
    return bottom


def _title_label(img: Image.Image, heading: str, top: int) -> int:
    """TikTok-style title: black normal-font text on white rounded labels, centred."""
    W = img.width
    d = ImageDraw.Draw(img)
    for size in range(58, 38, -4):
        font = _plain_font(size)
        lines = _wrap(d, heading, font, W - 2 * SIDE - 60)
        if len(lines) <= 3:
            break
    line_h = int(font.size * 1.32)
    y = top + 10
    for line in lines:
        lw = measure(d, line, font)
        x0 = (W - lw) / 2 - 26
        _soft_shadow(img, (x0, y - 6, x0 + lw + 52, y + line_h - 4), 18, alpha=90, blur=10, dy=5)
        ImageDraw.Draw(img).rounded_rectangle((x0, y - 6, x0 + lw + 52, y + line_h - 4), radius=18,
                                              fill=(255, 255, 255, 250))
        draw_rich(img, ((W - lw) / 2, y + int(font.size * 0.08)), line, font, (0, 0, 0, 255))
        y += line_h
    return y + 10


def _title_outline(img: Image.Image, heading: str, top: int) -> int:
    """Classic meme title: big white Impact caps, thick black outline, no box."""
    W = img.width
    d = ImageDraw.Draw(img)
    font, lines = _fit_heading(d, heading.upper(), W - 2 * SIDE)
    font = _font("heading", min(font.size + 16, 112))
    lines = _wrap(d, heading.upper(), font, W - 2 * SIDE)[:3]
    line_h = int(font.size * 1.08)
    y = top
    for line in lines:
        lw = measure(d, line, font)
        draw_rich(img, ((W - lw) / 2, y), line, font, (255, 255, 255, 255), stroke=9,
                  stroke_fill=(0, 0, 0, 255))
        y += line_h
    return y + 10


def make_overlay(heading: str, case_no: int, spice: int, out: Path,
                 watermark_y: int | None = None, tag: str | None = None,
                 title_style: str = "box") -> dict:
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
        tag_box = (SIDE, SAFE_TOP, SIDE + tw + 78, SAFE_TOP + 62)
        _soft_shadow(img, tag_box, 31)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle(tag_box, radius=31, fill=(12, 12, 20, 200),
                            outline=(255, 255, 255, 70), width=2)
        d.ellipse((SIDE + 22, SAFE_TOP + 22, SIDE + 40, SAFE_TOP + 40), fill=_hex(c["cyan"]))
        draw_rich(img, (SIDE + 54, SAFE_TOP + 9), tag, tag_font, _hex(c["white"]))
        d = ImageDraw.Draw(img)
        stars_x = tag_box[2] + 24
    if title_style == "box" or tag:
        draw_stars(d, stars_x, SAFE_TOP - 3, max(1, min(6, spice)), size=32, gap=10)

    if title_style in ("plain", "outline", "label"):
        top = SAFE_TOP + (62 + 26 if tag else 0)
        bottom = {"plain": _title_plain, "outline": _title_outline,
                  "label": _title_label}[title_style](img, heading, top)
        box = (SIDE, top, W - SIDE, bottom)
        d = ImageDraw.Draw(img)
        return _finish_overlay(img, d, s, c, W, H, box, watermark_y, out)

    # Heading box
    max_w = W - 2 * SIDE - 60
    font, lines = _fit_heading(d, heading.upper(), max_w)
    line_h = int(font.size * 1.12)
    top = SAFE_TOP + 62 + 26
    box = (SIDE, top, W - SIDE, top + 40 + line_h * len(lines))
    _soft_shadow(img, box, 24)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, radius=24, fill=_hex(c["dark"], 225), outline=(255, 255, 255, 45), width=2)
    # slim brand accent along the top edge of the card
    d.rounded_rectangle((box[0] + 40, box[1] - 3, box[0] + 160, box[1] + 3), radius=3,
                        fill=_hex(c["pink"]))
    y = top + 20
    for line in lines:
        lw = measure(d, line, font)
        draw_rich(img, ((W - lw) / 2, y), line, font, _hex(c["white"]), shadow=(0, 0, 0, 200))
        y += line_h

    return _finish_overlay(img, d, s, c, W, H, box, watermark_y, out)


def _finish_overlay(img, d, s, c, W, H, box, watermark_y, out) -> dict:
    # Watermark (left side, above the bottom UI zone)
    wm_font = _font("body", 28)
    handle = s["brand"]["handle"]
    wm_y = watermark_y if watermark_y is not None else H - SAFE_BOTTOM - 150
    d = ImageDraw.Draw(img)
    d.text((SIDE + 2, wm_y + 2), handle, font=wm_font, fill=(0, 0, 0, 110))
    d.text((SIDE, wm_y), handle, font=wm_font, fill=_hex(c["white"], 165))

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


# ---------- animated "sunset" end card (original design) ---------------
#
# Drawn as separate transparent layers so ffmpeg can animate them over the clip's
# last frames: a see-through purple→pink→orange sunset tint, a neon frame with palm
# silhouettes and a striped sun, the page name with a neon glow, and the follow line.

END_VERSION = 2
SUNSET = ("#2B1E6B", "#6B3FA0", "#E2559B", "#FF9A5A")     # top → bottom


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def _gradient(W: int, H: int, stops: list[str], alpha_top: int, alpha_bottom: int) -> Image.Image:
    cols = [_hex(c)[:3] for c in stops]
    img = Image.new("RGBA", (W, H))
    px = img.load()
    for y in range(H):
        t = y / (H - 1) * (len(cols) - 1)
        i = min(int(t), len(cols) - 2)
        r, g, b = _lerp(cols[i], cols[i + 1], t - i)
        a = int(alpha_top + (alpha_bottom - alpha_top) * y / (H - 1))
        for x in range(W):
            px[x, y] = (r, g, b, a)
    return img


def _palm(d: ImageDraw.ImageDraw, x: float, base_y: float, h: float, lean: float, color) -> None:
    """A palm-tree silhouette: a curved trunk and a fan of drooping fronds."""
    pts = []
    for i in range(21):
        t = i / 20
        pts.append((x + lean * h * t * t, base_y - h * t))
    for i in range(len(pts) - 1):
        wdt = int(h * 0.045 * (1 - 0.5 * i / 20)) + 2
        d.line([pts[i], pts[i + 1]], fill=color, width=wdt)
    tx, ty = pts[-1]
    for ang in (-170, -140, -110, -70, -40, -10, 200, 160):
        a = math.radians(ang)
        L = h * 0.42
        frond = []
        for j in range(13):
            s = j / 12
            fx = tx + math.cos(a) * L * s
            fy = ty + math.sin(a) * L * s + (L * 0.55) * s * s       # droop
            frond.append((fx, fy))
        for j in range(len(frond) - 1):
            d.line([frond[j], frond[j + 1]], fill=color, width=max(3, int(h * 0.035 * (1 - j / 12))))
        for j in range(2, 12):                                        # leaflets
            fx, fy = frond[j]
            k = h * 0.06 * (1 - j / 14)
            d.line([(fx, fy), (fx + math.cos(a + 1.2) * k, fy + math.sin(a + 1.2) * k + k * 0.6)],
                   fill=color, width=3)
            d.line([(fx, fy), (fx + math.cos(a - 1.2) * k, fy + math.sin(a - 1.2) * k + k * 0.6)],
                   fill=color, width=3)


def _neon(layer: Image.Image, radius: int = 18, boost: int = 2) -> Image.Image:
    """Adds a soft glow under bright strokes."""
    glow = layer.filter(ImageFilter.GaussianBlur(radius))
    out = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    for _ in range(boost):
        out.alpha_composite(glow)
    out.alpha_composite(layer)
    return out


def make_end_layers(out_dir: Path) -> dict[str, Path]:
    """Writes the end-card layers (cached per END_VERSION) and returns their paths:
    tint, scene (sun + palms + frame), name (+glow), cta."""
    s = settings()
    W, H = s["video"]["width"], s["video"]["height"]
    c = s["brand"]["colors"]
    out_dir = Path(out_dir) / f"end_v{END_VERSION}"
    paths = {k: out_dir / f"{k}.png" for k in ("tint", "scene", "name", "cta")}
    if all(p.exists() for p in paths.values()):
        return paths
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. sunset tint — the clip still shows through (more at the top)
    _gradient(W, H, list(SUNSET), 150, 225).save(paths["tint"])

    # 2. scene: striped sun on the horizon, palms, neon frame
    scene = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(scene)
    sun_c, sun_r, hz = (W // 2, 1300), 250, 1420
    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    for y in range(sun_c[1] - sun_r, hz):
        t = (y - (sun_c[1] - sun_r)) / (2 * sun_r)
        col = _lerp(_hex("#FFD36E")[:3], _hex("#FF4F9A")[:3], min(1, t))
        dy = y - sun_c[1]
        if abs(dy) > sun_r:
            continue
        half = math.sqrt(sun_r * sun_r - dy * dy)
        band = (y - sun_c[1]) // 22
        if y > sun_c[1] - 40 and band % 2 == 1 and (y % 22) < 4 + 2 * band:   # synthwave stripes
            continue
        sd.line([(sun_c[0] - half, y), (sun_c[0] + half, y)], fill=col + (235,))
    scene.alpha_composite(_neon(sun, 40, 1))
    d = ImageDraw.Draw(scene)
    d.rectangle([0, hz, W, H], fill=_hex("#1A0F3A", 235))                        # ground
    for i in range(1, 9):                                                         # perspective grid
        y = hz + int((i / 8) ** 2 * (H - hz))
        d.line([(0, y), (W, y)], fill=_hex(c["pink"], 90), width=2)
    for i in range(-8, 9):
        d.line([(W / 2 + i * 30, hz), (W / 2 + i * 260, H)], fill=_hex(c["pink"], 70), width=2)
    sil = _hex("#140A2E", 255)
    _palm(d, 120, hz + 30, 560, 0.18, sil)
    _palm(d, 250, hz + 40, 380, -0.12, sil)
    _palm(d, W - 130, hz + 30, 620, -0.2, sil)
    _palm(d, W - 300, hz + 45, 340, 0.1, sil)
    frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(frame).rounded_rectangle([70, 330, W - 70, H - 330], radius=46,
                                            outline=_hex(c["cyan"]), width=7)
    scene.alpha_composite(_neon(frame, 16, 2))
    scene.save(paths["scene"])

    # 3. page name — big neon lettering, one word per line
    name = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    nd = ImageDraw.Draw(name)
    f = _font("heading", 150)
    words = s["brand"]["name"].split()
    y = 470
    for i, word in enumerate(words):
        w = nd.textlength(word, font=f)
        nd.text(((W - w) / 2, y), word, font=f, fill=_hex(c["white"]),
                stroke_width=5, stroke_fill=_hex([c["pink"], c["cyan"], c["orange"]][i % 3]))
        y += 165
    _neon(name, 22, 3).save(paths["name"])

    # 4. follow line + handle, in a pill
    cta = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cta)
    tf, hf = _font("body", 50), _font("body", 42)
    text = s["brand"]["end_card_text"]
    tw = cd.textlength(text, font=tf)
    py = 1000
    cd.rounded_rectangle([(W - tw) / 2 - 44, py - 18, (W + tw) / 2 + 44, py + 82], radius=50,
                         fill=_hex(c["pink"], 235))
    cd.text(((W - tw) / 2, py), text, font=tf, fill=_hex(c["white"]))
    hw = cd.textlength(s["brand"]["handle"], font=hf)
    cd.text(((W - hw) / 2, py + 120), s["brand"]["handle"], font=hf, fill=_hex(c["white"]),
            stroke_width=3, stroke_fill=_hex("#140A2E"))
    cta.save(paths["cta"])
    return paths
