"""Thin wrapper around the yt-dlp command line (run as `python -m yt_dlp`)."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys


class YtdlpError(RuntimeError):
    pass


def _base(url: str) -> list[str]:
    cmd = [sys.executable, "-m", "yt_dlp", "--no-warnings", "--ignore-config"]
    if "youtube.com" in url or "youtu.be" in url:
        node = shutil.which("node") or "/usr/local/bin/node"
        cmd += ["--js-runtimes", f"node:{node}"]
    return cmd


def run(url: str, *args: str, timeout: int = 180) -> str:
    cmd = _base(url) + list(args) + [url]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise YtdlpError(f"timeout after {timeout}s: {url}")
    if res.returncode != 0:
        err = (res.stderr.strip().splitlines() or ["unknown error"])[-1]
        raise YtdlpError(err[:300])
    return res.stdout


def flat_list(url: str, limit: int) -> list[dict]:
    """Lists a channel tab / playlist without visiting every video."""
    out = run(url, "--flat-playlist", "--playlist-end", str(limit), "-J")
    return json.loads(out).get("entries") or []


def info(url: str, timeout: int = 120) -> dict:
    return json.loads(run(url, "-J", "--no-playlist", timeout=timeout))
