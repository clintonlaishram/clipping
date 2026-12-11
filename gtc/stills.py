"""The daily image post in the meme-page tweet-card layout (photo.make_photo):

    setup line · a picture · our page card (avatar, name, handle) · punchline · credit

The picture is never from one of our reels. Three pools, taking turns by day:
  rockstar  Rockstar's official GTA 6 screenshots (data/stills/rockstar/img/<People|Places>/<name>/…)
  gameplay  a still from a GTA 6 gameplay video, at least `gap` seconds away from any moment we clipped
  reallife  "real life vs GTA 6": a free photo of the real Florida place (Pixabay with PIXABAY_API_KEY,
            else Wikimedia Commons, reusable licences only) above a Rockstar screenshot of its
            Leonida counterpart (no photo or no match → rockstar)
Claude looks at a few candidates, picks the best, says where to crop (webcam / chat / logos out)
and writes the text. Fashion days are about the clothes, colours and setting — never bodies.

Made once per day: data/stills/<date>/post.jpg + caption.txt + meta.json.
"""

from __future__ import annotations

import json
import logging
import random
import re
import shutil
import tempfile
from datetime import date
from pathlib import Path

from PIL import Image

from . import DATA
from .config import settings

log = logging.getLogger("gtc.stills")

ROCKSTAR = DATA / "stills" / "rockstar" / "img"
GAP = 90            # seconds a gameplay still keeps away from our clipped moments
N_ROCKSTAR = 6
N_GAMEPLAY = 4

SYSTEM = """You make ONE image post a day for a GTA 6 fan page on Instagram/Facebook, in the \
meme-page tweet-card layout: a short setup line above a picture, then our page name, then a \
punchline under it. You are shown numbered candidate pictures (official screenshots or stills from \
gameplay videos). Pick the single most striking one — a great scene, sunset, car, outfit, city view or \
a funny/telling moment. Never pick menus, loading or black screens, blurry frames, or frames that are \
mostly a streamer's webcam.

crop: [x0, y0, x1, y1] as fractions of the picture (0–1) that keep the game image and leave out any \
streamer webcam, chat box, alerts, channel logos or watermarks. Aim for roughly 6:5 (a bit wider than tall).

top_text: the setup, at most 10 words, may end with one emoji. punch: one line, at most 16 words — \
witty, relatable or a genuinely useful detail. Only claim what the picture shows or what is widely \
known about GTA 6; never invent features. caption: 1–2 short lines + a question for comments, then \
5–7 hashtags (#GTA6 #GTAVI …).

On FASHION days talk about the clothes, colours, accessories and the setting's vibe (beachwear, \
club fits, Vice City style). Never describe or rate bodies, never sexualised wording. On other days any \
GTA 6 angle works: places, cars, characters, details, the wait for the game, jokes.
Plain English. Set ok=false if no candidate is usable."""

SCHEMA = {
    "type": "object",
    "properties": {
        "ok": {"type": "boolean"},
        "pick": {"type": "integer"},
        "crop": {"type": "array", "items": {"type": "number"}},
        "top_text": {"type": "string"},
        "punch": {"type": "string"},
        "caption": {"type": "string"},
    },
    "required": ["ok", "pick", "crop", "top_text", "punch", "caption"],
}


# Leonida region (Rockstar's screenshot folder) → the real Florida place fans compare it to.
REAL_PLACES = {
    "Vice City": ("Miami", ["Miami Ocean Drive", "Miami skyline", "Miami Beach"]),
    "Leonida Keys": ("the Florida Keys", ["Florida Keys", "Key West"]),
    "Grassrivers": ("the Everglades", ["Everglades airboat", "Everglades swamp"]),
    "Port Gellhorn": ("the Florida Panhandle", ["Panama City Beach Florida", "Florida gulf coast town"]),
    "Ambrosia": ("Florida's sugar-cane country", ["sugar cane field Florida", "sugar mill"]),
    "Mount Kalaga National Park": ("north Florida's forests and springs", ["Florida springs forest", "Ocala National Forest"]),
}

