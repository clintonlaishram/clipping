"""Fully original Instagram/Facebook carousels: no streamer footage, no game frames.

Instagram judges originality account-wide, so posts that are 100% ours (our text, our design)
pull the account's original share up between the narrated clips. Each carousel is a short
GTA 6 explainer — Claude picks a topic we haven't done, checks the facts with a web search,
and writes 5–7 slides; we draw them in the brand style (neon sunset, palms, our own type).
Never Rockstar's key art or logo, never pictures of people.

    cover  (hook title + "SWIPE →")
    4–6 fact slides (big number, headline, one or two short lines)
    end slide (follow card)

1080×1350 (4:5). Sources are saved next to the slides so the facts can be checked before posting.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw

from .brand import _font, _gradient, _hex, _neon, _palm, _plain_font, _wrap, draw_rich
from .config import settings

log = logging.getLogger("gtc.carousel")

W, H = 1080, 1350
PAD = 80

ANGLES = [
    "things most players missed in the GTA 6 trailers or the game",
    "Leonida map facts: the real places behind its regions and cities",
    "GTA 6 features that are new to the series",
    "Lucia & Jason: what Rockstar has actually shown about the two leads (story and personality only)",
    "GTA 6 vs GTA 5: the biggest differences, by the numbers",
    "Vice City then vs now: what changed since the 2002 game",
    "real Florida news stories that inspired GTA 6 moments",
    "GTA 6 records and big numbers (views, sales, size)",
    "myths vs facts: popular GTA 6 rumours checked",
    "beginner tips for the first hours of GTA 6",
    "wildlife, weather and world details in Leonida",
    "the making of GTA 6: development timeline in short",
]

# GTA 6 fashion (style only — clothes, colours, accessories, what a look says; never bodies)
FASHION_ANGLES = [
    "GTA 6 fashion: the outfits and street style seen in the trailers and the game",
    "Lucia & Jason's style: what their outfits say about each character (clothes and personality only)",
    "Leonida street fashion: the real Florida and Miami trends the NPCs wear",
    "Vice City fashion then vs now: the 2002 game's 80s looks vs GTA 6",
    "dressing up in GTA 6: clothing stores, customisation and outfit tips",
    "GTA 6 looks to copy in real life: outfits, colours and accessories",
]

SYSTEM = """You write Instagram carousels for a GTA 6 fan page. Every post must be 100% original \
writing — our own words, never copied sentences.

Rules:
- Facts must be TRUE and current. Use web search to check every claim against official Rockstar \
sources or major outlets (IGN, Polygon, Eurogamer, The Verge, Kotaku, Rockstar Newswire). If you \
can't confirm a claim, leave it out. Rumours only on a "myths vs facts" post, clearly marked.
- Today's date is {today}. Don't call released things "upcoming" or old news "new".
- No sexual content; characters are described by story and personality, never their bodies.
- Fashion posts are about clothes, colours, accessories, brands-in-the-world and what a look says \
about a character — never bodies, never "hot/sexy", never rating anyone's looks.
- Short and punchy: a slide headline is at most 7 words, a slide body at most 22 words.
- Write like a fan talking to fans, not like an encyclopedia. No hashtags on the slides.
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {"type": "string", "description": "short topic name, used to avoid repeats"},
        "cover": {"type": "string", "description": "hook title for slide 1, at most 8 words"},
        "slides": {"type": "array", "minItems": 4, "maxItems": 6, "items": {
            "type": "object",
            "properties": {"headline": {"type": "string"}, "body": {"type": "string"}},
            "required": ["headline", "body"]}},
        "caption": {"type": "string", "description": "Instagram caption: 1–3 short lines, a question "
                    "to drive comments, then 5–8 hashtags"},
        "sources": {"type": "array", "items": {"type": "string"}, "description": "URLs used"},
    },
    "required": ["topic", "cover", "slides", "caption", "sources"],
}


def cfg() -> dict:
    return settings().get("carousel", {})


def enabled() -> bool:
    return bool(cfg().get("enabled", True))


def is_carousel_day(day: date) -> bool:
    """Carousels go out every `every_days` days (settings.yaml carousel.every_days; 1 = daily)."""
    every = max(1, int(cfg().get("every_days", 1) or 1))
    return day.toordinal() % every == 1 % every


