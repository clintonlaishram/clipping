"""Our own commentary on top of a streamer clip, so the reel is OUR edit, not a duplicate.

Instagram flagged 10 reels as "Duplicated content" (account not recommended to non-followers).
Meta's originality rules: a border, watermark, subtitles or a credit do NOT make a repost original;
a new voiceover, a meme/reaction edit, or text/graphics that add context beyond describing the
action DO. So every clip gets:

  1. (optional, settings → commentary.intro, off) a narrated intro over the first seconds,
     the stream sound ducked under it
  2. a freeze-frame "breakdown" in the middle — the picture stops and slowly zooms, a card with our
     own line (a fact, the context, or the meme beat) pops up, our narrator reads it, with a whoosh.
     This is the "meme in the middle", built from our own assets — not copied meme clips, which
     would be someone else's content again.

The text comes from the ranker (voiceover / breakdown / beat). Older clips get it from a small
Claude call the first time they render. The voice is macOS `say` (offline, free): the best installed
voice is picked (a Premium one if downloaded), read with natural pauses and mixed like a voiceover;
voice / rate / pitch are in settings.yaml → commentary.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from .brand import _font, _hex, _plain_font, _wrap, draw_rich
from .config import settings

BEATS = ["WAIT FOR IT", "DID YOU KNOW?", "LOOK CLOSER", "PLOT TWIST", "THE PLAN", "BREAKDOWN"]

WRITE_SYSTEM = """You write the narrator lines for "Grand Theft Clipper", a GTA 6 Shorts/Reels page \
that edits streamer clips. Our narrator must ADD something the raw stream does not have, so the \
reel counts as our own edit: the setup and what is at stake, the context a stranger needs, a game \
fact, or the meme framing — never just describe what the viewer can already see, never repeat the \
heading word for word. Everything must be TRUE to the clip; never invent events. Plain English \
(also for Hindi streamers), no hashtags, no emoji, no swearing, never sexual. Lucia/female characters: \
style and personality, never the body. It is read aloud, so write it the way a person talks: \
contractions, short sentences, a comma or "…" where you would breathe.
- voiceover: the intro the narrator says over the first seconds, 8–16 words, spoken style, \
e.g. "Alanzoka had thirty-three grand in the bag. One alarm was all it took."
- breakdown: the line on the freeze-frame card halfway through, 5–12 words — a fact, the twist \
setup, or the joke, e.g. "The vault timer gives you ninety seconds. He used eighty."
- beat: the card label, one of: """ + ", ".join(BEATS)

WRITE_SCHEMA = {
    "type": "object",
    "properties": {
        "voiceover": {"type": "string"},
        "breakdown": {"type": "string"},
        "beat": {"type": "string", "enum": BEATS},
    },
    "required": ["voiceover", "breakdown", "beat"],
    "additionalProperties": False,
}


def cfg() -> dict:
    return settings().get("commentary") or {}


def enabled() -> bool:
    return bool(cfg().get("enabled", True))


def has_commentary(clip) -> bool:
    try:
        m = json.loads(clip["moment_json"] or "{}") if clip["moment_json"] else {}
    except (ValueError, TypeError):
        return False
    return bool(m.get("breakdown") and m.get("commentary_rendered"))


def lines_for(db, clip) -> dict | None:
    """voiceover / breakdown / beat for a clip — from the ranker, else one small Claude call (saved)."""
    m = json.loads(clip["moment_json"] or "{}") if clip["moment_json"] else {}
    if m.get("voiceover") and m.get("breakdown"):
        return {"voiceover": m["voiceover"], "breakdown": m["breakdown"],
                "beat": m.get("beat") or "WAIT FOR IT"}
    from .ranker import ask
    user = (f"Streamer: {clip['streamer']}\nHeading: {clip['heading']}\nCaption: {clip['caption']}\n"
            f"What they say: {m.get('quote_en') or m.get('quote') or ''}\nWhy it works: {m.get('why') or ''}\n"
            f"Transcript: {' '.join(w.get('word', w.get('w', '')) for w in json.loads(clip['transcript_json'] or '[]'))[:1500]}")
    try:
        data = ask(WRITE_SYSTEM, user, WRITE_SCHEMA, label="commentary")
    except Exception:                                   # Claude offline: render without it this time
        return None
    if not data or not (data.get("voiceover") and data.get("breakdown")):
        return None
    data = {k: data[k] for k in ("voiceover", "breakdown", "beat") if k in data}
    m.update(data)
    db.update_clip(clip["id"], moment_json=json.dumps(m))
    return data


def mark_rendered(db, clip_id: int) -> None:
    clip = db.get_clip(clip_id)
    m = json.loads(clip["moment_json"] or "{}") if clip["moment_json"] else {}
    m["commentary_rendered"] = True
    db.update_clip(clip_id, moment_json=json.dumps(m))


# ---------- audio --------------------------------------------------------------

# Best-sounding macOS voices first. Premium/Enhanced ones are free downloads (System Settings →
# Accessibility → Spoken Content → System voice → Manage Voices); `say` uses them once installed.
PREFERRED = ["Zoe (Premium)", "Ava (Premium)", "Evan (Premium)", "Nathan (Premium)", "Tom (Premium)",
             "Allison (Premium)", "Susan (Premium)", "Jamie (Premium)", "Serena (Premium)",
             "Zoe (Enhanced)", "Ava (Enhanced)", "Evan (Enhanced)", "Nathan (Enhanced)",
             "Tom (Enhanced)", "Allison (Enhanced)", "Samantha (Enhanced)", "Samantha"]


def pick_voice() -> str:
    want = cfg().get("voice", "auto")
    if want and want != "auto":
        return want
    try:
        out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True).stdout
    except OSError:
        return "Samantha"
    have = {line.split("  ")[0].strip() for line in out.splitlines()}
    return next((v for v in PREFERRED if v in have), "Samantha")


def _speakable(text: str) -> str:
    """Write the line the way a person reads it: breaths between sentences, a beat at commas and
    dashes, a lift on the last word — the flat, even rhythm is what makes TTS sound auto-read."""
    import re
    t = " ".join(text.replace("—", ", ").replace(" - ", ", ").replace("...", "…").split())
    t = re.sub(r"…\s*", "[[slnc 380]] ", t)
    t = re.sub(r"([.!?])\s+(?=\S)", r"\1 [[slnc 300]] ", t)
    t = re.sub(r",\s+", ", [[slnc 110]] ", t)
    t = re.sub(r":\s+", ": [[slnc 200]] ", t)
    words = t.rstrip(".!? ").rsplit(" ", 1)              # punch the final word, like a narrator does
    if len(words) == 2 and not words[1].startswith("[["):
        t = f"{words[0]} [[emph +]]{t[len(words[0]) + 1:]}"
    return t


def tts(text: str, out: Path) -> Path:
    """Narrator voice → 48 kHz stereo WAV, mixed like a voiceover (not a screen reader)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    aiff = out.with_suffix(".aiff")
    c = cfg()
    subprocess.run(["say", "-v", pick_voice(), "-r", str(c.get("rate", 176)),
                    "-o", str(aiff), _speakable(text)], check=True)
    pitch = float(c.get("pitch", 0.96))                  # a touch deeper = warmer, less "assistant"
    chain = (f"aresample=48000,asetrate={48000 * pitch:.0f},aresample=48000,atempo={1 / pitch:.4f},"
             "highpass=f=85,"
             "equalizer=f=180:t=q:w=1.0:g=2.5,"          # body
             "equalizer=f=3200:t=q:w=1.4:g=-2.5,"        # the synthetic edge
             "equalizer=f=6500:t=q:w=2:g=-3,"            # hiss / sibilance
             "acompressor=threshold=-22dB:ratio=3:attack=8:release=120:makeup=2,"
             "aecho=0.9:0.5:28|47:0.10|0.06,"            # small-room air, like a real mic in a room
             "volume=1.3,alimiter=limit=0.95")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(aiff), "-af", chain, "-ac", "2", str(out)],
                   check=True)
    aiff.unlink(missing_ok=True)
    return out


def duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


# ---------- the breakdown card ----------------------------------------------------

def card_png(beat: str, text: str, out: Path, W: int = 1080, H: int = 1920, top: int = 1060) -> Path:
    c = settings()["brand"]["colors"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # compact card: hugs its text, so the frozen gameplay stays visible around it
    ip = 26                                              # inner padding
    max_inner = W - 2 * 120 - 2 * ip
    for size in range(42, 30, -4):
        font = _plain_font(size)
        lines = _wrap(d, text, font, max_inner)
        if len(lines) <= 3:
            break
    lines = lines[:3]
    lh = int(font.size * 1.22)
    label_f = _font("heading", 34)
    text_w = max([d.textlength(beat, font=label_f)] + [d.textlength(l, font=font) for l in lines])
    box_w = int(text_w) + 2 * ip
    x0 = (W - box_w) // 2
    box_h = ip + 40 + 8 + len(lines) * lh + ip - 6
    box = (x0, top, x0 + box_w, top + box_h)
    d.rounded_rectangle((box[0] + 6, box[1] + 8, box[2] + 6, box[3] + 8), radius=24, fill=(0, 0, 0, 110))
    d.rounded_rectangle(box, radius=24, fill=_hex(c["dark"], 225), outline=_hex(c["pink"]), width=4)
    d.text((x0 + ip, top + ip - 4), beat, font=label_f, fill=_hex(c["cyan"]))
    y = top + ip + 40 + 8
    for line in lines:
        draw_rich(img, (x0 + ip, y), line, font, (255, 255, 255, 255))
        y += lh
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


# ---------- put it together ------------------------------------------------------

def freeze_point(dur: float, intro: float, punch_at: float | None) -> float | None:
    """Where the picture freezes: just before the punch, after the intro, well clear of the end
    (the last moments dissolve into the start for the seamless loop)."""
    lo, hi = intro + 0.8, dur - 2.5
    if hi <= lo:
        return None
    t = (punch_at - 0.3) if punch_at else dur * 0.45
    return round(min(max(t, lo), hi), 2)


def intro_on() -> bool:
    return bool(cfg().get("intro", False))


def add_commentary(src: Path, out: Path, lines: dict, punch_at: float | None = None,
                   work: Path | None = None) -> Path | None:
    """None when there was nothing to add (no intro, and too short to freeze) — `out` not written."""
    s = settings()
    fps = s["video"]["fps"]
    from .render import probe
    info = probe(src)
    W, H = info["width"], info["height"]                 # the finished 1080×1920 clip
    work = work or out.parent / "commentary"
    intro = intro_on() and bool(lines.get("voiceover"))
    vo1 = tts(lines["voiceover"], work / "vo_intro.wav") if intro else None
    vo2 = tts(lines["breakdown"], work / "vo_break.wav")
    d1, d2 = (duration(vo1) if vo1 else 0.0), duration(vo2)
    dur = duration(src)
    at = freeze_point(dur, d1 + 0.15 if intro else 0.0, punch_at)
    if at is None and not intro:
        return None
    F = round(max(2.4, d2 + 0.7), 2)
    card = card_png(lines.get("beat") or "WAIT FOR IT", lines["breakdown"], work / "card.png", W, H,
                    top=int(H * 0.345))
    duck = f"volume=enable='between(t,0,{d1 + 0.35:.2f})':volume=0.22" if intro else "anull"

    if at is None:                                       # too short to freeze: narrated intro only
        vf = "[0:v]null[v]"
        af = (f"[0:a]{duck}[a0];[1:a]adelay=150|150[n1];"
              f"[a0][n1]amix=inputs=2:normalize=0:duration=first[a]")
        inputs = ["-i", str(src), "-i", str(vo1)]
    else:
        nf = int(F * fps)
        vf = (f"[0:v]split=3[x0][x1][x2];"
              f"[x0]trim=0:{at},setpts=PTS-STARTPTS[va];"
              f"[x1]trim=start={at},setpts=PTS-STARTPTS,trim=end_frame=1,loop=loop={nf}:size=1:start=0,"
              f"setpts=N/{fps}/TB,zoompan=z='1+0.0007*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
              f"d=1:s={W}x{H}:fps={fps},eq=brightness=-0.10:saturation=0.85[fz];"
              f"[{3 if intro else 2}:v]format=rgba,fade=t=in:st=0.12:d=0.18:alpha=1[cd];"
              f"[fz][cd]overlay=0:0:shortest=1,trim=end_frame={nf}[vb];"
              f"[x2]trim=start={at},setpts=PTS-STARTPTS[vc];"
              f"[va][vb][vc]concat=n=3:v=1:a=0,format=yuv420p[v]")
        whoosh = ("aevalsrc='0.35*sin(2*PI*(300+2400*t)*t)*exp(-9*t)|0.35*sin(2*PI*(300+2400*t)*t)*exp(-9*t)'"
                  ":s=48000:d=0.35")
        af = (f"[0:a]asplit=2[s0][s1];"
              + (f"[s0]atrim=0:{at},asetpts=PTS-STARTPTS,{duck}[aa0];"
                 f"[1:a]adelay=150|150[n1];[aa0][n1]amix=inputs=2:normalize=0:duration=first[aa];"
                 if intro else f"[s0]atrim=0:{at},asetpts=PTS-STARTPTS[aa];") +
              f"{whoosh}[wh];[{2 if intro else 1}:a]adelay=350|350[n2];"
              f"[wh][n2]amix=inputs=2:normalize=0:duration=longest,apad=whole_dur={F}[ab];"
              f"[s1]atrim=start={at},asetpts=PTS-STARTPTS[ac];"
              f"[aa][ab][ac]concat=n=3:v=0:a=1[a]")
        inputs = (["-i", str(src)] + (["-i", str(vo1)] if intro else [])
                  + ["-i", str(vo2), "-loop", "1", "-i", str(card)])

    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + ["-filter_complex", vf + ";" + af,
                                                      "-map", "[v]", "-map", "[a]", "-r", str(fps)]
    tail = ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
    err = ""
    for enc in dict.fromkeys([s["video"]["encoder"], "libx264"]):
        venc = (["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"] if enc == "libx264"
                else ["-c:v", enc, "-b:v", s["video"]["bitrate"]])
        r = subprocess.run(cmd + venc + tail, capture_output=True, text=True)
        if r.returncode == 0:
            return out
        err = r.stderr.strip()[-1500:]
    raise RuntimeError(f"commentary ffmpeg failed: {err}")
