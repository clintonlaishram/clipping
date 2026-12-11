"""Review logic behind the Telegram commands. Pure functions over the DB so
they can be tested without Telegram."""

from __future__ import annotations

import html
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .config import settings
from .db import DB

PLATFORM_ALIASES = {
    "yt": "yt", "youtube": "yt", "shorts": "yt",
    "ig": "ig", "insta": "ig", "instagram": "ig", "reels": "ig",
    "fb": "fb", "facebook": "fb",
}
PLATFORM_NAMES = {"yt": "YouTube Shorts", "ig": "Instagram", "fb": "Facebook"}
FINAL = {"posted"}


class ReviewError(ValueError):
    """User-facing error; the message is sent back to Telegram as-is."""


def tz() -> ZoneInfo:
    return ZoneInfo(settings()["schedule"]["timezone"])


# ---------- parsing -----------------------------------------------------

def parse_id(token: str) -> int:
    token = token.lstrip("#")
    if not token.isdigit():
        raise ReviewError(f"'{token}' is not a clip number. Example: /approve 142")
    return int(token)


def parse_platforms(tokens: list[str]) -> list[str]:
    if not tokens or tokens == ["all"]:
        return list(settings()["platforms"])
    out = []
    for t in tokens:
        p = PLATFORM_ALIASES.get(t.lower())
        if not p:
            raise ReviewError(f"Unknown platform '{t}'. Use yt, ig, fb or all.")
        if p not in out:
            out.append(p)
    return out


def parse_time(token: str) -> float:
    """'31' → 31.0, '0:31' → 31.0, '1:02.5' → 62.5"""
    try:
        parts = [float(p) for p in token.split(":")]
    except ValueError:
        raise ReviewError(f"'{token}' is not a time. Example: 0:31")
    secs = 0.0
    for p in parts:
        secs = secs * 60 + p
    return secs


def fmt_time(secs: float) -> str:
    return f"{int(secs // 60)}:{secs % 60:04.1f}"


def _clip(db: DB, clip_id: int):
    clip = db.get_clip(clip_id)
    if not clip:
        raise ReviewError(f"Case #{clip_id} not found.")
    return clip


def _editable(db: DB, clip_id: int):
    clip = _clip(db, clip_id)
    if clip["status"] in FINAL:
        raise ReviewError(f"Case #{clip_id} is already posted.")
    return clip


# ---------- scheduling --------------------------------------------------

def audience_of(clip) -> str:
    """'india' for Indian creators (their fans watch in IST evenings), else 'global'
    (mostly US — IST early morning is US evening). Comparisons count as global unless
    every creator in them is Indian."""
    from .sources import find_streamer
    m = json.loads(clip["moment_json"] or "{}") if clip["moment_json"] else {}
    names = [x["streamer"] for x in m["segments"]] if m.get("type") == "compare" else [clip["streamer"] or ""]
    langs = [(find_streamer(n) or {}).get("lang") or ("hi" if clip["lang"] == "hi" else "en") for n in names]
    return "india" if langs and all(l == "hi" for l in langs) else "global"


def slots_for(audience: str | None) -> list[str]:
    sched = settings()["schedule"]
    by = sched.get("audience_slots") or {}
    return by.get(audience) or sched["slots"]


def next_free_slot(db: DB, now: datetime | None = None, audience: str | None = None) -> datetime:
    now = (now or datetime.now(tz())).astimezone(tz())
    taken = {
        r["scheduled_at"] for r in db.booked(now) if r["scheduled_at"]
    }
    # schedule.start_date: no streamer slot before this day (user, 10 Dec: the new clips start on 13 Dec)
    first = now
    if settings()["schedule"].get("start_date"):
        s = datetime.fromisoformat(str(settings()["schedule"]["start_date"])).replace(tzinfo=tz())
        first = max(now, s)
    for day in range(0, 30):
        date = (first + timedelta(days=day)).date()
        for slot in slots_for(audience):
            h, m = map(int, slot.split(":"))
            t = datetime(date.year, date.month, date.day, h, m, tzinfo=tz())
            if t > now and t.isoformat() not in taken:
                return t
    return now + timedelta(minutes=5)


