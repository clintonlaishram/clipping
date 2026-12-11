"""Layout 1 — "desk": landscape gameplay played on the monitor in our own filmed room.

The room is real footage we shot on a phone: a dark room, a monitor showing a green screen, an RGB
lamp. It's prepared once per clip (`python -m gtc desk-footage <video>`):

  1. find the green screen in every frame (its 4 corners, sub-pixel, from straight-line fits)
  2. lock the shot: every frame is warped so the screen sits exactly where it is in the reference
     frame (handheld shake gone, like a tripod), then cropped to 9:16 with no black edges
  3. remove the green light the screen throws on the room (the gameplay lights it instead)
  4. save a seamless loop + the screen's corners (data/desk/<name>/bg.mp4 + meta.json)

At render time the gameplay is warped onto the screen (perspective-correct), a soft glow of it
lights the room, and our title sits in the dark space above the monitor.
For landscape gameplay that shows no streamer (walkthroughs, free roam, NPC, weather, guides).
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import DATA
from .brand import SAFE_TOP, _font, _hex, _wrap, draw_rich, measure
from .config import settings

log = logging.getLogger("gtc.desk")

FOOTAGE_VERSION = 3                  # 3: rooms prepared for 1080p renders (from the 4K phone frames)
W, H = 1080, 1920                    # this layout renders in 1080p (9 Dec: all layouts in 1080p)
K = W // 1080                        # brand sizes (safe zones, fonts) are given for 1080 wide
SS = 2                               # warp at 2× then shrink: the 4K detail is kept, no aliasing
FPS = 30
WORK_W, WORK_H = 1080, 1920          # detection resolution
HI_W, HI_H = 2160, 3840              # warp from the phone's full 4K frames
LOOP_FADE = 1.0                      # seconds of crossfade that make the loop seamless
SPILL_MAX = 120                      # pixels darker than this get de-spilled (spill light is dim)
GROW = 3.5 * K                       # px the gameplay reaches past the detected screen edge
CORNER = 0.012                       # rounded screen corners: radius as a share of the screen width
GLOW = 0.16                          # how strongly the screen lights the room around it


def footage_dir() -> Path:
    return DATA / "desk"


# ---------- 1. finding the green screen -------------------------------------

def _order(pts: np.ndarray) -> np.ndarray:
    """tl, tr, br, bl."""
    s, d = pts.sum(1), np.diff(pts, axis=1).ravel()
    return np.array([pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]], np.float64)


def find_screen(frame_bgr: np.ndarray) -> np.ndarray | None:
    """The green screen's corners (tl, tr, br, bl) in pixels, or None. Each edge is a straight-line
    fit through that side's contour points, and the corners are where the lines meet (sub-pixel,
    and not fooled by the screen's slightly rounded corners)."""
    import cv2
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (35, 70, 70), (90, 255, 255))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return None
    c = max(cs, key=cv2.contourArea)
    if cv2.contourArea(c) < 0.05 * frame_bgr.shape[0] * frame_bgr.shape[1]:
        return None
    approx = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True).reshape(-1, 2)
    if len(approx) != 4:
        hull = cv2.convexHull(c).reshape(-1, 2)
        approx = cv2.approxPolyDP(hull, 0.02 * cv2.arcLength(hull, True), True).reshape(-1, 2)
        if len(approx) != 4:
            return None
    rough = _order(approx.astype(np.float64))
    pts = c.reshape(-1, 2).astype(np.float64)
    lines = []
    for i in range(4):                                   # points near each side, away from the corners
        a, b = rough[i], rough[(i + 1) % 4]
        ab = b - a
        L = np.linalg.norm(ab)
        rel = pts - a
        t = (rel @ ab) / (L * L)
        dist = np.abs(ab[0] * rel[:, 1] - ab[1] * rel[:, 0]) / L
        sel = pts[(t > 0.08) & (t < 0.92) & (dist < 6)]
        if len(sel) < 20:
            return None
        vx, vy, x0, y0 = cv2.fitLine(sel.astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        lines.append((np.array([x0, y0], np.float64), np.array([vx, vy], np.float64)))
    out = []
    for i in range(4):                                   # corner i = side (i-1) ∩ side i
        (p1, d1), (p2, d2) = lines[(i - 1) % 4], lines[i]
        A = np.array([d1, -d2]).T
        if abs(np.linalg.det(A)) < 1e-6:
            return None
        s = np.linalg.solve(A, p2 - p1)
        out.append(p1 + s[0] * d1)
    return np.array(out)


def _frames(src: Path, w: int, h: int, fps: int = FPS):
    """Decoded frames (display-rotated, scaled to w×h, BGR)."""
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(src), "-vf",
                             f"fps={fps},scale={w}:{h}:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = w * h * 3
    try:
        while True:
            buf = proc.stdout.read(n)
            if len(buf) < n:
                break
            yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    finally:                                             # stopping early is fine: just end the decoder
        proc.stdout.close()
        proc.terminate()
        proc.wait()


def _smooth(track: np.ndarray, sigma: float = 2.0) -> np.ndarray:
    """Gaussian smoothing over time (detection noise only; the lock removes the real shake)."""
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    flat = track.reshape(len(track), -1)
    padded = np.pad(flat, ((r, r), (0, 0)), mode="edge")
    out = np.stack([np.convolve(padded[:, j], k, mode="valid") for j in range(flat.shape[1])], 1)
    return out.reshape(track.shape)


def _margin(q: np.ndarray | None) -> float:
    """How far the screen's nearest corner is from the frame edge (negative = cut off)."""
    if q is None:
        return -1.0
    return float(min(q[:, 0].min(), WORK_W - 1 - q[:, 0].max(), q[:, 1].min(), WORK_H - 1 - q[:, 1].max()))


def usable_span(quads: list, min_seconds: float = 6.0) -> tuple[int, int]:
    """The longest run of frames in which the whole screen is in view (a corner touching the frame
    edge means part of the screen is cut off, so its corners can't be trusted)."""
    best, start = (0, 0), None
    for i, q in enumerate(list(quads) + [None]):
        ok = _margin(q) > 8
        if ok and start is None:
            start = i
        if not ok and start is not None:
            if i - start > best[1] - best[0]:
                best = (start, i)
            start = None
    if (best[1] - best[0]) / FPS < min_seconds:
        raise RuntimeError(f"the whole screen is in view for only {(best[1] - best[0]) / FPS:.1f} s "
                           f"in a row; film with the full monitor in frame")
    return best


def _fill_gaps(quads: list) -> np.ndarray:
    ok = [i for i, q in enumerate(quads) if q is not None]
    if len(ok) < 0.8 * len(quads):
        raise RuntimeError(f"green screen found in only {len(ok)} of {len(quads)} frames")
    flat = np.zeros((len(quads), 8))
    for j in range(8):
        vals = np.array([quads[i].ravel()[j] for i in ok])
        flat[:, j] = np.interp(np.arange(len(quads)), ok, vals)
    return flat.reshape(len(quads), 4, 2)


# ---------- 2-4. lock, crop, de-spill, loop ----------------------------------

CROP_SLACK = 70     # px a crop corner may sit outside a shaken frame: the edge pixels are stretched
                    # into that gap, and at the frame edges our room is dark, so it doesn't show


def _inside(poly: np.ndarray, pts: np.ndarray, slack: float = CROP_SLACK) -> bool:
    import cv2
    p = poly.astype(np.float32).reshape(-1, 1, 2)
    return all(cv2.pointPolygonTest(p, (float(x), float(y)), True) >= -slack for x, y in pts)


def _crop_rect(homs: list[np.ndarray], ref: np.ndarray) -> tuple[float, float, float, float]:
    """Largest 9:16 window, centred on the screen horizontally, that every locked frame covers."""
    import cv2
    border = np.array([[0, 0], [WORK_W, 0], [WORK_W, WORK_H], [0, WORK_H]], np.float32).reshape(-1, 1, 2)
    polys = [cv2.perspectiveTransform(border, Hm).reshape(-1, 2) for Hm in homs[::3]]
    cx = float(ref[:, 0].mean())
    cy = WORK_H / 2
    lo, hi = 0.5, 1.0
    for _ in range(30):
        s = (lo + hi) / 2
        w, h = WORK_W * s, WORK_H * s
        x0 = min(max(cx - w / 2, 0), WORK_W - w)
        corners = np.array([[x0, cy - h / 2], [x0 + w, cy - h / 2], [x0 + w, cy + h / 2], [x0, cy + h / 2]])
        if all(_inside(p, corners) for p in polys):
            lo = s
        else:
            hi = s
    s = lo * 0.995
    w, h = WORK_W * s, WORK_H * s
    x0 = min(max(cx - w / 2, 0), WORK_W - w)
    return x0, cy - h / 2, w, h


def prepare_footage(src: Path | str, name: str | None = None, min_seconds: float = 6.0) -> Path:
    """Turns a phone clip of the green-screen monitor into a locked, 9:16, de-spilled loop.
    Returns the folder with bg.mp4 + meta.json."""
    import cv2
    src = Path(src)
    name = name or re.sub(r"[^a-z0-9]+", "_", src.stem.lower()).strip("_")
    out_dir = footage_dir() / name
    out_dir.mkdir(parents=True, exist_ok=True)

    quads = [find_screen(f) for f in _frames(src, WORK_W, WORK_H)]
    first, last = usable_span(quads, min_seconds)
    track = _smooth(_fill_gaps(quads[first:last]))
    ref = np.median(track, axis=0)                       # where the screen sits in the locked shot
    homs = [cv2.getPerspectiveTransform(q.astype(np.float32), ref.astype(np.float32)) for q in track]
    x0, y0, cw, ch = _crop_rect(homs, ref)
    k = W / cw
    S = np.array([[k, 0, -x0 * k], [0, k, -y0 * k], [0, 0, 1]])          # crop window → output size
    A = np.diag([WORK_W / HI_W, WORK_H / HI_H, 1.0])                     # hi-res pixels → work pixels
    screen = cv2.perspectiveTransform(ref.reshape(-1, 1, 2), S).reshape(-1, 2)

    screen_px = np.round(grown(screen, GROW + 3 * K)).astype(np.int32)   # panel + its thin edge fringe
    near_screen = np.zeros((H, W), np.uint8)             # the screen + a band round its edge
    cv2.fillConvexPoly(near_screen, np.round(screen).astype(np.int32), 255)
    near_screen = cv2.dilate(near_screen, np.ones((25 * K, 25 * K), np.uint8)) > 0

    S2 = np.diag([SS, SS, 1.0]) @ S                      # crop window → the 2× warp canvas

    raw = out_dir / "locked.mp4"
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "14",
                            "-pix_fmt", "yuv420p", str(raw)], stdin=subprocess.PIPE)
    n = 0
    for i, frame in enumerate(_frames(src, HI_W, HI_H)):
        if i < first:
            continue
        if i >= last:
            break
        M = S2 @ homs[i - first] @ A
        big = cv2.warpPerspective(frame, M, (W * SS, H * SS), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        out = cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA)
        # de-spill: the dim green light the screen throws on the room and the green fringe round
        # the screen's edge go neutral; bright lights (the RGB lamp) keep their colours
        b, g, r = (out[..., j].astype(np.int16) for j in range(3))
        spill = (np.maximum(np.maximum(r, g), b) < SPILL_MAX) | near_screen
        out[..., 1] = np.where(spill, np.minimum(g, np.maximum(r, b) + 4), g).astype(np.uint8)
        cv2.fillConvexPoly(out, screen_px, (6, 6, 8))   # the panel itself: off/black (shows in the
                                                        # rounded corners, like a real screen's edge)
        enc.stdin.write(out.tobytes())
        n += 1
    enc.stdin.close()
    if enc.wait() != 0:
        raise RuntimeError("encoding the locked footage failed")

    dur = n / FPS
    loop = out_dir / "bg.mp4"                            # the last second crossfades into the first
    vf = (f"[0:v]split=2[a][b];[a]trim={LOOP_FADE}:{dur:.3f},setpts=PTS-STARTPTS[body];"
          f"[b]trim=0:{LOOP_FADE},setpts=PTS-STARTPTS[head];"
          f"[body][head]xfade=transition=fade:duration={LOOP_FADE}:offset={dur - 2 * LOOP_FADE:.3f},format=yuv420p[v]")
    res = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-filter_complex", vf, "-map", "[v]",
                          "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-movflags", "+faststart",
                          str(loop)], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip()[-400:])
    raw.unlink(missing_ok=True)
    (out_dir / "screen_mask.png").unlink(missing_ok=True)
    meta = {"version": FOOTAGE_VERSION, "size": [W, H], "source": src.name, "frames": n,
            "loop_seconds": round(dur - LOOP_FADE, 3),
            "used_seconds": [round(first / FPS, 2), round(last / FPS, 2)],
            "screen": [[round(float(x), 2), round(float(y), 2)] for x, y in screen],
            "crop_zoom": round(WORK_W / cw, 4)}
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2))
    log.info("desk footage %s: %d frames, screen %s", name, n, meta["screen"])
    return out_dir


