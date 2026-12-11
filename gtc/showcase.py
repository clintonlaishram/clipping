r"""Layout 5 — "labelled showcase": one character, labels pop up around them.

    ┌──────────────────────┐
    │ SUMMER FIT IN GTA 6 👟│  small bold title, fixed
    │                      │
    │  HAIR ●    ( )       │
    │  LONG CURLS  |       │  labels beside the body (part in yellow, item in white),
    │        ● TOP|        │  each pops in when our narrator says it, then stays,
    │  BLACK TANK |  ● PHONE│ so the last frames hold the whole breakdown (pause → screenshot → save)
    │            / \       │
    │  SHOES ●  /   \      │
    └──────────────────────┘

layout["labels"]: [{"part": "Top", "item": "Black racerback tank", "y": 0.47, "side": "left", "x": 0.42,
"say": optional words to read, "at": optional seconds into the clip to pin the label to the footage}]. y = where on the screen (0-1) the body part is; side = which side the
text goes; x = where the dot sits (0-1, default just beside the centre). Without y/side the labels
alternate left/right down the screen.
Our narrator reads layout["intro"], then every label ("Top: black racerback tank."), then layout["outro"].
For tattoos per body part, outfit breakdowns, car mods, loadouts, "build" stats.
"""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw

from .brand import SAFE_TOP, SIDE, _font, _hex, _wrap, draw_rich, measure

W, H = 1080, 1920
DOT_DX = 0.15                     # default dot distance from the centre line (of the width)
TEXT_GAP = 18                     # between the dot and the text
PART_SIZE, ITEM_SIZE = 36, 50
YELLOW = "#FFD23F"
OUTLINE = (10, 6, 22, 255)
VOICE_AT = 0.4
DUCK = 0.3                        # the game sound while our narrator talks (× its level; user, 9 Dec: lower)
FIRST_AT, EVERY = 1.5, 1.3        # label times when there's no narrator


# ---------- graphics --------------------------------------------------------------------

def title_png(heading: str, out: Path) -> Path:
    """The small bold title at the top (white, dark outline, emoji kept), up to 2 lines."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    size = 62
    font = _font("heading", size)
    lines = _wrap(d, heading.upper(), font, W - 2 * SIDE)
    while len(lines) > 2 and size > 44:
        size -= 4
        font = _font("heading", size)
        lines = _wrap(d, heading.upper(), font, W - 2 * SIDE)
    y = SAFE_TOP + 30
    for ln in lines[:2]:
        lw = measure(d, ln, font)
        draw_rich(img, ((W - lw) / 2, y), ln, font, (255, 255, 255, 255), stroke=6, stroke_fill=OUTLINE)
        y += int(size * 1.12)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def place(labels: list[dict]) -> list[dict]:
    """Each label's side, dot x and y (0-1). Missing ones alternate left/right, spread down the body."""
    n = len(labels)
    out = []
    for i, lab in enumerate(labels):
        side = lab.get("side") or ("left" if i % 2 == 0 else "right")
        y = float(lab["y"]) if lab.get("y") is not None else 0.30 + 0.55 * (i / max(1, n - 1))
        x = float(lab["x"]) if lab.get("x") is not None else 0.5 + (-DOT_DX if side == "left" else DOT_DX)
        out.append({**lab, "side": side, "x": x, "y": y})
    return out


def label_png(part: str, item: str, side: str, out: Path) -> tuple[Path, int, int]:
    """One label: a yellow dot, the part in yellow over the item in white, text away from the body.
    Returns (png, width, dot_y) — the dot sits on the png's inner edge at dot_y."""
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    pf, itf = _font("heading", PART_SIZE), _font("heading", ITEM_SIZE)
    max_w = int(W * (0.5 - DOT_DX)) - SIDE // 2 - TEXT_GAP - 16
    size = ITEM_SIZE
    item_lines = _wrap(probe, item.upper(), itf, max_w)
    while (len(item_lines) > 2 or any(measure(probe, ln, itf) > max_w for ln in item_lines)) and size > 30:
        size -= 4                                    # a long item shrinks to fit 2 lines, never loses words
        itf = _font("heading", size)
        item_lines = _wrap(probe, item.upper(), itf, max_w)
    lines = [(part.upper(), pf, _hex(YELLOW))] + [(ln, itf, (255, 255, 255, 255)) for ln in item_lines]
    text_w = int(max(measure(probe, t, f) for t, f, _ in lines)) + 8
    dot = 11
    w = text_w + TEXT_GAP + 2 * dot + 8
    h = PART_SIZE + 10 + len(item_lines) * int(size * 1.08) + 16
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    dot_y = 6 + PART_SIZE // 2 + 4
    dot_x = w - dot - 4 if side == "left" else dot + 4
    d.ellipse((dot_x - dot - 3, dot_y - dot - 3, dot_x + dot + 3, dot_y + dot + 3), fill=OUTLINE)
    d.ellipse((dot_x - dot, dot_y - dot, dot_x + dot, dot_y + dot), fill=_hex(YELLOW))
    y = 4
    for t, f, col in lines:
        tw = measure(d, t, f)
        x = (dot_x - dot - TEXT_GAP - tw) if side == "left" else (dot_x + dot + TEXT_GAP)
        draw_rich(img, (x, y), t, f, col, stroke=5, stroke_fill=OUTLINE)
        y += PART_SIZE + 10 if f is pf else int(size * 1.08)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out, w, dot_y