REAL_SYSTEM = """You make a "REAL LIFE vs GTA 6" image post for a GTA 6 fan page (Instagram/Facebook tweet-card layout: setup line, the picture, our page name, a punchline). You get numbered candidates: some are real photos (Pixabay / Wikimedia Commons) of a Florida place, some are Rockstar's official GTA 6 screenshots of its in-game counterpart in Leonida. Pick the real photo and the screenshot that match best (similar view, landmarks, colours, mood). Each crop: [x0, y0, x1, y1] fractions (0–1) aiming for a wide ~2.4:1 strip of the most telling part. top_text: at most 10 words, may end with one emoji (e.g. "Real life vs GTA 6: Miami 🌴"). punch: one line, at most 16 words, about how close (or funny) the match is. Say fans compare the places; never claim Rockstar confirmed it. No people's bodies, no sexualised wording. caption: 1–2 short lines + a question, then 5–7 hashtags. Set ok=false if nothing matches."""

REAL_SCHEMA = {
    "type": "object",
    "properties": {
        "ok": {"type": "boolean"},
        "pick_real": {"type": "integer"},
        "pick_game": {"type": "integer"},
        "crop_real": {"type": "array", "items": {"type": "number"}},
        "crop_game": {"type": "array", "items": {"type": "number"}},
        "top_text": {"type": "string"},
        "punch": {"type": "string"},
        "caption": {"type": "string"},
    },
    "required": ["ok", "pick_real", "pick_game", "crop_real", "crop_game", "top_text", "punch", "caption"],
}


def _used(db) -> list[str]:
    return json.loads(db.get("still_used") or "[]")


def rockstar_candidates(day: date, used: list[str], fashion: bool, n: int = N_ROCKSTAR) -> list[dict]:
    files = sorted(p for p in ROCKSTAR.rglob("*.jpg"))
    if fashion:
        files = [p for p in files if "/People/" in str(p)] or files
    fresh = [p for p in files if f"rs:{p.name}" not in used] or files
    rnd = random.Random(day.toordinal())
    picks = rnd.sample(fresh, min(n, len(fresh)))
    return [{"key": f"rs:{p.name}", "path": p, "credit": "Screenshot: Rockstar Games",
             "about": f"official screenshot — {p.parent.name}"} for p in picks]


def _clipped(db, source_id: int) -> list[tuple[float, float]]:
    rows = db.conn.execute("SELECT source_start, source_end FROM clips WHERE source_id=?", (source_id,))
    return [(r[0] or 0, r[1] or 0) for r in rows]


def gameplay_source(db, used: list[str], day: date):
    """An English-language GTA 6 gameplay video (long YouTube VOD) we haven't taken a still from lately."""
    rows = db.conn.execute(
        "SELECT * FROM sources WHERE platform='youtube' AND kind='vod' AND status IN ('done','new') "
        "AND duration > 1200 AND (lang IS NULL OR lang='' OR lang='en') ORDER BY id DESC LIMIT 40").fetchall()
    rows = [r for r in rows if f"src:{r['id']}" not in used] or rows
    return random.Random(day.toordinal()).choice(rows) if rows else None


def gameplay_times(src, clipped: list[tuple[float, float]], n: int, seed: int) -> list[float]:
    """n moments spread over the GTA 6 parts of the video, each GAP s clear of what we clipped."""
    segs = json.loads(src["segments_json"] or "[]") or [[0, src["duration"] or 0]]
    rnd = random.Random(seed)
    out: list[float] = []
    for _ in range(n * 20):
        a, b = rnd.choice(segs)
        if b - a < 600:
            continue
        t = rnd.uniform(a + 300, b - 300)            # skip intros/outros
        if all(t < s - GAP or t > e + GAP for s, e in clipped) and all(abs(t - o) > 300 for o in out):
            out.append(t)
        if len(out) == n:
            break
    return sorted(out)


