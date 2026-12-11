"""Telegram review bot.

- Every few seconds: re-renders clips marked 'rerender' and sends clips marked
  'ready' to the review group with Approve / Reject / Edit buttons.
- Only users in TELEGRAM_ALLOWED_USER_IDS, inside TELEGRAM_REVIEW_CHAT_ID,
  can control it. Everyone else is ignored (except /whoami, which only
  echoes ids so you can fill in .env).
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CallbackQueryHandler, CommandHandler, ContextTypes, MessageHandler, filters,
)

from . import DATA, dashboard
from . import review as rv
from .config import secrets, settings
from .db import DB
from .render import make_preview

log = logging.getLogger("gtc.bot")

COMMANDS = ["approve", "reject", "title", "caption", "schedule", "bleep", "unbleep",
            "addword", "bleepstyle", "spicy", "safe", "pause", "resume", "queue",
            "stats", "help", "start", "sources", "allow", "campaign", "block",
            "unknown", "watchlist", "captions", "bleeplevel", "layout", "dropped", "force",
            "claim", "accounts"]


def keyboard(clip_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Approve all", callback_data=f"ap:{clip_id}:all"),
         InlineKeyboardButton("❌ Reject", callback_data=f"rj:{clip_id}")],
        [InlineKeyboardButton("▶️ YT only", callback_data=f"ap:{clip_id}:yt"),
         InlineKeyboardButton("📸 IG + FB", callback_data=f"ap:{clip_id}:ig,fb"),
         InlineKeyboardButton("✏️ Edit", callback_data=f"ed:{clip_id}")],
    ])


def authorized(update: Update) -> bool:
    sec = secrets()
    user = update.effective_user
    chat = update.effective_chat
    return bool(
        user and chat
        and user.id in sec.allowed_user_ids
        and (sec.review_chat_id is None or chat.id == sec.review_chat_id)
    )


# ---------- handlers -----------------------------------------------------

async def on_command(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not authorized(update):
        return
    db: DB = ctx.bot_data["db"]
    text = update.effective_message.text or ""
    cmd, *args = text.split()
    try:
        reply = rv.handle_command(db, cmd, args)
    except rv.ReviewError as e:
        reply = f"⚠️ {e}"
    await update.effective_message.reply_text(reply)


async def on_gtc(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/gtc — short status + the dashboard link (opens on the Mac running the bot)."""
    if not authorized(update):
        return
    d = await asyncio.to_thread(dashboard.snapshot)
    c, b = d["counts"], d["bot"]
    run = [f"• {k}: {v['what']} ({v['for']})" for k, v in b["jobs"].items()]
    run += [f"• making clips: {p['streamer']} — {(p['title'] or '')[:50]} ({p['since']})" for p in d["processing"]]
    pipe = [f"• #{x['id']} {x['heading']} — {st}" for st, xs in
            (("rendering", d["pipeline"]["rerender"]), ("to Telegram", d["pipeline"]["ready"]),
             ("in review", d["pipeline"]["in_review"])) for x in xs]
    nxt = [f"• {day['date'][:3]} {sl['time']} {'🇮🇳' if sl['aud'] == 'india' else '🌍'} "
           f"{'#%d %s' % (sl['clip']['id'], sl['clip']['heading']) if sl['clip'] else '— empty'}"
           for day in d["days"] for sl in day["slots"] if not sl["past"]][:8]
    text = (f"🎬 GTC — {d['now']}\n"
            f"{'⏸ paused' if b['paused'] else '▶️ running'} · up {b['uptime']}"
            f"{' · clip-making waits (a day is full)' if b['backlog_full'] else ''}\n\n"
            f"⚙️ Now:\n" + ("\n".join(run) or "• idle") + "\n\n"
            f"🛠 Pipeline:\n" + ("\n".join(pipe) or "• nothing in progress") + "\n\n"
            f"📅 Next slots:\n" + "\n".join(nxt) + "\n\n"
            f"To make: {d['need']['india']} 🇮🇳 + {d['need']['global']} 🌍 empty slots (3 days) · "
            f"{d['src_counts'].get('new', 0)} streams queued · {c.get('scheduled', 0)} scheduled · "
            f"{c.get('posted', 0)} posted\n\n"
            f"📊 Dashboard (on the Mac): http://127.0.0.1:{dashboard.PORT}")
    await update.effective_message.reply_text(text, disable_web_page_preview=True)


