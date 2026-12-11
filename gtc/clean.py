"""Layout 11 — "clean window": Layout 6's frame with nothing else, made for trending music.

    ┌──────────────────────┐
    │                      │  black band
    │┌────────────────────┐│
    ││                    ││
    ││  gameplay, 4:5     ││  centred on the player
    ││                    ││
    │└────────────────────┘│
    │                      │  black band
    └──────────────────────┘

No text, no narrator, no game sound (user, 9 Dec): the reel is exported with a silent audio track and
a trending song is added in the Instagram app on upload (on YouTube/Facebook, only music we're allowed
to use). The post's own caption carries the words. For drives, walks, sunsets, vibes.
layout: subject_x / auto_subject.
"""

from __future__ import annotations

from pathlib import Path

from .story import H, W, WIN_H, WIN_W, WIN_Y, front_png


def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs. `heading` isn't drawn (it's the post's caption)."""
    from .aesthetic import _subject
    from .guide import _crop
    front = front_png(None, work / "overlay.png")

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, src=None, start=0.0, end=None) -> str:
        sx = layout.get("subject_x")
        if sx is None and layout.get("auto_subject", True) and src is not None:
            sx = _subject(src, start, end if end is not None else info["duration"], work)
        return (f"[0:v]fps={fps},{_crop(info, WIN_W / WIN_H, sx)},"
                f"scale={WIN_W}:{WIN_H}:flags=lanczos+accurate_rnd+full_chroma_int"
                + (f",{grade}" if grade else "")
                + f",pad={W}:{H}:0:{WIN_Y}:black,format=yuv420p[base]")

    return {"size": (W, H), "front": front, "inputs": [], "filter": filter_, "caption_y": WIN_Y + WIN_H // 2,
            "header_bottom": WIN_Y, "watermark_y": H, "audio_gain": 0.0}