def footages() -> list[Path]:
    """Prepared rooms (folders with bg.mp4 + meta.json), sorted by name."""
    d = footage_dir()
    if not d.exists():
        return []
    return sorted(p for p in d.iterdir() if (p / "bg.mp4").exists() and (p / "meta.json").exists()
                  and json.loads((p / "meta.json").read_text()).get("version") == FOOTAGE_VERSION)


def pick_footage(case_no: int, name: str | None = None) -> Path:
    rooms = footages()
    if not rooms:
        raise RuntimeError("no desk footage yet (or only an old version): run  "
                           "python -m gtc desk-footage <phone video>")
    if name:
        for r in rooms:
            if r.name == name:
                return r
    return rooms[case_no % len(rooms)]                   # rooms take turns so the feed varies


# ---------- render pieces ----------------------------------------------------

def _bbox(screen: np.ndarray, pad: int = int(GROW) + 4) -> tuple[int, int, int, int]:
    x0, y0 = (np.floor(screen.min(0)).astype(int) - pad).tolist()
    x1, y1 = (np.ceil(screen.max(0)).astype(int) + pad).tolist()
    x0, y0 = max(0, x0 - x0 % 2), max(0, y0 - y0 % 2)
    x1, y1 = min(W, x1), min(H, y1)
    return x0, y0, (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2


def grown(screen: np.ndarray, by: float = GROW) -> np.ndarray:
    """The screen's corners pushed out by `by` px, so the gameplay reaches the bezel."""
    centre = screen.mean(0)
    return centre + (screen - centre) * (1 + by / np.linalg.norm(screen - centre, axis=1, keepdims=True))


def screen_mask(room: Path, screen: np.ndarray) -> Path:
    """The screen's shape inside its box: a rounded rectangle (small corners, like a real panel)
    seen in the screen's perspective, a few px bigger so it reaches the bezel, anti-aliased."""
    import cv2
    out = room / "screen_mask.png"
    if out.exists():
        return out
    x0, y0, w, h = _bbox(screen)
    g = grown(screen)
    sw = (np.linalg.norm(g[1] - g[0]) + np.linalg.norm(g[2] - g[3])) / 2
    sh = (np.linalg.norm(g[3] - g[0]) + np.linalg.norm(g[2] - g[1])) / 2
    ss = 3                                               # warp at 3× size, then shrink: smooth edges
    cw, ch = int(sw * ss), int(sh * ss)
    flat = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(flat).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=int(CORNER * cw), fill=255)
    src = np.array([[0, 0], [cw, 0], [cw, ch], [0, ch]], np.float32)
    dst = ((g - [x0, y0]) * ss).astype(np.float32)
    big = cv2.warpPerspective(np.array(flat), cv2.getPerspectiveTransform(src, dst), (w * ss, h * ss),
                              flags=cv2.INTER_LINEAR)
    Image.fromarray(cv2.resize(big, (w, h), interpolation=cv2.INTER_AREA)).save(out)
    return out


