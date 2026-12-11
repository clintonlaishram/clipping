"""Layout 4 — "fast find": a find with a place on the map, told fast.

    ┌──────────────────────┐
    │  THIS WHALE IN GTA 6 │  2-line hook title, fixed: line 1 white, line 2 pink ("Line 1 | Line 2")
    │    IS A LOOT BOX     │
    │                      │
    │   full-screen crop   │  the gameplay fills the screen, centred on the player
    │                      │
    │       METEORITE      │  one big key word at a time (yellow / cyan), timed to our narrator
    │                      │
    │ GELLHORN RACEWAY BEACH│ the location card near the end (yellow name, white area line)
    │ KELLY COUNTY · S-W SIDE│
    └──────────────────────┘

Our own narrator (commentary.tts) reads layout["script"]; only the key words are shown (fillers
like "the", "and", "you" are skipped), one at a time, each until the next key word.
For secrets, easter eggs, hidden items, free cars, unlocks: anything with a spot on the map.
"""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from .brand import SAFE_TOP, SIDE, _font, _hex, _wrap, draw_rich, measure
from .config import settings

W, H = 1080, 1920
WORD_Y = 1180                     # the key word's centre line
CARD_Y = 1330                     # top of the location card (clear of Instagram's bottom text)
CARD_FOR = 6.0                    # the card shows for the last this-many seconds (or from location.at)
FILLER = set("""a an the and or but so of to in on at by for with from into onto over under up down out off
this that these those it its it's is are was were be been being am do does did done have has had having
i you your you're we our they them their he she his her him me my mine us
just really very then than there here what which who when where how why if because as about
can could will would should may might must shall get got gets go goes going gonna wanna let lets
not no yes all any some more most much many one two also too only even still like""".split())
COLORS = ("yellow", "cyan")


# ---------- the title and the location card ------------------------------------------

