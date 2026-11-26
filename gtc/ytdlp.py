"""Thin wrapper around the yt-dlp command line (run as `python -m yt_dlp`)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys


class YtdlpError(RuntimeError):
    pass


def _is_youtube(url: str) -> bool:
    return "youtube.com" in url or "youtu.be" in url


def cookies_browser() -> str:
    """e.g. "chrome:Profile 3" — YouTube asks downloaders to "confirm you're not a bot";
    a signed-in browser's cookies get past that. Empty = no cookies."""
    from .config import settings
    return (settings().get("sources", {}).get("youtube_cookies") or "").strip()


def _base(url: str, cookies: bool = True) -> list[str]:
    cmd = [sys.executable, "-m", "yt_dlp", "--no-warnings", "--ignore-config"]
    if _is_youtube(url):
        node = shutil.which("node") or "/usr/local/bin/node"
        cmd += ["--js-runtimes", f"node:{node}"]
        if cookies and cookies_browser():
            cmd += ["--cookies-from-browser", cookies_browser()]
    return cmd


def _exec(cmd: list[str], url: str, timeout: int) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise YtdlpError(f"timeout after {timeout}s: {url}")


def _last_error(res: subprocess.CompletedProcess) -> str:
    lines = [l for l in res.stderr.strip().splitlines() if l.startswith("ERROR")] \
        or res.stderr.strip().splitlines() or ["unknown error"]
    return lines[-1][:300]


def run(url: str, *args: str, timeout: int = 180) -> str:
    res = _exec(_base(url) + list(args) + [url], url, timeout)
    if res.returncode != 0 and _is_youtube(url) and cookies_browser():
        err = _last_error(res)
        # Couldn't read the browser's cookies (Keychain denied, profile gone…):
        # try once without them rather than failing outright.
        if "cookie" in err.lower() and "sign in" not in err.lower():
            res = _exec(_base(url, cookies=False) + list(args) + [url], url, timeout)
    if res.returncode != 0:
        raise YtdlpError(_last_error(res))
    return res.stdout


def flat_list(url: str, limit: int) -> list[dict]:
    """Lists a channel tab / playlist without visiting every video."""
    out = run(url, "--flat-playlist", "--playlist-end", str(limit), "-J")
    return json.loads(out).get("entries") or []


def info(url: str, timeout: int = 120) -> dict:
    return json.loads(run(url, "-J", "--no-playlist", timeout=timeout))