def at_time(token: str, now: datetime | None = None) -> datetime:
    """'19:30' → today 19:30 (or tomorrow if already past). 'now' → now."""
    now = (now or datetime.now(tz())).astimezone(tz())
    if token.lower() == "now":
        return now
    try:
        h, m = map(int, token.split(":"))
        t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    except ValueError:
        raise ReviewError(f"'{token}' is not a time. Example: /schedule 142 19:30")
    return t if t > now else t + timedelta(days=1)


def _fmt_when(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(tz()).strftime("%a %d %b, %H:%M")


# ---------- actions -----------------------------------------------------

def gate_flags(clip) -> list[str]:
    """Reasons the safety gate would have dropped this clip (empty = it passed)."""
    checks = json.loads(clip["checks_json"] or "{}")
    return checks.get("gate_drop", [])


def is_manual_upload(clip) -> bool:
    """Layouts exported silent for in-app music (settings posting.manual_layouts, user 10 Dec):
    the bot never posts them; they're uploaded in the browser with the music added by hand."""
    kinds = (settings().get("posting") or {}).get("manual_layouts") or []
    try:
        kind = json.loads(clip["layout_json"] or "{}").get("type")
    except (TypeError, ValueError):
        kind = None
    return clip["format"] == "layout" and kind in kinds


def approve(db: DB, clip_id: int, platforms: list[str], when: datetime | None = None,
            now: datetime | None = None, confirm: bool = False) -> str:
    clip = _editable(db, clip_id)
    if clip["status"] == "rerender":
        raise ReviewError(f"Case #{clip_id} is being re-rendered — approve the new version when it arrives.")
    flags = gate_flags(clip)
    if flags and not confirm:
        raise ReviewError(f"🛑 Case #{clip_id} was flagged by the safety gate: {'; '.join(flags)[:200]}.\n"
                          f"Posting it can get a strike. If you've watched it and still want it: "
                          f"/approve {clip_id} confirm")
    if clip["format"] != "layout":
        # streamer clips never go to Instagram (user, 9–10 Dec: it flagged them as "not yours")
        platforms = [p for p in platforms if p != "ig"] or ["yt"]
    if when is None and clip["scheduled_at"]:
        # planned in CONTENT_PLAN.md (new-layout videos): keep that slot if it's still ahead
        planned = datetime.fromisoformat(clip["scheduled_at"])
        if planned > (now or datetime.now(tz())):
            when = planned
    when = when or next_free_slot(db, now, audience_of(clip))
    db.update_clip(clip_id, status="scheduled", platforms=",".join(platforms),
                   scheduled_at=when.isoformat(), reject_reason=None)
    if is_manual_upload(clip):
        # silent layouts (music picked in the app): uploaded by hand in the browser, never by the bot
        db.clear_queued_posts(clip_id)
        db.log(clip_id, "approved", f"{platforms} at {when.isoformat()} — manual upload (music in the app)")
        return (f"✅ Case #{clip_id} approved — manual upload (add the music in the app)\n"
                f"🕒 {_fmt_when(when.isoformat())}")
    db.queue_posts(clip_id, platforms)
    db.log(clip_id, "approved", f"{platforms} at {when.isoformat()}")
    names = ", ".join(PLATFORM_NAMES[p] for p in platforms)
    return f"✅ Case #{clip_id} approved → {names}\n🕒 {_fmt_when(when.isoformat())}"


def reject(db: DB, clip_id: int, reason: str = "") -> str:
    _editable(db, clip_id)
    db.update_clip(clip_id, status="rejected", reject_reason=reason or "no reason",
                   scheduled_at=None)
    db.clear_queued_posts(clip_id)
    db.log(clip_id, "rejected", reason)
    return f"❌ Case #{clip_id} rejected" + (f" — {reason}" if reason else "")


def schedule(db: DB, clip_id: int, token: str, now: datetime | None = None) -> str:
    clip = _editable(db, clip_id)
    platforms = (clip["platforms"] or ",".join(settings()["platforms"])).split(",")
    return approve(db, clip_id, platforms, when=at_time(token, now), now=now)


def set_title(db: DB, clip_id: int, text: str) -> str:
    if not text.strip():
        raise ReviewError("Give the new heading. Example: /title 142 Speed LOST IT 💀")
    _editable(db, clip_id)
    db.update_clip(clip_id, heading=text.strip(), status="rerender", checked=0)
    db.clear_queued_posts(clip_id)
    db.log(clip_id, "title", text)
    return f"✏️ Case #{clip_id} heading updated — re-rendering, the new version will be sent here."


def set_caption(db: DB, clip_id: int, text: str) -> str:
    if not text.strip():
        raise ReviewError("Give the new caption. Example: /caption 142 Speed did NOT expect that 😭 #GTA6")
    _editable(db, clip_id)
    db.update_clip(clip_id, caption=text.strip())
    db.log(clip_id, "caption", text)
    return f"📝 Case #{clip_id} caption updated."


def _bleeps(clip) -> list[list[float]]:
    return json.loads(clip["bleeps_json"] or "[]")


def add_bleep(db: DB, clip_id: int, token: str, length: float = 0.5) -> str:
    clip = _editable(db, clip_id)
    t = parse_time(token)
    bleeps = sorted(_bleeps(clip) + [[t, t + length]])
    db.update_clip(clip_id, bleeps_json=bleeps, status="rerender")
    db.clear_queued_posts(clip_id)
    return f"🔇 Case #{clip_id}: bleep added at {fmt_time(t)} — re-rendering."


def remove_bleep(db: DB, clip_id: int, token: str, tolerance: float = 0.6) -> str:
    clip = _editable(db, clip_id)
    t = parse_time(token)
    before = _bleeps(clip)
    after = [b for b in before if not (b[0] - tolerance <= t <= b[1] + tolerance)]
    if len(after) == len(before):
        raise ReviewError(f"No bleep near {fmt_time(t)} in Case #{clip_id}.")
    db.update_clip(clip_id, bleeps_json=after, status="rerender")
    db.clear_queued_posts(clip_id)
    return f"🔊 Case #{clip_id}: bleep at {fmt_time(t)} removed — re-rendering."


def add_word(db: DB, word: str) -> str:
    word = word.strip().lower()
    if not word:
        raise ReviewError("Example: /addword bkl")
    return f"➕ '{word}' added to the bleep list." if db.add_word(word) else f"'{word}' is already on the list."


def set_mode(db: DB, mode: str) -> str:
    db.set("mode", mode)
    return {"spicy": "🌶️ Spicy mode ON — higher-energy picks first.",
            "safe": "🧊 Safe mode ON — lower-risk picks first."}[mode]


def set_bleep_style(db: DB, style: str) -> str:
    style = style.lower()
    if style not in ("beep", "mute"):
        raise ReviewError("Styles: beep, mute (sound effects come in Phase 4).")
    db.set("bleep_style", style)
    return f"🔇 Bleep style set to {style}."


def pause(db: DB) -> str:
    db.set("paused", "1")
    return "⏸️ Pipeline paused — nothing new will be sent or posted. /resume to continue."


def resume(db: DB) -> str:
    db.set("paused", "0")
    return "▶️ Pipeline resumed."


def is_paused(db: DB) -> bool:
    return db.get("paused", "0") == "1"


def queue_text(db: DB) -> str:
    review = db.clips_with_status("in_review", "ready", "rerender")
    sched = db.booked()
    lines = [f"📋 Waiting for review: {len(review)}"]
    lines += [f"  • #{c['id']} {c['streamer'] or ''} — {c['heading']} ({c['status']})" for c in review[:15]]
    lines.append(f"🕒 Scheduled: {len(sched)}")
    for c in sorted(sched, key=lambda c: c["scheduled_at"] or "")[:15]:
        lines.append(f"  • #{c['id']} {_fmt_when(c['scheduled_at'])} → {c['platforms']} — {c['heading']}")
    if is_paused(db):
        lines.append("⏸️ Pipeline is PAUSED")
    return "\n".join(lines)


def stats_text(db: DB) -> str:
    counts = db.status_counts()
    total = sum(counts.values())
    order = ["ready", "in_review", "rerender", "scheduled", "posted", "rejected", "dropped", "failed"]
    lines = [f"📊 Clips total: {total}"]
    lines += [f"  {s}: {counts[s]}" for s in order if counts.get(s)]
    lines.append(f"Mode: {db.get('mode', 'normal')} · Bleep: {db.get('bleep_style', settings()['bleep']['style'])}")
    lines.append("(View counts arrive in Phase 8.)")
    return "\n".join(lines)


HELP = """🎬 GrandTheftClipper commands
/approve 142 — post to all platforms (next free slot)
/approve 142 yt ig — only those platforms
/approve 142 now — post immediately
/reject 142 boring — drop it (reason helps tuning)
/title 142 New heading — re-render with new heading
/caption 142 text — change the post caption
/schedule 142 19:30 — post at a time
/bleep 142 0:31 — add a bleep · /unbleep 142 0:05 — remove
/bleepstyle beep|mute · /bleeplevel light|medium|strict · /addword word
/layout 142 split|bubble|gameplay|crop|fit|auto — change a clip's layout
/captions on|off
/dropped — clips the safety gate stopped · /force 142 — send a HIGH-risk one anyway

📤 Posting
/delete 142 — remove a posted clip from YouTube & Facebook
/claim 142 ig note — record a copyright claim (raises that streamer's risk)
/accounts — which platforms are connected
/claude question — ask Claude about the channel (reply to continue, /claude new to restart)
/mandy — Mandy mission progress · /mandy build — a 3-creator comparison now · /mandy single — one creator's clip now · /mandy redo 10 — regenerate a Mandy clip from scratch · /mandy drop name / add name — leave a creator out of Mandy clips
/spicy · /safe — picking mode
/queue · /stats · /views · /pause · /resume · /whoami

🔎 Sources
/sources — GTA VI streams & clips waiting to be clipped
/scan — look for new ones now
/watchlist — streamers being watched
/campaign name · /allow name · /block name · /unknown name"""


# ---------- review message ---------------------------------------------

def review_caption(clip) -> str:
    """HTML caption for the Telegram review message (≤1024 chars)."""
    e = html.escape
    checks = json.loads(clip["checks_json"] or "{}")
    bleeps = json.loads(clip["bleeps_json"] or "[]")
    risk_icon = {"low": "🟢", "medium": "🟡", "high": "🔴"}.get(clip["risk_level"], "⚪")
    flags = checks.get("gate_drop", [])
    lines = ([f"🛑 <b>SAFETY GATE WOULD DROP THIS</b>: {e('; '.join(flags)[:150])}",
              "Watch it carefully — approving needs /approve N confirm", ""] if flags else []) + [
        f"🎬 <b>Case #{clip['id']}</b> — {e(clip['streamer'] or 'unknown')}",
        f"<b>{e(clip['heading'] or '')}</b>",
        f"⭐ Wanted Level: {'★' * (clip['spice'] or 0)}{'☆' * (6 - (clip['spice'] or 0))}",
        "",
        f"{'✅' if checks.get('content', {}).get('ok', True) else '⚠️'} Content: {e(checks.get('content', {}).get('note', 'not checked yet (Phase 5)'))}",
        f"{'✅' if checks.get('quality', {}).get('ok', True) else '⚠️'} Quality: {e(checks.get('quality', {}).get('note', 'not checked yet (Phase 5)'))}",
        f"{risk_icon} Risk: {e(clip['risk_level'].upper())} {e(checks.get('risk', {}).get('note', ''))}".rstrip(),
    ]
    keys = clip.keys()
    moment = json.loads(clip["moment_json"]) if "moment_json" in keys and clip["moment_json"] else {}
    if moment.get("quote_en"):
        q = moment["quote_en"]
        if moment.get("quote") and moment["quote"].strip().lower() != q.strip().lower():
            q = f"{moment['quote']} → {q}"
        lines.append(f"🗣️ “{e(q[:160])}”")
    if "layout_json" in keys and clip["layout_json"]:
        lay = json.loads(clip["layout_json"]).get("type", "fit")
        cap = json.loads(clip["captions_json"] or "{}") if clip["captions_json"] else {}
        icon = {"split": "📷 facecam split", "crop": "🎯 face crop", "fit": "🖼️ full frame",
                "gameplay": "🎮 full gameplay", "bubble": "🫧 gameplay + face bubble"}.get(lay, lay)
        cl = {"en": "English", "hinglish": "Hinglish"}.get(cap.get("lang"), cap.get("lang") or "none")
        lines.append(f"{icon} · 💬 captions: {cl}")
    if moment.get("type") == "compare":
        lines.append("🎭 Same Moment: " + " → ".join(
            f"{e(x['streamer'])} ({int(x['stream_t'] // 3600)}:{int(x['stream_t'] // 60 % 60):02d}:{int(x['stream_t'] % 60):02d})" for x in moment.get("segments", [])))
    if "format" in keys and clip["format"] == "world_heist":
        lines.append(f"🌍 World Heist — translated from {e(clip['lang'] or '?')}")
    if bleeps:
        lines.append(f"🔇 Bleeps: {', '.join(fmt_time(b[0]) for b in bleeps)}")
    if clip["scheduled_at"] and clip["status"] != "scheduled":
        lines.append(f"📅 Planned: {_fmt_when(clip['scheduled_at'])} (approve keeps this time)")
    if clip["source_url"]:
        lines.append(f"🔗 {e(clip['source_url'])}")
    head = "\n".join(lines)[:900]
    if head.count("<b>") > head.count("</b>"):            # never cut through a tag
        head = head[:head.rfind("<b>")]
    caption = clip["caption"] or "(no caption)"
    while caption and len(head) + len(e(caption)) + 12 > 1020:   # Telegram caption limit: 1024
        caption = caption[:-20] + "…" if len(caption) > 21 else ""
    return f"{head}\n\n<i>{e(caption)}</i>" if caption else head


# ---------- command dispatcher (used by the bot and tests) --------------

def handle_command(db: DB, cmd: str, args: list[str], now: datetime | None = None) -> str:
    cmd = cmd.lower().lstrip("/").split("@")[0]
    need_id = {"approve", "reject", "title", "caption", "schedule", "bleep", "unbleep"}
    if cmd in need_id and not args:
        raise ReviewError(f"Which clip? Example: /{cmd} 142")
    if cmd == "approve":
        rest = args[1:]
        when = None
        if any(a.lower() == "now" for a in rest):
            rest = [a for a in rest if a.lower() != "now"]
            when = (now or datetime.now(tz()))
        confirm = any(a.lower() == "confirm" for a in rest)
        rest = [a for a in rest if a.lower() != "confirm"]
        return approve(db, parse_id(args[0]), parse_platforms(rest), when=when, now=now, confirm=confirm)
    if cmd == "reject":
        return reject(db, parse_id(args[0]), " ".join(args[1:]))
    if cmd == "title":
        return set_title(db, parse_id(args[0]), " ".join(args[1:]))
    if cmd == "caption":
        return set_caption(db, parse_id(args[0]), " ".join(args[1:]))
    if cmd == "schedule":
        if len(args) < 2:
            raise ReviewError("Example: /schedule 142 19:30")
        return schedule(db, parse_id(args[0]), args[1], now=now)
    if cmd == "bleep":
        if len(args) < 2:
            raise ReviewError("Example: /bleep 142 0:31")
        return add_bleep(db, parse_id(args[0]), args[1])
    if cmd == "unbleep":
        if len(args) < 2:
            raise ReviewError("Example: /unbleep 142 0:05")
        return remove_bleep(db, parse_id(args[0]), args[1])
    if cmd == "addword":
        return add_word(db, " ".join(args))
    if cmd == "bleepstyle":
        return set_bleep_style(db, args[0] if args else "")
    if cmd in ("spicy", "safe"):
        return set_mode(db, cmd)
    if cmd == "pause":
        return pause(db)
    if cmd == "resume":
        return resume(db)
    if cmd == "queue":
        return queue_text(db)
    if cmd == "stats":
        return stats_text(db)
    if cmd == "sources":
        from . import sources as src
        rows = src.pending(db, 12)
        last = db.get("last_scan")
        head = f"🔎 Waiting to be clipped (last scan {last[11:16] + ' UTC' if last else 'never'}):"
        return "\n".join([head] + [src.describe(r) for r in rows]) if rows else head + "\n(nothing yet — /scan)"
    if cmd in ("allow", "campaign", "block", "unknown"):
        from . import sources as src
        if not args:
            raise ReviewError(f"Example: /{cmd} IShowSpeed")
        perm = {"allow": "allowed", "block": "blocked"}.get(cmd, cmd)
        try:
            name = src.set_permission(db, " ".join(args), perm)
        except ValueError as e:
            raise ReviewError(str(e))
        icon = {"campaign": "💰", "allowed": "✅", "blocked": "⛔", "unknown": "❔"}[perm]
        return f"{icon} {name} → {perm}"
    if cmd == "dropped":
        rows = db.conn.execute("SELECT id, streamer, heading, reject_reason FROM clips "
                               "WHERE status = 'dropped' ORDER BY id DESC LIMIT 10").fetchall()
        if not rows:
            return "🛡️ No dropped clips."
        return "🛡️ Dropped by the safety gate:\n" + "\n".join(
            f"  • #{r['id']} {r['streamer'] or ''} — {r['heading']}\n    {r['reject_reason']}" for r in rows)
    if cmd == "force":
        if not args:
            raise ReviewError("Example: /force 142")
        clip = _clip(db, parse_id(args[0]))
        if clip["status"] != "dropped":
            raise ReviewError(f"Case #{clip['id']} wasn't dropped.")
        checks = json.loads(clip["checks_json"] or "{}")
        checks.setdefault("gate_drop", [(clip["reject_reason"] or "dropped").removeprefix("auto: ")])
        db.update_clip(clip["id"], status="ready", reject_reason=None, checks_json=checks)
        db.log(clip["id"], "forced")
        return f"⚠️ Case #{clip['id']} sent for review despite HIGH risk — your call."
    if cmd == "claim":
        from .publisher import record_claim
        if len(args) < 2 or args[1].lower() not in ("yt", "ig", "fb"):
            raise ReviewError("Example: /claim 142 ig copyright notice from Kai's team")
        clip = _clip(db, parse_id(args[0]))
        streamer, n = record_claim(db, clip["id"], args[1].lower(), " ".join(args[2:]))
        return (f"🚨 Claim recorded for Case #{clip['id']} ({streamer}). {streamer} has {n} claim(s) — "
                + ("their new clips will be dropped by the safety gate. Use /block to stop clipping them."
                   if n >= 2 else "their clips now get a higher risk score."))
    if cmd == "captions":
        state = (args[0].lower() if args else "")
        if state not in ("on", "off"):
            raise ReviewError("Example: /captions off")
        db.set("captions", state)
        return f"💬 Captions {state.upper()} for new renders."
    if cmd == "bleeplevel":
        lvl = (args[0].lower() if args else "")
        if lvl not in ("light", "medium", "strict"):
            raise ReviewError("Levels: light (slurs only), medium (strong swears), strict (all)")
        db.set("bleep_level", lvl)
        return f"🔇 Bleep level: {lvl} (applies to clips prepared from now on)."
    if cmd == "layout":
        if len(args) < 2 or args[1].lower() not in ("fit", "split", "crop", "gameplay", "bubble", "auto"):
            raise ReviewError("Example: /layout 142 bubble   (split · bubble · gameplay · crop · fit · auto)")
        clip = _editable(db, parse_id(args[0]))
        kind = args[1].lower()
        lay = json.loads(clip["layout_json"] or "{}")
        if kind == "auto":
            db.update_clip(clip["id"], prepared=0, status="rerender")
        else:
            if kind in ("split", "bubble") and not lay.get("cam"):
                raise ReviewError("No facecam was found in this clip — try fit or crop.")
            if kind == "crop" and lay.get("face_cx") is None:
                face = lay.get("face")      # follow the facecam's face, else the centre
                lay["face_cx"] = face[0] + face[2] // 2 if face else (lay.get("src") or [1920])[0] // 2
            lay["type"] = kind
            db.update_clip(clip["id"], layout_json=json.dumps(lay), status="rerender")
        db.clear_queued_posts(clip["id"])
        return f"🖼️ Case #{clip['id']} → layout {kind} — re-rendering."
    if cmd == "watchlist":
        from . import sources as src
        lines = ["👀 Watchlist:"]
        for s in src.watchlist():
            plats = " ".join(p for p in ("youtube", "twitch") if s.get(p))
            lines.append(f"  • {s['name']} [{s.get('lang')}] {plats} — {src.permission(db, s)}")
        return "\n".join(lines)
    if cmd == "accounts":
        from . import meta, youtube
        lines = ["🔌 Platforms:"]
        lines.append(f"  YouTube: {'✅ connected' if youtube.connected() else '❌ not connected (python -m gtc youtube-login)'}")
        if meta.connected():
            c = meta.creds()
            lines.append(f"  Facebook: ✅ Page “{c.get('page_name')}”")
            lines.append(f"  Instagram: {'✅ @' + c['ig_username'] if c.get('ig_username') else '❌ not linked to the Page'}")
        else:
            lines.append("  Facebook + Instagram: ❌ not connected (python -m gtc meta-login)")
        return "\n".join(lines)
    if cmd in ("help", "start"):
        return HELP
    raise ReviewError(f"Unknown command /{cmd}. Send /help for the list.")