def grab(url: str, t: float, out: Path) -> Path:
    """One frame at t seconds: yt-dlp fetches a 2 s piece (direct URLs are refused), ffmpeg takes a frame."""
    import subprocess
    from . import ytdlp
    tmp = out.with_suffix(".part.mp4")
    ytdlp.run(url, "-f", "bv*[height<=1080][vcodec^=avc1]/bv*[height<=1080]",
              "--download-sections", f"*{t:.0f}-{t + 2:.0f}", "-o", str(tmp),
              "--no-part", "--force-overwrites", "-q", timeout=240)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-sseof", "-0.5", "-i", str(tmp),
                    "-frames:v", "1", str(out)], check=True)
    tmp.unlink(missing_ok=True)
    return out


def gameplay_candidates(db, day: date, used: list[str], work: Path, n: int = N_GAMEPLAY) -> list[dict]:
    src = gameplay_source(db, used, day)
    if src is None:
        return []
    out = []
    for i, t in enumerate(gameplay_times(src, _clipped(db, src["id"]), n, day.toordinal())):
        try:
            p = grab(src["url"], t, work / f"g{i}.jpg")
        except Exception as e:  # noqa: BLE001 — a missing frame just means fewer candidates
            log.warning("still from source %s at %.0f failed: %s", src["id"], t, e)
            continue
        out.append({"key": f"src:{src['id']}", "path": p, "credit": f"Gameplay: {src['streamer'].strip()}",
                    "about": f"still from {src['streamer'].strip()}'s gameplay video", "t": t,
                    "source_id": src["id"]})
    return out


def _thumb(p: Path, out: Path) -> Path:
    im = Image.open(p).convert("RGB")
    im.thumbnail((768, 768))
    im.save(out, quality=85)
    return out


def crop(img: Image.Image, box) -> Image.Image:
    try:
        x0, y0, x1, y1 = (min(1.0, max(0.0, float(v))) for v in box)
    except (TypeError, ValueError):
        return img
    if x1 - x0 < 0.3 or y1 - y0 < 0.3:            # nonsense box: keep the whole picture
        return img
    w, h = img.size
    return img.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))


UA = "GrandTheftClipper/1.0 (GTA 6 fan page image bot)"     # generic, no personal details
FREE_LICENCES = re.compile(r"^(cc0|public domain|pd|cc by(-sa)? \d(\.\d)?)", re.I)


