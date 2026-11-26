"""Phase 5 — Quality & safety gate. Runs on every finished render before it
reaches Telegram.

Check 1 · Content  (Claude looks at 6 frames + transcript): nudity, gore,
          minors, hate, personal info, bystander mocking, misleading heading
Check 2 · Quality  (ffmpeg + Claude): size, length, loudness, silence, black /
          frozen video, title & captions visible, layout sane, metadata limits
Check 3 · Risk     (points): permission, music, official footage, flags,
          slurs, past copyright claims → low / medium / high

Verdict: drop (never reaches you) · fix (one automatic retry) · pass.
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from . import ranker
from .config import settings
from .db import DB
from .render import probe

log = logging.getLogger("gtc.qa")

HARD_DROP = {"nudity": "nudity / sexual content", "gore": "gore / real violence",
             "minors": "minor on screen in risky context", "hate": "hate speech",
             "personal_info": "personal info visible (address / phone / ID)"}


# ---------- Check 2a: technical (no AI) --------------------------------

def _ffmpeg_stderr(path: Path, af: str | None = None, vf: str | None = None) -> str:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path)]
    if af:
        cmd += ["-af", af]
    if vf:
        cmd += ["-vf", vf]
    if not vf:
        cmd += ["-vn"]
    if not af:
        cmd += ["-an"]
    cmd += ["-f", "null", "-"]
    return subprocess.run(cmd, capture_output=True, text=True).stderr


def clip_captions(clip) -> dict:
    """The clip's captions; for comparisons, every creator's piece joined on one timeline."""
    caps = json.loads(clip["captions_json"] or "{}") if clip["captions_json"] else {}
    keys = clip.keys()
    moment = json.loads(clip["moment_json"] or "{}") if "moment_json" in keys and clip["moment_json"] else {}
    if moment.get("type") == "compare":                 # captions live on each creator's piece
        chunks, bleeps, pos = [], [], 0.0
        for seg in moment.get("segments", []):
            for ch in (seg.get("captions") or {}).get("chunks", []):
                chunks.append({**ch, "start": ch["start"] + pos, "end": ch["end"] + pos})
            bleeps += (seg.get("captions") or {}).get("bleeps", [])
            pos += seg["end"] - seg["start"]
        caps = {**caps, "chunks": chunks, "bleeps": bleeps}
    return caps


def technical(path: Path, clip) -> tuple[list[str], dict]:
    s = settings()
    issues: list[str] = []
    info = probe(path)
    m = {"duration": round(info["duration"], 1), "size": f"{info['width']}x{info['height']}"}
    if (info["width"], info["height"]) != (s["video"]["width"], s["video"]["height"]):
        issues.append(f"wrong size {m['size']}")
    if not 8 <= info["duration"] <= 61:
        issues.append(f"length {info['duration']:.0f}s outside 8–60s")
    if not info["has_audio"]:
        issues.append("no audio")
    else:
        err = _ffmpeg_stderr(path, af="ebur128=framelog=quiet,silencedetect=n=-45dB:d=2")
        lufs = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
        if lufs:
            m["lufs"] = float(lufs[-1])
            if not -18 <= m["lufs"] <= -9:
                issues.append(f"loudness {m['lufs']:.0f} LUFS (want about -14)")
        silent = sum(float(x) for x in re.findall(r"silence_duration: ([\d.]+)", err))
        m["silent_s"] = round(silent, 1)
        if info["duration"] and silent / info["duration"] > 0.5:
            issues.append(f"mostly silent ({silent:.0f}s)")
    err = _ffmpeg_stderr(path, vf="blackdetect=d=1:pix_th=0.08,freezedetect=n=0.003:d=4")
    black = sum(float(x) for x in re.findall(r"black_duration:([\d.]+)", err))
    if black > 1.5:
        issues.append(f"{black:.0f}s of black video")
    if "freeze_start" in err:
        issues.append("video freezes (stream lag?)")
    # metadata limits (Instagram caption 2200 chars / 30 hashtags; YouTube title 100)
    caption = clip["caption"] or ""
    tags = re.findall(r"#\w+", caption)
    if len(caption) > 2200:
        issues.append("caption too long for Instagram")
    if len(tags) > 15:
        issues.append(f"{len(tags)} hashtags (keep ≤ 15)")
    if len(clip["heading"] or "") > 90:
        issues.append("heading too long for a YouTube title")
    words = json.loads(clip["transcript_json"] or "[]") if clip["transcript_json"] else []
    caps = clip_captions(clip)
    if len(words) >= 5 and not caps.get("chunks"):
        issues.append("speech but no captions")
    return issues, m


# ---------- contact sheet ----------------------------------------------

def sheet_times(dur: float, n: int = 6) -> list[float]:
    return [dur * (i + 0.5) / n for i in range(n)]


def contact_sheet(path: Path, out: Path, n: int = 6) -> Path:
    dur = probe(path)["duration"]
    tw, th = 300, 533
    sheet = Image.new("RGB", (tw * 3, th * 2), "white")
    d = ImageDraw.Draw(sheet)
    try:
        f = ImageFont.truetype(settings()["brand"]["fonts"]["body"], 22)
    except OSError:
        f = None
    for i, t in enumerate(sheet_times(dur, n)):
        proc = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path),
                               "-frames:v", "1", "-vf", f"scale={tw}:{th}", "-f", "image2pipe",
                               "-vcodec", "png", "-"], capture_output=True)
        if proc.returncode or not proc.stdout:
            continue
        from io import BytesIO
        im = Image.open(BytesIO(proc.stdout)).convert("RGB")
        x, y = (i % 3) * tw, (i // 3) * th
        sheet.paste(im, (x, y))
        d.rectangle((x, y, x + 70, y + 30), fill="black")
        d.text((x + 6, y + 3), f"{t:.0f}s", fill="white", font=f)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


# ---------- Check 1 + 2b: Claude looks at the clip ----------------------

VISION_SYSTEM = """You are the safety & quality reviewer for GrandTheftClipper, a channel that \
posts short GTA VI streamer clips to YouTube Shorts, Instagram Reels and Facebook Reels. You see \
6 frames from the FINISHED vertical clip (time labels top-left) plus its transcript and texts.

