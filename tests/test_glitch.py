"""Layout 8 ("glitch"): window on a blurred copy, 2-line title, narrator, and the pixel censor."""

import re
import subprocess

import numpy as np
import pytest
from PIL import Image

from gtc import glitch, guide


def _eval(expr: str, t: float) -> float:
    py = re.sub(r"\bif\(", "_if(", expr).replace("lt(", "_lt(")
    return eval(py, {"_if": lambda c, a, b: a if c else b, "_lt": lambda a, b: a < b, "t": t})


def test_lerp_expression_moves_between_keys_and_holds_at_the_ends():
    e = glitch._lerp_expr([(2.0, 100.0), (4.0, 300.0), (6.0, 300.0)])
    assert _eval(e, 0.0) == pytest.approx(100)
    assert _eval(e, 3.0) == pytest.approx(200)
    assert _eval(e, 5.0) == pytest.approx(300)
    assert _eval(e, 9.0) == pytest.approx(300)


def test_front_has_yellow_then_pink_title_and_badge(tmp_path):
    a = np.array(Image.open(glitch.front_png("Do not try this | with Lucia", tmp_path / "f.png")).convert("RGBA")).astype(int)
    top = a[glitch.SAFE_TOP:glitch.WIN_Y + 40]
    yellow = (top[..., 0] > 220) & (top[..., 1] > 180) & (top[..., 2] < 120) & (top[..., 3] > 200)
    pink = (top[..., 0] > 200) & (top[..., 1] < 150) & (top[..., 3] > 200)
    assert yellow.sum() > 1000 and pink.sum() > 1000
    assert np.argwhere(yellow)[:, 0].mean() < np.argwhere(pink)[:, 0].mean()
    assert a[glitch.BADGE_Y:glitch.BADGE_Y + 80, :, 3].max() > 200           # our badge, not the GTA VI logo
    assert a[glitch.WIN_Y + 200:glitch.WIN_Y + glitch.WIN_H - 200, :, 3].max() == 0


def _render(tmp_path, monkeypatch, censor):
    from gtc.render import render_branded
    voice = tmp_path / "v.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=3", "-ac", "2", str(voice)],
                   check=True)
    monkeypatch.setattr(guide, "narrate", lambda script, work: {
        "voice": voice, "words": [{"w": "Outfit", "s": 0.1, "e": 0.4}, {"w": "two.", "s": 0.45, "e": 0.8}],
        "seconds": 3.0})
    src = tmp_path / "game.mp4"                          # a fine checkerboard: pixelating it leaves flat grey
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=s=1920x1080:r=30:d=8",
                    "-f", "lavfi", "-i", "sine=d=8", "-vf",
                    "geq=lum='if(mod(floor(X/6)+floor(Y/6),2),235,16)':cb=128:cr=128", "-shortest",
                    "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(src)], check=True)
    return render_branded(src, tmp_path / "out.mp4", heading="Do not try this | with Lucia", case_no=1,
                          layout={"type": "glitch", "script": "Outfit two.", "subject_x": 0.5, "censor": censor},
                          work_dir=tmp_path / "work")


def _frame(video, t):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1920, 1080).astype(float)


def test_censor_pixelates_the_box_only_inside_its_span(tmp_path, monkeypatch):
    from gtc.render import probe
    out = _render(tmp_path, monkeypatch, [{"from": 2.0, "to": 5.0, "box": [0.4, 0.3, 0.2, 0.4]}])
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920) and info["has_audio"]
    # source box (+15 % pad) centred at (960, 540) → output window x≈227-852, y≈624-1326
    region = (slice(800, 1100), slice(400, 700))
    during, after = _frame(out, 3.5)[region], _frame(out, 6.5)[region]
    assert after.std() > 60                              # the checkerboard's detail
    assert during.std() < 15                             # gone: big flat blocks
    outside = (slice(500, 600), slice(40, 140))          # window area, left of the box
    assert _frame(out, 3.5)[outside].std() > 60          # the rest of the picture is untouched


def test_full_frame_censor_and_check_sheet(tmp_path, monkeypatch):
    out = _render(tmp_path, monkeypatch, [{"from": 0, "to": 8, "full": True}])
    win = _frame(out, 3.0)[glitch.WIN_Y + 50:glitch.WIN_Y + 400, 100:980]
    assert win.std() < 15
    sheet = glitch.check_sheet(out, tmp_path / "sheet.jpg", every=1.0, cols=4)
    im = Image.open(sheet)
    assert im.width == 4 * 216 and im.height > 2 * 300                       # 8 frames → 2 rows


def _peak_hz(video, a, b):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(video), "-vn",
                          "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(float)
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    return np.fft.rfftfreq(len(x), 1 / 16000)[spec.argmax()]


def _band_level(video, a, b, hz):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", str(video), "-vn",
                          "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16).astype(float)
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    f = np.fft.rfftfreq(len(x), 1 / 16000)
    return 20 * np.log10(spec[(f > hz - 30) & (f < hz + 30)].max() + 1e-9)


def test_music_replaces_the_source_sound(tmp_path, monkeypatch):
    """layout["music"]: a song instead of the source audio, so no creator voice leaks in after the
    narrator stops (user, 10 Dec). The source here is a 440 Hz tone, the "song" 1500 Hz."""
    from gtc import render
    song = tmp_path / "song.m4a"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=1500:d=20", "-ac", "2", str(song)],
                   check=True)
    real = render.render_branded

    def with_music(src, out, **kw):
        kw["layout"] = {**kw["layout"], "music": str(song), "music_start": 5, "music_gain": 0.5}
        return real(src, out, **kw)
    monkeypatch.setattr(render, "render_branded", with_music)
    out = _render(tmp_path, monkeypatch, [])
    assert abs(_peak_hz(out, 4.5, 6.5) - 1500) < 20      # after the narrator: the song, not the game's 440 Hz
    # the song stays low under the whole narration (0.3-3.3 s) and comes up only after it
    assert _band_level(out, 1.0, 2.5, 1500) < _band_level(out, 5.0, 6.5, 1500) - 6


def test_missing_music_file_is_an_error(tmp_path, monkeypatch):
    from gtc import render
    real = render.render_branded
    monkeypatch.setattr(render, "render_branded",
                        lambda src, out, **kw: real(src, out, **{**kw, "layout": {**kw["layout"], "music": "nope.m4a"}}))
    with pytest.raises(render.RenderError):
        _render(tmp_path, monkeypatch, [])
