"""ffmpeg rendering: 9:16 layout + brand overlay + end card + bleeps + loudness."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from . import DATA
from .brand import make_overlay
from .config import settings


class RenderError(RuntimeError):
    pass


CUSTOM_LAYOUTS = ("desk", "aesthetic", "guide", "fastfind", "showcase", "story", "listicle", "glitch", "chaos", "clean")           # new layouts that build their own frame (gtc/<name>.py)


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
        # PQ / HLG = HDR: shown as plain video it looks grey and washed out (no tonemapper in this ffmpeg)
        "hdr": bool(v) and v.get("color_transfer") in ("smpte2084", "arib-std-b67"),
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


def loop_filters(v_in: str, a_in: str, dur: float, fade: float) -> tuple[str, str]:
    """A seamless loop: the clip starts `fade` s in, and its last `fade` s dissolve into those first
    frames (picture and sound), so when Instagram/YouTube replay it the viewer can't see the seam.
    Returns the video and audio filters (ending in [v] / [a]); the clip gets `fade` s shorter."""
    off = dur - 2 * fade
    v = (f"[{v_in}]split=2[lp_b][lp_h];"
         f"[lp_b]trim=start={fade:.3f},setpts=PTS-STARTPTS[lp_body];"
         f"[lp_h]trim=end={fade:.3f},setpts=PTS-STARTPTS[lp_head];"
         f"[lp_body][lp_head]xfade=transition=fade:duration={fade:.3f}:offset={off:.3f},format=yuv420p[v]")
    a = (f"[{a_in}]asplit=2[la_b][la_h];"
         f"[la_b]atrim=start={fade:.3f},asetpts=PTS-STARTPTS[la_body];"
         f"[la_h]atrim=end={fade:.3f},asetpts=PTS-STARTPTS[la_head];"
         f"[la_body][la_head]acrossfade=d={fade:.3f}:c1=tri:c2=tri[a]")
    return v, a


def loop_fade(dur: float) -> float:
    """How long the loop's dissolve is (settings video.loop_fade, 0 = off); none on very short clips."""
    fade = float(settings()["video"].get("loop_fade", 0.5))
    return fade if fade > 0 and dur >= 3 * fade + 2 else 0.0


SAFE_BOTTOM_CARD = 300                              # news card: facecam stops above the post text
BUBBLE_W, BUBBLE_RIGHT, BUBBLE_TOP = 440, 30, 30   # webcam bubble: width, gap to the right edge, gap under the title


