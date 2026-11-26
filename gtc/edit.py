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

    lay = layout.decide(src, start, end)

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


def render(db: DB, clip_id: int) -> Path:
    clip = db.get_clip(clip_id)
    if clip["format"] == "compare":                     # 🎭 multi-creator reaction comparison
        from .mission import render_compare
        return render_compare(db, clip_id)
    if not clip["prepared"]:
        prepare(db, clip)
        clip = db.get_clip(clip_id)
    out = DATA / "renders" / f"case_{clip_id}" / "final.mp4"
    use_captions = db.get("captions", "on") != "off"
    render_branded(
        clip["raw_path"], out, heading=clip["heading"] or "", case_no=clip_id,
        spice=clip["spice"] or 3, bleeps=json.loads(clip["bleeps_json"] or "[]"),
        bleep_style=db.get("bleep_style"), start=clip["raw_start"], end=clip["raw_end"],
        layout=json.loads(clip["layout_json"] or "{}"),
        captions=json.loads(clip["captions_json"]) if use_captions and clip["captions_json"] else None,
        caption_level=db.get("bleep_level"), punch_at=clip["punch_at"],
    )
    return out