def title_lines(heading: str) -> tuple[str, str]:
    """'Line one | line two' → two lines; without '|', the words are split in two halves."""
    if "|" in heading:
        a, b = heading.split("|", 1)
        return a.strip(), b.strip()
    words = heading.split()
    cut = max(1, (len(words) + 1) // 2)
    if cut < len(words) and words[cut - 1].upper() == "GTA" and words[cut].upper() in ("6", "VI"):
        cut += 1                                         # never split "GTA 6"
    return " ".join(words[:cut]), " ".join(words[cut:])


def front_png(heading: str, out: Path) -> Path:
    """The 2-line hook title at the top (bold caps, dark outline; line 2 in pink)."""
    c = settings()["brand"]["colors"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lines = [ln.upper() for ln in title_lines(heading) if ln]
    max_w = W - 2 * SIDE
    size = 92
    while size > 50 and any(measure(d, ln, _font("heading", size)) > max_w for ln in lines):
        size -= 4
    font = _font("heading", size)
    y = SAFE_TOP + 40
    for i, ln in enumerate(lines):
        lw = measure(d, ln, font)
        col = _hex(c["pink"]) if i == 1 else (255, 255, 255, 255)
        draw_rich(img, ((W - lw) / 2, y), ln, font, col, stroke=7, stroke_fill=(10, 6, 22, 255))
        y += int(size * 1.08)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def card_png(name: str, area: str, out: Path) -> Path:
    """The location card: the place in yellow, the area under it in white, on a soft dark band."""
    c = settings()["brand"]["colors"]
    img = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
    band = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(band).rounded_rectangle((SIDE - 10, 20, W - SIDE + 10, 240), radius=26, fill=(0, 0, 0, 150))
    img.alpha_composite(band.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(img)
    pin = "📍 "
    big = _font("heading", 76)
    lines = _wrap(d, pin + name.upper(), big, W - 2 * SIDE)
    if len(lines) > 1:
        big = _font("heading", 60)
    t1 = pin + name.upper()
    lw = measure(d, t1, big)
    draw_rich(img, ((W - lw) / 2, 50), t1, big, _hex("#FFD23F"), stroke=6, stroke_fill=(10, 6, 22, 255))
    small = _font("body", 34)
    t2 = area.upper()
    lw2 = measure(d, t2, small)
    draw_rich(img, ((W - lw2) / 2, 50 + big.size + 18), t2, small, (255, 255, 255, 255), stroke=4,
              stroke_fill=(10, 6, 22, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


# ---------- key words ------------------------------------------------------------------

def key_words(words: list[dict], delay: float) -> dict:
    """Whisper's words → one chunk per key word (fillers skipped), each shown until the next.
    Numbers join the word before them ("GTA 6", "$70,000")."""
    keep: list[dict] = []
    for w in words:
        bare = re.sub(r"[^\w$']", "", w["w"]).lower()
        if not bare:
            continue
        if keep and (bare.isdigit() or bare.startswith("$")) and w["s"] - keep[-1]["e"] < 0.35 \
                and keep[-1]["w"].rstrip(".,!?").upper() in ("GTA", "PART", "CHAPTER", "LEVEL"):
            keep[-1] = {**keep[-1], "w": f"{keep[-1]['w']} {w['w']}", "e": w["e"]}
            continue
        if bare in FILLER or (len(bare) < 3 and not bare.isdigit()):
            continue
        keep.append(dict(w))
    chunks = []
    for i, w in enumerate(keep):
        text = re.sub(r"[.,!?;:]+$", "", w["w"]).upper()
        s = round(w["s"] + delay, 3)
        e = round((keep[i + 1]["s"] if i + 1 < len(keep) else w["e"] + 0.6) + delay, 3)
        chunks.append({"start": s, "end": e, "words": [{"w": text, "s": s, "e": e, "sev": None}]})
    return {"chunks": chunks, "bleeps": [], "lang": "en"}


# ---------- render contract ---------------------------------------------------------------

def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs. layout: script (the narration), location {name, area, at}
    (at = seconds from the clip start when the card appears; default: the last CARD_FOR seconds),
    subject_x / auto_subject (where the player is)."""
    from .aesthetic import _subject
    from .guide import narrate
    front = front_png(heading, work / "overlay.png")
    loc = layout.get("location") or {}
    card = card_png(loc["name"], loc.get("area", ""), work / "location.png") if loc.get("name") else None
    voice = narrate(layout["script"], work) if layout.get("script") else None
    delay = 0.3

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, src=None, start=0.0, end=None) -> str:
        from .guide import _crop
        dur = (end if end is not None else info["duration"]) - start
        sx = layout.get("subject_x")
        if sx is None and layout.get("auto_subject", True) and src is not None:
            sx = _subject(src, start, end if end is not None else info["duration"], work)
        f = (f"[0:v]fps={fps},{_crop(info, 9 / 16, sx)},scale={W}:{H}:flags=lanczos+accurate_rnd+full_chroma_int"
             + (f",{grade}" if grade else ""))
        if not card:
            return f + ",format=yuv420p[base]"
        at = float(loc.get("at", max(1.0, dur - CARD_FOR)))
        return (f + "[game];"
                f"[{first_input}:v]format=rgba,fade=t=in:st={at:.2f}:d=0.25:alpha=1[loc];"
                f"[game][loc]overlay=0:'{CARD_Y}+40*pow(max(0,1-(t-{at:.2f})/0.3),3)':"
                f"enable='gte(t,{at:.2f})',format=yuv420p[base]")

    out = {"size": (W, H), "front": front, "inputs": (["-loop", "1", "-i", str(card)] if card else []),
           "filter": filter_, "caption_y": WORD_Y, "header_bottom": SAFE_TOP + 240, "watermark_y": H,
           "audio_gain": 1.0, "caption_style": "word"}
    if voice:
        out.update({"voice": voice["voice"], "voice_at": delay, "captions": key_words(voice["words"], delay),
                    "voice_seconds": voice["seconds"]})
    return out