def clean_crop(sw: int, sh: int, cam, aspect: float) -> tuple[int, int, int, int]:
    """The biggest `aspect` (w/h) window of the source frame that leaves the webcam box out —
    so the gameplay is shown clean instead of with a blurred box over the streamer.
    Tries the areas left / right / above / below the webcam; ties go to the most central one.
    Inside an area the window sits as close to the frame's centre as it can (the action — the
    player's car — is usually in the middle; centring it in the area cut the car off, #160/#194)."""
    def fit(rx, ry, rw, rh):
        w = min(rw, rh * aspect)
        h = w / aspect
        x = min(max(sw / 2 - w / 2, rx), rx + rw - w)
        y = min(max(sh / 2 - h / 2, ry), ry + rh - h)
        return x, y, w, h
    if not cam:
        regions = [(0, 0, sw, sh)]
    else:
        cx, cy, cw, ch = (int(v) for v in cam)
        regions = [(0, 0, cx, sh), (cx + cw, 0, sw - cx - cw, sh),
                   (0, 0, sw, cy), (0, cy + ch, sw, sh - cy - ch)]
    best = max((fit(*r) for r in regions if r[2] > 0 and r[3] > 0),
               key=lambda b: (round(b[2] * b[3], -3),
                              -abs(b[0] + b[2] / 2 - sw / 2) - abs(b[1] + b[3] / 2 - sh / 2)))
    x, y, w, h = best
    ev = lambda v: max(2, int(v) // 2 * 2)
    return int(x), int(y), ev(w), ev(h)


def _layout_filter(layout: dict, info: dict, W: int, H: int, fps: int, header_bottom: int,
                   watermark_y: int) -> tuple[str, int]:
    """Builds [base] from [0:v]. Returns (filter, caption centre y)."""
    bg = (f"[bgsrc]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
          f"colorchannelmixer=rr=0:gg=0:bb=0[bg];")      # plain black fill (no blur)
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
        # meme-page style: gameplay fills everything under the title, cropped so the webcam is
        # left out (no blur). bubble: plus the streamer's webcam in a small framed box (lower
        # left — clear of the like/comment buttons on the right and the description at the bottom)
        cam = layout.get("cam")
        bubble = kind == "bubble" and cam
        game_y = header_bottom + 20
        game_h = H - game_y
        x, y, w, h = clean_crop(sw, sh, cam, W / game_h)
        if layout.get("game_x") is not None:            # hand-placed window (source px, left edge), e.g. #160
            x = int(min(max(float(layout["game_x"]), 0), sw - w)) // 2 * 2
        f = (f"[0:v]fps={fps},split={2 if bubble else 1}[gamesrc]{'[bubsrc]' if bubble else ''};"
             f"color=c=black:s={W}x{H}:r={fps}[bg];"
             f"[gamesrc]crop={w}:{h}:{x}:{y},scale={W}:{game_h}[game];"
             f"[bg][game]overlay=0:{game_y}:shortest=1[{'g' if bubble else 'base'}]")
        if bubble:
            cx, cy, cw, ch = (int(v) for v in cam)
            bw, bh, b = BUBBLE_W, BUBBLE_W * 2 // 3, 8
            f += (f";[bubsrc]crop={cw}:{ch}:{cx}:{cy},scale={bw}:{bh}:force_original_aspect_ratio=increase,"
                  f"crop={bw}:{bh},pad={bw + 2 * b}:{bh + 2 * b}:{b}:{b}:color=white[bub];"
                  f"[g][bub]overlay={W - BUBBLE_RIGHT - bw - 2 * b}:{game_y + BUBBLE_TOP}[base]")
        return f, H - 420
    if kind == "card":
        # news card: black page, a clean 16:9 gameplay window under the header (the webcam is
        # cropped out, never blurred), and the streamer's facecam full-width under it
        cam = layout.get("cam")
        face = bool(cam) and layout.get("facecam", True)
        game_y = header_bottom + 30
        game_h = round(W * 9 / 16 / 2) * 2
        x, y, w, h = clean_crop(sw, sh, cam, 16 / 9)
        f = (f"color=c=black:s={W}x{H}:r={fps}[blk];"
             f"[0:v]fps={fps},split={2 if face else 1}[gamesrc]{'[facesrc]' if face else ''};"
             f"[gamesrc]crop={w}:{h}:{x}:{y},scale={W}:{game_h}[game];"
             f"[blk][game]overlay=0:{game_y}:shortest=1[{'g' if face else 'base'}]")
        if not face:
            return f, min(game_y + game_h + 90, H - 420)
        cx, cy, cw, ch = (int(v) for v in cam)
        cam_y = game_y + game_h + 24
        cam_h = max(240, min(640, H - SAFE_BOTTOM_CARD - cam_y))
        f += (f";[facesrc]crop={cw}:{ch}:{cx}:{cy},scale={W}:{cam_h}:force_original_aspect_ratio=increase,"
              f"crop={W}:{cam_h}[face];[g][face]overlay=0:{cam_y}[base]")
        return f, cam_y          # captions on the seam between gameplay and the streamer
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
    tame_clanks: bool = False,
    work_dir: Path | None = None,
    title_style: str = "box",
    loop: bool = True,
) -> Path:
    """Renders a source segment into a branded 1080×1920 clip.

    layout:   {"type": "fit"|"split"|"crop"|"gameplay"|"bubble"|"card"|"desk", …} from layout.decide();
              "desk" (Layout 1) puts landscape gameplay on the monitor in our filmed room (gtc/desk.py);
              "aesthetic" (Layout 2) is full-screen gameplay with one elegant title (gtc/aesthetic.py);
              "guide" (Layout 3) is a title card + gameplay window + our narrator's subtitles (gtc/guide.py);
              "fastfind" (Layout 4) is full screen + a 2-line hook + one key word at a time + a location card;
              "showcase" (Layout 5) is full screen + labels popping in around the character as our narrator reads them;
              "story" (Layout 6) is a 4:5 window between black bands, no title, our narrator + 1-3 word captions;
              "listicle" (Layout 7) is a square of gameplay + plain lowercase list text, silent (music added on upload);
              "glitch" (Layout 8) is a window on a blurred copy + 2-line title + our narrator + pixel censor spans;
              "chaos" (Layout 10) is a square of NPC chaos + a hook line above it, game sound kept;
              "clean" (Layout 11) is Layout 6's 4:5 window between black bands, no text, silent (music on upload);
              all render in 1080p (9 Dec), YouTube gets a 4K upscale (make_master_4k)
    captions: prepared captions from captions.prepare() (times relative to clip start)
    punch_at: second (clip-relative) for a quick zoom punch
    loop:     end with a seamless loop (the last moments dissolve into the first), no end card;
              off for the pieces of a comparison (the joined video loops instead)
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
    if info.get("hdr"):
        raise RenderError("HDR source: it would look washed out. Download the SDR version "
                          "(yt-dlp format filter [dynamic_range=SDR])")

    work = work_dir or DATA / "renders" / f"case_{case_no}"
    overlay_png = work / "overlay.png"
    kind = (layout or {}).get("type")
    custom = None
    if kind in CUSTOM_LAYOUTS:                          # the new layouts build their own frame (gtc/<name>.py)
        from importlib import import_module
        custom = import_module(f".{kind}", __package__).build(heading, work, case_no,
                                                                {**(layout or {}), "clip_seconds": dur})
        lay = {"header_bottom": custom["header_bottom"], "watermark_y": custom["watermark_y"]}
        W, H = custom["size"]                           # each layout says its size (all 1080p now)
    elif kind == "card":
        from .brand import NEWS_TOP, NEWS_TOP_CAM
        title_style = "news"
        lay = make_overlay(heading, case_no, spice, overlay_png, tag=tag, title_style="news",
                           news_top=NEWS_TOP_CAM if layout.get("cam") and layout.get("facecam", True) else NEWS_TOP)
    else:
        lay = make_overlay(heading, case_no, spice, overlay_png, tag=tag, title_style=title_style)
    if (layout or {}).get("type") in ("split", "bubble"):
        # keep the watermark off the streamer's face: top-left of the gameplay panel
        lay = make_overlay(heading, case_no, spice, overlay_png,
                           watermark_y=lay["header_bottom"] + 40, tag=tag, title_style=title_style)
    kx = W / s["video"]["width"]                        # >1 for 2K/4K renders: 1080-wide graphics scale up
    grade = s["video"].get("grade")

    custom_inputs: list[str] = []
    if custom:                                          # its own inputs start at 2
        custom_inputs = custom["inputs"]
        base_f, cap_y = custom["filter"](info, fps, 2, grade, src=src, start=start, end=start + dur), custom["caption_y"]
        grade = None                                    # graded inside (only the gameplay)
    else:
        base_f, cap_y = _layout_filter(layout or {}, info, W, H, fps, lay["header_bottom"], lay["watermark_y"])
    chain = [base_f]
    last = "base"
    if punch_at is not None and 0 < punch_at < dur - 0.5:
        a, b = int(punch_at * fps), int((punch_at + 0.6) * fps)
        chain.append(f"[base]zoompan=z='if(between(in,{a},{b}),1.1,1)':x='iw/2-(iw/zoom/2)':"
                     f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={fps}[punch]")
        last = "punch"
    if grade:                                           # colour grade + sharpening on the footage
        chain.append(f"[{last}]{grade}[graded]")
        last = "graded"

    inputs = ["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
              "-loop", "1", "-i", str(overlay_png)]
    inputs += custom_inputs
    n_in = 2 + custom_inputs.count("-i")
    chain.append(f"[{last}][1:v]overlay=0:0[branded]")
    last = "branded"
    level = caption_level or s["bleep"]["level"]
    if custom and custom.get("captions") and not captions:
        captions = custom["captions"]                   # e.g. the guide: our narrator's own words
    style = (custom or {}).get("caption_style", "pop")
    cap_list = render_sequence(captions or {}, dur, work / "captions", level, style) if captions else None
    if cap_list:
        inputs += ["-f", "concat", "-safe", "0", "-i", str(cap_list)]
        from .captions import STRIP_H
        up = f",scale={W}:{round(STRIP_H * kx)}:flags=lanczos" if kx != 1 else ""
        chain.append(f"[{n_in}:v]format=rgba{up}[cap];[{last}][cap]overlay=0:{round(cap_y - STRIP_H * kx / 2)}:"
                     f"eof_action=pass[captioned]")
        last = "captioned"
        n_in += 1
    fade = loop_fade(dur) if loop else 0.0
    if not fade:
        chain.append(f"[{last}]format=yuv420p[v]")

    pad = s["bleep"]["padding_ms"] / 1000
    mutes, beep_expr = bleep_filter(bleeps or [], bleep_style or s["bleep"]["style"], dur, pad)
    music = (layout or {}).get("music")
    game_audio = info["has_audio"] and not music
    if music:
        # 🎵 a song instead of the source's sound, so no creator/streamer voice leaks in (user, 10 Dec);
        # layout: music (file in data/music/ or a path), music_start (s into the song), music_gain
        mp = Path(music) if "/" in str(music) else DATA / "music" / str(music)
        if not mp.exists():
            raise RenderError(f"Music file not found: {mp}")
        inputs += ["-ss", f"{float(layout.get('music_start', 0)):.3f}", "-t", f"{dur:.3f}", "-i", str(mp)]
        a_in = f"[{n_in}:a]"
        n_in += 1
    elif info["has_audio"]:
        a_in = "[0:a]"
    else:
        inputs += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        a_in = f"[{n_in}:a]"
        n_in += 1
    if music:
        achain = (f"aresample=48000,aformat=channel_layouts=stereo,"
                  f"volume={float(layout.get('music_gain', 0.35)):.2f},afade=t=in:d=0.4,apad,atrim=end={dur:.3f}")
    else:
        achain = level_filter(src, start, dur) if info["has_audio"] else "aresample=48000"
    if custom and game_audio and custom.get("audio_gain", 1.0) != 1.0:
        achain += f",volume={custom['audio_gain']:.2f}"     # e.g. aesthetic: ambience under the app's music
    if music and custom and custom.get("voice"):
        # the song stays low for the WHOLE narration (no swelling in the pauses between sentences)
        # and only comes up, over a second, once the narrator has finished (user, 10 Dec, #118)
        d = float(layout.get("music_duck", 0.15))       # 10 Dec (user, #112): lower still under the voice
        a = float(custom.get("voice_at", 0.0))
        b = a + float(custom.get("voice_seconds") or dur)
        achain += (f",volume='1-{1 - d:.3f}*clip(min((t-{a - 0.4:.2f})/0.4,({b + 1.2:.2f}-t)/1.0),0,1)'"
                   f":eval=frame")
    if custom and game_audio and custom.get("voice") and custom.get("duck"):
        # the game drops to `duck` × while our narrator talks (0.3 s ramps), on top of the sidechain ducking
        d, a = float(custom["duck"]), float(custom.get("voice_at", 0.0))
        b = a + float(custom.get("voice_seconds") or dur)
        achain += (f",volume='1-{1 - d:.3f}*clip(min((t-{a - 0.3:.2f})/0.3,({b + 0.3:.2f}-t)/0.3),0,1)'"
                   f":eval=frame")
    if tame_clanks and game_audio:
        ducks = find_clanks(src, start, start + dur)
        if ducks:
            achain += "," + ",".join(f"volume=enable='between(t,{a:.3f},{b:.3f})':volume=0.12" for a, b in ducks)
    if mutes and not music:
        achain += "," + mutes
    if music and info["has_audio"] and layout.get("keep_game"):
        # 🎵 + 🎮 the song AND the game sound, with the game muted where the streamer talks
        # (layout: keep_game true, game_gain, mute_spans [[a, b], …] in clip seconds; user, 10 Dec, #169)
        gchain = level_filter(src, start, dur) + f",volume={float(layout.get('game_gain', 1.0)):.2f}"
        for a, b in layout.get("mute_spans") or []:
            gchain += (f",volume='1-clip(min((t-{float(a) - 0.15:.3f})/0.15,({float(b) + 0.15:.3f}-t)/0.15),0,1)'"
                       f":eval=frame")
        achain += f"[mus];[0:a]{gchain}[gam];[mus][gam]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.9"
    a_out = "a0" if fade else "a"
    voice = (custom or {}).get("voice")
    game_out = "g_mix" if voice else a_out
    if beep_expr:
        af = (f"{a_in}{achain}[main];aevalsrc='{beep_expr}':s=48000:d={dur:.3f}[beep];"
              f"[main][beep]amix=inputs=2:normalize=0:duration=first[{game_out}]")
    else:
        af = f"{a_in}{achain}[{game_out}]"
    if voice:                                           # 🎙 our narrator; the game ducks under the voice
        inputs += ["-i", str(voice)]
        ms = int(float(custom.get("voice_at", 0.0)) * 1000)
        if music:                                       # steady bed (volume envelope above), no pumping
            vg = float(layout.get("voice_gain", 1.5))   # narrator up ~3.5 dB over the song (user, #112)
            af += (f";[{n_in}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms},"
                   f"volume={vg:.2f},apad,atrim=end={dur:.3f}[vo_mix];"
                   f"[{game_out}][vo_mix]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[{a_out}]")
        else:
            af += (f";[{n_in}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms},"
                   f"apad,atrim=end={dur:.3f},asplit=2[vo_key][vo_mix];"
                   f"[{game_out}][vo_key]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=350:makeup=1[g_duck];"
                   f"[g_duck][vo_mix]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[{a_out}]")
        n_in += 1
    if fade:                                            # 🔁 seamless loop instead of an end card
        lv, la = loop_filters(last, "a0", dur, fade)
        chain.append(lv)
        af += ";" + la
    vf = ";".join(chain)
    out_dur = dur - fade

    # lanczos scaling everywhere: sharper upscales of 720p/900p game footage than bicubic
    inputs = bounded_loops(inputs, dur)
    cmd = ["ffmpeg", "-y", "-v", "error", "-sws_flags", "lanczos+accurate_rnd+full_chroma_int"] + inputs + [
        "-filter_complex", vf + ";" + af,
        "-map", "[v]", "-map", "[a]",
        "-t", f"{out_dur:.3f}", "-r", str(fps)]
    out.parent.mkdir(parents=True, exist_ok=True)
    tail = ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]

    last_err = ""
    for enc in dict.fromkeys([s["video"]["encoder"], "libx264"]):
        rate = (s["video"]["bitrate"] if kx == 1 else "24M" if kx < 2
                else (s["video"].get("master_4k") or {}).get("bitrate", "45M"))
        venc = ["-c:v", enc, "-b:v", rate]
        if enc == "libx264":
            venc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20" if kx == 1 else "17"]
        try:                                            # the hardware encoder can stall when two renders
            res = subprocess.run(cmd + venc + tail, capture_output=True, text=True,     # share it: give up
                                 stdin=subprocess.DEVNULL, timeout=render_timeout(dur, W))  # and use libx264
        except subprocess.TimeoutExpired:
            last_err = f"{enc} stalled (no result after {render_timeout(dur, W):.0f} s)"
            continue
        if res.returncode == 0:
            return out
        last_err = f"{enc} exit {res.returncode}: " + res.stderr.strip()[-1500:]
    raise RenderError(f"ffmpeg failed: {last_err}")


def loop_video(src: Path | str, out: Path | str) -> Path:
    """Makes a finished video loop seamlessly (for videos joined from pieces, e.g. comparisons)."""
    s = settings()
    src, out = Path(src), Path(out)
    info = probe(src)
    dur = info["duration"]
    fade = loop_fade(dur)
    if not fade:
        if src != out:
            subprocess.run(["cp", str(src), str(out)], check=True)
        return out
    lv, la = loop_filters("0:v", "0:a", dur, fade)
    tmp = out.with_name(out.stem + ".loop.mp4")
    last_err = ""
    for venc in (["-c:v", s["video"]["encoder"], "-b:v", s["video"]["bitrate"]],
                 ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"]):
        try:
            res = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(src), "-filter_complex", lv + ";" + la,
                                  "-map", "[v]", "-map", "[a]"] + venc
                                 + ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)],
                                 capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                 timeout=render_timeout(dur, info["width"]))
        except subprocess.TimeoutExpired:
            last_err = f"{venc[1]} stalled"
            continue
        if res.returncode == 0:
            tmp.replace(out)
            return out
        last_err = res.stderr.strip()[-600:]
    raise RenderError(f"loop failed: {last_err}")


def bounded_loops(inputs: list[str], dur: float) -> list[str]:
    """Gives every looped input (-loop 1 images, -stream_loop -1 videos) an end, a little after the
    clip's. Endless inputs can deadlock ffmpeg 7's threaded scheduler (every thread waiting, 0% CPU)."""
    out: list[str] = []
    for i, a in enumerate(inputs):
        if a == "-i" and i >= 2 and inputs[i - 2] in ("-loop", "-stream_loop") and "-t" not in inputs[max(0, i - 4):i]:
            out += ["-t", f"{dur + 0.5:.3f}"]
        out.append(a)
    return out


def render_timeout(dur: float, width: int) -> float:
    """Generous upper bound for one render (a stalled encoder otherwise waits forever)."""
    return 120 + dur * 12 * max(1.0, (width / 1080) ** 2)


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
    if probe(video)["width"] >= w:                      # already rendered in 4K
        return video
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
