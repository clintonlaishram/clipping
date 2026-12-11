"""Layout 3 — "guide": a step-by-step guide card with our narrator and word-by-word subtitles.

    first ~1 s: the gameplay full screen (the hook), then the card:
    ┌──────────────────────┐
    │  MATCHING MERMAID    │  bold title, one key word in colour (mark it *like this*, or it's picked)
    │       OUTFIT         │
    │ ┌──────────────────┐ │
    │ │    gameplay      │ │  a big 4:3 window, centred on the player's character
    │ │  ▌And the best▐  │ │  the narrator's words, 1-3 at a time, white on a pink box
    │ └──────────────────┘ │
    │   (GTC) @handle      │  our badge
    └──────────────────────┘

The narration is our own voice (the macOS narrator from commentary.tts) reading layout["script"];
Whisper times every word for the subtitles, and the game sound ducks under the voice.
For "how to get X" guides: outfits, stores, unlocks, tattoos, locations.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path

from PIL import Image, ImageDraw

from .brand import SAFE_TOP, SIDE, _font, _hex, _plain_font, _soft_shadow, _wrap, draw_rich, measure
from .config import settings

log = logging.getLogger("gtc.guide")

W, H = 1080, 1920
WIN_Y = 560                       # the gameplay window: full width, 4:3
WIN_H = 810
BADGE_Y = WIN_Y + WIN_H + 46
HOOK = 1.5                        # seconds of full-screen gameplay first (≈1 s shows after the loop trim)
VOICE_AT = 0.35                   # the narrator starts this far in
STOP = {"GTA", "6", "VI", "THE", "A", "AN", "IN", "OF", "TO", "AND", "FOR", "ON", "AT", "WITH", "YOUR", "YOU",
        "HOW", "GET", "THIS", "THAT", "IS", "IT", "MY", "FREE", "BEST", "NEW"}


# ---------- title + badge (the card's own graphics) --------------------------

def key_word(heading: str, highlight: str | None = None) -> tuple[str, str | None]:
    """(heading without *markup*, the word to colour). *word* in the heading wins, then the
    highlight given, then the longest word that isn't a filler or "GTA 6"."""
    m = re.search(r"\*([^*]+)\*", heading)
    clean = re.sub(r"\*([^*]+)\*", r"\1", heading).strip()
    if m:
        return clean, m.group(1).strip().upper()
    if highlight:
        return clean, highlight.strip().upper()
    words = [re.sub(r"[^\w$']", "", w).upper() for w in clean.split()]
    cands = [w for w in words if w and w not in STOP and not w.isdigit()]
    return clean, (max(cands, key=len) if cands else None)


