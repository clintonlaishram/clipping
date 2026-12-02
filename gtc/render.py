"""ffmpeg rendering: 9:16 layout + brand overlay + end card + bleeps + loudness."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from . import ASSETS, DATA
from .brand import make_end_layers, make_overlay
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
    wins = merge_windows([(max(0.0, a - pad), min(duration, b + pad)) for a, b in bleeps])
    mutes = ",".join(f"volume=enable='between(t,{a:.3f},{b:.3f})':volume=0" for a, b in wins)
    if style == "mute":
        return mutes, None
    # one smooth beep per window: 30 ms fade in/out so it doesn't click like a gunshot
    env = "+".join(f"clip((t-{a:.3f})/0.03,0,1)*clip(({b:.3f}-t)/0.03,0,1)" for a, b in wins)
    expr = f"0.25*sin(2*PI*1000*t)*({env})"
    return mutes, expr


def measure_lufs(src: Path | str, start: float, dur: float) -> float | None:
    """Integrated loudness (LUFS) of a stretch of audio."""
    import json as _json
    res = subprocess.run(["ffmpeg", "-v", "info", "-hide_banner", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}",
                          "-i", str(src), "-vn", "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                         capture_output=True, text=True)
    txt = res.stderr
    try:
        data = _json.loads(txt[txt.rindex("{"): txt.rindex("}") + 1])
        v = float(data["input_i"])
        return v if v > -70 else None
    except (ValueError, KeyError):
        return None


def level_filter(src: Path | str, start: float, dur: float, target: float = -14.0,
                 max_gain: float = 9.0) -> str:
    """ONE steady volume change to reach `target` LUFS (capped), then a peak limiter.
    loudnorm's dynamic mode keeps re-adjusting on short clips — it pumps and drags
    up the noise of quiet streams, which sounds like distortion / signal loss."""
    lufs = measure_lufs(src, start, dur)
    gain = 0.0 if lufs is None else max(-12.0, min(max_gain, target - lufs))
    return f"volume={gain:.2f}dB,alimiter=limit=0.89:attack=5:release=50:level=disabled,aresample=48000"


def find_clanks(src: Path | str, start: float, end: float, factor: float = 6.0) -> list[list[float]]:
    """Sharp, high-pitched hits (metal clanks, wrench on a pipe) — times relative
    to `start`. Found as 20 ms bursts above 2.5 kHz that are `factor`× louder
    than usual for this clip."""
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}",
                          "-i", str(src), "-vn", "-ac", "1", "-ar", "24000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    if len(a) < 24000:
        return []
    sp = np.fft.rfft(a)
    sp[np.fft.rfftfreq(len(a), 1 / 24000) < 2500] = 0
    hp = np.fft.irfft(sp, len(a))
    fr = 480                                                        # 20 ms
    env = np.sqrt(np.add.reduceat(hp[: len(hp) // fr * fr] ** 2, np.arange(0, len(hp) // fr * fr, fr)) / fr)
    med = float(np.median(env)) + 1e-6
    hits = [i * 0.02 for i, e in enumerate(env) if e > factor * med]
    return [list(w) for w in merge_windows([(t - 0.03, t + 0.07) for t in hits], gap=0.12)]


MERGE_GAP = 1.0   # swears less than this apart become ONE beep, not a burst of them


def merge_windows(wins: list[tuple[float, float]], gap: float = MERGE_GAP) -> list[tuple[float, float]]:
    out: list[list[float]] = []
    for a, b in sorted(wins):
        if out and a - out[-1][1] < gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def find_punch(src: Path | str, start: float, end: float) -> float | None:
    """Second (relative to clip start) of the loudest peak, if it clearly stands out."""
    from .signals import loudness_per_second
    import numpy as np
    loud = loudness_per_second(src)[int(start):int(end) + 1]
    if len(loud) < 5:
        return None
    i = int(np.argmax(loud))
    if loud[i] - float(np.median(loud)) < 6:      # needs ~6 dB above typical level
        return None
    return float(max(0, i - 0.3))


def end_card_filter(last: str, T: float) -> str:
    """Animated end card over the clip's last frames (inputs 2-5 = tint, scene, name, cta):
    the clip blurs, the sunset tint fades in, the scene rises, the name flickers on like
    neon, then the follow line slides up."""
    def ease(t0: float, d: float) -> str:                # 1 → 0, cubic ease-out
        return f"pow(max(0,1-(t-{t0:.3f})/{d}),3)"
    n0 = T + 0.12
    return (f"[{last}]split=2[e_main][e_bsrc];"
            f"[e_bsrc]boxblur=18:2,format=rgba,fade=t=in:st={T:.3f}:d=0.15:alpha=1[e_blur];"
            f"[e_main][e_blur]overlay=0:0:enable='gte(t,{T:.3f})'[e0];"
            f"[2:v]format=rgba,fade=t=in:st={T:.3f}:d=0.2:alpha=1[e_tint];"
            f"[e0][e_tint]overlay=0:0:enable='gte(t,{T:.3f})'[e1];"
            f"[3:v]format=rgba,fade=t=in:st={T + 0.03:.3f}:d=0.22:alpha=1[e_scene];"
            f"[e1][e_scene]overlay=0:'90*{ease(T + 0.03, 0.32)}':enable='gte(t,{T:.3f})'[e2];"
            f"[4:v]format=rgba,fade=t=in:st={n0:.3f}:d=0.08:alpha=1[e_name];"
            f"[e2][e_name]overlay=0:'-50*{ease(n0, 0.25)}':enable='gte(t,{n0:.3f})"
            f"*not(between(t,{n0 + 0.09:.3f},{n0 + 0.13:.3f}))*not(between(t,{n0 + 0.18:.3f},{n0 + 0.2:.3f}))'[e3];"
            f"[5:v]format=rgba,fade=t=in:st={T + 0.3:.3f}:d=0.15:alpha=1[e_cta];"
            f"[e3][e_cta]overlay=0:'110*{ease(T + 0.3, 0.25)}':enable='gte(t,{T + 0.3:.3f})',"
            f"format=yuv420p[v]")


BUBBLE_W, BUBBLE_X, BUBBLE_BOTTOM = 440, 40, 460   # webcam bubble: width, left edge, gap to the bottom


def _layout_filter(layout: dict, info: dict, W: int, H: int, fps: int, header_bottom: int,
                   watermark_y: int) -> tuple[str, int]:
    """Builds [base] from [0:v]. Returns (filter, caption centre y)."""
    bg = (f"[bgsrc]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"boxblur=24:2,colorchannelmixer=rr=0.45:gg=0.45:bb=0.45[bg];")
    kind = (layout or {}).get("type", "fit")
    sw, sh = info["width"], info["height"]
    if kind == "split" and layout.get("cam"):
        # [title] → gameplay (content) → streamer reaction (facecam) at the bottom
        cx, cy, cw, ch = layout["cam"]
        cam_h = 720
        game_y = header_bottom + 20
        cam_y = H - cam_h
        game_h = cam_y - game_y
        # lean the gameplay crop away from the facecam's side
        gx = "iw-ow" if cx + cw / 2 < sw / 2 else "0"
        f = (f"[0:v]fps={fps},split=3[bgsrc][camsrc][gamesrc];" + bg +
             f"[camsrc]crop={cw}:{ch}:{cx}:{cy},scale={W}:{cam_h}[cam];"
             f"[gamesrc]scale={W}:{game_h}:force_original_aspect_ratio=increase,"
             f"crop={W}:{game_h}:{gx}:(ih-{game_h})/2[game];"
             f"[bg][game]overlay=0:{game_y}[t1];[t1][cam]overlay=0:{cam_y}[base]")
        return f, cam_y          # captions sit on the seam between gameplay and reaction
    if kind in ("gameplay", "bubble"):
        # meme-page style: blur the webcam out, gameplay fills everything under the title.
        # bubble: the same, plus the streamer's webcam in a small framed box (lower left —
        # clear of the like/comment buttons on the right and the description at the bottom)
        bubble = kind == "bubble" and layout.get("cam")
        pre = f"[0:v]fps={fps}"
        if layout.get("cam"):
            cx, cy, cw, ch = (int(v) for v in layout["cam"])
            pre = (f"[0:v]fps={fps},split={3 if bubble else 2}[raw][camsrc]{'[bubsrc]' if bubble else ''};"
                   f"[camsrc]crop={cw}:{ch}:{cx}:{cy},"
                   f"boxblur=40:4[camblur];[raw][camblur]overlay={cx}:{cy}")
        gx = "(iw-ow)/2"                                       # centre: the action is usually mid-frame
        game_y = header_bottom + 20
        game_h = H - game_y
        f = (pre + ",split=2[bgsrc][gamesrc];" + bg +
             f"[gamesrc]scale=-2:{game_h},crop='min({W},iw)':{game_h}:{gx}:0[game];"
             f"[bg][game]overlay=(W-w)/2:{game_y}[{'g' if bubble else 'base'}]")
        if bubble:
            bw, bh, b = BUBBLE_W, BUBBLE_W * 2 // 3, 8
            f += (f";[bubsrc]crop={cw}:{ch}:{cx}:{cy},scale={bw}:{bh}:force_original_aspect_ratio=increase,"
                  f"crop={bw}:{bh},pad={bw + 2 * b}:{bh + 2 * b}:{b}:{b}:color=white[bub];"
                  f"[g][bub]overlay={BUBBLE_X}:{H - BUBBLE_BOTTOM - bh - 2 * b}[base]")
        return f, H - 420
    if kind == "crop" and layout.get("face_cx") is not None:
        scaled_w = int(round(sw * H / sh / 2) * 2)
        x = int(min(max(layout["face_cx"] * H / sh - W / 2, 0), max(scaled_w - W, 0)))
        f = f"[0:v]fps={fps},scale={scaled_w}:{H},crop={W}:{H}:{x}:0[base]"
        return f, int(H * 0.66)
    # fit: whole frame in the middle, blurred fill
    area_top = header_bottom + 30
    area_bottom = watermark_y - 20
    vid_h = round(W * sh / max(sw, 1) / 2) * 2
    vid_y = max(area_top, area_top + (area_bottom - area_top - vid_h) // 2)
    f = (f"[0:v]fps={fps},split=2[bgsrc][fgsrc];" + bg +
         f"[fgsrc]scale={W}:-2[fg];[bg][fg]overlay=0:{vid_y}[base]")
    return f, min(vid_y + vid_h + 60, H - 420)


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
    layout: dict | None = None,
    captions: dict | None = None,
    caption_level: str | None = None,
    punch_at: float | None = None,
    tag: str | None = None,
    end_card: bool = True,
    tame_clanks: bool = False,
    work_dir: Path | None = None,
    title_style: str = "box",
) -> Path:
    """Renders a source segment into a branded 1080×1920 clip.

    layout:   {"type": "fit"|"split"|"crop"|"gameplay"|"bubble", …} from layout.decide()
    captions: prepared captions from captions.prepare() (times relative to clip start)
    punch_at: second (clip-relative) for a quick zoom punch
    """
    from .captions import render_sequence

    s = settings()
    W, H, fps = s["video"]["width"], s["video"]["height"], s["video"]["fps"]
    src, out = Path(src), Path(out)
    info = probe(src)
    start = start or 0.0
    dur = (end if end is not None else info["duration"]) - start
    dur = min(dur, float(s["video"]["max_seconds"]))
    if dur <= 0.5:
        raise RenderError("Clip is too short")

    work = work_dir or DATA / "renders" / f"case_{case_no}"
    overlay_png = work / "overlay.png"
    lay = make_overlay(heading, case_no, spice, overlay_png, tag=tag, title_style=title_style)
    if (layout or {}).get("type") in ("split", "bubble"):
        # keep the watermark off the streamer's face: top-left of the gameplay panel
        lay = make_overlay(heading, case_no, spice, overlay_png,
                           watermark_y=lay["header_bottom"] + 40, tag=tag, title_style=title_style)
    end = make_end_layers(ASSETS / "generated")

    base_f, cap_y = _layout_filter(layout or {}, info, W, H, fps, lay["header_bottom"], lay["watermark_y"])
    chain = [base_f]
    last = "base"
    if punch_at is not None and 0 < punch_at < dur - 0.5:
        a, b = int(punch_at * fps), int((punch_at + 0.6) * fps)
        chain.append(f"[base]zoompan=z='if(between(in,{a},{b}),1.1,1)':x='iw/2-(iw/zoom/2)':"
                     f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={fps}[punch]")
        last = "punch"
    grade = s["video"].get("grade")
    if grade:                                           # colour grade + sharpening on the footage
        chain.append(f"[{last}]{grade}[graded]")
        last = "graded"

    inputs = ["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
              "-loop", "1", "-i", str(overlay_png)]
    for k in ("tint", "scene", "name", "cta"):          # inputs 2-5: end-card layers
        inputs += ["-loop", "1", "-i", str(end[k])]
    n_in = 6
    chain.append(f"[{last}][1:v]overlay=0:0[branded]")
    last = "branded"
    level = caption_level or s["bleep"]["level"]
    cap_list = render_sequence(captions or {}, dur, work / "captions", level) if captions else None
    if cap_list:
        inputs += ["-f", "concat", "-safe", "0", "-i", str(cap_list)]
        from .captions import STRIP_H
        chain.append(f"[{n_in}:v]format=rgba[cap];[{last}][cap]overlay=0:{cap_y - STRIP_H // 2}:"
                     f"eof_action=pass[captioned]")
        last = "captioned"
        n_in += 1
    end_t = max(0.0, dur - float(s["brand"]["end_card_seconds"])) if end_card else dur + 60
    chain.append(end_card_filter(last, end_t) if end_card else f"[{last}]format=yuv420p[v]")
    vf = ";".join(chain)

    pad = s["bleep"]["padding_ms"] / 1000
    mutes, beep_expr = bleep_filter(bleeps or [], bleep_style or s["bleep"]["style"], dur, pad)
    if info["has_audio"]:
        a_in = "[0:a]"
    else:
        inputs += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        a_in = f"[{n_in}:a]"
        n_in += 1
    achain = level_filter(src, start, dur) if info["has_audio"] else "aresample=48000"
    if tame_clanks and info["has_audio"]:
        ducks = find_clanks(src, start, start + dur)
        if ducks:
            achain += "," + ",".join(f"volume=enable='between(t,{a:.3f},{b:.3f})':volume=0.12" for a, b in ducks)
    if mutes:
        achain += "," + mutes
    if end_card and dur - end_t > 0.05:               # the sound fades out under the end card
        achain += f",afade=t=out:st={end_t:.3f}:d={dur - end_t:.3f}"
    if beep_expr:
        af = (f"{a_in}{achain}[main];aevalsrc='{beep_expr}':s=48000:d={dur:.3f}[beep];"
              f"[main][beep]amix=inputs=2:normalize=0:duration=first[a]")
    else:
        af = f"{a_in}{achain}[a]"

    # lanczos scaling everywhere: sharper upscales of 720p/900p game footage than bicubic
    cmd = ["ffmpeg", "-y", "-v", "error", "-sws_flags", "lanczos+accurate_rnd+full_chroma_int"] + inputs + [
        "-filter_complex", vf + ";" + af,
        "-map", "[v]", "-map", "[a]",
        "-t", f"{dur:.3f}", "-r", str(fps)]
    out.parent.mkdir(parents=True, exist_ok=True)
    tail = ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]

    last_err = ""
    for enc in dict.fromkeys([s["video"]["encoder"], "libx264"]):
        venc = ["-c:v", enc, "-b:v", s["video"]["bitrate"]]
        if enc == "libx264":
            venc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
        res = subprocess.run(cmd + venc + tail, capture_output=True, text=True)
        if res.returncode == 0:
            return out
        last_err = res.stderr.strip()[-1500:]
    raise RenderError(f"ffmpeg failed: {last_err}")


def master_path(video: Path | str) -> Path:
    v = Path(video)
    return v.with_name(v.stem + "_4k.mp4")


def make_master_4k(video: Path | str) -> Path:
    """4K (2160×3840) YouTube master of a finished 1080p render: lanczos upscale + fine detail
    sharpening, HEVC at a high bitrate. YouTube gives 1440p+ uploads its better codec (VP9/AV1)
    and a higher bitrate, so the Short looks visibly crisper even on 1080p phones.
    Reuses the master if it is newer than the render."""
    s = settings()["video"].get("master_4k") or {}
    video = Path(video)
    out = master_path(video)
    if out.exists() and out.stat().st_mtime >= video.stat().st_mtime:
        return out
    w, h = s.get("width", 2160), s.get("height", 3840)
    vf = (f"scale={w}:{h}:flags=lanczos+accurate_rnd+full_chroma_int,"
          f"unsharp=3:3:{s.get('sharpen', 0.45)}:3:3:0.0,format=yuv420p")
    tmp = out.with_name(out.stem + ".part.mp4")
    last_err = ""
    for venc in (["-c:v", "hevc_videotoolbox", "-b:v", s.get("bitrate", "45M"), "-tag:v", "hvc1"],
                 ["-c:v", "libx264", "-preset", "fast", "-crf", "16"]):
        res = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vf", vf] + venc
                             + ["-c:a", "copy", "-movflags", "+faststart", str(tmp)],
                             capture_output=True, text=True)
        if res.returncode == 0:
            tmp.replace(out)
            return out
        last_err = res.stderr.strip()[-800:]
    raise RenderError(f"4K master failed: {last_err}")


def make_preview(src: Path | str, out: Path | str) -> Path:
    """Light 720p copy for Telegram review (bots can't upload > 50 MB)."""
    out = Path(out)
    res = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", "scale=720:1280",
         "-c:v", "h264_videotoolbox", "-b:v", "2500k", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", str(out)], capture_output=True, text=True)
    if res.returncode != 0:
        res = subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", "scale=720:1280",
             "-c:v", "libx264", "-preset", "veryfast", "-b:v", "2500k", "-c:a", "aac",
             "-b:a", "128k", "-movflags", "+faststart", str(out)], capture_output=True, text=True)
    if res.returncode != 0:
        raise RenderError(f"preview failed: {res.stderr[-300:]}")
    return out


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
