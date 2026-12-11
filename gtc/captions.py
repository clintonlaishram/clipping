"""Phase 4 — Animated word-by-word captions, translation and auto-bleep.

prepare():  words (from Whisper) → caption chunks in the display language
            (English for World Heist clips, Hinglish for Hindi) + bleep windows.
render_sequence(): chunks → PNG frames + an ffmpeg concat list (one overlay input),
            with the spoken word highlighted and a small "pop" on each new word.
"""

from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont

from . import ROOT, ranker
from .brand import _hex, strip_emoji
from .config import settings

LEVELS = {"light": {"slur"}, "medium": {"slur", "strong"}, "strict": {"slur", "strong", "mild"}}
TARGET = {"hi": "Hinglish (Hindi written in Latin letters, natural and casual)", "default": "English"}

STRIP_H = 300          # height of one caption strip image
POP = 0.08             # seconds of the enlarged "pop" when a word appears


# ---------- swear detection --------------------------------------------

def _norm(w: str) -> str:
    w = unicodedata.normalize("NFKD", w.lower())
    w = "".join(c for c in w if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", w)


@lru_cache
def word_lists() -> dict[str, set[str]]:
    with open(ROOT / "config" / "bleep_words.yaml", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return {k: {_norm(w) for w in v or []} for k, v in data.items()}


def severity(word: str, extra_strong: set[str] = frozenset()) -> str | None:
    n = _norm(word)
    if not n:
        return None
    lists = dict(word_lists())
    lists["strong"] = lists.get("strong", set()) | {_norm(w) for w in extra_strong}
    for sev in ("slur", "strong", "mild"):
        for entry in lists.get(sev, ()):
            if n == entry or (len(entry) >= 4 and n.startswith(entry)):
                return sev
    return None


def censor(word: str) -> str:
    letters = [i for i, c in enumerate(word) if c.isalnum()]
    if len(letters) <= 1:
        return word
    keep = letters[0]
    return "".join(c if (i == keep or not c.isalnum()) else "*" for i, c in enumerate(word))


# ---------- chunking ---------------------------------------------------

def chunk_words(words: list[dict], max_words: int = 3, max_gap: float = 0.6) -> list[dict]:
    chunks, cur = [], []
    for i, w in enumerate(words):
        brk = cur and (len(cur) >= max_words or w["s"] - cur[-1]["e"] > max_gap
                       or cur[-1]["w"][-1:] in ".?!,")
        if brk:
            chunks.append(cur)
            cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    return [{"start": c[0]["s"], "end": c[-1]["e"], "words": c} for c in chunks]


def phrases(words: list[dict], max_gap: float = 0.7, max_words: int = 12) -> list[list[dict]]:
    out, cur = [], []
    for w in words:
        if cur and (w["s"] - cur[-1]["e"] > max_gap or len(cur) >= max_words
                    or cur[-1]["w"][-1:] in ".?!"):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def _spread(text_words: list[str], start: float, end: float) -> list[dict]:
    """Translated words get evenly spread timing across the original phrase."""
    n = max(1, len(text_words))
    step = max(0.12, (end - start) / n)
    return [{"w": t, "s": round(start + i * step, 2), "e": round(min(end, start + (i + 1) * step), 2)}
            for i, t in enumerate(text_words)]


# ---------- the caption pass ------------------------------------------

TRANSLATE_SYSTEM = """You write burned-in subtitles for short gaming clips (GTA VI streamers). \
You get the streamer's speech as numbered phrases, each word numbered. For each phrase:
- text: a subtitle translation into {target}. Short, punchy, natural spoken style, keep the \
energy (screams stay screams: "NO NO NO!"). Keep names. Never add content that wasn't said. \
Write swear words in full — censoring is done later.
- bad: indices of words in the ORIGINAL phrase that are swear words, insults or slurs, with \
severity "mild" (damn/shit level), "strong" (f-word level, insults about mothers etc.) or \
"slur" (hateful slurs). Empty list if none."""

TRANSLATE_SCHEMA = {
    "type": "object",
    "properties": {"phrases": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "i": {"type": "integer"},
            "text": {"type": "string"},
            "bad": {"type": "array", "items": {
                "type": "object",
                "properties": {"word": {"type": "integer"},
                               "severity": {"type": "string", "enum": ["mild", "strong", "slur"]}},
                "required": ["word", "severity"], "additionalProperties": False}},
        },
        "required": ["i", "text", "bad"], "additionalProperties": False}}},
    "required": ["phrases"], "additionalProperties": False,
}


