"""Downloads only the parts of a stream we need (never whole 8-hour VODs)."""

from __future__ import annotations

import glob
from dataclasses import dataclass
from pathlib import Path

from . import DATA, ytdlp
from .config import settings


@dataclass
class Segment:
    path: Path
    offset: float   # stream time (s) at which this file starts — for exact cuts later


def section_args(start: float, end: float, pad: float) -> tuple[list[str], float]:
    a = max(0.0, start - pad)
    return ["--download-sections", f"*{a:.2f}-{end + pad:.2f}"], a


def download_section(url: str, start: float, end: float, name: str,
                     pad: float = 3.0, out_dir: Path | None = None) -> Segment:
    """Downloads [start-pad, end+pad] of a stream. Cut points are not exact
    (no re-encoding here, which is ~10× faster); the renderer cuts precisely."""
    out_dir = out_dir or DATA / "clips"
    out_dir.mkdir(parents=True, exist_ok=True)
    sec, offset = section_args(start, end, pad)
    tpl = str(out_dir / f"{name}.%(ext)s")
    ytdlp.run(url, "-f", settings()["sources"]["youtube_format"], *sec,
              "--merge-output-format", "mp4", "-o", tpl, "--no-playlist",
              "--no-part", "--force-overwrites", "-q", timeout=900)
    return Segment(_found(out_dir, name), offset)


def download_clip(url: str, name: str, out_dir: Path | None = None) -> Segment:
    """Downloads a short clip (e.g. a Twitch clip) in full."""
    out_dir = out_dir or DATA / "clips"
    out_dir.mkdir(parents=True, exist_ok=True)
    ytdlp.run(url, "-f", "best[height<=1080]/best", "-o", str(out_dir / f"{name}.%(ext)s"),
              "--no-part", "--force-overwrites", "-q", timeout=300)
    return Segment(_found(out_dir, name), 0.0)


def download_chat(url: str, name: str, out_dir: Path | None = None) -> Path | None:
    """YouTube live-chat replay (used by Phase 3 to spot chat explosions)."""
    if "youtube.com" not in url:
        return None
    out_dir = out_dir or DATA / "chat"
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        ytdlp.run(url, "--skip-download", "--write-subs", "--sub-langs", "live_chat",
                  "-o", str(out_dir / f"{name}.%(ext)s"), "-q", timeout=900)
    except ytdlp.YtdlpError:
        return None
    hits = glob.glob(str(out_dir / f"{glob.escape(name)}*.live_chat.json"))
    return Path(hits[0]) if hits else None


def _found(out_dir: Path, name: str) -> Path:
    hits = sorted(p for p in out_dir.glob(f"{glob.escape(name)}.*") if p.suffix in (".mp4", ".mkv", ".webm"))
    if not hits:
        raise ytdlp.YtdlpError(f"download produced no file for {name}")
    return hits[0]


def download_audio(url: str, start: float, end: float, name: str,
                   out_dir: Path | None = None) -> Segment:
    """Audio only for a (possibly hours-long) stretch — for the hype scan."""
    out_dir = out_dir or DATA / "audio"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f"{glob.escape(name)}.*"):
        old.unlink()
    ytdlp.run(url, "-f", "bestaudio[abr<=160]/bestaudio/worst", "--download-sections",
              f"*{start:.2f}-{end:.2f}", "-o", str(out_dir / f"{name}.%(ext)s"),
              "--no-playlist", "--no-part", "--force-overwrites", "-q", timeout=3600)
    hits = sorted(out_dir.glob(f"{glob.escape(name)}.*"))
    if not hits:
        raise ytdlp.YtdlpError(f"audio download produced no file for {name}")
    return Segment(hits[0], start)
