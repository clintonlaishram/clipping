"""/claude in Telegram — chat with Claude about the channel.

Runs Claude Code headless on your Claude plan, inside this project, READ-ONLY:
it can read the code, config, logs and the database (via `python -m gtc sql`)
to explain what's going on, but it can't edit files or change settings.
One conversation per Telegram chat; `/claude new` starts over.
"""

from __future__ import annotations

import json
import logging
import os
import re
import sqlite3
import subprocess
from pathlib import Path

from . import DATA, ROOT
from .config import settings
from .db import DB

log = logging.getLogger("gtc.assistant")

LOGS = Path.home() / "Library" / "Logs" / "GrandTheftClipper"
PY = ".venv/bin/python -m gtc"

SYSTEM = f"""You are the assistant in the private Telegram review group of GrandTheftClipper — an \
automated GTA VI clipping channel (YouTube Shorts / Instagram / Facebook Reels). The owner chats \
with you from Telegram, often from a phone: answer short and clear, plain text (no markdown tables \
or headers), in the language they write in (English or Hinglish).

You are inside the project folder. Useful places:
- README.md, PLAN.md (phases), SETUP.md · gtc/*.py (code) · config/settings.yaml, config/watchlist.yaml
- bot log: {LOGS}/bot.log (newest lines at the end — use Grep or Read with an offset)
- database (SQLite): tables clips (one per "Case #"), posts, sources, mission_hits, mission_scans,
  events, kv. Query it ONLY with: {PY} sql "SELECT …"
- status: {PY} stats · {PY} queue · {PY} sources

You are READ-ONLY: you can't edit files, change settings, approve or post. When the owner wants \
something done, tell them the exact Telegram command (approve/reject/title/caption/schedule/bleep/\
layout/captions/spicy/safe/pause/resume/campaign/allow/block/mandy/claim/delete — see the /help \
text in gtc/review.py), or say clearly that it needs a code change from the developer and what it is.
Never reveal tokens or secrets (.env, data/*token*)."""

TOOLS = "Read,Grep,Glob,Bash"
ALLOWED = ["Read", "Grep", "Glob", f"Bash({PY} sql:*)", f"Bash({PY} stats)", f"Bash({PY} queue)",
           f"Bash({PY} sources)"]
DENIED = ["Read(./.env)", "Read(./.env.*)", "Read(./data/*token*)", "Read(./config/youtube_client_secret.json)"]


class AssistantError(RuntimeError):
    pass


def readonly_query(q: str, limit: int = 50) -> str:
    """A single SELECT, on a read-only connection, results as text."""
    if not re.match(r"^\s*(select|with)\b", q, re.I) or ";" in q.strip().rstrip(";"):
        return "Only a single SELECT query is allowed."
    conn = sqlite3.connect(f"file:{DATA / 'gtc.sqlite3'}?mode=ro", uri=True)
    try:
        cur = conn.execute(q.strip().rstrip(";"))
        cols = [d[0] for d in cur.description or []]
        rows = cur.fetchmany(limit)
    except sqlite3.Error as e:
        return f"SQL error: {e}"
    finally:
        conn.close()
    out = [" | ".join(cols)] + [" | ".join(str(v)[:200] for v in r) for r in rows]
    return "\n".join(out) + (f"\n(first {limit} rows)" if len(rows) == limit else "")


def _session_key(chat_id: int) -> str:
    return f"claude_session:{chat_id}"


def reset(db: DB, chat_id: int) -> None:
    db.set(_session_key(chat_id), "")


def chat(db: DB, chat_id: int, text: str, runner=subprocess.run) -> str:
    """One turn of the conversation. Returns Claude's reply text."""
    from .ranker import claude_cli
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    session = db.get(_session_key(chat_id))
    cmd = [claude_cli(), "-p", "--output-format", "json",
           "--model", settings()["moments"].get("subscription_model", "opus"),
           "--append-system-prompt", SYSTEM, "--tools", TOOLS,
           "--allowedTools", *ALLOWED, "--disallowedTools", *DENIED,
           "--add-dir", str(LOGS), "--setting-sources", ""]
    if session:
        cmd += ["--resume", session]
    try:
        res = runner(cmd, input=text, capture_output=True, text=True, timeout=600, cwd=str(ROOT), env=env)
    except subprocess.TimeoutExpired:
        raise AssistantError("Claude took longer than 10 minutes — try a narrower question.")
    try:
        data = json.loads(res.stdout.strip())
    except json.JSONDecodeError:
        if session and "session" in (res.stderr or "").lower():   # old conversation is gone
            reset(db, chat_id)
            return chat(db, chat_id, text, runner)
        raise AssistantError(f"Claude Code failed: {(res.stderr or res.stdout)[-300:]}")
    if data.get("session_id"):
        db.set(_session_key(chat_id), data["session_id"])
    if data.get("is_error"):
        msg = str(data.get("result") or data.get("subtype") or "error")
        if "login" in msg.lower() or "auth" in msg.lower():
            raise AssistantError("Claude Code is not logged in — run: ~/.local/bin/claude auth login")
        if "limit" in msg.lower():
            raise AssistantError(f"Claude plan usage limit reached — try again after it resets ({msg[:120]})")
        raise AssistantError(f"Claude: {msg[:300]}")
    log.info("/claude: %s ms, cost-equivalent $%s", data.get("duration_ms"), data.get("total_cost_usd"))
    return (data.get("result") or "").strip() or "(no answer)"


def split(text: str, size: int = 3900) -> list[str]:
    """Telegram messages max out at 4096 characters."""
    parts = []
    while len(text) > size:
        cut = text.rfind("\n", 0, size)
        cut = cut if cut > size // 2 else size
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    return parts + ([text] if text else [])