async def on_whoami(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    u, c = update.effective_user, update.effective_chat
    log.info("WHOAMI user_id=%s chat_id=%s chat_type=%s", u.id if u else None,
             c.id if c else None, c.type if c else None)
    await update.effective_message.reply_text(
        f"Your user id: {u.id if u else '?'}\nThis chat id: {c.id if c else '?'}\n"
        "Put them in .env as TELEGRAM_ALLOWED_USER_IDS and TELEGRAM_REVIEW_CHAT_ID."
    )


async def on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    q = update.callback_query
    if not authorized(update):
        await q.answer("Not allowed", show_alert=False)
        return
    db: DB = ctx.bot_data["db"]
    kind, clip_id, *rest = q.data.split(":")
    clip_id = int(clip_id)
    log.info("button %s", q.data)
    try:
        if kind in ("ap", "apc"):                  # apc = "post anyway" on a flagged clip
            plats = rv.parse_platforms(rest[0].split(",") if rest and rest[0] != "all" else [])
            own = db.get_clip(clip_id)
            if (not rest or rest[0] == "all") and own["format"] == "layout" and own["platforms"]:
                plats = [p for p in own["platforms"].split(",") if p]   # new-layout videos: their own YT + FB + IG
            if kind == "ap" and rv.gate_flags(db.get_clip(clip_id)):
                await _answer(q)
                await q.message.reply_text(
                    f"🛑 Case #{clip_id} was flagged by the safety gate:\n"
                    f"{'; '.join(rv.gate_flags(db.get_clip(clip_id)))[:300]}\n\n"
                    "Posting it can get a strike or limited reach. Watched it and still want it?",
                    reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("⚠️ Yes, post anyway",
                                             callback_data=f"apc:{clip_id}:{rest[0] if rest else 'all'}"),
                        InlineKeyboardButton("❌ Reject", callback_data=f"rj:{clip_id}")]]))
                return
            result = rv.approve(db, clip_id, plats, confirm=kind == "apc")
        elif kind == "rj":
            result = rv.reject(db, clip_id, "rejected with button")
        else:
            await _answer(q)
            await q.message.reply_text(
                f"Edit Case #{clip_id}:\n/title {clip_id} New heading\n/caption {clip_id} New caption\n"
                f"/bleep {clip_id} 0:12 · /unbleep {clip_id} 0:12\n/schedule {clip_id} 19:30"
            )
            return
    except rv.ReviewError as e:
        if not await _answer(q, str(e)[:190], alert=True):
            await q.message.reply_text(str(e))
        return
    await _answer(q, "Done")
    clip = db.get_clip(clip_id)
    try:
        if kind == "apc":                                 # the confirm prompt is a text message
            await q.edit_message_text(f"✅ {result}")
        else:
            await q.edit_message_caption(
                caption=rv.review_caption(clip) + f"\n\n<b>{result}</b>",
                parse_mode=ParseMode.HTML,
                reply_markup=None if kind == "rj" else keyboard(clip_id),
            )
    except Exception:                  # card couldn't be updated → still tell you what happened
        log.exception("could not update the review card for #%s", clip_id)
        await q.message.reply_text(result)


async def _answer(q, text: str = "", alert: bool = False) -> bool:
    """Stops the button spinner. A tap answered late (bot busy or restarting) can't be
    answered any more — that must not stop the approve/reject from being confirmed."""
    try:
        await q.answer(text, show_alert=alert)
        return True
    except Exception as e:
        log.warning("could not answer button: %s", e)
        return False


# ---------- background job: render + send for review --------------------

