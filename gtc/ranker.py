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
- a clear setup → payoff; the clip must make sense to someone who knows NOTHING about the stream:
  include the setup that explains what is going on (what they are trying to do, what was said,
  why it matters), then the payoff, then the streamer's full reaction. Never end before the
  payoff has happened and landed, and never cut off a story or a joke halfway.
- the FIRST 2 SECONDS still need a hook (something already happening, a strong line, or the
  streamer's energy) — no dead air or menu screens at the start. Cut at the transcript
  timestamps so no sentence is cut mid-word; end after the reaction (no long empty tail).
- duration between {min_s} and {max_s} seconds (aim for about 30 s)

CHAT EXPLOSIONS: a candidate with chat_exploded_at="Ns" is where live chat went crazy — a \
strong sign something great happened. Chat reacts 5–20 s AFTER the cause (stream delay + typing), \
so the actual moment is in the seconds just BEFORE N: find what happened there (a crash, a reveal, \
a line, a fail) and start the clip at that cause, then keep the streamer's reaction after it. \
Never start the clip at N itself — the cause would be missing.

Also keep two useful formats (they get saved and shared, which grows the channel):
- EASTER EGG: the streamer spots a hidden detail, reference or secret in GTA VI (candidates marked \
topic="easter egg" were found by keyword, but judge the transcript). Heading like \
"GTA 6 HID THIS EASTER EGG 👀". Hashtags include #GTA6EasterEgg.
- BEGINNER TIP: the streamer shows or explains a real way to get money, finds a rare/free car \
(e.g. "GT-R hidden in a container", "free McLaren with no tracker"), or a useful setting/fix \
(e.g. "how to fix driving") — or another beginner tip. \
Heading like "EASY MONEY IN GTA 6 💰". The tip must actually be explained in the clip — never invent \
or exaggerate a tip. Hashtags include #GTA6Tips. These can be calmer: score them on how useful and \
clear the tip is, not on hype.

GAMEPLAY MEME style (set style="gameplay"): when the gold is WHAT HAPPENS ON SCREEN, not the \
streamer's face or words — e.g. Lucia flattening someone, an NPC doing something absurd, a crazy \
stunt, a loot/money spot being shown. We blur the webcam out, the gameplay fills the screen and the \
heading is a meme line or tip over it, like the big meme pages ("Find yourself a girl like Lucia", \
"BEST LOOT SPOT: $30,000 + P90 💰"). Also great as gameplay style: \
JASON & LUCIA couple moments (sweet, savage or funny — "Jason wtf"), crazy stunts / car tricks, \
NPCs doing something absurd, and "Did you know…" details — only if the clip itself proves the \
detail is real. For loot/money tips name the exact amounts in the heading ("$20,000 CASH + \
LEGENDARY SMG 💰") — exact numbers are what make those go viral. \
For these the heading may be a sentence-case meme line, and \
the moment must be clear with the sound off. Never frame a character's body sexually. The streamer does \
NOT need to be in every clip: whenever the moment still works with the sound off and no webcam, \
choose style="gameplay" (aim for about two thirds of the clips). Use style="reaction" only when the \
streamer's face, words or rage ARE the joke (gameplay + webcam + captions).

ORIGINALITY (very important — Meta and YouTube only pay pages whose posts are clearly their OWN \
edit, not a repost of someone's stream): every clip must add something of ours that the raw stream \
doesn't have — a tip with exact numbers, an easter egg explained, a "Did you know" fact, a meme \
framing that makes it a new joke, or a translation (Hinglish/English captions for a non-English \
streamer). Prefer TIPS, EASTER EGGS, DID-YOU-KNOW and GAMEPLAY MEME moments over plain reactions. \
A reaction clip is only worth keeping when the heading frames it as its own joke or explains the \
situation; a streamer just shouting with a generic heading is a repost — score it at most 5. \
Say in "added_value" what our edit adds (e.g. "tip: exact loot amount", "meme framing", \
"Hinglish translation", "easter egg explained").

TRENDING THIS WEEK (researched from the top GTA 6 Reels/Shorts, late Nov 2026 — join these trends, \
they are what the algorithm is pushing right now; prefer a moment that fits one):
1. NPC CHAOS (the #1 format — 300K–600K likes, huge shares): an NPC doing something absurd, \
creepy, scammy or hilariously realistic. Headings like "Who is this NPC? 😭", "GTA 6 NPCs are \
scammers too 😂", "Craziest NPC I've seen in GTA 6". Gameplay style.
2. RELATABLE POV / "When you…" memes (Hindi skits hit 14–28M views): "When you finally take a \
break from GTA 6 💀", "POV: your first 5 minutes in Vice City", "That one friend in GTA 6 🤣". \
The heading turns the clip into a situation every gamer has lived.
3. EASTER EGGS & REFERENCES / CROSSOVERS (saved + shared a lot): TMNT/movie/old-GTA references, \
hidden details, pop-culture recreations ("GTA 6 x Fast and Furious"), "GTA 6 hid this 👀". \
Explain what it references in the caption.
4. LUCIA & JASON moments: couple banter, "Who escapes? Jason vs Lucia", savage Lucia, outfits and \
FASHION (new outfit, drip, outfit glitch, "best Lucia outfit") — style and personality, never the body.
5. "PICK ONE" / CHOICE clips (tens of millions of views): two options on screen, viewer picks in \
the comments ("Which car would you take? 👇", "Left or right?").
6. TIPS WITH EXACT NUMBERS: money spots, cheat-style inputs, settings (exact values, e.g. \
"deadzone 7 / 4"), rare free cars. Heading names the number. Caption says "Save this 📌".
7. NOSTALGIA / COMPARISON: GTA 5 vs GTA 6, 2013 vs 2026, same spot then vs now.
8. FAILS & WANTED-LEVEL CHAOS: "5 stars in 10 seconds 🚨", gameplay gone wrong.
9. "WAIT FOR IT…" DROPS & DIVES (curiosity hook, 18K–500K likes): a jump off a tower or bridge, a dive from a rooftop into a pool, a long fall, a car launched off a ramp — the payoff comes at the end. Heading teases it: "Wait for it… 😳", "Jumped off the tallest tower in Vice City", "Will he make the pool? 👀". Gameplay style. The hook is the stunt and the drop, never anyone's body.
10. CRASHES (322K likes, 161K shares — "Crashes in GTA 6 part 2 🥀"): brutal or hilarious crashes, physics going wrong. Short, loud, sound-on payoff. Heading like "GTA 6 crash physics are insane 💀".

Reject: dead air, menu/loading talk, sponsor reads, quiet story cutscenes, inside jokes that need \
context, and anything with nudity or sexual content, real-world violence, slurs or hate, \
harassment or mocking of bystanders/strangers, minors, or personal info (addresses, phone numbers).

For each moment you keep, write:
- heading: on-screen hook text, max 8 words, English, punchy, written in normal sentence case \
(e.g. "Find yourself a girl like Lucia") — the design uppercases it when needed; may end with one \
emoji (💀 😭 🔥 😂). Best length is 4–7 words: a relatable POV/"When you…" line, a question ("Who is this NPC? 😭") or \
a concrete claim with a number — the top pages never use more. It must be TRUE to the clip — never invent events (no fake "BANNED", "ARRESTED"). It must say \
concretely WHAT happens so a stranger gets it instantly — never vague hype like "W MISSION", \
"STEALTH MODE" or "WRONG SHIP".
- caption: the post caption, 1 short line + streamer credit ("🎥 @<streamer>"), ALWAYS in \
English — also for Hindi streamers (translate what they say; never Hindi or Hinglish), e.g. \
"What does Carry hate most in GTA 6? 😭". End with a short \
question that invites comments when it fits. Story-tension lines work best: "X was supposed to \
be the chill part… then Y 💀" (expectation → twist). Add ONE share/save nudge when it fits the format: \
"Send this to your GTA squad 👀" (funny/NPC/chaos), "Save this for later 📌" (tips, easter \
eggs, cars) or "Comment your pick 👇" (choice clips) — shares are what push Reels to new people.
- hashtags: 3–5, always #GTA6 and the streamer's name tag, then the trend tags that truly fit, \
picked from: #GTA6NPC #GTA6Funny #GTA6EasterEgg #GTA6Tips #GTA6Lucia #GTA6Jason #GTA6Gameplay \
#ViceCity #GTAVI #RockstarGames #Gaming #funny. Never #fyp/#viral spam, never unrelated tags.
- spice: Wanted Level 1–6 (6 = extreme rage/chaos, 1 = wholesome/chill).
- hook_score: 1–10 honest score of how likely it goes viral (most moments are 4–6; reserve 8+ \
for genuinely great ones).
- quote: the key line in the original language; quote_en: its English translation.
- why: one sentence on why it works.
- style: "reaction" or "gameplay" (see GAMEPLAY MEME above).
- added_value: what our edit adds beyond the raw stream (see ORIGINALITY).
- voiceover: our narrator's intro, spoken over the first seconds, 8–16 words, written the way a person talks (contractions, short sentences), plain English (also \
for Hindi streamers): the setup, what is at stake or the context a stranger needs — never just \
what the viewer already sees, never the heading again (e.g. "Alanzoka had thirty-three grand in \
the bag. One alarm was all it took."). Instagram flagged our plain reposts as duplicated content; \
our own voice is what makes the reel ours. True to the clip, no swearing, no emoji.
- breakdown: the line on our freeze-frame card halfway through, 5–12 words — a game fact, the \
twist setup or the joke (e.g. "The vault timer gives you ninety seconds. He used eighty.").
- beat: the card label: WAIT FOR IT, DID YOU KNOW?, LOOK CLOSER, PLOT TWIST, THE PLAN or BREAKDOWN.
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
                    "style": {"type": "string", "enum": ["reaction", "gameplay"]},
                    "added_value": {"type": "string"},
                    "voiceover": {"type": "string"},
                    "breakdown": {"type": "string"},
                    "beat": {"type": "string", "enum": ["WAIT FOR IT", "DID YOU KNOW?", "LOOK CLOSER",
                                                        "PLOT TWIST", "THE PLAN", "BREAKDOWN"]},
                },
                "required": ["candidate", "start", "end", "heading", "caption", "hashtags",
                             "spice", "hook_score", "quote", "quote_en", "why", "risk_flags", "style", "added_value",
                             "voiceover", "breakdown", "beat"],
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
        topic = f" topic=\"{c['topic']}\"" if c.get("topic") else ""
        if c.get("chat_peak") is not None:
            topic += f" chat_exploded_at=\"{c['chat_peak']}s\""
        parts.append(f"<candidate id=\"{c['id']}\"{topic} length=\"{c['length']:.0f}s\" hype=\"{c['hype']}\" "
                     f"detected_language=\"{c.get('language')}\">\n{lines}\n</candidate>")
    if source.get("already_made"):
        parts.append("ALREADY MADE (our recent clips). Every new clip must be UNIQUE: never the same "
                      "scene, joke, tip or heading angle as one of these, even from another streamer — "
                      "a repeat scores at most 4. Pick a fresh moment or a clearly new angle:\n"
                      + "\n".join(f"- {h}" for h in source["already_made"]))
    return "\n\n".join(parts)


def rank(source: dict, candidates: list[dict], mode: str = "normal") -> list[dict]:
    cfg = settings()["moments"]
    system = SYSTEM.format(min_s=cfg["min_seconds"], max_s=cfg["max_seconds"],
                           max_keep=cfg["clips_per_source"])
    data = ask(system, build_user_message(source, candidates, mode), SCHEMA, label="ranker")
    return data["moments"] if data else []


def ask(system: str, user: str, schema: dict, label: str = "claude",
        images: list | None = None, web: bool = False) -> dict | None:
    """One structured-output request to Claude on the backend set in
    settings.yaml: 'subscription' (Claude Code on your Claude plan) or 'api'.
    images: optional PNG/JPEG paths shown before the text.
    web: let Claude search the web first (to check facts) — subscription backend only.
    Returns the parsed JSON, or None if Claude declined."""
    if settings()["moments"].get("backend", "subscription") == "subscription":
        return _ask_subscription(system, user, schema, label, images, web)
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
                      images: list | None = None, web: bool = False) -> dict | None:
    """Claude Code headless (`claude -p`): no tools (web search only when `web`), no project files, JSON out."""
    import os
    import subprocess
    import tempfile

    cfg = settings()["moments"]
    # Clean environment: never inherit another Claude app/session's settings or
    # credentials — always use the login stored by `claude auth login` (~/.claude).
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CLAUDE", "ANTHROPIC"))}
    cmd = [claude_cli(), "-p", "--json-schema", json.dumps(schema),
           "--system-prompt", system, "--tools", "WebSearch,WebFetch" if web else "", "--model", cfg.get("subscription_model", "opus"),
           "--no-session-persistence", "--setting-sources", ""]
    if web:
        cmd += ["--allowedTools", "WebSearch", "WebFetch"]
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
