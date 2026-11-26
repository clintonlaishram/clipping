"""Speech-to-text with Whisper running on the Mac's GPU (Apple MLX)."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

from .config import settings


def cut_audio(src: Path | str, start: float, end: float, out: Path) -> Path:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-t", f"{end - start:.2f}",
         "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(out)],
        check=True, capture_output=True,
    )
    return out


def transcribe(path: Path | str, start: float = 0.0, end: float | None = None,
               language: str | None = None) -> dict:
    """Returns {"language", "words": [{"w", "s", "e"}], "text"} with times
    relative to `start` (i.e. to the window), not the file."""
    import mlx_whisper  # heavy import — only when needed

    model = settings()["moments"]["whisper_model"]
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(path)
        if start or end is not None:
            src = cut_audio(path, start, end if end is not None else start + 600, Path(tmp) / "w.wav")
        r = mlx_whisper.transcribe(str(src), path_or_hf_repo=model, word_timestamps=True,
                                   language=language, condition_on_previous_text=False)
    words = [{"w": w["word"].strip(), "s": round(float(w["start"]), 2), "e": round(float(w["end"]), 2)}
             for seg in r.get("segments", []) for w in seg.get("words", []) if w["word"].strip()]
    return {"language": r.get("language"), "words": words,
            "text": " ".join(w["w"] for w in words)}


def timed_lines(words: list[dict], max_gap: float = 0.8, max_len: int = 14) -> list[str]:
    """'[12.4] text …' lines, so Claude can pick exact cut points."""
    lines, cur, t0 = [], [], None
    for i, w in enumerate(words):
        if cur and (w["s"] - words[i - 1]["e"] > max_gap or len(cur) >= max_len):
            lines.append(f"[{t0:.1f}] {' '.join(cur)}")
            cur, t0 = [], None
        if t0 is None:
            t0 = w["s"]
        cur.append(w["w"])
    if cur:
        lines.append(f"[{t0:.1f}] {' '.join(cur)}")
    return lines
