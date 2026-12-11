# Layout 1: Desk / monitor setup

**Status:** ✅ final · **Code:** `gtc/desk.py` · **layout type:** `desk`
**Preview video(s)** (in this folder): `desk_room_a.mp4`, `desk_room_b.mp4` (Munoa walk / Vice Beach drive in each room).

## What it looks like
- The gameplay plays **on a real monitor in a gaming room**: the user's own phone clips (room_a = IMG_4854, room_b = IMG_4855), green screen locked and stabilised.
- The gameplay is warped into the screen with rounded corners and a faint glow, kept sharp (the rooms are processed from the 4K phone frames).
- A title on the screen area.

## Sound
Music added on upload (or our narrator for guides).

## Use it for
All landscape gameplay with no streamer: walkthroughs, free roam, walks, NPC videos, weather, guides.

## Platforms
Instagram · YouTube · Facebook

## How to render
```python
render_branded(src, out, heading="…", case_no=n, start=a, end=b,
               layout={"type": "desk", "room": "room_a"})      # or "room_b"
```
Add a new room: `python -m gtc desk-footage <phone video> --name room_c` (green-screen clip of a monitor).

## Reference
devil_game02 "$70000 Secret Location" (DgrY51MvqTc) and oledgamer "GTA 6 really topped RDR 2??" (DgrnZFRM7_q).

## Decisions
- User feedback applied: not "pasted" looking, glow reduced, image kept clear (no faded film look), little rounded corners.
- Final 9 Dec.

## Rules for every layout (user, 9 Dec)
- 1080p output, 30–40 s, loops seamlessly (the last 0.5 s dissolve into the start). No end card, no Follow pop-up.
- Footage: non-streamer gameplay, or streams with the face cropped out (never blurred). SDR sources only (HDR looks washed out; the renderer refuses it).
- Our own badge only, never the GTA VI logo.
