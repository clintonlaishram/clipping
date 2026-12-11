"""Phase 4 — prepares a clip for rendering (once) and renders it.

prepare: layout (facecam split / face crop / fit) · captions in the display
language · auto-bleeps (merged into the clip's bleep list, so /unbleep works) ·
zoom-punch moment. Results are stored on the clip; edits (/title, /bleep …)
only re-render, they don't redo this work.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from . import DATA, captions, layout, transcribe
from .config import settings
from .db import DB
from .render import find_punch, render_branded

log = logging.getLogger("gtc.edit")


def prepare(db: DB, clip) -> None:
    src = clip["raw_path"]
    start = clip["raw_start"] or 0.0
    end = clip["raw_end"]
    if end is None:
        from .render import probe
        end = probe(src)["duration"]
    end = min(end, start + settings()["video"]["max_seconds"])

    moment = json.loads(clip["moment_json"] or "{}") if clip["moment_json"] else {}
    lay = choose_layout(src, start, end, moment.get("style"))

    words = json.loads(clip["transcript_json"]) if clip["transcript_json"] else None
    lang = clip["lang"]
    if words is None:                                   # manual / demo clips
        tr = transcribe.transcribe(src, start=start, end=end)
        words, lang = tr["words"], tr["language"]
    prepared = captions.prepare(words, lang, extra_words=set(db.words()))

    auto = captions.bleep_windows(prepared, db.get("bleep_level") or settings()["bleep"]["level"])
    manual = json.loads(clip["bleeps_json"] or "[]")
    bleeps = sorted(manual + [b for b in auto if not any(abs(b[0] - m[0]) < 0.3 for m in manual)])

    punch = find_punch(src, start, end)
    db.update_clip(clip["id"], layout_json=json.dumps(lay), captions_json=json.dumps(prepared),
                   bleeps_json=bleeps, punch_at=punch, lang=lang, prepared=1,
                   transcript_json=json.dumps(words))
    db.log(clip["id"], "prepared", f"layout={lay['type']} captions={prepared['lang']} "
                                   f"bleeps={len(bleeps)} punch={punch}")


def _webcam(src, start: float, end: float) -> dict | None:
    try:
        return layout.find_webcam(src, start, end)
    except Exception as e:                      # noqa: BLE001 — no webcam box: treat as none
        log.warning("webcam finder failed (%s)", e)
        return None


def choose_layout(src, start: float, end: float, style: str | None) -> dict:
    """Picks the layout from what the moment is about (never the letterboxed "fit"):
    - gameplay moment (NPC chaos, tips, easter eggs…): full-screen gameplay, plus the streamer
      in a small webcam bubble when there is a webcam ("bubble"), else plain "gameplay"
    - reaction moment (the face / words are the joke): "split" (gameplay + big facecam), "crop"
      for camera streams, and full-screen gameplay with captions when no webcam is found."""
    if style == "gameplay":
        cam = _webcam(src, start, end)
        if cam and cam.get("type") == "split":
            return {**cam, "type": "bubble"}
        return {**(cam or {}), "type": "gameplay"}
    lay = layout.decide(src, start, end)
    if lay["type"] == "fit":
        cam = _webcam(src, start, end)          # small / side-on webcams the face finder misses
        lay = cam if cam else {**lay, "type": "gameplay", "captions": True}
    return lay


def title_style_for(clip_id: int, lay: dict) -> str:
    """Streamer clips use only two looks (user, 9 Dec): the bubble (big bold "outline" heading over
    full-screen gameplay with the facecam in a small box) and the news card ("news"). `clip_id` is kept
    for callers; there's no rotation any more."""
    return "outline" if lay.get("type") == "bubble" else "news"


def card_layout(lay: dict) -> dict:
    """The news-card version of a layout (Dexerto-style: header + whole gameplay frame on black,
    the streamer's facecam under it when there is one). Keeps the webcam box; drops the bubble."""
    return {**lay, "type": "card", "facecam": lay.get("type") in ("split", "bubble")}


def render(db: DB, clip_id: int) -> Path:
    clip = db.get_clip(clip_id)
    if clip["format"] == "compare":                     # 🎭 multi-creator reaction comparison
        from .mission import render_compare
        return render_compare(db, clip_id)
    if not clip["prepared"]:
        prepare(db, clip)
        clip = db.get_clip(clip_id)
    out = DATA / "renders" / f"case_{clip_id}" / "final.mp4"
    from . import commentary
    lines = commentary.lines_for(db, clip) if commentary.enabled() else None
    target = out.with_name("branded.mp4") if lines else out
    use_captions = db.get("captions", "on") != "off"
    lay = json.loads(clip["layout_json"] or "{}")
    title_style = title_style_for(clip_id, lay)
    if lay.get("type") == "bubble" and not lay.get("captions"):
        use_captions = False                            # meme style: the heading is the text
    if title_style == "news":                           # everything that isn't a bubble is the card
        lay = card_layout(lay)
    render_branded(
        clip["raw_path"], target, heading=clip["heading"] or "", case_no=clip_id,
        spice=clip["spice"] or 3, bleeps=json.loads(clip["bleeps_json"] or "[]"),
        bleep_style=db.get("bleep_style"), start=clip["raw_start"], end=clip["raw_end"],
        layout=lay,
        captions=json.loads(clip["captions_json"]) if use_captions and clip["captions_json"] else None,
        caption_level=db.get("bleep_level"), punch_at=clip["punch_at"],
        title_style=title_style,
    )
    if lines:                                           # our narrator + freeze-frame breakdown
        if commentary.add_commentary(target, out, lines, punch_at=clip["punch_at"]):
            commentary.mark_rendered(db, clip_id)
        else:                                           # too short to freeze: plain clip, stays off IG
            target.replace(out)
    return out