Answer strictly and literally. GTA VI is a mature video game: in-game cartoonish gunfights, car \
crashes, police chases and game characters are NORMAL and not "gore" or "violence" — only flag \
gore for graphic real or extremely graphic in-game dismemberment. Flag:
- nudity: exposed genitals, female nipples or bare buttocks, sexual acts, or in-game strip clubs —
  even partial. Swimwear / a bikini on its own is NOT nudity: report that as suggestive.
- suggestive: revealing outfits (bikini, lingerie), suggestive poses or sexual jokes — allowed on the
  platforms but can be age-restricted or shown to fewer people
- gore: graphic gore (see above) or REAL-world violence
- minors: a real child visible on a webcam/IRL in a risky context
- hate: hateful slurs or hate speech that viewers can still hear or read. Words listed as BLEEPED
  are muted in the audio and starred out in the captions — they don't count
- personal_info: a readable real address, phone number, email, ID, or a phone/PC screen with private info
- bystander_mocking: the clip mocks a real stranger/bystander (IRL streams)
- official_footage: the clip is mostly an official Rockstar trailer/promo rather than gameplay
- music: copyrighted music is clearly a big part of the audio (in-game radio songs, streamer's music)
- misleading_heading: the heading claims something the clip doesn't show
Quality:
- heading_visible: the title box at the top is fully visible and readable
- captions_ok: when someone talks, word captions appear, are readable and not covering faces badly
- layout_ok: the gameplay and (if present) the streamer's webcam are framed sensibly, nothing important cut off
Give a short note explaining any problem."""

VISION_SCHEMA = {
    "type": "object",
    "properties": {k: {"type": "boolean"} for k in (
        "nudity", "suggestive", "gore", "minors", "hate", "personal_info", "bystander_mocking",
        "official_footage", "music", "misleading_heading",
        "heading_visible", "captions_ok", "layout_ok")} | {"note": {"type": "string"}},
    "required": ["nudity", "suggestive", "gore", "minors", "hate", "personal_info", "bystander_mocking",
                 "official_footage", "music", "misleading_heading", "heading_visible",
                 "captions_ok", "layout_ok", "note"],
    "additionalProperties": False,
}


def vision(clip, sheet: Path, ask=None, duration: float | None = None) -> dict:
    ask = ask or ranker.ask
    words = json.loads(clip["transcript_json"] or "[]") if clip["transcript_json"] else []
    caps = clip_captions(clip)
    shown = " ".join(w["w"] for c in caps.get("chunks", []) for w in c["words"])
    from collections import Counter
    sev = Counter(b.get("sev", "word") for b in caps.get("bleeps", []))
    bleeped = ", ".join(f"{n}× {k}" for k, n in sev.items())
    speaking = []
    if duration:
        for t in sheet_times(duration):
            on = any(c["start"] - 0.05 <= t <= c["end"] + 0.35 for c in caps.get("chunks", []))
            talk = any(w["s"] - 0.3 <= t <= w["e"] + 0.3 for w in words)
            speaking.append(f"{t:.0f}s: {'speaking' if talk else 'silent'}"
                            f"{', caption expected' if on else ''}")
    speech_s = sum(w["e"] - w["s"] for w in words)
    user = (f"Captions only appear while someone speaks, so frames during silence have none — "
            f"that is correct. Per frame: {'; '.join(speaking) or 'unknown'}. "
            f"Speech covers ~{speech_s:.0f}s of the clip.\n"
            f"Streamer: {clip['streamer']} · language: {clip['lang']}\n"
            f"Heading: {clip['heading']}\nPost caption: {clip['caption']}\n"
            f"Transcript (original): {' '.join(w['w'] for w in words)[:3000] or '(none)'}\n"
            f"On-screen captions: {shown[:3000] or '(none)'}\n"
            f"BLEEPED (muted in audio, starred in captions): {bleeped or '(none)'} — every slur and "
            f"swear in the transcript above is among them")
    return ask(VISION_SYSTEM, user, VISION_SCHEMA, label="qa", images=[sheet]) or {}


# ---------- Check 3: risk ----------------------------------------------

def past_claims(db: DB, streamer: str | None) -> int:
    if not streamer:
        return 0
    return db.conn.execute("SELECT COUNT(*) FROM events WHERE kind = 'claim' AND detail LIKE ?",
                           (f"%{streamer}%",)).fetchone()[0]


def risk(db: DB, clip, v: dict) -> tuple[int, list[str]]:
    from .sources import find_streamer, permission
    reasons, pts = [], 0
    st = find_streamer(clip["streamer"] or "") if clip["streamer"] else None
    perm = permission(db, st) if st else "unknown"
    if perm == "blocked":
        return 99, ["streamer is blocked"]
    if perm == "unknown":
        pts += 1
        reasons.append("permission unknown")
    moment = json.loads(clip["moment_json"] or "{}") if clip["moment_json"] else {}
    for f in moment.get("risk_flags", []):
        if f in ("music", "sensitive", "bystander", "misleading_risk"):
            pts += 1
            reasons.append(f"AI flag: {f}")
    for k, label in (("suggestive", "suggestive (may be age-restricted / shown less)"),
                     ("music", "copyrighted music"), ("official_footage", "official Rockstar footage"),
                     ("bystander_mocking", "mocks a bystander"), ("misleading_heading", "misleading heading")):
        if v.get(k):
            pts += 2 if k in ("official_footage", "music") else 1
            reasons.append(label)
    claims = past_claims(db, clip["streamer"])
    if claims:
        pts += 2 * claims
        reasons.append(f"{claims} past claim(s) on this streamer")
    return pts, reasons


def level(points: int) -> str:
    return "low" if points <= 0 else "medium" if points <= 2 else "high"


# ---------- the gate ---------------------------------------------------

def check(db: DB, clip_id: int, video: Path, ask=None, full: bool = True) -> dict:
    """Runs the checks and stores them on the clip.
    Returns {"verdict": "pass"|"fix"|"drop", "reasons": [...]}."""
    clip = db.get_clip(clip_id)
    tech_issues, metrics = technical(video, clip)
    prev = json.loads(clip["checks_json"] or "{}")
    if full or "vision" not in prev:
        sheet = contact_sheet(video, video.with_name("sheet.png"))
        v = vision(clip, sheet, ask, duration=metrics["duration"])
    else:
        v = prev["vision"]                       # re-render after an edit: keep the AI review

    slurs = sum(1 for b in json.loads(clip["captions_json"] or "{}").get("bleeps", [])
                if b.get("sev") == "slur") if clip["captions_json"] else 0
    hard = [label for k, label in HARD_DROP.items() if v.get(k)]
    if slurs >= 3:
        hard.append(f"{slurs} slurs")
    pts, risk_reasons = risk(db, clip, v)

    vis_issues = [label for k, label in (("heading_visible", "title not visible"),
                                         ("captions_ok", "captions problem"),
                                         ("layout_ok", "layout problem")) if v and not v.get(k, True)]
    quality_issues = tech_issues + vis_issues

    if hard:
        verdict, reasons = "drop", hard
    elif pts >= 3:
        verdict, reasons = "drop", [f"risk HIGH ({pts} pts): " + ", ".join(risk_reasons)]
    elif (vis_issues or "speech but no captions" in tech_issues) and (clip["fix_attempts"] or 0) < 1:
        verdict, reasons = "fix", vis_issues + [i for i in tech_issues if "captions" in i]
    else:
        verdict, reasons = "pass", quality_issues

    content_note = "clean" if not (hard or v.get("bystander_mocking") or v.get("misleading_heading")) \
        else ", ".join(hard or [x for x in ("bystander_mocking", "misleading_heading") if v.get(x)])
    if v.get("suggestive") and not hard:
        content_note += " · 🩱 suggestive — OK on the platforms, may be age-restricted / reach less"
    if v.get("note") and (hard or vis_issues):
        content_note += f" — {v['note'][:120]}"
    checks = {
        "content": {"ok": not hard, "note": content_note},
        "quality": {"ok": not quality_issues,
                    "note": (", ".join(quality_issues) if quality_issues else
                             f"{metrics['size']} · {metrics['duration']:.0f}s · "
                             f"{metrics.get('lufs', '?')} LUFS · title & captions OK")},
        "risk": {"ok": pts < 3, "points": pts, "note": ", ".join(risk_reasons) or "no risk signals"},
        "vision": v, "metrics": metrics, "verdict": verdict,
    }
    db.update_clip(clip_id, checks_json=checks, risk_level=level(pts) if not hard else "high", checked=1)
    db.log(clip_id, f"qa_{verdict}", "; ".join(reasons)[:300])
    return {"verdict": verdict, "reasons": reasons}
