"""Layout 1 ("desk"): finding the green screen, locking shaky phone footage, 1080p render."""

import json
import subprocess

import cv2
import numpy as np
import pytest

from gtc import desk

QUAD = np.array([[130.0, 700.0], [1000.0, 660.0], [990.0, 1250.0], [120.0, 1200.0]])     # 1080×1920 frame
MARKS = np.array([[300.0, 600.0], [800.0, 560.0], [560.0, 1400.0]], np.float32)   # off the screen, same plane


def _frame(quad, w=1080, h=1920):
    img = np.full((h, w, 3), 8, np.uint8)
    cv2.fillConvexPoly(img, np.round(quad).astype(np.int32), (30, 230, 20))      # BGR green screen
    cv2.ellipse(img, (w // 2, int(quad[:, 1].max()) + 90), (160, 40), 0, 0, 360, (200, 60, 240), -1)  # lamp
    return img


def _white_spots(frame):
    mask = cv2.inRange(frame, (200, 200, 200), (255, 255, 255))
    n, _, stats, cents = cv2.connectedComponentsWithStats(mask)
    spots = [cents[i] for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] > 60]
    return sorted(spots, key=lambda p: (p[1] > 1000, p[0]))


@pytest.fixture(scope="module")
def room(tmp_path_factory):
    """A hand-held phone clip (the screen wobbles ±25 px and tilts), prepared as a desk room."""
    tmp = tmp_path_factory.mktemp("desk")
    src = tmp / "shaky.mp4"
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1080x1920",
                            "-r", "30", "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(src)],
                           stdin=subprocess.PIPE)
    for i in range(90):
        dx, dy = 25 * np.sin(i / 7), 20 * np.cos(i / 5)
        tilt = 12 * np.sin(i / 9)
        q = QUAD + [[dx, dy - tilt], [dx, dy + tilt], [dx, dy + tilt], [dx, dy - tilt]]
        img = _frame(q)
        hom = cv2.getPerspectiveTransform(QUAD.astype(np.float32), q.astype(np.float32))
        for m in cv2.perspectiveTransform(MARKS.reshape(-1, 1, 2), hom).reshape(-1, 2):   # white dots on the
            cv2.circle(img, (int(round(m[0])), int(round(m[1]))), 9, (255, 255, 255), -1)  # screen's plane
        enc.stdin.write(img.tobytes())
    enc.stdin.close()
    assert enc.wait() == 0
    mp = pytest.MonkeyPatch()
    mp.setattr(desk, "footage_dir", lambda: tmp / "desk")
    out = desk.prepare_footage(src, "test_room", min_seconds=2)
    yield out
    mp.undo()


def test_find_screen_corners_are_subpixel_accurate():
    found = desk.find_screen(_frame(QUAD))
    assert found is not None
    assert np.abs(found - QUAD).max() < 1.5


def test_find_screen_none_without_a_screen():
    assert desk.find_screen(np.zeros((1920, 1080, 3), np.uint8)) is None


def test_usable_span_skips_frames_with_the_screen_cut_off(monkeypatch):
    monkeypatch.setattr(desk, "FPS", 10)
    good, cut = QUAD, QUAD + [[0, 0], [100, 0], [100, 0], [0, 0]]   # right edge past the frame
    quads = [cut] * 5 + [good] * 70 + [None] * 3 + [good] * 20
    assert desk.usable_span(quads) == (5, 75)
    with pytest.raises(RuntimeError):
        desk.usable_span([good] * 30 + [cut] * 40)


def test_prepare_locks_shaky_footage(room):
    meta = json.loads((room / "meta.json").read_text())
    assert meta["size"] == [1080, 1920] and meta["version"] == desk.FOOTAGE_VERSION
    w, h = (int(v) for v in subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                            "stream=width,height", "-of", "csv=p=0", str(room / "bg.mp4")],
                                           capture_output=True, text=True).stdout.strip().split(","))
    assert (w, h) == (1080, 1920)
    # the green is gone from the output (de-spilled, the panel blacked out), so follow the white dots
    spots = [_white_spots(f) for f in desk._frames(room / "bg.mp4", 1080, 1920)]
    spots = np.array([s for s in spots if len(s) == len(MARKS)])
    assert len(spots) > 0.8 * 60                        # the loop is the clip minus the 1 s crossfade
    drift = np.abs(spots - np.median(spots, axis=0)).max(axis=(1, 2))
    assert np.median(drift) < 1.5 and drift.max() < 3
    assert meta["crop_zoom"] >= 1.0


def test_scene_and_filter(room, tmp_path, monkeypatch):
    monkeypatch.setattr(desk, "footage_dir", lambda: room.parent)
    sc = desk.scene("This spring in GTA 6 looks REAL 🌴", tmp_path / "work", case_no=3)
    screen = np.array(json.loads((room / "meta.json").read_text())["screen"])
    assert sc["room"] == room and sc["front"].exists() and sc["mask"].exists()
    assert sc["size"] == (1080, 1920) and sc["header_bottom"] == int(screen[:, 1].min())
    m = cv2.imread(str(sc["mask"]), cv2.IMREAD_GRAYSCALE)
    assert m[m.shape[0] // 2, m.shape[1] // 2] == 255           # the screen is filled …
    assert m[0, 0] == 0 and m[-1, -1] == 0                      # … the box corners outside it are not
    f = desk.layout_filter(sc, 30, 6, 7, "eq=saturation=1.2")
    assert "perspective=" in f and "sense=destination" in f and "alphamerge" in f
    assert "[6:v]" in f and "[7:v]" in f and f.endswith("[base]")
    assert "eq=saturation=1.2" in f                     # the grade goes on the gameplay only


def test_render_desk_in_1080p(room, tmp_path, monkeypatch):
    from gtc.render import probe, render_branded
    monkeypatch.setattr(desk, "footage_dir", lambda: room.parent)
    src = tmp_path / "game.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=3",
                    "-f", "lavfi", "-i", "sine=f=440:d=3", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    str(src)], check=True)
    out = render_branded(src, tmp_path / "out.mp4", heading="Test clip in GTA 6 🌴", case_no=1,
                         layout={"type": "desk", "room": "test_room"}, work_dir=tmp_path / "work")
    info = probe(out)
    assert (info["width"], info["height"]) == (1080, 1920)
    assert abs(info["duration"] - 3.0) < 0.2 and info["has_audio"]          # too short to loop


def test_no_footage_is_a_clear_error(tmp_path, monkeypatch):
    monkeypatch.setattr(desk, "footage_dir", lambda: tmp_path / "none")
    with pytest.raises(RuntimeError, match="desk-footage"):
        desk.pick_footage(0)