def prepare(words: list[dict], lang: str | None, extra_words: set[str] = frozenset(),
            ask=None) -> dict:
    """→ {"chunks": [...], "bleeps": [{"s","e","sev"}], "lang": display_lang}"""
    ask = ask or ranker.ask
    if not words:
        return {"chunks": [], "bleeps": [], "lang": lang}
    flagged: dict[int, str] = {}
    for i, w in enumerate(words):
        sev = severity(w["w"], extra_words)
        if sev:
            flagged[i] = sev

    if not lang or lang == "en":
        display = [dict(w, sev=flagged.get(i)) for i, w in enumerate(words)]
        out_lang = "en"
    else:
        target = TARGET.get(lang, TARGET["default"])
        ph = phrases(words)
        index = []                       # phrase word → global word index
        g = 0
        lines = []
        for pi, p in enumerate(ph):
            idx = list(range(g, g + len(p)))
            index.append(idx)
            g += len(p)
            numbered = " ".join(f"{k}:{w['w']}" for k, w in enumerate(p))
            lines.append(f"<phrase i=\"{pi}\" t=\"{p[0]['s']:.1f}-{p[-1]['e']:.1f}\">{numbered}</phrase>")
        data = ask(TRANSLATE_SYSTEM.format(target=target),
                   f"Stream language: {lang}\n" + "\n".join(lines), TRANSLATE_SCHEMA,
                   label="captions") or {"phrases": []}
        by_i = {p["i"]: p for p in data["phrases"]}
        display = []
        for pi, p in enumerate(ph):
            tr = by_i.get(pi)
            for b in (tr or {}).get("bad", []):
                if 0 <= b["word"] < len(p):
                    gi = index[pi][b["word"]]
                    flagged[gi] = max(flagged.get(gi, "mild"), b["severity"],
                                      key=["mild", "strong", "slur"].index)
            text = (tr or {}).get("text") or " ".join(w["w"] for w in p)
            for w in _spread(text.split(), p[0]["s"], p[-1]["e"]):
                w["sev"] = severity(w["w"], extra_words)
                display.append(w)
        out_lang = "hinglish" if lang == "hi" else "en"

    bleeps = [{"s": words[i]["s"], "e": words[i]["e"], "sev": sev} for i, sev in sorted(flagged.items())]
    return {"chunks": chunk_words(display), "bleeps": bleeps, "lang": out_lang}


def bleep_windows(prepared: dict, level: str) -> list[list[float]]:
    allowed = LEVELS.get(level, LEVELS["medium"])
    return [[b["s"], b["e"]] for b in prepared.get("bleeps", []) if b["sev"] in allowed]


# ---------- rendering --------------------------------------------------

def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(settings()["brand"]["fonts"]["body"], size)