def pixabay_search(query: str, n: int = 4, key: str | None = None) -> list[dict]:
    """Landscape photos from Pixabay (Content License: free to use, no credit needed — we credit anyway)."""
    import requests
    from .config import secrets
    key = key if key is not None else secrets().pixabay_key
    if not key:
        return []
    r = requests.get("https://pixabay.com/api/", timeout=30, headers={"User-Agent": UA},
                     params={"key": key, "q": query, "image_type": "photo", "orientation": "horizontal",
                             "safesearch": "true", "per_page": 20, "min_width": 1200})
    r.raise_for_status()
    return [{"id": f"pb{h['id']}", "img": h["largeImageURL"], "by": h.get("user") or "Pixabay",
             "alt": h.get("tags") or query, "url": h.get("pageURL"), "site": "Pixabay",
             "credit": f"{h.get('user') or 'Pixabay'} / Pixabay"} for h in r.json().get("hits", [])[:n]]


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def wikimedia_search(query: str, n: int = 4) -> list[dict]:
    """Photos from Wikimedia Commons under licences that allow reuse (CC0 / public domain / CC BY / CC BY-SA).
    No key needed; the credit must name the author and the licence."""
    import requests
    r = requests.get("https://commons.wikimedia.org/w/api.php", timeout=30, headers={"User-Agent": UA}, params={
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 25,
        "gsrsearch": f"{query} filetype:bitmap", "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime",
        "iiurlwidth": 1600})
    r.raise_for_status()
    pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda x: x.get("index", 0))
    out = []
    for pg in pages:
        ii = (pg.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata") or {}
        lic = _plain((meta.get("LicenseShortName") or {}).get("value", ""))
        by = _plain((meta.get("Artist") or {}).get("value", ""))[:60] or "unknown author"
        if ii.get("mime") != "image/jpeg" or not FREE_LICENCES.match(lic) or ii.get("width", 0) < 1200 \
                or ii.get("width", 0) < ii.get("height", 1):
            continue
        out.append({"id": f"wm{pg.get('pageid')}", "img": ii.get("thumburl") or ii["url"], "by": by,
                    "alt": _plain((meta.get("ImageDescription") or {}).get("value", ""))[:120] or query,
                    "url": ii.get("descriptionurl"), "site": "Wikimedia Commons",
                    "credit": f"{by}, {lic} / Wikimedia Commons"})
        if len(out) >= n:
            break
    return out


def real_photos(query: str, n: int = 4) -> list[dict]:
    """Pixabay first (when there's a key), then Wikimedia Commons."""
    found = []
    for search in (pixabay_search, wikimedia_search):
        try:
            found += search(query, n - len(found))
        except Exception as e:  # noqa: BLE001
            log.warning("%s for %r failed: %s", search.__name__, query, e)
        if len(found) >= n:
            break
    return found


def _download(url: str, out: Path) -> Path:
    import requests
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    out.write_bytes(r.content)
    Image.open(out).verify()                     # a real image, or this raises
    return out


def label(img: Image.Image, text: str, where: str = "bottom") -> Image.Image:
    """A neon pill ("REAL LIFE" / "GTA 6"), centred at the bottom or top edge — next to the gap in
    the stacked picture, the part the tweet card's crop never cuts."""
    from PIL import ImageDraw
    from .brand import _font, _hex
    cyan = _hex(settings()["brand"]["colors"]["cyan"])
    base = img.convert("RGBA")
    over = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    f = _font("heading", max(28, base.height // 11))
    w = d.textlength(text, font=f) + 44
    h = f.size + 24
    x = (base.width - w) / 2
    y = base.height - h - 20 if where == "bottom" else 20
    d.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=(10, 6, 18, 215), outline=cyan, width=4)
    d.text((x + 22, y + 6), text, font=f, fill=cyan)
    base.alpha_composite(over)
    return base.convert("RGB")


def stack(top: Image.Image, bottom: Image.Image, width: int = 1600, ratio: float = 1.21,
          labels: tuple[str, str] | None = None) -> Image.Image:
    """Real photo above, game below, as one picture of `ratio` (w/h) with a white gap between;
    `labels` are put on after sizing, beside the gap."""
    gap = 16
    sh = int((width / ratio - gap) / 2)
    out = Image.new("RGB", (width, sh * 2 + gap), (255, 255, 255))
    for i, im in enumerate((top, bottom)):
        sw, sh0 = im.size
        a = width / sh
        if sw / sh0 > a:
            w = int(sh0 * a)
            im = im.crop(((sw - w) // 2, 0, (sw - w) // 2 + w, sh0))
        else:
            h = int(sw / a)
            im = im.crop((0, (sh0 - h) // 2, sw, (sh0 - h) // 2 + h))
        im = im.resize((width, sh), Image.LANCZOS)
        if labels:
            im = label(im, labels[i], "bottom" if i == 0 else "top")
        out.paste(im, (0, i * (sh + gap)))
    return out


def reallife_post(db, day: date, used: list[str], work: Path, ask, out: Path, tries: int = 3) -> bool:
    """Real life vs GTA 6: tries up to `tries` Leonida regions (unused ones first) until Claude finds
    a real photo and a screenshot that truly match. False when none did."""
    regions = [r for r in REAL_PLACES if (ROCKSTAR / "Places" / r).exists()]
    rnd = random.Random(day.toordinal())
    fresh = [r for r in regions if f"real:{r}" not in used]
    rnd.shuffle(fresh)
    stale = [r for r in regions if r not in fresh]
    rnd.shuffle(stale)
    for region in (fresh + stale)[:tries]:
        if _reallife_region(db, day, region, used, work / region.replace(" ", "_"), ask, out):
            return True
    return False


def _reallife_region(db, day: date, region: str, used: list[str], work: Path, ask, out: Path) -> bool:
    from .photo import make_photo
    work.mkdir(parents=True, exist_ok=True)
    rnd = random.Random(day.toordinal())
    place, queries = REAL_PLACES[region]
    game = sorted((ROCKSTAR / "Places" / region).glob("*.jpg"))
    game = rnd.sample(game, min(3, len(game)))
    real = []
    for q in queries:
        for ph in real_photos(q, 4 - len(real) // 2):
            if len(real) >= 4 or any(r["id"] == ph["id"] for r in real):
                continue
            try:
                ph["path"] = _download(ph["img"], work / f"{ph['id']}.jpg")
            except Exception as e:  # noqa: BLE001
                log.warning("real photo %s failed: %s", ph.get("id"), e)
                continue
            real.append(ph)
        if len(real) >= 4:
            break
    if not real or not game:
        return False
    cands = [("real", r["path"], f"REAL PHOTO of {place}: {r['alt']}") for r in real] + \
            [("game", g, f"GTA 6 SCREENSHOT of {region}") for g in game]
    thumbs = [_thumb(p, work / f"t{i}.jpg") for i, (_, p, _) in enumerate(cands)]
    listing = "\n".join(f"{i}: {about}" for i, (_, _, about) in enumerate(cands))
    d = ask(REAL_SYSTEM, f"Leonida region: {region} (fans compare it to {place}).\n"
            f"Candidates (numbered from 0):\n{listing}", REAL_SCHEMA, label="reallife", images=thumbs)
    if not d or not d.get("ok"):
        return False
    pr, pg = int(d["pick_real"]), int(d["pick_game"])
    if not (0 <= pr < len(cands) and cands[pr][0] == "real" and 0 <= pg < len(cands) and cands[pg][0] == "game"):
        return False
    r = real[pr]
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy(r["path"], out / "real.jpg")             # kept so the picture can be re-rendered
    top = crop(Image.open(r["path"]).convert("RGB"), d.get("crop_real"))
    bot = crop(Image.open(cands[pg][1]).convert("RGB"), d.get("crop_game"))
    make_photo(stack(top, bot, labels=("REAL LIFE", "GTA 6")), None, d["top_text"].strip(), d["punch"].strip(),
               f"Photo: {r['credit']} · Screenshot: Rockstar Games", out / "post.jpg")
    (out / "caption.txt").write_text(d["caption"].strip() + f"\n\n📷 Real photo: {r['credit']} ({r['url']})\n",
                                     encoding="utf-8")
    meta = {"key": f"real:{region}", "pool": "reallife", "region": region, "place": place,
            "photo_url": r["url"], "photo_site": r["site"], "photographer": r["by"], "game_file": cands[pg][1].name,
            "game_path": str(cands[pg][1]), "crop_real": d.get("crop_real"), "crop_game": d.get("crop_game"),
            "credit": f"Real life vs GTA 6 ({r['site']} + Rockstar)", "top_text": d["top_text"], "punch": d["punch"]}
    (out / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    db.set("still_used", json.dumps((used + [meta["key"]])[-120:]))
    return True


def pool_for(day: date) -> str:
    return ("rockstar", "gameplay", "reallife")[day.toordinal() % 3]


def post_for_day(db, day: date, fashion: bool = False, ask=None) -> Path | None:
    """The image post for `day` (made once, kept in data/stills/<date>/)."""
    from .photo import make_photo
    out = DATA / "stills" / day.isoformat()
    if (out / "post.jpg").exists():
        return out
    if ask is None:
        from .ranker import ask
    used = _used(db)
    work = Path(tempfile.mkdtemp(prefix="gtc_stills_"))
    try:
        pool = pool_for(day)
        if pool == "reallife" and reallife_post(db, day, used, work, ask, out):
            return out
        cands = gameplay_candidates(db, day, used, work) if pool == "gameplay" else []
        if len(cands) < 2:
            cands += rockstar_candidates(day, used, fashion)
        if not cands:
            return None
        thumbs = [_thumb(c["path"], work / f"t{i}.jpg") for i, c in enumerate(cands)]
        listing = "\n".join(f"{i}: {c['about']}" for i, c in enumerate(cands))
        user = (f"Day: {day:%A %d %B %Y}. {'FASHION day.' if fashion else 'Regular day.'}\n"
                f"Candidates (shown in this order, numbered from 0):\n{listing}")
        d = ask(SYSTEM, user, SCHEMA, label="still", images=thumbs)
        if not d or not d.get("ok") or not 0 <= int(d.get("pick", -1)) < len(cands):
            return None
        c = cands[int(d["pick"])]
        frame = crop(Image.open(c["path"]).convert("RGB"), d.get("crop"))
        out.mkdir(parents=True, exist_ok=True)
        make_photo(frame, None, d["top_text"].strip(), d["punch"].strip(), c["credit"], out / "post.jpg")
        (out / "caption.txt").write_text(d["caption"].strip() + "\n", encoding="utf-8")
        meta = {k: v for k, v in c.items() if k != "path"} | {"file": str(c["path"].name), "fashion": fashion,
                                                              "top_text": d["top_text"], "punch": d["punch"]}
        (out / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        db.set("still_used", json.dumps((used + [c["key"]])[-120:]))
        return out
    except Exception as e:  # noqa: BLE001 — a missing image post never blocks the meta-pack
        log.warning("image post for %s failed: %s", day, e)
        return None
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ── Glamour: the women of Leonida, every other day ────────────────────────────────────────────────
GLAMOUR_PEOPLE = ("Lucia Caminos", "Real Dimez", "Jason and Lucia")
N_GLAMOUR = 6

GLAMOUR_SYSTEM = """You make a "women of Leonida" glamour post for a GTA 6 fan page run by a woman, \
in the meme-page tweet-card layout (setup line, picture, our page name, punchline). The angle is \
EMPOWERMENT: bold, confident women who own the scene — Lucia running the plan, Real Dimez owning the \
stage, glam nightlife, beach and city looks. You get numbered official screenshots. Pick the one where \
a woman is the clear focus and looks most powerful and striking (pose, attitude, outfit, setting). \
crop: [x0, y0, x1, y1] fractions (0–1) for a ~6:5 frame that keeps her and the scene. \
top_text: at most 10 words, may end with one emoji (a fresh line each time, never a stock phrase). \
punch: one line, at most 16 words, celebrating her confidence, ambition, style or attitude. \
Talk about power, attitude, style, outfit, colours and setting — never her body, never rate her looks, \
no sexualised or objectifying wording, nothing about men's approval. \
caption: 1–2 short lines + a question that invites women to share (e.g. "Which Leonida queen are you?"), \
then 5–7 hashtags (e.g. #GTA6 #Lucia #WomenInGaming #GirlGamer #Leonida). \
Set ok=false if no candidate has a woman as the clear focus."""


COUPLE_SYSTEM = """You make a "Jason & Lucia" style couple meme for a GTA 6 fan page, in the meme-page \
tweet-card layout: a setup line, the picture, our page name, then the punchline. Think viral couple memes \
like top "accidentally took my finest jason lucia pic" / punch "The photo your parents have from before you \
were born and ruined their lives:". You get numbered pictures: official screenshots of Jason and Lucia, and \
stills from GTA 6 gameplay videos and streams. GAME CHARACTERS ONLY — Jason, Lucia or any NPCs in the game. \
Never pick or keep a real person: if a stream still has the streamer's webcam/facecam or overlays, the crop \
must leave them out completely (or skip that picture). Pick the picture that reads most like a couple photo \
(two characters together, a moment between them, beach, sunset, car, road trip, a chaotic NPC pair). \
crop: [x0, y0, x1, y1] fractions (0–1) for a ~6:5 frame that keeps the pair and drops any HUD/webcam/overlay. \
top_text: at most 12 words, lower-case meme voice, may end with one emoji (a fresh joke each time). \
punch: at most 18 words, the punchline: relationships, toxic-couple chaos, "us vs the world", parents, \
exes, road trips, ride-or-die energy. The joke is about them as a couple — never about their bodies, \
no sexual jokes, no rating looks. \
caption: 1 short line + a question that gets people tagging their partner or bestie (e.g. "Tag your Lucia 👇"), \
then 5–7 hashtags (e.g. #GTA6 #JasonAndLucia #GTAVI #CoupleGoals #Leonida). \
Set ok=false if no picture shows two game characters together without a real person in the crop."""


def glamour_candidates(day: date, used: list[str], n: int = N_GLAMOUR, people=GLAMOUR_PEOPLE) -> list[dict]:
    files = sorted(p for name in people for p in (ROCKSTAR / "People" / name).glob("*.jpg"))
    fresh = [p for p in files if f"rs:{p.name}" not in used] or files
    rnd = random.Random(day.toordinal() * 7)
    return [{"key": f"rs:{p.name}", "path": p, "credit": "Screenshot: Rockstar Games",
             "about": f"official screenshot — {p.parent.name}"} for p in rnd.sample(fresh, min(n, len(fresh)))]


def couple_post_for_day(db, day: date, ask=None) -> Path | None:
    """The Jason & Lucia couple meme for `day` (made once, kept in data/stills/couple/<date>/)."""
    return glamour_post_for_day(db, day, ask, kind="couple")


def glamour_post_for_day(db, day: date, ask=None, kind: str = "glamour") -> Path | None:
    """The glamour post for `day` (made once, kept in data/stills/<kind>/<date>/)."""
    from .photo import make_photo
    system, people = (COUPLE_SYSTEM, ("Jason and Lucia",)) if kind == "couple" else (GLAMOUR_SYSTEM, GLAMOUR_PEOPLE)
    out = DATA / "stills" / kind / day.isoformat()
    if (out / "post.jpg").exists():
        return out
    if ask is None:
        from .ranker import ask
    used = _used(db)
    work = Path(tempfile.mkdtemp(prefix="gtc_glam_"))
    try:
        cands = glamour_candidates(day, used, n=4 if kind == "couple" else N_GLAMOUR, people=people)
        if kind == "couple":                     # plus stills from gameplay videos and streams
            try:
                cands += gameplay_candidates(db, day, used, work, n=6)
            except Exception as e:  # noqa: BLE001 — official shots alone are enough
                log.warning("couple gameplay stills for %s failed: %s", day, e)
        if not cands:
            return None
        thumbs = [_thumb(c["path"], work / f"t{i}.jpg") for i, c in enumerate(cands)]
        listing = "\n".join(f"{i}: {c['about']}" for i, c in enumerate(cands))
        import json as _json
        said = [f'{j.get("top_text", "")} / {j.get("punch", "")}' for j in
                (_json.loads(m.read_text()) for m in (DATA / "stills" / kind).glob("*/meta.json"))]
        avoid = (f"\nJokes already used on earlier {kind} posts (top / punch). Write a fresh one, different words and idea:\n"
                 + "\n".join(f"- {t}" for t in said if t)) if said else ""
        d = ask(system, f"Day: {day:%A %d %B %Y}.\nCandidates (numbered from 0):\n{listing}{avoid}",
                SCHEMA, label=kind, images=thumbs)
        if not d or not d.get("ok") or not 0 <= int(d.get("pick", -1)) < len(cands):
            return None
        c = cands[int(d["pick"])]
        out.mkdir(parents=True, exist_ok=True)
        make_photo(crop(Image.open(c["path"]).convert("RGB"), d.get("crop")), None, d["top_text"].strip(),
                   d["punch"].strip(), c["credit"], out / "post.jpg")
        (out / "caption.txt").write_text(d["caption"].strip() + "\n", encoding="utf-8")
        meta = {k: v for k, v in c.items() if k != "path"} | {"file": c["path"].name, "pool": kind,
                                                              "top_text": d["top_text"], "punch": d["punch"]}
        (out / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        db.set("still_used", json.dumps((used + [c["key"]])[-120:]))
        return out
    except Exception as e:  # noqa: BLE001 — a missing glamour post never blocks the meta-pack
        log.warning("glamour post for %s failed: %s", day, e)
        return None
    finally:
        shutil.rmtree(work, ignore_errors=True)
