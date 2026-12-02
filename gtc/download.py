"""Downloads only the parts of a stream we need (never whole 8-hour VODs)."""

from __future__ import annotations

import glob
import logging
from dataclasses import dataclass
from pathlib import Path

from . import DATA, ytdlp
from .config import settings

log = logging.getLogger(__name__)


class DownloadIncomplete(ytdlp.YtdlpError):
    """yt-dlp 'succeeded' but the file has no video or is far too short — typically a stream that
    just ended and YouTube is still processing (post_live): later parts can't be fetched yet."""


def _check_video(path: Path, want: float) -> None:
    import json
    import subprocess
    res = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True)
    try:
        info = json.loads(res.stdout or "{}")
        has_video = any(st.get("codec_type") == "video" for st in info.get("streams", []))
        dur = float(info.get("format", {}).get("duration") or 0)
    except (ValueError, TypeError):
        has_video, dur = False, 0.0
    if not has_video or dur < want * 0.6:
        path.unlink(missing_ok=True)
        raise DownloadIncomplete(f"not ready: got {dur:.1f}s{'' if has_video else ' audio-only'} of "
                                 f"{want:.0f}s (stream still processing on YouTube?)")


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
    path = _found(out_dir, name)
    _check_video(path, end + pad - offset)
    return Segment(path, offset)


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


def _full_audio(out_dir: Path, base: str) -> list[Path]:
    """The finished full-length audio file (not a .part / -FragN leftover)."""
    return sorted(p for p in out_dir.glob(f"{glob.escape(base)}_full.*")
                  if "-Frag" not in p.name and not p.name.endswith((".part", ".ytdl")))


def _clear_partial(out_dir: Path, base: str, everything: bool = False) -> None:
    for p in out_dir.glob(f"{glob.escape(base)}_full.*"):
        if everything or "-Frag" in p.name or p.name.endswith((".part", ".ytdl")):
            p.unlink(missing_ok=True)


def download_audio(url: str, start: float, end: float, name: str,
                   out_dir: Path | None = None) -> Segment:
    """Audio for a (possibly hours-long) stretch — for the hype scan.

    Downloads the WHOLE low-bitrate audio track in parallel pieces (fast:
    ~1 min for 5 h) and cuts the stretch locally. Asking yt-dlp for a section
    instead makes it stream in real time (> 1 h for a long VOD)."""
    import subprocess
    out_dir = out_dir or DATA / "audio"
    out_dir.mkdir(parents=True, exist_ok=True)
    base = name.rsplit("_", 1)[0] if "_" in name else name
    full = _full_audio(out_dir, base)
    if not full:
        # 16 pieces at once is fast, but yt-dlp sometimes loses one of its own fragment
        # files ("No such file … -Frag21"): clear the leftovers and retry gently.
        for n, extra in ((16, ["--no-part"]), (4, [])):
            _clear_partial(out_dir, base, everything=True)   # a failed try may leave a cut-short file
            try:
                ytdlp.run(url, "-f", "ba[abr<=80]/wa/ba/Audio_Only/worst", "-N", str(n),
                          "-o", str(out_dir / f"{base}_full.%(ext)s"), "--no-playlist",
                          *extra, "--force-overwrites", "-q", timeout=3600)
                break
            except ytdlp.YtdlpError as e:
                if n == 4 or not any(k in str(e) for k in ("Frag", "No such file", "fragment")):
                    _clear_partial(out_dir, base, everything=True)
                    raise
                log.info("audio download lost a fragment (%s) — retrying with 4 pieces", e)
        full = _full_audio(out_dir, base)
        if not full:
            raise ytdlp.YtdlpError(f"audio download produced no file for {base}")
    part = out_dir / f"{name}.m4a"
    res = subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-to", f"{end:.2f}",
                          "-i", str(full[0]), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "aac",
                          "-b:a", "48k", str(part)], capture_output=True, text=True)
    if res.returncode != 0:
        raise ytdlp.YtdlpError(f"audio cut failed: {res.stderr[-200:]}")
    return Segment(part, start)
