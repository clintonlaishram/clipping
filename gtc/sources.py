"""Phase 2 — Source finder.

Watches the streamers in config/watchlist.yaml and records new GTA VI material
in the `sources` table:

- YouTube: the channel's /streams tab (live + past streams). GTA detection by title.
- Twitch VODs: past broadcasts; GTA detection by the VOD's game chapters, so
  only the GTA VI part of a long multi-game stream is kept.
- Twitch clips: top viewer-made clips of the last 24h, filtered by game
  category = Grand Theft Auto VI and a minimum view count.

Live streams are recorded with status 'live' and become 'new' once they end.
Phase 3 (moment finder) picks up 'new' sources in priority order.
"""

from __future__ import annotations

import json
import re
import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable

import yaml

from . import ROOT, ytdlp
from .config import settings
from .db import DB, now

log = logging.getLogger("gtc.sources")

PERMISSIONS = ("campaign", "allowed", "unknown", "blocked")
PERM_WEIGHT = {"campaign": 100, "allowed": 60, "unknown": 30}


@dataclass
class ScanResult:
    new: list[dict] = field(default_factory=list)
    ended: list[dict] = field(default_factory=list)   # live → finished, now ready
    errors: list[str] = field(default_factory=list)


# ---------- watchlist + permissions -----------------------------------