def _strip(words: list[str], active: int, scale: float, level: str) -> Image.Image:
    c = settings()["brand"]["colors"]
    W = settings()["video"]["width"]
    img = Image.new("RGBA", (W, STRIP_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    size = 88
    shown = [w.upper() for w in words]
    while size > 44:
        f = _font(size)
        if sum(d.textlength(w, font=f) for w in shown) + 22 * (len(shown) - 1) <= W - 120:
            break
        size -= 4
    f = _font(int(size * scale))
    gap = 22 * scale
    total = sum(d.textlength(w, font=f) for w in shown) + gap * (len(shown) - 1)
    x = (W - total) / 2
    y = (STRIP_H - f.size) / 2
    for i, w in enumerate(shown):
        color = _hex(c["orange"]) if i == active else _hex(c["white"])
        d.text((x, y), w, font=f, fill=color, stroke_width=max(6, f.size // 10),
               stroke_fill=(0, 0, 0, 255))
        x += d.textlength(w, font=f) + gap
    return img


def _strip_box(words: list[str], active: int, scale: float, level: str) -> Image.Image:
    """Guide-card subtitles: the chunk in white bold sentence case on a pink rounded box
    (the box pops a little bigger when each new word comes in)."""
    c = settings()["brand"]["colors"]
    W = settings()["video"]["width"]
    img = Image.new("RGBA", (W, STRIP_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    text = " ".join(words)
    size = 62
    while size > 36 and d.textlength(text, font=_font(size)) > W - 200:
        size -= 4
    f = _font(int(size * scale))
    tw = d.textlength(text, font=f)
    px, py = int(26 * scale), int(14 * scale)
    x0, y0 = (W - tw) / 2 - px, (STRIP_H - f.size) / 2 - py
    d.rounded_rectangle((x0, y0, x0 + tw + 2 * px, y0 + f.size + 2 * py + 6), radius=int(16 * scale),
                        fill=_hex(c["pink"], 240))
    d.text(((W - tw) / 2, (STRIP_H - f.size) / 2), text, font=f, fill=_hex(c["white"]))
    return img


def _strip_word(words: list[str], active: int, scale: float, level: str) -> Image.Image:
    """Fast-find key words: ONE big word, yellow or cyan (picked by the word, so neighbours vary),
    heavy dark outline; it pops in slightly bigger."""
    from .brand import _font as brand_font
    c = settings()["brand"]["colors"]
    W = settings()["video"]["width"]
    img = Image.new("RGBA", (W, STRIP_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    text = " ".join(words).upper()
    size = 130
    while size > 60 and d.textlength(text, font=brand_font("heading", size)) > W - 140:
        size -= 6
    f = brand_font("heading", int(size * scale))
    tw = d.textlength(text, font=f)
    color = _hex("#FFD23F") if sum(map(ord, text)) % 2 else _hex(c["cyan"])
    d.text(((W - tw) / 2, (STRIP_H - f.size) / 2), text, font=f, fill=color, stroke_width=max(7, f.size // 12),
           stroke_fill=(10, 6, 22, 255))
    return img


def _strip_plain(words: list[str], active: int, scale: float, level: str) -> Image.Image:
    """Story-guide captions: 1-3 words, plain white bold caps with a heavy black outline, centred."""
    from .brand import _font as brand_font
    W = settings()["video"]["width"]
    img = Image.new("RGBA", (W, STRIP_H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    text = " ".join(words).upper()
    size = 92
    while size > 56 and d.textlength(text, font=brand_font("heading", size)) > W - 160:
        size -= 4
    f = brand_font("heading", int(size * scale))
    tw = d.textlength(text, font=f)
    d.text(((W - tw) / 2, (STRIP_H - f.size) / 2), text, font=f, fill=(255, 255, 255, 255),
           stroke_width=max(6, f.size // 13), stroke_fill=(0, 0, 0, 255))
    return img


STYLES = {"pop": None, "box": _strip_box, "word": _strip_word, "plain": _strip_plain}   # pop = the classic captions (_strip)


def render_sequence(prepared: dict, duration: float, out_dir: Path, level: str = "medium",
                    style: str = "pop") -> Path | None:
    """Writes caption PNGs + concat list; returns the list path (or None if no captions).
    style: "pop" (big caps, the spoken word in orange) or "box" (guide subtitles on a pink box)."""
    strip = STYLES.get(style) or _strip
    chunks = prepared.get("chunks") or []
    if not chunks:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("cap_*.png"):
        old.unlink()
    blank = out_dir / "cap_blank.png"
    Image.new("RGBA", (settings()["video"]["width"], STRIP_H), (0, 0, 0, 0)).save(blank)
    allowed = LEVELS.get(level, LEVELS["medium"])

    def shown_word(w):
        txt = strip_emoji(w["w"]) or w["w"]
        return censor(txt) if w.get("sev") in allowed else txt

    entries: list[tuple[Path, float]] = []
    t = 0.0
    n = 0
    for ci, ch in enumerate(chunks):
        words = ch["words"]
        nxt = chunks[ci + 1]["start"] if ci + 1 < len(chunks) else duration
        end = min(nxt, ch["end"] + 0.35, duration)
        start = max(ch["start"], t)
        if start >= duration:
            break
        if start > t + 0.01:
            entries.append((blank, start - t))
        texts = [shown_word(w) for w in words]
        for wi, w in enumerate(words):
            ws = max(w["s"], start) if wi else start
            we = words[wi + 1]["s"] if wi + 1 < len(words) else end
            we = min(max(we, ws + 0.05), end)
            if we <= ws:
                continue
            pop = min(POP, (we - ws) / 2)
            for scale, dur in ((1.12, pop), (1.0, we - ws - pop)):
                if dur <= 0.005:
                    continue
                p = out_dir / f"cap_{n:04d}.png"
                strip(texts, wi, scale, level).save(p)
                entries.append((p, dur))
                n += 1
        t = end
    if t < duration:
        entries.append((blank, duration - t))
    lst = out_dir / "captions.txt"
    with open(lst, "w") as f:
        f.write("ffconcat version 1.0\n")
        for p, dur in entries:
            f.write(f"file '{p.name}'\nduration {dur:.3f}\n")
        f.write(f"file '{entries[-1][0].name}'\n")   # concat demuxer needs the last file twice
    return lst