def is_fashion_carousel(day: date) -> bool:
    """Fashion carousels take turns with the regular ones (counted in carousel days, not dates)."""
    every = max(1, int(cfg().get("every_days", 1) or 1))
    if every == 1:
        return is_fashion_day(day)
    fe = int(cfg().get("fashion_every", 2) or 0)
    return bool(fe) and (day.toordinal() // every) % fe == 0


def _done_topics(db) -> list[str]:
    return json.loads(db.get("carousel_topics") or "[]")


def is_fashion_day(day: date) -> bool:
    """Every other day (odd dates by default) the carousel is a GTA 6 fashion one."""
    every = int(cfg().get("fashion_every", 2) or 0)
    return bool(every) and day.day % every == 1 % every


def write(db, angle: str | None = None, ask=None, today: date | None = None,
          fashion: bool = False) -> dict:
    """Asks Claude for one carousel (web search on). Remembers the topic so it isn't repeated."""
    if ask is None:
        from .ranker import ask
    done = _done_topics(db)
    if angle is None:
        pool, key = (FASHION_ANGLES, "fashion_n") if fashion else (ANGLES, "carousel_n")
        n = int(db.get(key) or 0)
        angle = pool[n % len(pool)]
        db.set(key, str(n + 1))
    today = today or date.today()
    user = (f"Angle: {angle}\n\nTopics we already posted (pick something different):\n"
            + ("\n".join(f"- {t}" for t in done[-40:]) or "- none yet"))
    data = ask(SYSTEM.format(today=today.isoformat()), user, SCHEMA, label="carousel", web=True)
    if not data:
        raise RuntimeError("Claude declined the carousel")
    db.set("carousel_topics", json.dumps((done + [data["topic"]])[-80:]))
    return data


# ---------- drawing ---------------------------------------------------

def _background(seed: int) -> Image.Image:
    """Our neon-sunset backdrop: dark sky → magenta → orange, a sun, palm silhouettes."""
    c = settings()["brand"]["colors"]
    img = _gradient(W, H, [c["dark"], "#2A0A3A", "#7A1A5A", c["pink"], c["orange"]], 255, 255)
    scene = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(scene)
    cx, cy, r = W // 2 + (seed % 3 - 1) * 180, int(H * 0.80), 260
    for i in range(r, 0, -2):                                      # sun, banded like a retro poster
        y = cy - i
        if (y // 18) % 3 == 2 and y > cy - r * 0.5:
            continue
        t = i / r
        d.line([(cx - (r * r - (r - i) ** 2) ** 0.5, y), (cx + (r * r - (r - i) ** 2) ** 0.5, y)],
               fill=(255, int(200 - 120 * (1 - t)), int(90 * t), 200))
    sil = (10, 6, 18, 255)
    _palm(d, 120 + (seed % 2) * 40, H + 10, 520, 0.18, sil)
    _palm(d, W - 110, H + 10, 600, -0.22, sil)
    if seed % 2:
        _palm(d, W - 300, H + 10, 360, -0.1, sil)
    img.alpha_composite(scene)
    shade = _gradient(W, H, ["#000000", "#000000"], 150, 40)      # keeps the text readable
    img.alpha_composite(shade)
    return img


def _text(img, xy, text, size, fill, width=W - 2 * PAD, max_lines=4, font=None, gap=1.18):
    d = ImageDraw.Draw(img)
    f = font or _plain_font(size)
    lines = _wrap(d, text, f, width)[:max_lines]
    x, y = xy
    for line in lines:
        draw_rich(img, (x, y), line, f, fill, shadow=(0, 0, 0, 170))
        y += int(f.size * gap)
    return y


def _fit(img, text, kind, sizes, width, max_lines):
    d = ImageDraw.Draw(img)
    for size in sizes:
        f = _font(kind, size) if kind != "plain" else _plain_font(size)
        if len(_wrap(d, text, f, width)) <= max_lines:
            return f
    return f


def _handle_tag(img, page: int, total: int):
    s = settings()["brand"]
    d = ImageDraw.Draw(img)
    d.text((PAD, PAD - 10), s["handle"], font=_plain_font(30), fill=(255, 255, 255, 220))
    tag = f"{page}/{total}"
    f = _plain_font(30)
    d.text((W - PAD - d.textlength(tag, font=f), PAD - 10), tag, font=f, fill=(255, 255, 255, 220))


def cover_slide(title: str, total: int, seed: int) -> Image.Image:
    c = settings()["brand"]["colors"]
    img = _background(seed)
    _handle_tag(img, 1, total)
    kicker = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    kd = ImageDraw.Draw(kicker)
    kd.rounded_rectangle((PAD, 220, PAD + 300, 290), radius=35, outline=_hex(c["cyan"]), width=5)
    f = _font("body", 30)
    kd.text((PAD + (300 - kd.textlength("GTA 6", font=f)) / 2, 236), "GTA 6", font=f, fill=_hex(c["cyan"]))
    img.alpha_composite(_neon(kicker, 12))
    f = _fit(img, title.upper(), "heading", range(130, 70, -6), W - 2 * PAD, 4)
    _text(img, (PAD, 330), title.upper(), 0, (255, 255, 255, 255), font=f, gap=1.05)
    d = ImageDraw.Draw(img)
    f2 = _font("body", 40)
    d.text((W - PAD - d.textlength("SWIPE →", font=f2), H - PAD - 50), "SWIPE →", font=f2,
           fill=_hex(c["cyan"]))
    return img.convert("RGB")


def fact_slide(n: int, headline: str, body: str, page: int, total: int, seed: int) -> Image.Image:
    c = settings()["brand"]["colors"]
    img = _background(seed)
    _handle_tag(img, page, total)
    num = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(num).text((PAD - 6, 170), f"{n:02d}", font=_font("heading", 220), fill=_hex(c["cyan"]))
    img.alpha_composite(_neon(num, 16))
    f = _fit(img, headline.upper(), "heading", range(96, 56, -6), W - 2 * PAD, 3)
    y = _text(img, (PAD, 450), headline.upper(), 0, (255, 255, 255, 255), font=f, gap=1.05)
    d = ImageDraw.Draw(img)
    d.rectangle((PAD, y + 24, PAD + 120, y + 32), fill=_hex(c["pink"]))
    bf = _fit(img, body, "plain", range(52, 36, -4), W - 2 * PAD, 5)
    _text(img, (PAD, y + 64), body, 0, (255, 255, 255, 240), font=bf, max_lines=5, gap=1.28)
    return img.convert("RGB")


def end_slide(total: int, seed: int) -> Image.Image:
    s = settings()["brand"]
    c = s["colors"]
    img = _background(seed)
    _handle_tag(img, total, total)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = _fit(img, s["name"], "heading", range(120, 60, -6), W - 2 * PAD, 2)
    y = 380
    for line in _wrap(d, s["name"], f, W - 2 * PAD):
        d.text(((W - d.textlength(line, font=f)) / 2, y), line, font=f, fill=_hex(c["cyan"]))
        y += int(f.size * 1.05)
    img.alpha_composite(_neon(layer, 16))
    d = ImageDraw.Draw(img)
    for text, size, col, dy in (("Follow for daily GTA 6", 50, (255, 255, 255, 255), 50),
                                (s["handle"], 44, _hex(c["cyan"]), 80),
                                ("Save this for later 🔖", 40, (255, 255, 255, 220), 80)):
        y += dy
        f2 = _plain_font(size)
        draw_rich(img, ((W - d.textlength(text, font=f2)) / 2, y), text, f2, col, shadow=(0, 0, 0, 170))
        y += size
    return img.convert("RGB")


def render(data: dict, out_dir: Path, seed: int = 0) -> list[Path]:
    """Draws the slides as 01.jpg, 02.jpg … and writes caption.txt and sources.txt."""
    out_dir.mkdir(parents=True, exist_ok=True)
    slides = data["slides"][:6]
    total = len(slides) + 2
    imgs = [cover_slide(data["cover"], total, seed)]
    imgs += [fact_slide(i + 1, s["headline"], s["body"], i + 2, total, seed + i) for i, s in enumerate(slides)]
    imgs.append(end_slide(total, seed))
    paths = []
    for i, im in enumerate(imgs, 1):
        p = out_dir / f"{i:02d}.jpg"
        im.save(p, quality=94)
        paths.append(p)
    (out_dir / "caption.txt").write_text(data["caption"].strip() + "\n", encoding="utf-8")
    (out_dir / "sources.txt").write_text("\n".join(data.get("sources") or []) + "\n", encoding="utf-8")
    (out_dir / "carousel.json").write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return paths


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "carousel"


def for_day(db, day: date, ask=None) -> Path | None:
    """The carousel for `day`, made once and kept in data/carousels/<date>/ (Claude is only asked
    when that folder has no slides yet)."""
    from . import DATA
    out = DATA / "carousels" / day.isoformat()
    if list(out.glob("*.jpg")):
        return out
    try:
        data = write(db, ask=ask, today=day, fashion=is_fashion_carousel(day))
    except Exception as e:  # noqa: BLE001 — a missing carousel never blocks the meta-pack
        log.warning("carousel for %s failed: %s", day, e)
        return None
    render(data, out, seed=day.toordinal())
    return out