def watchlist() -> list[dict]:
    with open(ROOT / "config" / "watchlist.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f).get("streamers") or []


def find_streamer(name: str) -> dict | None:
    key = name.lower().replace(" ", "")
    for s in watchlist():
        if s["name"].lower().replace(" ", "") == key or key in (
            str(s.get("twitch", "")).lower(), str(s.get("youtube", "")).lower().lstrip("@")
        ):
            return s
    return None


def permission(db: DB, streamer: dict) -> str:
    """Telegram overrides (/allow, /block…) win over watchlist.yaml."""
    return db.get(f"perm:{streamer['name'].lower()}") or streamer.get("permission", "unknown")


def set_permission(db: DB, name: str, perm: str) -> str:
    s = find_streamer(name)
    if not s:
        names = ", ".join(x["name"] for x in watchlist())
        raise ValueError(f"'{name}' is not on the watchlist. Watching: {names}")
    if perm not in PERMISSIONS:
        raise ValueError(f"Permission must be one of {', '.join(PERMISSIONS)}")
    db.set(f"perm:{s['name'].lower()}", perm)
    # re-rank pending sources of this streamer
    for row in db.conn.execute(
        "SELECT * FROM sources WHERE streamer = ? AND status IN ('new','live')", (s["name"],)
    ).fetchall():
        if perm == "blocked":
            db.conn.execute("UPDATE sources SET status='skipped', skip_reason='blocked' WHERE id=?", (row["id"],))
        else:
            db.conn.execute("UPDATE sources SET priority=? WHERE id=?",
                            (priority(perm, row["kind"], row["views"]), row["id"]))
    db.conn.commit()
    return s["name"]


# ---------- helpers ----------------------------------------------------

GTA_VI = re.compile(r"\bgta ?(6|vi)\b|grand theft auto:? ?(6|vi)\b", re.I)
# the older games (incl. "Grand Theft Auto: Vice City" from 2002) and GTA 5 / Online / RP
GTA_OLD = re.compile(r"grand theft auto:? ?(iii|3|iv|4|v|5|vice city|san andreas|liberty city|online)\b"
                     r"|\bgta:? ?(iii|3|iv|4|v|5|vc|sa|vice city|san andreas|online|rp)\b"
                     r"|every gta|fivem|\brp\b", re.I)
GTA_VI_PLACES = re.compile(r"leonida|vice city|\blucia\b", re.I)


def is_gta(*texts: str | None) -> bool:
    """GTA VI only: "GTA 6/VI" wins; older games / GTA 5 / Online / RP are skipped;
    then GTA VI places and the keywords."""
    blob = " ".join(t for t in texts if t).lower()
    if GTA_VI.search(blob):
        return True
    if GTA_OLD.search(blob):
        return False
    if GTA_VI_PLACES.search(blob):
        return True
    return any(k in blob for k in settings()["sources"]["keywords"])


def gta_segments(info: dict) -> list[list[float]]:
    """GTA VI time ranges of a Twitch VOD from its game chapters."""
    chapters = info.get("chapters") or []
    segs = [[float(c["start_time"]), float(c["end_time"])]
            for c in chapters if is_gta(c.get("title"))]
    if segs:
        return segs
    if not chapters and is_gta(info.get("title"), " ".join(info.get("categories") or [])):
        return [[0.0, float(info.get("duration") or 0)]]
    return []


def priority(perm: str, kind: str, views: int | None) -> float:
    p = PERM_WEIGHT.get(perm, 0)
    if kind == "clip":
        p += min(40, (views or 0) / 1000)
    elif kind == "vod":
        p += 20
    return round(p, 2)


def _get(db: DB, platform: str, item_id: str):
    return db.conn.execute(
        "SELECT * FROM sources WHERE platform = ? AND item_id = ?", (platform, item_id)
    ).fetchone()


def _insert(db: DB, **f) -> dict:
    f.setdefault("first_seen", now())
    f["updated_at"] = f["first_seen"]
    f["segments_json"] = json.dumps(f.get("segments_json", []))
    cols = ", ".join(f)
    db.conn.execute(f"INSERT OR IGNORE INTO sources ({cols}) VALUES ({', '.join('?' * len(f))})",
                    tuple(f.values()))
    db.conn.commit()
    return f


# ---------- per-platform scanners -------------------------------------

Fetcher = Callable[..., object]


def _scan_youtube(db, s, perm, res, flat_list, info):
    cfg = settings()["sources"]
    handle = s["youtube"].lstrip("/")
    # Some creators upload their GTA VI sessions as videos instead of streaming them.
    tabs = ["streams"] + (["videos"] if s.get("youtube_videos") else [])
    entries = []
    for tab in tabs:
        try:
            entries += flat_list(f"https://www.youtube.com/{handle}/{tab}", cfg["max_vods_per_streamer"])
        except ytdlp.YtdlpError as e:
            if "does not have a" not in str(e):   # e.g. a channel with no streams tab
                raise
    for e in entries:
        vid = e.get("id")
        if not vid or not _youtube_is_gta(db, vid, e.get("title"), info):
            continue
        live = e.get("live_status") in ("is_live", "is_upcoming")
        existing = _get(db, "youtube", vid)
        dur = float(e.get("duration") or 0)
        if existing:
            if existing["status"] == "live" and not live:
                db.conn.execute(
                    "UPDATE sources SET status='new', kind='vod', duration=?, segments_json=?, "
                    "priority=?, updated_at=? WHERE id=?",
                    (dur, json.dumps([[0.0, dur]]), priority(perm, "vod", None), now(), existing["id"]))
                db.conn.commit()
                res.ended.append({"streamer": s["name"], "title": e.get("title"), "platform": "youtube"})
            continue
        if e.get("live_status") == "is_upcoming":
            continue
        row = _insert(db, platform="youtube", item_id=vid, streamer=s["name"], lang=s.get("lang"),
                      kind="live" if live else "vod", title=e.get("title"),
                      url=f"https://www.youtube.com/watch?v={vid}", duration=dur, views=e.get("view_count"),
                      segments_json=[] if live else [[0.0, dur]],
                      status="live" if live else "new",
                      priority=priority(perm, "live" if live else "vod", None))
        res.new.append(row)


def _youtube_is_gta(db, vid: str, title: str | None, info) -> bool:
    """Title first; titles like "AAJ LOOTENGE BANK" say nothing, so then the
    description + tags decide (answer cached — no re-check every scan)."""
    if is_gta(title):
        return True
    if not title or GTA_OLD.search(title):
        return False
    key = f"ytgta:{vid}"
    cached = db.get(key)
    if cached:
        return cached == "1"
    try:
        d = info(f"https://www.youtube.com/watch?v={vid}", timeout=120)
        ok = is_gta(d.get("description"), " ".join(d.get("tags") or []), " ".join(
            c.get("title", "") for c in d.get("chapters") or []))
    except ytdlp.YtdlpError:
        return False                                     # try again next scan
    db.set(key, "1" if ok else "0")
    return ok


NO_SPEECH = re.compile(r"no ?comment|no ?talk|\bsilent\b|\bASMR\b"
                       r"|funny moments|\bfails?\b|compilation|\btop \d+|\bwtf\b|encounters", re.I)  # + other clippers' edits


def _scan_search(db, res, flat_list):
    """Full GTA VI gameplay / walkthrough videos from ANY channel (YouTube search, this
    week, sorted by relevance). Long, popular, with commentary — the moment finder needs
    speech, and plain no-commentary footage is closest to a repost."""
    from urllib.parse import quote_plus
    cfg = settings()["sources"].get("search") or {}
    for q in cfg.get("queries") or []:
        url = f"https://www.youtube.com/results?search_query={quote_plus(q)}&sp=EgQIBBAB"  # this month, videos
        try:
            entries = flat_list(url, int(cfg.get("max_results", 20)))
        except ytdlp.YtdlpError as e:
            res.errors.append(f"search '{q}': {e}")
            continue
        for e in entries:
            vid, title = e.get("id"), e.get("title") or ""
            dur, views = float(e.get("duration") or 0), int(e.get("view_count") or 0)
            if not vid or _get(db, "youtube", vid) or e.get("live_status") in ("is_live", "is_upcoming"):
                continue
            if not is_gta(title) or NO_SPEECH.search(title):
                continue
            if dur < cfg.get("min_minutes", 20) * 60 or views < cfg.get("min_views", 50000):
                continue
            channel = e.get("channel") or e.get("uploader") or "YouTube"
            s = find_streamer(channel) or {"name": channel, "permission": "unknown"}
            perm = permission(db, s)
            if perm == "blocked":
                continue
            row = _insert(db, platform="youtube", item_id=vid, streamer=s["name"], lang=s.get("lang"),
                          kind="vod", title=title, url=f"https://www.youtube.com/watch?v={vid}",
                          duration=dur, views=views, segments_json=[[0.0, dur]], status="new",
                          priority=priority(perm, "vod", None) - 5)   # watchlist first
            res.new.append(row)


def _twitch_live(login: str, info) -> bool:
    try:
        return bool(info(f"https://www.twitch.tv/{login}", timeout=60).get("is_live"))
    except ytdlp.YtdlpError:
        return False  # "not currently live"


def _scan_twitch_vods(db, s, perm, res, flat_list, info):
    cfg = settings()["sources"]
    login = s["twitch"]
    entries = flat_list(f"https://www.twitch.tv/{login}/videos?filter=archives&sort=time",
                        cfg["max_vods_per_streamer"])
    live_now = _twitch_live(login, info) if entries else False
    for i, e in enumerate(entries):
        vid = str(e.get("id") or "")
        if not vid:
            continue
        is_live = live_now and i == 0           # newest archive of a live channel is still recording
        existing = _get(db, "twitch", vid)
        if existing and not (existing["status"] == "live" and not is_live):
            continue
        if is_live:
            if not existing and is_gta(e.get("title")):
                res.new.append(_insert(db, platform="twitch", item_id=vid, streamer=s["name"],
                                       lang=s.get("lang"), kind="live", title=e.get("title"),
                                       url=f"https://www.twitch.tv/videos/{vid.lstrip('v')}",
                                       duration=float(e.get("duration") or 0), status="live",
                                       priority=priority(perm, "live", None)))
            continue
        full = info(f"https://www.twitch.tv/videos/{vid.lstrip('v')}")
        segs = gta_segments(full)
        dur = float(full.get("duration") or 0)
        if existing:   # live stream that has now ended
            db.conn.execute(
                "UPDATE sources SET status=?, skip_reason=?, kind='vod', duration=?, segments_json=?, "
                "priority=?, updated_at=? WHERE id=?",
                ("new" if segs else "skipped", None if segs else "no GTA VI part", dur,
                 json.dumps(segs), priority(perm, "vod", None), now(), existing["id"]))
            db.conn.commit()
            if segs:
                res.ended.append({"streamer": s["name"], "title": full.get("title"), "platform": "twitch"})
            continue
        row = _insert(db, platform="twitch", item_id=vid, streamer=s["name"], lang=s.get("lang"),
                      kind="vod", title=full.get("title"),
                      url=f"https://www.twitch.tv/videos/{vid.lstrip('v')}", duration=dur,
                      views=full.get("view_count"), segments_json=segs,
                      status="new" if segs else "skipped",
                      skip_reason=None if segs else "no GTA VI part",
                      priority=priority(perm, "vod", None))
        if segs:
            res.new.append(row)


def _scan_twitch_clips(db, s, perm, res, flat_list, info):
    cfg = settings()["sources"]
    login = s["twitch"]
    url = f"https://www.twitch.tv/{login}/clips?filter=clips&range={cfg['clips_range']}"
    entries = [e for e in flat_list(url, cfg["max_clips_per_streamer"])
               if e.get("id") and not _get(db, "twitch", f"clip:{e['id']}")]

    def detail(e):
        try:
            return e, info(e.get("url") or e.get("webpage_url"), timeout=60)
        except ytdlp.YtdlpError as err:
            return e, err

    with ThreadPoolExecutor(6) as ex:
        details = list(ex.map(detail, entries))
    for e, full in details:
        if isinstance(full, Exception):
            res.errors.append(f"{s['name']} clip {e.get('id')}: {full}")
            continue
        cid = f"clip:{e['id']}"
        game_ok = is_gta(" ".join(full.get("categories") or []), full.get("title"))
        views = int(full.get("view_count") or 0)
        ok = game_ok and views >= cfg["min_clip_views"]
        row = _insert(db, platform="twitch", item_id=cid, streamer=s["name"], lang=s.get("lang"),
                      kind="clip", title=full.get("title"), url=full.get("webpage_url") or e.get("url"),
                      duration=float(full.get("duration") or 0), views=views,
                      segments_json=[[0.0, float(full.get("duration") or 0)]],
                      status="new" if ok else "skipped",
                      skip_reason=None if ok else ("not GTA VI" if not game_ok else "too few views"),
                      priority=priority(perm, "clip", views))
        if ok:
            res.new.append(row)


# ---------- main entry -------------------------------------------------

def scan(db: DB, flat_list: Fetcher = ytdlp.flat_list, info: Fetcher = ytdlp.info,
         only: str | None = None) -> ScanResult:
    res = ScanResult()
    for s in watchlist():
        if only and s["name"].lower() != only.lower():
            continue
        perm = permission(db, s)
        if perm == "blocked":
            continue
        jobs = []
        if s.get("youtube"):
            jobs.append(("youtube", _scan_youtube))
        if s.get("twitch"):
            jobs += [("twitch vods", _scan_twitch_vods), ("twitch clips", _scan_twitch_clips)]
        for label, fn in jobs:
            try:
                fn(db, s, perm, res, flat_list, info)
            except (ytdlp.YtdlpError, KeyError, ValueError) as e:
                msg = f"{s['name']} {label}: {e}"
                log.warning(msg)
                res.errors.append(msg)
    if not only:
        _scan_search(db, res, flat_list)
    db.set("last_scan", now())
    db.log(None, "scan", f"new={len(res.new)} ended={len(res.ended)} errors={len(res.errors)}")
    return res


def pending(db: DB, limit: int = 10) -> list:
    return db.conn.execute(
        "SELECT * FROM sources WHERE status IN ('new','live') "
        "ORDER BY status = 'live', priority DESC, first_seen DESC LIMIT ?", (limit,)
    ).fetchall()


def _fmt_dur(sec: float | None) -> str:
    sec = int(sec or 0)
    return f"{sec // 3600}h{sec % 3600 // 60:02d}m" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"


def describe(row) -> str:
    icon = {"clip": "✂️", "vod": "📼", "live": "🔴"}[row["kind"]]
    segs = json.loads(row["segments_json"] or "[]")
    gta = sum(b - a for a, b in segs)
    extra = f"{row['views']:,} views" if row["kind"] == "clip" else (
        "live now" if row["kind"] == "live" else f"GTA part {_fmt_dur(gta)}")
    return f"{icon} {row['streamer']} [{row['lang']}] — {(row['title'] or '')[:60]} · {extra}"


def summary_text(res: ScanResult, db: DB) -> str:
    lines = []
    if res.new:
        lines.append(f"🔎 {len(res.new)} new GTA VI sources")
        for kind, label in (("vod", "streams"), ("clip", "clips"), ("live", "live now")):
            n = sum(1 for r in res.new if r["kind"] == kind)
            if n:
                lines.append(f"  • {n} {label}")
    if res.ended:
        lines.append(f"🏁 {len(res.ended)} live streams ended → ready to clip")
        lines += [f"  • {e['streamer']} — {(e['title'] or '')[:50]}" for e in res.ended[:5]]
    if res.errors:
        lines.append(f"⚠️ {len(res.errors)} errors (see /sources)")
    top = pending(db, 5)
    if top:
        lines.append("\nTop of the queue:")
        lines += [describe(r) for r in top]
    return "\n".join(lines)
