"""YouTube thumbnail: Claude picks the most eye-catching gameplay frame and the
streamer's biggest reaction, then Pillow builds a bold 1080×1920 cover —
punchy colours, zoomed reaction face, huge outlined heading, GTA 6 badge."""

from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from . import brand, ranker

log = logging.getLogger("gtc.thumbnail")

W, H = 1080, 1920
N_FRAMES = 10
YELLOW, RED, BLACK, WHITE = (255, 221, 0, 255), (230, 20, 40, 255), (0, 0, 0, 255), (255, 255, 255, 255)

SYSTEM = """You pick the YouTube thumbnail frame for a GTA 6 Short.
You see numbered frames from the clip (gameplay with the streamer's webcam in it).
Pick the frame that will make a scroller stop and tap. Priority, best first:
1. A main character (Lucia or Jason) clearly in frame, posed like a movie poster:
   full body or waist up, face visible, confident or dramatic.
2. Iconic Vice City vibe: beach, sunset, neon nightlife, sports cars, palm trees.
3. Peak action or emotion: a crash, explosion, fight, a character screaming or shocked.
Avoid black, blurry, menu, map or loading frames, and frames where the subject is cut off.
Also pick the frame where the streamer's face shows the biggest reaction (shock, laughing,
screaming). focus_x is the horizontal centre (0=left edge, 1=right edge) of the chosen
subject in the gameplay frame, ignoring the webcam box, so a vertical crop keeps the
whole subject in view."""

SCHEMA = {
    "type": "object",
    "properties": {
        "gameplay": {"type": "integer"},
        "face": {"type": "integer"},
        "focus_x": {"type": "number"},
        "why": {"type": "string"},
    },
    "required": ["gameplay", "face", "focus_x", "why"],
    "additionalProperties": False,
}


def _frames(src: Path, start: float, end: float, out: Path) -> list[Path]:
    paths = []
    span = max(end - start, 1.0)
    for i in range(N_FRAMES):
        t = start + span * (i + 0.5) / N_FRAMES
        p = out / f"f{i}.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(src),
                        "-frames:v", "1", "-q:v", "2", str(p)], check=True)
        paths.append(p)
    return paths


