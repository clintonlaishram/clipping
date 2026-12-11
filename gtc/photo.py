"""Instagram/Facebook photo meme posts (the big GTA meme-page format):

    setup line (black on white)
    a clean gameplay still (webcam cropped out — never blurred)
    our page card: avatar, name, handle, and the streamer's real reaction as the punchline

1080×1350 (4:5, the tallest feed photo). Made from a clip that is already rendered, so it costs
one ffmpeg frame grab. Only real gameplay frames — never generated pictures of people.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from .brand import SIDE, _font, _hex, _plain_font, _wrap, draw_rich
from .config import settings
from .render import clean_crop

W, H = 1080, 1350
PAD = 56


def punchline(clip) -> str:
    """Our own breakdown line (context the frame doesn't show) — else the streamer's words (English)."""
    m = json.loads(clip["moment_json"] or "{}") if clip["moment_json"] else {}
    if m.get("breakdown"):
        return m["breakdown"].strip()
    q = (m.get("quote_en") or m.get("quote") or "").strip()
    if not q:
        return ""
    q = q.split("...")[0].strip() if len(q) > 90 else q
    if len(q) > 90:
        q = q[:87].rsplit(" ", 1)[0] + "…"
    return f"“{q.strip(' .')}”"


def grab_frame(clip, out: Path) -> Image.Image:
    """A full source frame at the clip's punch moment (or its middle)."""
    start, end = clip["raw_start"] or 0, clip["raw_end"] or 0
    t = start + (clip["punch_at"] if clip["punch_at"] is not None else max(0.0, (end - start) / 2))
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{t:.2f}", "-i", str(clip["raw_path"]),
                    "-frames:v", "1", str(out)], check=True)
    return Image.open(out).convert("RGB")