def card_png(heading: str, out: Path, highlight: str | None = None) -> Path:
    """Title (white caps, one word cyan) above the window and our badge under it, on black."""
    c = settings()["brand"]["colors"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    d = ImageDraw.Draw(img)
    text, key = key_word(heading, highlight)
    text = text.upper().replace("GTA 6", "GTA\x006")
    text = re.sub(r" (?=[^\w\s]+$)", "\x00", text)
    top, bottom = SAFE_TOP + 40, WIN_Y - 34
    max_w = W - 2 * SIDE
    for size in range(112, 54, -6):
        font = _font("heading", size)
        lines = [ln.replace("\x00", " ") for ln in _wrap(d, text, font, max_w)]
        if len(lines) <= 3 and all(measure(d, ln, font) <= max_w for ln in lines) \
                and int(size * 1.06) * len(lines) <= bottom - top:
            break
    line_h = int(font.size * 1.06)
    y = top + max(0, (bottom - top - line_h * len(lines)) // 2)
    for ln in lines:
        words = ln.split(" ")
        space = measure(d, " ", font)
        total = sum(measure(d, w, font) for w in words) + space * (len(words) - 1)
        x = (W - total) / 2
        for w in words:
            hot = key and re.sub(r"[^\w$']", "", w) == key
            draw_rich(img, (x, y), w, font, _hex(c["cyan"]) if hot else (255, 255, 255, 255), stroke=4,
                      stroke_fill=(0, 0, 0, 255))
            x += measure(d, w, font) + space
        y += line_h
    _badge(img, BADGE_Y)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def _badge(img: Image.Image, y: int) -> None:
    """Our channel badge: a small round GTC logo + the handle, in a dark pill, centred."""
    s = settings()
    c = s["brand"]["colors"]
    d = ImageDraw.Draw(img)
    handle = s["brand"]["handle"]
    hf = _plain_font(34)
    av = 62
    w = av + 18 + int(measure(d, handle, hf)) + 44
    x0 = (W - w) // 2
    box = (x0, y, x0 + w, y + av + 16)
    _soft_shadow(img, box, radius=(av + 16) // 2, alpha=120, blur=10, dy=4)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle(box, radius=(av + 16) // 2, fill=(22, 22, 32, 255), outline=(255, 255, 255, 40), width=2)
    ax, ay = x0 + 8, y + 8
    d.ellipse((ax, ay, ax + av, ay + av), fill=_hex(c["dark"]), outline=_hex(c["pink"]), width=4)
    mono = _font("heading", 26)
    tw = d.textlength("GTC", font=mono)
    d.text((ax + (av - tw) / 2, ay + (av - 31) / 2), "GTC", font=mono, fill=_hex(c["cyan"]))
    d.text((ax + av + 18, y + (av + 16 - 40) / 2), handle, font=hf, fill=(235, 235, 245, 255))


# ---------- the narrator ------------------------------------------------------

def narrate(script: str, work: Path) -> dict:
    """Our narrator reads the script → voice.wav, and Whisper times every word.
    Cached by the script text, so re-renders don't redo it. Returns {"voice", "words", "seconds"}."""
    from . import commentary, transcribe
    key = hashlib.sha1(f"{script}|{commentary.pick_voice()}|{commentary.cfg()}".encode()).hexdigest()[:12]
    voice = work / f"voice_{key}.wav"
    timing = work / f"voice_{key}.json"
    if voice.exists() and timing.exists():
        return {"voice": voice, **json.loads(timing.read_text())}
    commentary.tts(script, voice)
    tr = transcribe.transcribe(voice, language="en")
    data = {"words": tr["words"], "seconds": commentary.duration(voice)}
    timing.write_text(json.dumps(data))
    return {"voice": voice, **data}


def caption_chunks(words: list[dict], delay: float) -> dict:
    """Whisper's words → the subtitle chunks (1-3 words), shifted to when the voice starts.
    A number or a lone symbol joins the word before it, so "GTA 6" / "$70,000 cash" never split."""
    from .captions import chunk_words
    merged: list[dict] = []
    for w in words:
        bare = re.sub(r"[^\w$]", "", w["w"])
        if merged and (bare.isdigit() or not bare) and w["s"] - merged[-1]["e"] < 0.35:
            merged[-1] = {**merged[-1], "w": f"{merged[-1]['w']} {w['w']}", "e": w["e"]}
        else:
            merged.append(dict(w))
    shifted = [{"w": w["w"], "s": round(w["s"] + delay, 3), "e": round(w["e"] + delay, 3), "sev": None}
               for w in merged]
    return {"chunks": chunk_words(shifted, max_words=3), "bleeps": [], "lang": "en"}


# ---------- render contract ------------------------------------------------------

def _crop(info: dict, aspect: float, subject: float | None, keys: list | None = None) -> str:
    """A crop of the source to `aspect` (w/h), centred on the subject (0-1 of the width).
    keys: [[t, subject], ...] (t = seconds into the clip) — the crop jumps to each new position at
    its time, for a subject that moves between shots (e.g. #163)."""
    sw, sh = info["width"], info["height"]
    if sw / sh >= aspect:
        cw = sh * aspect
        off = lambda s: min(max((s if s is not None else 0.5) * sw - cw / 2, 0), sw - cw)
        if keys:
            ks = sorted((float(t), float(s)) for t, s in keys)
            expr = f"{off(ks[-1][1]):.1f}"
            for t, s in reversed(ks[:-1]):
                nxt = ks[ks.index((t, s)) + 1][0]
                expr = f"if(lt(t,{nxt:.3f}),{off(s):.1f},{expr})"
            return f"crop={cw:.0f}:{sh}:'{expr}':0"
        return f"crop={cw:.0f}:{sh}:{off(subject):.1f}:0"
    ch = sw / aspect
    return f"crop={sw}:{ch:.0f}:0:{(sh - ch) / 2:.1f}"


def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs. layout: script (the narration), highlight (title word),
    subject_x / auto_subject (as in the aesthetic layout), hook (seconds of full screen first)."""
    from .aesthetic import _subject
    hook = float(layout.get("hook", HOOK))
    card = card_png(heading, work / "card.png", layout.get("highlight"))
    blank = work / "overlay.png"                       # the card brings its own graphics
    Image.new("RGBA", (W, H), (0, 0, 0, 0)).save(blank)
    voice = narrate(layout["script"], work) if layout.get("script") else None

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, src=None, start=0.0, end=None) -> str:
        sx = layout.get("subject_x")
        if sx is None and layout.get("auto_subject", True) and src is not None:
            sx = _subject(src, start, end if end is not None else info["duration"], work)
        g = f",{grade}" if grade else ""
        lz = "flags=lanczos+accurate_rnd+full_chroma_int"
        return (f"[0:v]fps={fps},split=2[g_full][g_win];"
                f"[g_full]{_crop(info, 9 / 16, sx)},scale={W}:{H}:{lz}{g}[full];"
                f"[g_win]{_crop(info, 4 / 3, sx)},scale={W}:{WIN_H}:{lz}{g}[win];"
                f"[{first_input}:v]format=rgba[cardbg];"
                f"[cardbg][win]overlay=0:{WIN_Y}:shortest=1[card];"
                f"[card][full]overlay=0:0:enable='lt(t,{hook:.2f})',format=yuv420p[base]")

    out = {"size": (W, H), "front": blank, "inputs": ["-loop", "1", "-i", str(card)], "filter": filter_,
           "caption_y": WIN_Y + WIN_H - 105, "header_bottom": WIN_Y, "watermark_y": H, "audio_gain": 1.0,
           "caption_style": "box"}
    if voice:
        out.update({"voice": voice["voice"], "voice_at": VOICE_AT,
                    "captions": caption_chunks(voice["words"], VOICE_AT), "voice_seconds": voice["seconds"]})
    return out
