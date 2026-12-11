from datetime import date

from PIL import Image

from gtc import stills


def test_gameplay_times_stay_clear_of_our_clips():
    src = {"segments_json": "[[0, 7200]]", "duration": 7200}
    clipped = [(1000, 1030), (4000, 4040)]
    ts = stills.gameplay_times(src, clipped, 4, seed=1)
    assert len(ts) == 4
    for t in ts:
        assert 300 <= t <= 6900
        assert all(t < s - stills.GAP or t > e + stills.GAP for s, e in clipped)


def test_crop_uses_fractions_and_ignores_nonsense():
    img = Image.new("RGB", (1000, 500))
    assert stills.crop(img, [0.25, 0, 1, 1]).size == (750, 500)
    assert stills.crop(img, [0.5, 0.5, 0.55, 0.55]).size == (1000, 500)
    assert stills.crop(img, None).size == (1000, 500)


def test_fashion_days_use_people_screenshots(tmp_path, monkeypatch):
    for f in ("People/Lucia Caminos/L_01.jpg", "People/Jason Duval/J_01.jpg", "Places/Vice City/V_01.jpg"):
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (10, 10)).save(p)
    monkeypatch.setattr(stills, "ROCKSTAR", tmp_path)
    c = stills.rockstar_candidates(date(2026, 12, 5), [], fashion=True)
    assert c and all("/People/" in str(x["path"]) for x in c)
    used = [x["key"] for x in c[:1]]
    assert used[0] not in [x["key"] for x in stills.rockstar_candidates(date(2026, 12, 5), used, True)]


def test_pools_take_turns():
    days = [date(2026, 12, d) for d in range(3, 9)]
    assert {stills.pool_for(d) for d in days} == {"rockstar", "gameplay", "reallife"}


def test_stack_and_label_make_one_picture():
    top = stills.label(Image.new("RGB", (1200, 800), "blue"), "REAL LIFE")
    assert stills.stack(top, top, labels=("REAL LIFE", "GTA 6")).width == 1600
    bot = stills.label(Image.new("RGB", (800, 1200), "red"), "GTA 6")
    im = stills.stack(top, bot)
    assert im.width == 1600 and abs(im.width / im.height - 1.21) < 0.02


def test_real_photos_fall_back_to_wikimedia(monkeypatch):
    from gtc import config
    monkeypatch.setattr(config, "secrets", lambda: config.Secrets())
    assert stills.pixabay_search("Miami", key="") == []
    monkeypatch.setattr(stills, "wikimedia_search", lambda q, n: [{"id": "wm1", "img": "x", "credit": "A, CC BY 4.0"}])
    assert [p["id"] for p in stills.real_photos("Miami")] == ["wm1"]


def test_only_reusable_licences():
    ok = ["CC0", "Public domain", "CC BY 4.0", "CC BY-SA 3.0"]
    bad = ["CC BY-NC 4.0", "CC BY-ND 2.0", "All rights reserved", "Fair use"]
    assert all(stills.FREE_LICENCES.match(x) for x in ok)
    assert not any(stills.FREE_LICENCES.match(x) for x in bad)


def test_reallife_gives_up_without_photos(monkeypatch, tmp_path):
    monkeypatch.setattr(stills, "real_photos", lambda q, n=4: [])
    assert stills.reallife_post(None, date(2026, 12, 5), [], tmp_path, ask=None, out=tmp_path / "o") is False


def test_glamour_candidates_are_women_of_leonida(tmp_path, monkeypatch):
    for f in ("People/Lucia Caminos/L_01.jpg", "People/Real Dimez/R_01.jpg", "People/Jason Duval/J_01.jpg"):
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (10, 10)).save(p)
    monkeypatch.setattr(stills, "ROCKSTAR", tmp_path)
    c = stills.glamour_candidates(date(2026, 12, 4), [])
    assert {x["path"].parent.name for x in c} == {"Lucia Caminos", "Real Dimez"}


def test_couple_memes_use_jason_and_lucia_shots(tmp_path, monkeypatch):
    for f in ("People/Lucia Caminos/L_01.jpg", "People/Jason and Lucia/JL_01.jpg"):
        p = tmp_path / f
        p.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (10, 10)).save(p)
    monkeypatch.setattr(stills, "ROCKSTAR", tmp_path)
    c = stills.glamour_candidates(date(2026, 12, 3), [], people=("Jason and Lucia",))
    assert [x["path"].name for x in c] == ["JL_01.jpg"]