def _title(img: Image.Image, heading: str, top: int, bottom: int) -> None:
    """Big white caps with a pink neon glow, centred in the dark space above the monitor."""
    c = settings()["brand"]["colors"]
    d = ImageDraw.Draw(img)
    text = heading.upper().strip().replace("GTA 6", "GTA\x006").replace("GTA VI", "GTA\x00VI")
    text = re.sub(r" (?=[^\w\s]+$)", "\x00", text)       # a closing emoji stays with the last word
    max_w = W - 2 * 70 * K
    for size in range(112 * K, 56 * K, -6 * K):          # "GTA 6" never splits over two lines
        font = _font("heading", size)
        lines = [ln.replace("\x00", " ") for ln in _wrap(d, text, font, max_w)]
        if len(lines) <= 3 and all(measure(d, ln, font) <= max_w for ln in lines) \
                and int(font.size * 1.06) * len(lines) <= bottom - top:
            break
    lines = lines[:3]
    line_h = int(font.size * 1.06)
    y = top + max(0, (bottom - top - line_h * len(lines)) // 2)
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    yy = y
    for ln in lines:
        lw = measure(d, ln, font)
        draw_rich(glow, ((W - lw) / 2, yy), ln, font, _hex(c["pink"]), stroke=6 * K, stroke_fill=_hex(c["pink"]))
        yy += line_h
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(16 * K)))
    for ln in lines:
        lw = measure(d, ln, font)
        draw_rich(img, ((W - lw) / 2, y), ln, font, (255, 255, 255, 255), stroke=5 * K,
                  stroke_fill=(10, 6, 22, 255))
        y += line_h