# ---------- the narration and when each label pops in ---------------------------------------

def say_text(lab: dict) -> str:
    """What the narrator says for a label: its own "say", or "Part: item."."""
    if lab.get("say"):
        return lab["say"].strip()
    return f"{lab['part'].replace('&', 'and')}: {lab['item']}."


def script(layout: dict) -> str:
    parts = [layout.get("intro", "")] + [say_text(lab) for lab in layout.get("labels", [])] + [layout.get("outro", "")]
    return " ".join(p.strip() for p in parts if p and p.strip())


def _norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def label_times(labels: list[dict], words: list[dict] | None, delay: float) -> list[float]:
    """When each label pops in: the moment the narrator starts saying it (Whisper word times).
    A label whose first word can't be found comes a beat after the one before."""
    if not words:
        return [round(FIRST_AT + i * EVERY, 3) for i in range(len(labels))]
    norm = [_norm(w["w"]) for w in words]
    times, ptr, prev = [], 0, None
    for lab in labels:
        first = next((t for t in map(_norm, say_text(lab).split()) if t), "")
        hit = next((i for i in range(ptr, len(norm)) if norm[i] == first), None)
        if hit is None:
            t = (prev + 1.0) if prev is not None else words[0]["s"] + delay
        else:
            t = words[hit]["s"] + delay
            ptr = hit + 1
        t = round(max(t, prev + 0.3) if prev is not None else t, 3)
        times.append(t)
        prev = t
    return times


# ---------- render contract ---------------------------------------------------------------

def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs. layout: labels (see the module doc), intro / outro (extra
    narration), voice (False = no narrator, labels pop on a beat), subject_x / auto_subject."""
    from .aesthetic import _subject
    from .guide import narrate
    front = title_png(heading, work / "overlay.png")
    labels = place(layout.get("labels") or [])
    voice = narrate(script(layout), work) if labels and layout.get("voice", True) else None
    times = label_times(labels, voice["words"] if voice else None, VOICE_AT)
    # "at" pins a label to the footage (a try-on where the outfit changes): it pops in when that piece is on screen
    times = [round(float(lab["at"]), 3) if lab.get("at") is not None else t for lab, t in zip(labels, times)]
    pngs = []
    for i, lab in enumerate(labels):
        png, w, dot_y = label_png(lab["part"], lab["item"], lab["side"], work / f"label_{i}.png")
        dot_px = lab["x"] * W
        x = round(dot_px - (w - 15) if lab["side"] == "left" else dot_px - 15)
        x = min(max(x, SIDE // 2), W - SIDE // 2 - w)
        pngs.append((png, x, round(lab["y"] * H - dot_y), lab["side"], times[i]))

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, src=None, start=0.0, end=None) -> str:
        from .guide import _crop
        sx = layout.get("subject_x")
        if sx is None and layout.get("auto_subject", True) and src is not None:
            sx = _subject(src, start, end if end is not None else info["duration"], work)
        f = (f"[0:v]fps={fps},{_crop(info, 9 / 16, sx, layout.get('subject_keys'))},scale={W}:{H}:flags=lanczos+accurate_rnd+full_chroma_int"
             + (f",{grade}" if grade else "") + "[s0]")
        last = "s0"
        for i, (_, x, y, side, at) in enumerate(pngs):
            push = -1 if side == "left" else 1                      # slides in from outside, toward the body
            f += (f";[{first_input + i}:v]format=rgba,fade=t=in:st={at:.2f}:d=0.2:alpha=1[l{i}];"
                  f"[{last}][l{i}]overlay='{x}+{push * 40}*pow(max(0,1-(t-{at:.2f})/0.25),3)':{y}:"
                  f"enable='gte(t,{at:.2f})'[s{i + 1}]")
            last = f"s{i + 1}"
        return f + f";[{last}]format=yuv420p[base]"

    inputs: list[str] = []
    for png, *_ in pngs:
        inputs += ["-loop", "1", "-i", str(png)]
    out = {"size": (W, H), "front": front, "inputs": inputs, "filter": filter_, "caption_y": H // 2,
           "header_bottom": SAFE_TOP + 170, "watermark_y": H, "audio_gain": float(layout.get("audio_gain", 0.5)),
           "label_times": times}
    if voice:
        out.update({"voice": voice["voice"], "voice_at": VOICE_AT, "voice_seconds": voice["seconds"],
                    "duck": float(layout.get("duck", DUCK))})
    return out
