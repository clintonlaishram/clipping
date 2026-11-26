"""Claude picks the best moments from transcribed candidate windows and writes
the heading, caption, spice (Wanted Level) and hook score for each."""

from __future__ import annotations

import json
import logging

import anthropic

from .config import secrets, settings

log = logging.getLogger("gtc.ranker")

SYSTEM = """You are the head editor of GrandTheftClipper (@grandtheftclipper), a short-form channel \
(YouTube Shorts, Instagram Reels, Facebook Reels) that posts the best GTA VI moments from big \
streamers worldwide. The brand voice: a heist crew "stealing" the best moments — punchy, funny, \
high-energy, never mean-spirited.

You receive candidate windows from one stream (or one viewer-made clip). Each candidate has a \
transcript with timestamps in seconds relative to the window start, plus how loud/hyped the moment \
was (hype score) compared with the rest of the stream. Non-English streams are welcome: they feed \
the "World Heist" format, where we add translated captions.

Pick the moments that would stop a scroller in the first 2 seconds and pay off within {max_s} seconds:
- rage, panic, shock, big wins, fails, chaos, roasts, banter, genuine reactions to GTA VI
- a clear setup → payoff; the clip must make sense without context
- start 1–3 s before the action/line that hooks, end right after the payoff or reaction
  (no long tails). Cut at the transcript timestamps so no sentence is cut mid-word.
- duration between {min_s} and {max_s} seconds (aim for about 30 s; include the lead-up and the reaction)

Reject: dead air, menu/loading talk, sponsor reads, quiet story cutscenes, inside jokes that need \
context, and anything with nudity or sexual content, real-world violence, slurs or hate, \
harassment or mocking of bystanders/strangers, minors, or personal info (addresses, phone numbers).

For each moment you keep, write:
- heading: on-screen hook text, max 7 words, English, punchy, ALL-CAPS-friendly, may end with one \
emoji (💀 😭 🔥 😂). It must be TRUE to the clip — never invent events (no fake "BANNED", "ARRESTED").
- caption: the post caption, 1 short line + streamer credit ("🎥 @<streamer>"), English. For Hindi \
streamers you may write Hinglish.
- hashtags: 3–5, always including #GTA6 and the streamer's name tag.
- spice: Wanted Level 1–6 (6 = extreme rage/chaos, 1 = wholesome/chill).
- hook_score: 1–10 honest score of how likely it goes viral (most moments are 4–6; reserve 8+ \
for genuinely great ones).
- quote: the key line in the original language; quote_en: its English translation.
- why: one sentence on why it works.
- risk_flags: any of ["swearing", "music", "sensitive", "bystander", "misleading_risk"] that apply, \
else [].

Return at most {max_keep} moments, best first. Return an empty list if nothing is good — \
quality beats quantity."""