def make_photo(frame: Image.Image, cam, top_text: str, punch: str, credit: str, out: Path) -> Path:
    s = settings()
    c = s["brand"]["colors"]
    img = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    d = ImageDraw.Draw(img)
    inner = W - 2 * PAD

    # 1) setup line
    for size in range(50, 34, -4):
        font = _plain_font(size)
        lines = _wrap(d, top_text, font, inner)
        if len(lines) <= 2:
            break
    y = PAD
    for line in lines[:2]:
        draw_rich(img, (PAD, y), line, font, (15, 15, 20, 255))
        y += int(font.size * 1.25)
    y += 18

    # 2) punchline card height first, so the picture gets the rest
    pfont = _plain_font(40)
    plines = _wrap(d, punch, pfont, inner)[:3] if punch else []
    card_h = 96 + 28 + len(plines) * int(pfont.size * 1.25) + (40 if credit else 0) + PAD
    pic_h = H - y - card_h - 28

    # 3) the gameplay picture, webcam left out, rounded corners
    x0, y0, cw, ch = clean_crop(frame.width, frame.height, cam, inner / pic_h)
    pic = frame.crop((x0, y0, x0 + cw, y0 + ch)).resize((inner, pic_h), Image.LANCZOS)
    mask = Image.new("L", pic.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, *pic.size), radius=28, fill=255)
    img.paste(pic, (PAD, y), mask)
    y += pic_h + 28

    # 4) page card: avatar, name, handle, punchline
    av = 96
    d.ellipse((PAD, y, PAD + av, y + av), fill=_hex(c["dark"]), outline=_hex(c["pink"]), width=5)
    mono = _font("heading", 40)
    tw = d.textlength("GTC", font=mono)
    d.text((PAD + (av - tw) / 2, y + (av - 46) / 2), "GTC", font=mono, fill=_hex(c["cyan"]))
    name = " ".join(w.capitalize() for w in s["brand"]["name"].split())
    d.text((PAD + av + 24, y + 8), name, font=_plain_font(40), fill=(15, 15, 20, 255))
    d.text((PAD + av + 24, y + 56), s["brand"]["handle"], font=_plain_font(30), fill=(120, 120, 130, 255))
    y += av + 28
    for line in plines:
        draw_rich(img, (PAD, y), line, pfont, (15, 15, 20, 255))
        y += int(pfont.size * 1.25)
    if credit:
        d.text((PAD, y + 4), credit, font=_plain_font(28), fill=(120, 120, 130, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out, quality=95)
    return out


def photo_for_clip(clip, out: Path) -> Path:
    lay = json.loads(clip["layout_json"] or "{}") if clip["layout_json"] else {}
    frame = grab_frame(clip, out.with_suffix(".frame.png"))
    out.with_suffix(".frame.png").unlink(missing_ok=True)
    streamer = clip["streamer"] or ""
    return make_photo(frame, lay.get("cam"), (clip["heading"] or "GTA 6").strip(), punchline(clip),
                      f"— {streamer} on stream" if streamer else "", out)


# ---------- original insight card (no footage) -------------------------------

INSIGHT_SYSTEM = """You turn a GTA 6 short-video moment into ONE original image post for a fan page: \
the useful tip, fact or insight a viewer learns from it, written so it makes sense on its own \
(someone who never saw the video understands it). Our own words; no sexual content; never describe \
bodies. Only say what the transcript/notes support — no invented numbers."""

INSIGHT_SCHEMA = {
    "type": "object",
    "properties": {
        "kicker": {"type": "string", "enum": ["PRO TIP", "DID YOU KNOW?", "HIDDEN DETAIL", "GTA 6 FACT"]},
        "headline": {"type": "string", "description": "at most 8 words, may end with one emoji"},
        "body": {"type": "string", "description": "1–2 sentences, at most 28 words, standalone"},
    },
    "required": ["kicker", "headline", "body"],
}


def insight_text(clip, db=None, ask=None) -> tuple[str, str, str]:
    """(kicker, headline, body): the tip / insight our reel found, written by Claude to stand on its
    own (saved per clip in kv `insight_<id>`). Falls back to the reel's heading + breakdown."""
    key = f"insight_{clip['id']}"
    if db is not None and db.get(key):
        d = json.loads(db.get(key))
        return d["kicker"], d["headline"], d["body"]
    m = json.loads(clip["moment_json"] or "{}") if clip["moment_json"] else {}
    if db is not None:
        try:
            if ask is None:
                from .ranker import ask
            words = json.loads(clip["transcript_json"] or "[]") if clip["transcript_json"] else []
            said = " ".join(w.get("w", "") for w in words)[:1500]
            user = (f"Reel heading: {clip['heading']}\nOur breakdown line: {m.get('breakdown', '')}\n"
                    f"Moment notes: {m.get('why') or m.get('reason') or ''}\nStreamer: {clip['streamer']}\n"
                    f"What was said (auto transcript, may be another language): {said}")
            d = ask(INSIGHT_SYSTEM, user, INSIGHT_SCHEMA, label="insight")
            if d:
                db.set(key, json.dumps(d, ensure_ascii=False))
                return d["kicker"], d["headline"], d["body"]
        except Exception as e:  # noqa: BLE001 — fall back to the reel's own lines
            import logging
            logging.getLogger("gtc.photo").warning("insight text for #%s failed: %s", clip["id"], e)
    body = (m.get("breakdown") or "").strip()
    head = (clip["heading"] or "GTA 6").strip()
    text = f"{head} {body} {m.get('topic') or ''}".lower()
    if any(k in text for k in ("$", "money", "cash", "tip", "free", "save", "how to", "trick")):
        kicker = "PRO TIP"
    elif any(k in text for k in ("easter", "secret", "hidden", "reference", "detail")):
        kicker = "HIDDEN DETAIL"
    else:
        kicker = "DID YOU KNOW?"
    return kicker, head, body


def insight_card(clip, out: Path, db=None) -> Path:
    """A fully original image post: our neon design + the insight our reel taught, no video frame.
    The streamer is credited in text only."""
    from .carousel import _background, _fit, _text
    c = settings()["brand"]["colors"]
    kicker, head, body = insight_text(clip, db)
    img = _background(clip["id"])
    ImageDraw.Draw(img).text((PAD, PAD - 10), settings()["brand"]["handle"], font=_plain_font(30),
                             fill=(255, 255, 255, 220))
    d = ImageDraw.Draw(img)
    kf = _font("body", 34)
    kw = d.textlength(kicker, font=kf) + 60
    d.rounded_rectangle((PAD, 200, PAD + kw, 268), radius=34, outline=_hex(c["cyan"]), width=5)
    d.text((PAD + 30, 214), kicker, font=kf, fill=_hex(c["cyan"]))
    f = _fit(img, head.upper(), "heading", range(112, 60, -6), W - 2 * PAD, 4)
    y = _text(img, (PAD, 310), head.upper(), 0, (255, 255, 255, 255), font=f, gap=1.05)
    d = ImageDraw.Draw(img)
    d.rectangle((PAD, y + 24, PAD + 120, y + 32), fill=_hex(c["pink"]))
    if body:
        bf = _fit(img, body, "plain", range(54, 36, -4), W - 2 * PAD, 6)
        y = _text(img, (PAD, y + 64), body, 0, (255, 255, 255, 240), font=bf, max_lines=6, gap=1.28)
    streamer = clip["streamer"] or ""
    foot = f"Spotted on {streamer}'s stream · full clip on our Reels" if streamer else "Full clip on our Reels"
    ff = _plain_font(30)
    d.text((PAD, H - PAD - 40), foot, font=ff, fill=(255, 255, 255, 220))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out, quality=94)
    return out