def _sheet(frames: list[Path], out: Path) -> Path:
    tiles = [Image.open(p).convert("RGB") for p in frames]
    tw, th = 640, int(640 * tiles[0].height / tiles[0].width)
    cols = 2
    rows = (len(tiles) + 1) // cols
    sheet = Image.new("RGB", (tw * cols, th * rows), "black")
    d = ImageDraw.Draw(sheet)
    font = brand._font("heading", 60)
    for i, t in enumerate(tiles):
        x, y = (i % cols) * tw, (i // cols) * th
        sheet.paste(t.resize((tw, th)), (x, y))
        d.text((x + 14, y + 8), str(i), font=font, fill=YELLOW, stroke_width=5, stroke_fill=BLACK)
    p = out / "thumb_sheet.jpg"
    sheet.save(p, quality=85)
    return p


def _pick(clip, frames: list[Path], work: Path, ask=None) -> dict:
    ask = ask or ranker.ask
    user = (f"Frames 0–{len(frames) - 1} in order. Streamer: {clip['streamer']}. "
            f"Heading: {clip['heading']}")
    try:
        r = ask(SYSTEM, user, SCHEMA, label="thumbnail", images=[_sheet(frames, work)]) or {}
    except Exception as e:                      # noqa: BLE001 — fall back to the middle frame
        log.warning("thumbnail pick failed: %s", e)
        r = {}
    n = len(frames) - 1
    return {"gameplay": min(max(int(r.get("gameplay", n // 2)), 0), n),
            "face": min(max(int(r.get("face", n // 2)), 0), n),
            "focus_x": min(max(float(r.get("focus_x", 0.5)), 0.0), 1.0)}


def _cover(img: Image.Image, focus_x: float, cam: list | None) -> Image.Image:
    if cam:                                     # blur the webcam box out of the background
        x, y, w, h = cam
        box = img.crop((x, y, x + w, y + h)).filter(ImageFilter.GaussianBlur(30))
        img = img.copy()
        img.paste(box, (x, y))
    scale = H / img.height
    big = img.resize((int(img.width * scale), H), Image.LANCZOS)
    cx = int(focus_x * big.width)
    left = min(max(cx - W // 2, 0), big.width - W)
    bg = big.crop((left, 0, left + W, H))
    from PIL import ImageStat
    lum = ImageStat.Stat(bg.convert("L")).mean[0]
    if lum < 95:                                # lift dark night/interior frames
        bg = ImageEnhance.Brightness(bg).enhance(min(95 / max(lum, 20), 2.2))
    bg = ImageEnhance.Color(bg).enhance(1.4)
    bg = ImageEnhance.Contrast(bg).enhance(1.15)
    return ImageEnhance.Sharpness(bg).enhance(1.3)


def _face(img: Image.Image, face: list, size: int) -> Image.Image:
    x, y, w, h = face
    pad = int(max(w, h) * 0.9)
    cx, cy = x + w // 2, y + h // 2
    box = (max(cx - pad, 0), max(cy - pad, 0), min(cx + pad, img.width), min(cy + pad, img.height))
    f = ImageOps.fit(img.crop(box), (size, size), Image.LANCZOS)
    f = ImageEnhance.Color(f).enhance(1.25)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size + 28, size + 28), (0, 0, 0, 0))
    ImageDraw.Draw(out).ellipse((0, 0, size + 27, size + 27), fill=YELLOW)
    out.paste(f, (14, 14), mask)
    return out


def _heading(canvas: Image.Image, text: str) -> int:
    d = ImageDraw.Draw(canvas)
    size = 170
    while size > 90:
        font = brand._font("heading", size)
        lines = brand._wrap(d, text.upper(), font, W - 100)
        if len(lines) <= 3:
            break
        size -= 10
    y = 150
    # dark band behind the text so it pops on any frame
    band_h = int(len(lines) * size * 1.08) + 60
    shade = Image.new("RGBA", (W, band_h + 80), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for i in range(band_h + 80):
        a = 170 if i < band_h else int(170 * (1 - (i - band_h) / 80))
        sd.line([(0, i), (W, i)], fill=(0, 0, 0, a))
    canvas.alpha_composite(shade, (0, y - 30))
    for line in lines:
        lw = brand.measure(d, line, font)
        brand.draw_rich(canvas, ((W - lw) / 2, y), line, font, fill=YELLOW,
                        stroke=10, stroke_fill=BLACK)
        y += int(size * 1.08)
    return y


def _badge(canvas: Image.Image, y: int) -> None:
    d = ImageDraw.Draw(canvas)
    font = brand._font("heading", 84)
    text = "GTA 6"
    tw = d.textlength(text, font=font)
    x0 = (W - tw) / 2 - 34
    d.rounded_rectangle((x0, y, x0 + tw + 68, y + 112), radius=22, fill=RED, outline=WHITE, width=6)
    d.text(((W - tw) / 2, y + 8), text, font=font, fill=WHITE)


def make(clip, out: Path | None = None, ask=None) -> Path:
    """Builds data/renders/case_N/thumb.jpg (reuses it if it exists)."""
    video = Path(clip["video_path"])
    out = out or video.parent / "thumb.jpg"
    if out.exists():
        return out
    work = out.parent / "thumb_work"
    work.mkdir(parents=True, exist_ok=True)
    raw = Path(clip["raw_path"] or "")
    layout = json.loads(clip["layout_json"] or "{}") if clip["layout_json"] else {}
    if raw.exists():
        start, end = clip["raw_start"] or 0.0, clip["raw_end"] or 30.0
        src = raw
    else:                                       # raw gone: use the vertical render, no face crop
        src, start, end, layout = video, 1.0, 20.0, {}
    frames = _frames(src, start, end, work)
    pick = _pick(clip, frames, work, ask)
    game = Image.open(frames[pick["gameplay"]]).convert("RGB")
    canvas = _cover(game, pick["focus_x"], layout.get("cam")).convert("RGBA")
    y = _heading(canvas, clip["heading"] or "")
    _badge(canvas, y + 20)
    if layout.get("face"):
        face = _face(Image.open(frames[pick["face"]]).convert("RGB"), layout["face"], 520)
        canvas.alpha_composite(face, ((W - face.width) // 2, H - face.height - 230))
    canvas.convert("RGB").save(out, quality=90, optimize=True)
    log.info("thumbnail for clip %s: frame %s, face %s", clip["id"], pick["gameplay"], pick["face"])
    return out