SCHEMA = {
    "type": "object",
    "properties": {
        "moments": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "candidate": {"type": "integer"},
                    "start": {"type": "number"},
                    "end": {"type": "number"},
                    "heading": {"type": "string"},
                    "caption": {"type": "string"},
                    "hashtags": {"type": "array", "items": {"type": "string"}},
                    "spice": {"type": "integer"},
                    "hook_score": {"type": "integer"},
                    "quote": {"type": "string"},
                    "quote_en": {"type": "string"},
                    "why": {"type": "string"},
                    "risk_flags": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["candidate", "start", "end", "heading", "caption", "hashtags",
                             "spice", "hook_score", "quote", "quote_en", "why", "risk_flags"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["moments"],
    "additionalProperties": False,
}

MODE_NOTE = {
    "spicy": "MODE: SPICY — favour the highest-energy rage/chaos moments; spice 4+ preferred.",
    "safe": "MODE: SAFE — favour wholesome, funny, low-risk moments; skip anything with heavy swearing.",
    "normal": "MODE: NORMAL — best overall moments.",
}


class RankerError(RuntimeError):
    pass


def build_user_message(source: dict, candidates: list[dict], mode: str) -> str:
    head = (f"Streamer: {source['streamer']} (stream language: {source.get('lang') or 'unknown'})\n"
            f"Source: {source['kind']} — {source.get('title') or ''}\n{MODE_NOTE.get(mode, MODE_NOTE['normal'])}\n")
    parts = [head]
    for c in candidates:
        lines = "\n".join(c["lines"]) or "(no speech)"
        parts.append(f"<candidate id=\"{c['id']}\" length=\"{c['length']:.0f}s\" hype=\"{c['hype']}\" "
                     f"detected_language=\"{c.get('language')}\">\n{lines}\n</candidate>")
    return "\n\n".join(parts)


def rank(source: dict, candidates: list[dict], mode: str = "normal") -> list[dict]:
    cfg = settings()["moments"]
    system = SYSTEM.format(min_s=cfg["min_seconds"], max_s=cfg["max_seconds"],
                           max_keep=cfg["clips_per_source"])
    data = ask(system, build_user_message(source, candidates, mode), SCHEMA, label="ranker")
    return data["moments"] if data else []


def ask(system: str, user: str, schema: dict, label: str = "claude",
        images: list | None = None) -> dict | None:
    """One structured-output request to Claude on the backend set in
    settings.yaml: 'subscription' (Claude Code on your Claude plan) or 'api'.
    images: optional PNG/JPEG paths shown before the text.
    Returns the parsed JSON, or None if Claude declined."""
    if settings()["moments"].get("backend", "subscription") == "subscription":
        return _ask_subscription(system, user, schema, label, images)
    return _ask_api(system, user, schema, label, images)


def _image_blocks(images: list | None) -> list[dict]:
    import base64
    from pathlib import Path
    blocks = []
    for p in images or []:
        p = Path(p)
        media = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
        blocks.append({"type": "image", "source": {"type": "base64", "media_type": media,
                                                   "data": base64.b64encode(p.read_bytes()).decode()}})
    return blocks


def claude_cli() -> str:
    import shutil
    from pathlib import Path
    for p in (shutil.which("claude"), Path.home() / ".local/bin/claude"):
        if p and Path(p).exists():
            return str(p)
    raise RankerError("Claude Code is not installed (see SETUP.md)")


def _ask_subscription(system: str, user: str, schema: dict, label: str,
                      images: list | None = None) -> dict | None:
    """Claude Code headless (`claude -p`): no tools, no project files, JSON out."""
    import os
    import subprocess
    import tempfile

    cfg = settings()["moments"]
    # Clean environment: never inherit another Claude app/session's settings or
    # credentials — always use the login stored by `claude auth login` (~/.claude).
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    cmd = [claude_cli(), "-p", "--json-schema", json.dumps(schema),
           "--system-prompt", system, "--tools", "", "--model", cfg.get("subscription_model", "opus"),
           "--no-session-persistence", "--setting-sources", ""]
    if images:   # images go in as a stream-json user message
        cmd += ["--input-format", "stream-json", "--output-format", "stream-json", "--verbose"]
        stdin = json.dumps({"type": "user", "message": {"role": "user", "content":
                            _image_blocks(images) + [{"type": "text", "text": user}]}}) + "\n"
    else:
        cmd += ["--output-format", "json"]
        stdin = user
    with tempfile.TemporaryDirectory() as tmp:   # empty dir: no CLAUDE.md / project context
        try:
            res = subprocess.run(cmd, input=stdin, capture_output=True, text=True,
                                 timeout=600, cwd=tmp, env=env)
        except subprocess.TimeoutExpired:
            raise RankerError("Claude Code timed out")
    out = res.stdout.strip()
    try:
        if images:
            results = [json.loads(l) for l in out.splitlines()
                       if l.startswith("{") and '"type":"result"' in l.replace(" ", "")]
            data = results[-1]
        else:
            data = json.loads(out)
    except (json.JSONDecodeError, IndexError):
        raise RankerError(f"Claude Code failed: {(res.stderr or out)[-300:]}")
    if data.get("is_error"):
        msg = str(data.get("result") or data.get("subtype") or "error")
        if "login" in msg.lower() or "auth" in msg.lower():
            raise RankerError("Claude Code is not logged in — run: ~/.local/bin/claude auth login")
        if "limit" in msg.lower():
            raise RankerError(f"Claude plan usage limit reached — clipping pauses until it resets ({msg[:120]})")
        raise RankerError(f"Claude Code error: {msg[:300]}")
    payload = data.get("structured_output")
    if payload is None:
        try:
            payload = json.loads(data.get("result") or "")
        except json.JSONDecodeError:
            raise RankerError("Claude Code returned no structured output")
    log.info("%s (subscription): cost-equivalent $%s, %s ms", label,
             data.get("total_cost_usd"), data.get("duration_ms"))
    return payload


def _ask_api(system: str, user: str, schema: dict, label: str,
             images: list | None = None) -> dict | None:
    cfg = settings()["moments"]
    key = secrets().anthropic_api_key
    if not key:
        raise RankerError("ANTHROPIC_API_KEY is missing in .env")
    client = anthropic.Anthropic(api_key=key, max_retries=3)
    try:
        resp = client.beta.messages.create(
            model=cfg["claude_model"],
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            output_config={"effort": cfg["claude_effort"],
                           "format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": _image_blocks(images) + [{"type": "text", "text": user}]}],
        )
    except anthropic.AuthenticationError:
        raise RankerError("Claude API key was rejected — check ANTHROPIC_API_KEY in .env")
    except anthropic.RateLimitError:
        raise RankerError("Claude API rate limit — will retry next round")
    except anthropic.APIStatusError as e:
        raise RankerError(f"Claude API error {e.status_code}: {e.message}"[:300])
    except anthropic.APIConnectionError:
        raise RankerError("Could not reach the Claude API (network)")
    if resp.stop_reason == "refusal":
        log.warning("%s: Claude declined", label)
        return None
    if resp.stop_reason == "max_tokens":
        raise RankerError("Claude response was cut off (max_tokens)")
    text = next((b.text for b in resp.content if b.type == "text"), "")
    u = resp.usage
    log.info("%s usage: in=%s cached=%s out=%s", label, u.input_tokens, u.cache_read_input_tokens, u.output_tokens)
    return json.loads(text)
