"""Layout 8 — "glitch guide with pixel censor": a gameplay window on a blurred copy of itself,
a 2-line hook title, our narrator + 1-2 word captions, our badge, and a heavy pixel mosaic.

    ┌──────────────────────┐
    │   DO NOT TRY THIS    │  2-line title: line 1 yellow, line 2 pink
    │░░░  WITH LUCIA  ░░░░░│  ░ = the same gameplay, blurred and darker (no black bands)
    │┌────────────────────┐│
    ││                    ││
    ││  gameplay, 4:5     ││  centred on the player
    ││      ▓▓▓▓          ││  ▓ = pixel mosaic, wherever layout["censor"] says
    ││     OUTFIT 2       ││  1-2 words at a time, timed to our narrator
    │└────────────────────┘│
    │░░░░ (GTC) handle ░░░░│  our badge — never the GTA VI logo
    └──────────────────────┘

CENSOR RULE (user, 9 Dec): a heavy mosaic on EVERY frame where her chest shows from the front;
back views stay as they are. layout["censor"] is a list of spans, times in seconds from the clip
start, boxes as fractions (0-1) of the SOURCE frame, so the blurred background is censored too:
    {"from": 2.0, "to": 6.5, "box": [x, y, w, h]}                       a fixed box
    {"from": 2.0, "to": 6.5, "keys": [[t, x, y, w, h], [t, x, y, w, h]]}  a box that follows her
                                                                          (straight lines between keys)
    {"from": 0, "to": 40, "full": true}                                  the whole frame
Boxes grow by `pad` (default 15 %) on every side for safety. One missed frame counts as nudity:
ALWAYS look at check_sheet() of the finished reel before posting. Post on YouTube first.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from .brand import SAFE_TOP, SIDE, _font, _hex, draw_rich, measure
from .config import settings

W, H = 1080, 1920
WIN_W, WIN_H = 1080, 1350                 # 4:5 window
WIN_Y = 300
BADGE_Y = WIN_Y + WIN_H + 96
CAP_Y = WIN_Y + WIN_H - 260               # lower middle of the window
VOICE_AT = 0.3
DUCK = 0.3
PAD = 0.15
YELLOW = "#FFD23F"
OUTLINE = (10, 6, 22, 255)


# ---------- the frame -------------------------------------------------------------------

def front_png(heading: str, out: Path) -> Path:
    """The 2-line title on top (line 1 yellow, line 2 pink, dark outline) and our badge at the bottom."""
    from .fastfind import title_lines
    from .guide import _badge
    c = settings()["brand"]["colors"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lines = [ln.upper() for ln in title_lines(heading) if ln]
    size = 86
    while size > 50 and any(measure(d, ln, _font("heading", size)) > W - 2 * SIDE for ln in lines):
        size -= 4
    font = _font("heading", size)
    y = SAFE_TOP + 10
    for i, ln in enumerate(lines):
        lw = measure(d, ln, font)
        draw_rich(img, ((W - lw) / 2, y), ln, font, _hex(c["pink"]) if i else _hex(YELLOW), stroke=7,
                  stroke_fill=OUTLINE)
        y += int(size * 1.06)
    _badge(img, BADGE_Y)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


# ---------- the censor --------------------------------------------------------------------

def _even(v: float) -> int:
    return max(2, int(round(v / 2)) * 2)


def _lerp_expr(keys: list[tuple[float, float]]) -> str:
    """A piecewise-straight-line ffmpeg expression of t through (t, value) keys (held at the ends)."""
    keys = sorted(keys)
    expr = f"{keys[-1][1]:.2f}"
    for (t0, v0), (t1, v1) in reversed(list(zip(keys, keys[1:]))):
        seg = f"{v0:.2f}+({v1 - v0:.2f})*(t-{t0:.3f})/{max(t1 - t0, 1e-3):.3f}"
        expr = f"if(lt(t,{t1:.3f}),{seg},{expr})"
    return f"if(lt(t,{keys[0][0]:.3f}),{keys[0][1]:.2f},{expr})"


def censor_chain(spans: list[dict], sw: int, sh: int, label_in: str, label_out: str, pad: float = PAD) -> str:
    """ffmpeg filters that pixelate every span on the source frame (sw×sh), from [label_in] to [label_out]."""
    if not spans:
        return f"[{label_in}]null[{label_out}]"
    parts, last = [], label_in
    for i, sp in enumerate(spans):
        a, b = float(sp["from"]), float(sp["to"])
        if sp.get("full"):
            keys = [(a, 0.0, 0.0, 1.0, 1.0)]
            grow = 0.0
        else:
            keys = [tuple(k) for k in sp["keys"]] if sp.get("keys") else [(a, *sp["box"])]
            grow = pad
        bw = min(sw, max(k[3] for k in keys) * (1 + 2 * grow) * sw)
        bh = min(sh, max(k[4] for k in keys) * (1 + 2 * grow) * sh)
        cw, ch = min(_even(bw), sw - sw % 2), min(_even(bh), sh - sh % 2)
        # the box's top-left follows the keys' centres
        xs = [(k[0], min(max((k[1] + k[3] / 2) * sw - cw / 2, 0), sw - cw)) for k in keys]
        ys = [(k[0], min(max((k[2] + k[4] / 2) * sh - ch / 2, 0), sh - ch)) for k in keys]
        x, y = _lerp_expr(xs), _lerp_expr(ys)
        block = max(16, min(cw, ch) // 5)                        # big blocks: ~5 across the box
        nxt = f"cz{i}" if i < len(spans) - 1 else label_out
        parts.append(f"[{last}]split[cb{i}][cs{i}];[cs{i}]crop={cw}:{ch}:'{x}':'{y}',"
                     f"pixelize=w={block}:h={block}[cp{i}];"
                     f"[cb{i}][cp{i}]overlay='{x}':'{y}':enable='between(t,{a:.3f},{b:.3f})'[{nxt}]")
        last = nxt
    return ";".join(parts)


def check_sheet(video: Path, out: Path, every: float = 0.25, cols: int = 10, width: int = 216) -> Path:
    """Every `every` s of the finished reel on one big sheet, each tile stamped with its time,
    to check the censor by eye before posting."""
    from .render import probe
    n = int(probe(video)["duration"] / every) + 1
    rows = (n + cols - 1) // cols
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf",
                    f"fps=1/{every},scale={width}:-2,tile={cols}x{rows}", "-frames:v", "1", "-q:v", "3", str(out)],
                   check=True, stdin=subprocess.DEVNULL)
    img = Image.open(out).convert("RGB")
    d = ImageDraw.Draw(img)
    th = img.height // rows
    f = _font("body", 16)
    for i in range(n):
        x, y = (i % cols) * width, (i // cols) * th
        d.rectangle((x + 4, y + 4, x + 78, y + 26), fill=(0, 0, 0))
        d.text((x + 8, y + 6), f"{i * every:.2f}s", font=f, fill=(255, 255, 255))
    img.save(out, quality=90)
    return out


# ---------- render contract ---------------------------------------------------------------

def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs. layout: script (the narration: the glitch steps, not her body),
    censor (see the module doc), pad, duck, subject_x / auto_subject."""
    from .aesthetic import _subject
    from .guide import _crop, narrate
    from .story import phrase_chunks
    front = front_png(heading, work / "overlay.png")
    voice = narrate(layout["script"], work) if layout.get("script") else None

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, src=None, start=0.0, end=None) -> str:
        sx = layout.get("subject_x")
        if sx is None and layout.get("auto_subject", True) and src is not None:
            sx = _subject(src, start, end if end is not None else info["duration"], work)
        sw, sh = info["width"], info["height"]
        g = f",{grade}" if grade else ""
        return (f"[0:v]fps={fps}[raw];"
                + censor_chain(layout.get("censor") or [], sw, sh, "raw", "cen", float(layout.get("pad", PAD)))
                + ";[cen]split[cbg][cwin];"
                f"[cbg]{_crop(info, 9 / 16, sx)},scale={W // 4}:{H // 4},boxblur=12:2,"
                f"scale={W}:{H}:flags=bicubic,eq=brightness=-0.10:saturation=0.9[bg];"
                f"[cwin]{_crop(info, WIN_W / WIN_H, sx)},scale={WIN_W}:{WIN_H}:flags=lanczos+accurate_rnd+full_chroma_int{g}[win];"
                f"[bg][win]overlay=0:{WIN_Y},format=yuv420p[base]")

    out = {"size": (W, H), "front": front, "inputs": [], "filter": filter_, "caption_y": CAP_Y,
           "header_bottom": WIN_Y, "watermark_y": H, "audio_gain": float(layout.get("audio_gain", 1.0)),
           "caption_style": "word"}
    if voice:
        out.update({"voice": voice["voice"], "voice_at": VOICE_AT, "voice_seconds": voice["seconds"],
                    "captions": phrase_chunks(voice["words"], VOICE_AT, max_words=2),
                    "duck": float(layout.get("duck", DUCK))})
    return out