def scene(heading: str, work: Path, case_no: int = 0, room_name: str | None = None) -> dict:
    """Everything the renderer needs for one clip: the room loop, the screen corners, the title layer."""
    room = pick_footage(case_no, room_name)
    meta = json.loads((room / "meta.json").read_text())
    screen = np.array(meta["screen"], np.float64)
    top_of_screen = int(screen[:, 1].min())
    front = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _title(front, heading, (SAFE_TOP + 40) * K, top_of_screen - 50 * K)
    out = work / "overlay.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    front.save(out)
    return {"room": room, "bg": room / "bg.mp4", "screen": screen, "mask": screen_mask(room, screen),
            "front": out, "header_bottom": top_of_screen, "watermark_y": H,
            "caption_y": int(screen[:, 1].max()) - 90 * K, "size": (W, H), "k": K}


def layout_filter(desk: dict, fps: int, bg_idx: int, mask_idx: int, grade: str | None) -> str:
    """[base] (1080×1920) from [0:v] (gameplay), [bg_idx] (room loop) and [mask_idx] (screen mask):
    room → a faint glow of the gameplay on the room → the gameplay, clear and sharp, warped onto
    the screen with rounded corners."""
    screen = desk["screen"]
    x0, y0, w, h = _bbox(screen)
    # the picture fills the grown quad (the same shape as the mask): no stretched edge pixels show
    (tlx, tly), (trx, try_), (brx, bry), (blx, bly) = grown(screen) - np.array([x0, y0])
    persp = (f"perspective=x0={tlx:.2f}:y0={tly:.2f}:x1={trx:.2f}:y1={try_:.2f}:"
             f"x2={blx:.2f}:y2={bly:.2f}:x3={brx:.2f}:y3={bry:.2f}:sense=destination:interpolation=cubic")
    cx, cy = screen.mean(0)
    gw, gh = int(w * 1.08) // 2 * 2, int(h * 1.15) // 2 * 2
    pad = 110 * K
    fit = (f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}"
           + (f",{grade}" if grade else ""))
    q = 8                                                # the glow is built tiny (it's a blur anyway)
    return (f"[{bg_idx}:v]fps={fps},scale={W}:{H},format=rgba[room];"
            f"[0:v]fps={fps},split=2[gsrc][gl];"
            f"[gsrc]{fit},format=rgba,{persp}[gw];"
            f"[{mask_idx}:v]format=gray,scale={w}:{h}[gm];"
            f"[gw][gm]alphamerge[game];"
            # the screen lights the room a little: a small, very blurred copy scaled up, soft edges
            f"[gl]scale={gw // q}:{gh // q},format=rgba,"
            f"pad={(gw + 2 * pad) // q}:{(gh + 2 * pad) // q}:{pad // q}:{pad // q}:color=black@0,"
            f"boxblur=7:3:7:3:7:3,scale={gw + 2 * pad}:{gh + 2 * pad},colorchannelmixer=aa={GLOW}[glow];"
            f"[room][glow]overlay={int(cx - gw / 2 - pad)}:{int(cy - gh / 2 - pad)}:shortest=1[r1];"
            f"[r1][game]overlay={x0}:{y0}:shortest=1,format=yuv420p[base]")


def build(heading: str, work: Path, case_no: int, layout: dict) -> dict:
    """Everything render_branded needs for this layout (the shared contract of the new layouts)."""
    sc = scene(heading, work, case_no, layout.get("room"))
    inputs = ["-stream_loop", "-1", "-i", str(sc["bg"]), "-loop", "1", "-i", str(sc["mask"])]

    def filter_(info: dict, fps: int, first_input: int, grade: str | None, **_clip) -> str:
        return layout_filter(sc, fps, first_input, first_input + 1, grade)

    return {**sc, "inputs": inputs, "filter": filter_, "audio_gain": 1.0}
