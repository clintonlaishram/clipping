"""Picks the 9:16 layout for a clip by finding the streamer's webcam.

- split: a face that stays in the same small spot (a facecam overlay) →
         facecam on top, gameplay below
- crop:  a big face (IRL / full-camera stream) → full-height crop that follows the face
- fit:   no stable face → whole 16:9 frame with blurred background (the classic look)

GTA VI characters look real, so a face only counts when it stays put across
most sampled frames — game faces move around, webcams don't.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np

SAMPLES = 12
CAM_ASPECT = 1.5   # cam panel = 1080 × 720


def sample_frames(path: Path | str, start: float, end: float, n: int = SAMPLES) -> list[np.ndarray]:
    frames = []
    span = max(end - start, 1.0)
    for i in range(n):
        t = start + span * (i + 0.5) / n
        proc = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
             "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
        if proc.returncode == 0 and proc.stdout:
            img = cv2.imdecode(np.frombuffer(proc.stdout, np.uint8), cv2.IMREAD_COLOR)
            if img is not None:
                frames.append(img)
    return frames


def _faces(img: np.ndarray, cascade) -> list[tuple[int, int, int, int]]:
    gray = cv2.equalizeHist(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    h = img.shape[0]
    found = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=6,
                                     minSize=(max(24, h // 30), max(24, h // 30)))
    return [tuple(int(v) for v in f) for f in found]


def stable_face(frames: list[np.ndarray]) -> tuple[int, int, int, int] | None:
    """Median box of the face that appears in the same place in ≥50% of frames."""
    if not frames:
        return None
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    dets = [_faces(f, cascade) for f in frames]
    flat = [d for ds in dets for d in ds]
    best, best_hits = None, 0
    for cand in flat:
        cx, cy, cw = cand[0] + cand[2] / 2, cand[1] + cand[3] / 2, cand[2]
        hits = []
        for ds in dets:
            near = [d for d in ds if abs(d[0] + d[2] / 2 - cx) < cw * 0.6
                    and abs(d[1] + d[3] / 2 - cy) < cw * 0.6 and 0.6 < d[2] / cw < 1.6]
            if near:
                hits.append(near[0])
        if len(hits) > best_hits or (len(hits) == best_hits and best and cand[2] > best[2]):
            best_hits, best = len(hits), tuple(int(np.median([h[i] for h in hits])) for i in range(4))
    if best_hits >= max(3, len(frames) // 2):
        return best
    return None


def decide(path: Path | str, start: float, end: float) -> dict:
    frames = sample_frames(path, start, end)
    if not frames:
        return {"type": "fit"}
    H, W = frames[0].shape[:2]
    face = stable_face(frames)
    if not face:
        return {"type": "fit", "src": [W, H]}
    x, y, w, h = face
    if w >= W * 0.12:                     # big face → camera stream
        return {"type": "crop", "src": [W, H], "face_cx": x + w // 2}
    # facecam overlay: box around the face (3:2, the cam panel's shape), shifted
    # down a little to include shoulders/hands
    cw = min(W, int(w * 3.4))
    ch = min(H, int(cw / CAM_ASPECT))
    cx, cy = x + w // 2, y + int(h * 0.8)
    cam_x = int(np.clip(cx - cw // 2, 0, W - cw))
    cam_y = int(np.clip(cy - ch // 2, 0, H - ch))
    return {"type": "split", "src": [W, H], "cam": [cam_x, cam_y, cw, ch], "face": list(face)}
