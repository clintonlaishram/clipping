"""download_audio: a lost yt-dlp fragment is retried with fewer pieces."""
import subprocess

import pytest

from gtc import download, ytdlp


def _tone(path):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=d=3",
                    "-c:a", "aac", str(path)], check=True)


def test_lost_fragment_retries_gently(tmp_path, monkeypatch):
    calls = []

    def fake_run(url, *args, timeout=0):
        n = args[args.index("-N") + 1]
        calls.append(n)
        if n == "16":
            (tmp_path / "src9_full.m4a-Frag3").write_bytes(b"x")       # leftover piece
            (tmp_path / "src9_full.m4a").write_bytes(b"cut short")
            raise ytdlp.YtdlpError("ERROR: Unable to download video: [Errno 2] No such file or "
                                   "directory: 'src9_full.m4a-Frag21'")
        _tone(tmp_path / "src9_full.m4a")
        return ""

    monkeypatch.setattr(ytdlp, "run", fake_run)
    seg = download.download_audio("https://youtu.be/x", 0, 2, "src9_0", out_dir=tmp_path)
    assert calls == ["16", "4"]
    assert seg.path.exists() and not list(tmp_path.glob("*Frag*"))


def test_other_errors_fail_fast_and_leave_nothing(tmp_path, monkeypatch):
    def fake_run(url, *args, timeout=0):
        (tmp_path / "src9_full.m4a").write_bytes(b"cut short")
        raise ytdlp.YtdlpError("ERROR: Video unavailable")

    monkeypatch.setattr(ytdlp, "run", fake_run)
    with pytest.raises(ytdlp.YtdlpError):
        download.download_audio("https://youtu.be/x", 0, 2, "src9_0", out_dir=tmp_path)
    assert not list(tmp_path.glob("src9_full*"))