def _rerender(db: DB, clip) -> dict | None:
    """Render, then run the quality & safety gate. Returns the gate result."""
    from . import qa
    from .edit import render
    src = clip["raw_path"]
    if not src or not Path(src).exists():
        db.update_clip(clip["id"], status="failed")
        db.log(clip["id"], "render_failed", "raw source missing")
        return None
    out = render(db, clip["id"])
    db.update_clip(clip["id"], video_path=str(out))
    db.log(clip["id"], "rendered")
    result = qa.check(db, clip["id"], out, full=not clip["checked"])
    if result["verdict"] == "drop":
        # You decide: the clip still goes to review, marked, and approving it needs "confirm".
        checks = json.loads(db.get_clip(clip["id"])["checks_json"] or "{}")
        checks["gate_drop"] = result["reasons"]
        db.update_clip(clip["id"], status="ready", checks_json=checks)
        db.log(clip["id"], "gate_flagged", "; ".join(result["reasons"])[:200])
    elif result["verdict"] == "fix":
        # one automatic retry, matched to the problem
        fix = {"status": "rerender", "fix_attempts": (clip["fix_attempts"] or 0) + 1, "checked": 0}
        reasons = " ".join(result["reasons"])
        if "caption" in reasons:
            fix["prepared"] = 0            # redo transcript → captions → bleeps
        if "layout" in reasons or "title" in reasons:
            lay = json.loads(db.get_clip(clip["id"])["layout_json"] or "{}")
            lay["type"] = "gameplay"       # plain full-screen gameplay (webcam blurred if known)
            lay["captions"] = True
            fix["layout_json"] = json.dumps(lay)
        db.update_clip(clip["id"], **fix)
    else:
        db.update_clip(clip["id"], status="ready")
    return result


