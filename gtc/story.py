"""Layout 6 — "voice-led story guide": a big window, black bands, our narrator tells it like a secret.

    ┌──────────────────────┐
    │                      │  black band (optional tiny handle)
    │┌────────────────────┐│
    ││                    ││
    ││  gameplay, 4:5     ││  centred on the player
    ││    "$1.2 MILLION"  ││  1-3 words at a time, white with a black outline, on the gameplay
    ││                    ││
    │└────────────────────┘│
    │                      │  black band
    └──────────────────────┘

No title: the narration is the hook. layout["script"] should open on the payoff (the number, the
car, the place) by 3 s, walk through the steps, and end on a short question ("Would you drive this
every day?") — the reel loops, so the question runs straight back into the hook.
For "how to get X": watches, secret cars, money spots, hidden outfits, unlocks, routes.
"""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw

from .brand import _font, measure

W, H = 1080, 1920
WIN_W, WIN_H = 1080, 1350                 # 4:5
WIN_Y = (H - WIN_H) // 2                  # 285 px black bands top and bottom
CAP_Y = WIN_Y + WIN_H // 2 + 120          # just under the middle of the gameplay
VOICE_AT = 0.3
DUCK = 0.3                                # the game while our narrator talks (as in Layout 5)
WEAK = set("""a an the and or but so of to in on at by for with from into onto over as than
is are was were be my our their his her your its""".split())    # words a caption shouldn't end on


def _weak(w: dict) -> bool:
    return re.sub(r"[^\w']", "", w["w"]).lower() in WEAK


def _split_phrase(ph: list[dict], max_words: int) -> list[list[dict]]:
    """The best cut of one phrase into 1-3 word captions (4 only to keep a phrase together, e.g.
    "and the palm trees"): few chunks, none ending on a small word, no lone words."""
    n = len(ph)
    best = [(0.0, [])] + [(float("inf"), [])] * n
    for i in range(1, n + 1):
        for k in range(1, min(max_words + 1, i) + 1):
            j = i - k
            cost = (best[j][0] + 1 + (4 if _weak(ph[i - 1]) else 0) + (3 if k == 1 and n > 1 else 0)
                    + (2 if k > max_words else 0))
            if cost < best[i][0]:
                best[i] = (cost, best[j][1] + [ph[j:i]])
    return best[n][1]


def phrase_chunks(words: list[dict], delay: float, max_words: int = 3) -> dict:
    """Whisper's words → 1-3 word captions that read as phrases: split at punctuation, then each phrase
    cut so no caption ends on a small word ("the", "in", "and") and no word stands alone; numbers stay
    with their word ("GTA 6"); trailing commas/full stops are dropped (? and ! stay)."""
    merged: list[dict] = []
    for w in words:
        bare = re.sub(r"[^\w$]", "", w["w"])
        if merged and (bare.isdigit() or not bare) and w["s"] - merged[-1]["e"] < 0.35 \
                and not re.search(r"[.,!?;:]$", merged[-1]["w"]):
            merged[-1] = {**merged[-1], "w": f"{merged[-1]['w']} {w['w']}", "e": w["e"]}
        else:
            merged.append(dict(w))
    phrases, cur = [], []
    for w in merged:
        cur.append(w)
        if re.search(r"[.,!?;:]$", w["w"]):
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)
    groups = [g for ph in phrases for g in _split_phrase(ph, max_words)]
    chunks = []
    for g in groups:
        if not g:
            continue
        ws = [{"w": re.sub(r"[.,;:]+$", "", x["w"]), "s": round(x["s"] + delay, 3), "e": round(x["e"] + delay, 3),
               "sev": None} for x in g]
        chunks.append({"start": ws[0]["s"], "end": ws[-1]["e"], "words": ws})
    for a, b in zip(chunks, chunks[1:]):                 # hold each caption until the next (no flicker)
        if b["start"] - a["end"] < 0.6:
            a["end"] = b["start"]
    return {"chunks": chunks, "bleeps": [], "lang": "en"}


def front_png(handle: str | None, out: Path) -> Path:
    """The black bands (the window is a transparent hole), with an optional small handle in the bottom one."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    img.paste((0, 0, 0, 0), (0, WIN_Y, W, WIN_Y + WIN_H))
    if handle:
        d = ImageDraw.Draw(img)
        f = _font("body", 30)
        tw = measure(d, handle, f)
        d.text(((W - tw) / 2, WIN_Y + WIN_H + (H - WIN_Y - WIN_H - f.size) / 2), handle, font=f,
               fill=(255, 255, 255, 150))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs. layout: script (the narration, payoff first, question last),
    handle (optional text in the bottom band), duck, subject_x / auto_subject. `heading` is not drawn
    (it's the post's caption); there's no title on screen."""
    from .aesthetic import _subject
    from .guide import narrate
    front = front_png(layout.get("handle"), work / "overlay.png")
    voice = narrate(layout["script"], work) if layout.get("script") else None

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, src=None, start=0.0, end=None) -> str:
        from .guide import _crop
        sx = layout.get("subject_x")
        if sx is None and layout.get("auto_subject", True) and src is not None:
            sx = _subject(src, start, end if end is not None else info["duration"], work)
        return (f"[0:v]fps={fps},{_crop(info, WIN_W / WIN_H, sx)},"
                f"scale={WIN_W}:{WIN_H}:flags=lanczos+accurate_rnd+full_chroma_int"
                + (f",{grade}" if grade else "")
                + f",pad={W}:{H}:0:{WIN_Y}:black,format=yuv420p[base]")

    out = {"size": (W, H), "front": front, "inputs": [], "filter": filter_, "caption_y": CAP_Y,
           "header_bottom": WIN_Y, "watermark_y": H, "audio_gain": float(layout.get("audio_gain", 1.0)),
           "caption_style": "plain"}
    if voice:
        out.update({"voice": voice["voice"], "voice_at": VOICE_AT, "voice_seconds": voice["seconds"],
                    "captions": phrase_chunks(voice["words"], VOICE_AT),
                    "duck": float(layout.get("duck", DUCK))})
    return out
