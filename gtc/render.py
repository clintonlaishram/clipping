"""ffmpeg rendering: 9:16 layout + brand overlay + end card + bleeps + loudness."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from . import ASSETS, DATA
from .brand import make_end_card, make_overlay
from .config import settings


class RenderError(RuntimeError):
    pass


def probe(path: Path | str) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture_output=True, text=True,
    )
    if out.returncode != 0:
        raise RenderError(f"ffprobe failed: {out.stderr.strip()}")
    info = json.loads(out.stdout)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    return {
        "duration": float(info["format"].get("duration", 0)),
        "width": int(v["width"]) if v else 0,
        "height": int(v["height"]) if v else 0,
        "has_audio": a is not None,
        "video_codec": v["codec_name"] if v else None,
    }


def bleep_filter(bleeps: list[list[float]], style: str, duration: float, pad: float) -> tuple[str, str | None]:
    """Returns (audio filter chain for the main track, beep generator expr or None)."""
    if not bleeps:
        return "", None
    wins = [(max(0.0, a - pad), min(duration, b + pad)) for a, b in bleeps]
    mutes = ",".join(f"volume=enable='between(t,{a:.3f},{b:.3f})':volume=0" for a, b in wins)
    if style == "mute":
        return mutes, None
    gate = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in wins)
    expr = f"0.35*sin(2*PI*1000*t)*({gate})"
    return mutes, expr


def render_branded(
    src: Path | str,
    out: Path | str,
    *,
    heading: str,
    case_no: int,
    spice: int = 3,
    bleeps: list[list[float]] | None = None,
    start: float | None = None,
    end: float | None = None,
    bleep_style: str | None = None,
) -> Path:
    """Renders a source segment into a branded 1080×1920 clip ("fit" layout:
    blurred fill background, full-width video in the middle)."""
    s = settings()
    W, H, fps = s["video"]["width"], s["video"]["height"], s["video"]["fps"]
    src, out = Path(src), Path(out)
    info = probe(src)
    start = start or 0.0
    dur = (end if end is not None else info["duration"]) - start
    dur = min(dur, float(s["video"]["max_seconds"]))
    if dur <= 0.5:
        raise RenderError("Clip is too short")

    work = DATA / "renders" / f"case_{case_no}"
    overlay_png = work / "overlay.png"
    layout = make_overlay(heading, case_no, spice, overlay_png)
    end_png = ASSETS / "generated" / "end_card.png"
    if not end_png.exists():
        make_end_card(end_png)

    # Video sits just below the header, centred in the remaining space.
    area_top = layout["header_bottom"] + 30
    area_bottom = layout["watermark_y"] - 20
    vid_h = round(W * info["height"] / max(info["width"], 1) / 2) * 2
    vid_y = max(area_top, area_top + (area_bottom - area_top - vid_h) // 2)

    end_t = max(0.0, dur - float(s["brand"]["end_card_seconds"]))
    vf = (
        f"[0:v]fps={fps},split=2[bgsrc][fgsrc];"
        f"[bgsrc]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
        f"boxblur=24:2,colorchannelmixer=rr=0.45:gg=0.45:bb=0.45[bg];"
        f"[fgsrc]scale={W}:-2[fg];"
        f"[bg][fg]overlay=0:{vid_y}[base];"
        f"[base][1:v]overlay=0:0[branded];"
        f"[branded][2:v]overlay=0:0:enable='gte(t,{end_t:.3f})',format=yuv420p[v]"
    )

    pad = s["bleep"]["padding_ms"] / 1000
    mutes, beep_expr = bleep_filter(bleeps or [], bleep_style or s["bleep"]["style"], dur, pad)
    a_in = "[0:a]" if info["has_audio"] else "[3:a]"
    chain = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"
    if mutes:
        chain += "," + mutes
    if beep_expr:
        af = (
            f"{a_in}{chain}[main];"
            f"aevalsrc='{beep_expr}':s=48000:d={dur:.3f}[beep];"
            f"[main][beep]amix=inputs=2:normalize=0:duration=first[a]"
        )
    else:
        af = f"{a_in}{chain}[a]"

    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
           "-loop", "1", "-i", str(overlay_png), "-loop", "1", "-i", str(end_png)]
    if not info["has_audio"]:
        cmd += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    cmd += ["-filter_complex", vf + ";" + af, "-map", "[v]", "-map", "[a]",
            "-t", f"{dur:.3f}", "-r", str(fps)]
    out.parent.mkdir(parents=True, exist_ok=True)
    tail = ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]

    encoders = [s["video"]["encoder"], "libx264"]
    last_err = ""
    for enc in dict.fromkeys(encoders):
        venc = ["-c:v", enc, "-b:v", s["video"]["bitrate"]]
        if enc == "libx264":
            venc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
        res = subprocess.run(cmd + venc + tail, capture_output=True, text=True)
        if res.returncode == 0:
            return out
        last_err = res.stderr.strip()[-1500:]
    raise RenderError(f"ffmpeg failed: {last_err}")


def make_test_source(out: Path | str, seconds: int = 12) -> Path:
    """A synthetic 16:9 'gameplay' video with a tone, for testing without real footage."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"testsrc2=size=1920x1080:rate=30:duration={seconds}",
        "-f", "lavfi", "-i", f"sine=frequency=220:sample_rate=48000:duration={seconds}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest", str(out),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RenderError(res.stderr)
    return out