async def tick(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    db: DB = ctx.bot_data["db"]
    chat_id = secrets().review_chat_id
    for clip in db.clips_with_status("rerender"):
        try:
            result = await asyncio.to_thread(_rerender, db, clip)
            if result and result["verdict"] == "drop" and chat_id:
                await ctx.bot.send_message(
                    chat_id, f"🛑 Case #{clip['id']} was flagged by the safety gate "
                             f"({'; '.join(result['reasons'])[:200]}) — sending it anyway so you can decide.")
        except Exception as e:
            db.update_clip(clip["id"], status="failed")
            db.log(clip["id"], "render_failed", str(e)[:500])
            if chat_id:
                await ctx.bot.send_message(chat_id, f"⚠️ Case #{clip['id']} render failed: {str(e)[:300]}")
    if chat_id is None or rv.is_paused(db):
        return
    for clip in db.clips_with_status("ready"):
        path = Path(clip["video_path"] or "")
        if not path.exists():
            db.update_clip(clip["id"], status="rerender")
            continue
        # the light 720p Telegram copy lives in telegram/, so final.mp4 is the only video in the case folder (user, 10 Dec)
        preview = path.parent / "telegram" / "preview_720p.mp4"
        preview.parent.mkdir(parents=True, exist_ok=True)
        if not preview.exists() or preview.stat().st_mtime < path.stat().st_mtime:
            await asyncio.to_thread(make_preview, path, preview)
        with open(preview, "rb") as f:
            msg = await ctx.bot.send_video(
                chat_id, video=f, caption=rv.review_caption(clip),
                parse_mode=ParseMode.HTML, reply_markup=keyboard(clip["id"]),
                supports_streaming=True, width=1080, height=1920,
            )
        db.update_clip(clip["id"], status="in_review", tg_message_id=msg.message_id)
        db.log(clip["id"], "sent_for_review")


def finder_enabled() -> bool:
    """The streamer finder (stream scans, mission scans, moment finding). Off since 10 Dec (user):
    review, posting, the monitor and views keep running for the clips already made."""
    return bool((settings().get("finder") or {}).get("enabled", True))


# ---------- background job: source finder (Phase 2) ---------------------

def _scan_blocking():
    from .sources import scan, summary_text
    db = DB()  # own connection: runs in a worker thread
    res = scan(db)
    return res, summary_text(res, db)


async def scan_job(ctx: ContextTypes.DEFAULT_TYPE, force: bool = False) -> str | None:
    db: DB = ctx.bot_data["db"]
    if (rv.is_paused(db) and not force) or ctx.bot_data.get("scanning"):
        return None
    ctx.bot_data["scanning"] = True
    try:
        res, text = await asyncio.to_thread(_scan_blocking)
    finally:
        ctx.bot_data["scanning"] = False
    log.info("scan: %d new, %d ended, %d errors", len(res.new), len(res.ended), len(res.errors))
    chat_id = secrets().review_chat_id
    if chat_id and not force and settings()["sources"]["notify_new"] and (res.new or res.ended):
        await ctx.bot.send_message(chat_id, text)
    return text or "🔎 Nothing new."


async def on_scan(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not authorized(update):
        return
    if ctx.bot_data.get("scanning"):
        await update.effective_message.reply_text("🔎 A scan is already running…")
        return
    await update.effective_message.reply_text("🔎 Scanning the watchlist (takes 1–3 min)…")
    text = await scan_job(ctx, force=True)
    await update.effective_message.reply_text(text or "🔎 Nothing new.")


# ---------- background job: moment finder (Phase 3) ---------------------

def _process_blocking():
    from .moments import process_next
    return process_next(DB())  # own connection: runs in a worker thread


def making_hours() -> bool:
    """True inside moments.make_hours (IST, may wrap midnight); no setting = always."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    win = settings()["moments"].get("make_hours")
    if not win:
        return True
    t = datetime.now(ZoneInfo(settings()["schedule"]["timezone"])).strftime("%H:%M")
    a, b = win
    return a <= t < b if a < b else (t >= a or t < b)


def backlog_full(db: DB) -> bool:
    """Saves CPU/GPU: no new clips while a day's worth (one per posting slot) is already
    waiting for review or scheduled and not yet posted."""
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    horizon, need = fill_horizon(now)       # normally the next 24h, so empty slots get filled
    # only streamer clips fill the streamer slots: the planned layout videos (format "layout",
    # made by hand from CONTENT_PLAN.md) have their own slots and must not pause the finder
    waiting = db.conn.execute(
        "SELECT COUNT(*) FROM clips WHERE status IN ('rerender','ready','in_review') "
        "AND COALESCE(format, '') != 'layout'").fetchone()[0]
    waiting += sum(1 for r in db.booked()                             # slot still ahead
                   if (r["format"] if "format" in r.keys() else "") != "layout"
                   and (not r["scheduled_at"] or now < datetime.fromisoformat(r["scheduled_at"]) <= horizon))
    return waiting >= need


def fill_horizon(now):
    """(horizon, clips needed). Default: the next 24 h → one clip per slot. With
    moments.fill_until (a date, IST) set, clip-making keeps going until every slot up to the
    end of that day has a clip."""
    from datetime import date, datetime, time, timedelta
    from zoneinfo import ZoneInfo
    s = settings()
    slots = s["schedule"]["slots"]
    horizon, need = now + timedelta(hours=24), len(slots)
    until = s["moments"].get("fill_until")
    if not until:
        return horizon, need
    tz = ZoneInfo(s["schedule"]["timezone"])
    last = until if isinstance(until, date) else date.fromisoformat(str(until))
    end = datetime.combine(last, time(23, 59), tz)
    if end <= horizon:
        return horizon, need
    day, n = now.astimezone(tz).date(), 0
    while day <= last:
        for hm in slots:
            h, m = (int(v) for v in hm.split(":"))
            if now < datetime.combine(day, time(h, m), tz) <= end:
                n += 1
        day += timedelta(days=1)
    return end, max(n, need)


async def process_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    db: DB = ctx.bot_data["db"]
    if rv.is_paused(db) or ctx.bot_data.get("processing") or backlog_full(db) or not making_hours():
        return
    ctx.bot_data["processing"] = True
    dashboard.mark("moment finder", "finding the best moments in the next stream")
    try:
        result = await asyncio.to_thread(_process_blocking)
    except Exception as e:  # keep the bot alive; the source is retried later
        log.exception("processing failed")
        chat_id = secrets().review_chat_id
        if chat_id and any(k in str(e) for k in ("API key", "logged in", "usage limit", "not installed")):
            await ctx.bot.send_message(chat_id, f"⚠️ Moment finder: {e}")
        return
    finally:
        ctx.bot_data["processing"] = False
        dashboard.mark("moment finder", None)
    if result:
        row, ids = result
        log.info("processed source %s (%s): %d clips", row["id"], row["streamer"], len(ids))


# ---------- background jobs: mission focus (Phase 7) ----------------------

def _mission_scan_blocking():
    from .mission import active, scan_next
    db = DB()
    return [m for m in (scan_next(db, mission) for mission in active()) if m]


def _mission_build_blocking(force_kind: str | None = None):
    """Tops up today's mission clips (1 comparison + 2 singles by default) — at most
    one new clip per kind per run. force_kind builds one of that kind now."""
    from datetime import date
    from .mission import KINDS, active, build, built_today, daily_target
    db = DB()
    made = []
    # Cap across ALL missions (e.g. 1 comparison a day in total): the missions take turns
    # day by day — Mandy today, Vicki tomorrow — and the next one steps in if today's can't build.
    cap = settings().get("mission_limits", {})
    missions = active()
    if missions:
        k = date.today().toordinal() % len(missions)
        missions = missions[k:] + missions[:k]
    for mission in missions:
        for kind in KINDS:
            limit = cap.get(f"{kind}_per_day")
            if force_kind is None and limit is not None and \
                    sum(built_today(db, m, kind) for m in active()) >= int(limit):
                continue
            if force_kind == kind or (force_kind is None and
                                      built_today(db, mission, kind) < daily_target(mission, kind)):
                cid = build(db, mission, kind=kind)
                if cid:
                    made.append((mission, cid))
    return made


async def mission_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Searches one stream for the mission scene, then tops up today's comparisons."""
    db: DB = ctx.bot_data["db"]
    if rv.is_paused(db) or ctx.bot_data.get("mission_busy") or not making_hours():
        return
    ctx.bot_data["mission_busy"] = True
    dashboard.mark("mission research", "searching streams for story scenes / building mission clips")
    chat_id = secrets().review_chat_id
    try:
        found = [] if backlog_full(db) else await asyncio.to_thread(_mission_scan_blocking)
        made = await asyncio.to_thread(_mission_build_blocking)
    except Exception as e:
        log.exception("mission job failed")
        if chat_id and any(k in str(e) for k in ("logged in", "usage limit")):
            await ctx.bot.send_message(chat_id, f"⚠️ Mission finder: {e}")
        return
    finally:
        ctx.bot_data["mission_busy"] = False
        dashboard.mark("mission research", None)
    for m in found:
        log.info(m)
        if chat_id:
            await ctx.bot.send_message(chat_id, m)
    for mission, cid in made:
        log.info("mission %s: built comparison Case #%s", mission, cid)


async def on_mandy(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/mandy — progress · /mandy build — a comparison now · /mandy single — a single-creator clip now."""
    if not authorized(update):
        return
    from .mission import status_text
    args = (update.effective_message.text or "").split()[1:]
    if len(args) >= 2 and args[0].lower() in ("drop", "add"):
        from .mission import MissionError, set_excluded
        try:
            name = set_excluded(DB(), "mandy", " ".join(args[1:]), out=args[0].lower() == "drop")
        except MissionError as e:
            await update.effective_message.reply_text(f"⚠️ {e}")
            return
        await update.effective_message.reply_text(
            f"🚫 {name} won't be used in Mandy clips." if args[0].lower() == "drop" else
            f"✅ {name} is back in the Mandy clips.")
        return
    if len(args) >= 2 and args[0].lower() == "redo":
        from .mission import MissionError, redo
        try:
            cid = rv.parse_id(args[1])
            await update.effective_message.reply_text(f"♻️ Regenerating Case #{cid} from scratch (~3 min)…")
            new = await asyncio.to_thread(lambda: redo(DB(), cid))
        except (MissionError, rv.ReviewError) as e:
            await update.effective_message.reply_text(f"⚠️ {e}")
            return
        await update.effective_message.reply_text(f"♻️ Case #{cid} → new Case #{new} is rendering; it'll arrive here.")
        return
    if args and args[0].lower() in ("build", "single"):
        kind = "compare" if args[0].lower() == "build" else "single"
        if ctx.bot_data.get("mission_busy"):
            await update.effective_message.reply_text("⏳ The mission finder is busy — try again in a few minutes.")
            return
        ctx.bot_data["mission_busy"] = True
        try:
            await update.effective_message.reply_text("🎭 Building a Mandy clip (downloads + captions, ~3 min)…")
            made = await asyncio.to_thread(lambda: _mission_build_blocking(force_kind=kind))
        finally:
            ctx.bot_data["mission_busy"] = False
        await update.effective_message.reply_text(
            f"🎭 Case #{made[0][1]} is rendering — it'll arrive here for review." if made else
            "Not enough creators found yet (or every combination is used). /mandy shows progress.")
        return
    await update.effective_message.reply_text(status_text(DB(), "mandy"))


# ---------- /claude: chat with Claude from Telegram ----------------------

async def _claude_reply(update: Update, ctx: ContextTypes.DEFAULT_TYPE, text: str) -> None:
    from .assistant import AssistantError, chat, split
    msg = update.effective_message
    chat_id = update.effective_chat.id
    busy = ctx.bot_data.setdefault("claude_busy", set())
    if chat_id in busy:
        await msg.reply_text("⏳ Still thinking about the last question…")
        return
    busy.add(chat_id)

    async def typing():
        while True:
            try:
                await ctx.bot.send_chat_action(chat_id, "typing")
            except Exception:  # noqa: BLE001
                pass
            await asyncio.sleep(5)
    typer = asyncio.create_task(typing())
    try:
        answer = await asyncio.to_thread(lambda: chat(DB(), chat_id, text))
    except AssistantError as e:
        answer = f"⚠️ {e}"
    except Exception as e:  # noqa: BLE001
        log.exception("/claude failed")
        answer = f"⚠️ /claude failed: {str(e)[:200]}"
    finally:
        typer.cancel()
        busy.discard(chat_id)
    ids = ctx.bot_data.setdefault("claude_msgs", set())
    for part in split(answer):
        sent = await msg.reply_text(part, disable_web_page_preview=True)
        ids.add(sent.message_id)            # replying to any of these continues the chat


async def on_claude(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/claude <message> — ask Claude (read-only: explains, never changes anything).
    /claude new — start a fresh conversation. Reply to Claude's message to continue."""
    if not authorized(update):
        return
    from .assistant import reset
    text = (update.effective_message.text or "").split(maxsplit=1)
    text = text[1].strip() if len(text) > 1 else ""
    if text.lower() in ("new", "reset", "clear"):
        reset(DB(), update.effective_chat.id)
        await update.effective_message.reply_text("🧠 New conversation started. Ask me anything with /claude …")
        return
    if not text:
        await update.effective_message.reply_text(
            "🧠 Ask me about the channel, e.g.\n/claude why was case 10 flagged?\n"
            "/claude what's scheduled for tomorrow?\n/claude how does the Mandy finder work?\n"
            "Reply to my answer to continue · /claude new to start over. I can read everything but "
            "can't change anything.")
        return
    await _claude_reply(update, ctx, text)


async def on_reply(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """A reply to one of Claude's messages continues the conversation."""
    msg = update.effective_message
    if not msg or not msg.reply_to_message or not authorized(update):
        return
    if msg.reply_to_message.message_id in ctx.bot_data.get("claude_msgs", set()):
        await _claude_reply(update, ctx, msg.text or "")


# ---------- background jobs: posting + copyright monitor (Phase 6) -------

def _post_blocking():
    from .publisher import run_due
    return run_due(DB())


async def post_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    db: DB = ctx.bot_data["db"]
    if rv.is_paused(db) or ctx.bot_data.get("posting"):
        return
    ctx.bot_data["posting"] = True
    try:
        messages = await asyncio.to_thread(_post_blocking)
    except Exception:
        log.exception("posting failed")
        return
    finally:
        ctx.bot_data["posting"] = False
    chat_id = secrets().review_chat_id
    for m in messages:
        if chat_id:
            await ctx.bot.send_message(chat_id, m, disable_web_page_preview=True)


async def monitor_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    from .publisher import monitor_youtube
    try:
        messages = await asyncio.to_thread(lambda: monitor_youtube(DB()))
    except Exception:
        log.exception("monitor failed")
        return
    chat_id = secrets().review_chat_id
    for m in messages:
        if chat_id:
            await ctx.bot.send_message(chat_id, m, disable_web_page_preview=True)


async def views_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
    from . import views, youtube
    if not youtube.connected():
        return
    try:
        await asyncio.to_thread(lambda: views.snapshot(DB()))
    except Exception:
        log.exception("view snapshot failed")


async def on_views(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """/views — average views per slot / audience / streamer at the same age."""
    if not authorized(update):
        return
    from . import views
    await update.effective_message.reply_text(await asyncio.to_thread(lambda: views.report(DB())))


async def on_delete(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    if not authorized(update):
        return
    from .publisher import delete_everywhere
    args = (update.effective_message.text or "").split()[1:]
    try:
        clip_id = rv.parse_id(args[0]) if args else None
    except rv.ReviewError as e:
        await update.effective_message.reply_text(f"⚠️ {e}")
        return
    if clip_id is None:
        await update.effective_message.reply_text("Example: /delete 142")
        return
    out = await asyncio.to_thread(lambda: delete_everywhere(DB(), clip_id))
    await update.effective_message.reply_text(
        f"🗑️ Case #{clip_id}:\n" + ("\n".join(out) or "nothing was posted"), disable_web_page_preview=True)


def run() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    sec = secrets()
    if not sec.telegram_token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is missing in .env — see SETUP.md step 2.")
    if not sec.allowed_user_ids or sec.review_chat_id is None:
        log.warning("Allowed user ids / review chat id not set yet. Send /whoami in your group, "
                    "then fill in .env and restart. Commands are ignored until then.")
    app = (Application.builder().token(sec.telegram_token)
           .read_timeout(60).write_timeout(120).media_write_timeout(300).build())
    app.bot_data["db"] = DB()
    app.add_handler(CommandHandler("whoami", on_whoami))
    app.add_handler(CommandHandler("gtc", on_gtc))
    app.add_handler(CommandHandler("scan", on_scan))
    app.add_handler(CommandHandler("delete", on_delete))
    app.add_handler(CommandHandler("mandy", on_mandy))
    app.add_handler(CommandHandler("claude", on_claude))
    app.add_handler(CommandHandler("views", on_views))
    app.add_handler(MessageHandler(filters.REPLY & filters.TEXT & ~filters.COMMAND, on_reply))
    app.add_handler(CommandHandler(COMMANDS, on_command))
    app.add_handler(CallbackQueryHandler(on_button))
    app.job_queue.run_repeating(tick, interval=settings()["review"]["poll_seconds"], first=3)
    finder_on = finder_enabled()
    if finder_on:                                       # the streamer finder: scans, missions, moments
        app.job_queue.run_repeating(scan_job, interval=settings()["sources"]["scan_minutes"] * 60,
                                    first=90, job_kwargs={"max_instances": 1, "coalesce": True})
        app.job_queue.run_repeating(mission_job, interval=10 * 60, first=240,
                                    job_kwargs={"max_instances": 1, "coalesce": True})
    else:
        log.info("finder is off (settings finder.enabled): no stream scans, missions or moment finding")
    post_cfg = settings().get("posting", {})
    app.job_queue.run_repeating(post_job, interval=post_cfg.get("check_minutes", 1) * 60, first=30,
                                job_kwargs={"max_instances": 1, "coalesce": True})
    app.job_queue.run_repeating(monitor_job, interval=post_cfg.get("monitor_hours", 6) * 3600, first=600,
                                job_kwargs={"max_instances": 1, "coalesce": True})
    app.job_queue.run_repeating(views_job, interval=30 * 60, first=120,
                                job_kwargs={"max_instances": 1, "coalesce": True})
    if not finder_on:
        pass
    elif settings()["moments"].get("backend") == "subscription" or sec.anthropic_api_key:
        app.job_queue.run_repeating(process_job, interval=settings()["moments"]["process_minutes"] * 60,
                                    first=300, job_kwargs={"max_instances": 1, "coalesce": True})
    else:
        log.warning("API backend selected but ANTHROPIC_API_KEY not set — moment finder is off.")
    dashboard.start()
    log.info("GrandTheftClipper bot running. Ctrl+C to stop.")
    async def on_error(update, ctx):
        log.error("telegram handler error: %s", ctx.error, exc_info=ctx.error)
    app.add_error_handler(on_error)
    app.run_polling(allowed_updates=Update.ALL_TYPES)
