"""Cheap "something happened here" signals over a whole stream:

- audio: loudness per second (screams, laughs, hype) vs. the stream's own baseline
- chat:  message rate per second from YouTube chat replay (chat explosions)

Combined into a hype curve; the top peaks become candidate windows that get
transcribed and judged by Claude (much cheaper than transcribing 8 hours).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np

SR = 8000  # analysis sample rate — plenty for loudness


def loudness_per_second(path: Path | str) -> np.ndarray:
    """Loudness (dBFS) for each second of an audio/video file."""
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(SR),
         "-f", "s16le", "-"],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode()[-300:])
    pcm = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    n = len(pcm) // SR
    if n == 0:
        return np.zeros(0)
    rms = np.sqrt(np.mean(pcm[: n * SR].reshape(n, SR) ** 2, axis=1) + 1e-10)
    return 20 * np.log10(rms + 1e-6)


def chat_rate_per_second(chat_json: Path | str, length: int, offset: float = 0.0) -> np.ndarray:
    """Messages per second from a yt-dlp YouTube live_chat.json (one JSON per line)."""
    counts = np.zeros(max(length, 0))
    with open(chat_json, encoding="utf-8") as f:
        for line in f:
            try:
                ms = json.loads(line)["replayChatItemAction"]["videoOffsetTimeMsec"]
            except (KeyError, ValueError, TypeError):
                continue
            t = int(int(ms) / 1000 - offset)
            if 0 <= t < length:
                counts[t] += 1
    return counts


def _smooth(x: np.ndarray, win: int) -> np.ndarray:
    if len(x) == 0 or win <= 1:
        return x
    k = np.ones(win) / win
    # pad with edge values so the start/end of a stream don't look like spikes
    padded = np.pad(x, (win // 2, win - 1 - win // 2), mode="edge")
    return np.convolve(padded, k, mode="valid")


def _baseline_z(x: np.ndarray, block: int = 120) -> np.ndarray:
    """How unusual each second is compared with the surrounding few minutes."""
    if len(x) == 0:
        return x
    n_blocks = max(1, int(np.ceil(len(x) / block)))
    med = np.empty(n_blocks)
    mad = np.empty(n_blocks)
    for i in range(n_blocks):
        b = x[i * block:(i + 1) * block]
        med[i] = np.median(b)
        mad[i] = np.median(np.abs(b - med[i])) + 1e-6
    centers = (np.arange(n_blocks) + 0.5) * block
    t = np.arange(len(x))
    m = np.interp(t, centers, med)
    s = np.interp(t, centers, mad) * 1.4826
    return (x - m) / np.maximum(s, 1e-3)


def hype_curve(loud_db: np.ndarray, chat: np.ndarray | None = None) -> np.ndarray:
    z = _baseline_z(_smooth(loud_db, 3))
    z = np.clip(z, -3, 8)
    if chat is not None and len(chat) == len(z) and chat.sum() > 20:
        cz = np.clip(_baseline_z(_smooth(chat, 10)), -3, 10)
        # chat reacts a few seconds after the moment — shift it back
        cz = np.concatenate([cz[5:], np.zeros(5)])
        z = 0.6 * z + 0.8 * cz
    return _smooth(z, 5)


def chat_peaks(chat: np.ndarray | None, n: int = 4, min_z: float = 4.0,
               min_gap: int = 90) -> list[int]:
    """Seconds where chat explodes (unshifted). Chat reacts 5–20 s after the thing that
    caused it, so callers look BEFORE each peak for the moment itself."""
    if chat is None or len(chat) < 30 or chat.sum() <= 20:
        return []
    z = _baseline_z(_smooth(chat, 5))
    out: list[int] = []
    for t in np.argsort(z)[::-1]:
        if len(out) >= n or z[t] < min_z:
            break
        if all(abs(int(t) - c) >= min_gap for c in out):
            out.append(int(t))
    return sorted(out)


def pick_windows(curve: np.ndarray, n: int, before: int = 40, after: int = 25,
                 min_gap: int = 90, min_score: float = 3.0, min_count: int = 0,
                 floor: float = 1.0) -> list[tuple[int, int, float]]:
    """Top-n peaks, at least min_gap seconds apart → (start, end, score).
    Peaks below min_score are only used to reach min_count (calm streams /
    edited videos still get a fair pool of candidates; Claude's hook score
    decides what's actually good), and never below `floor`."""
    order = np.argsort(curve)[::-1]
    chosen: list[int] = []
    for t in order:
        if len(chosen) >= n or curve[t] < floor or (curve[t] < min_score and len(chosen) >= min_count):
            break
        if all(abs(int(t) - c) >= min_gap for c in chosen):
            chosen.append(int(t))
    return [(max(0, c - before), min(len(curve), c + after), round(float(curve[c]), 2))
            for c in sorted(chosen)]
