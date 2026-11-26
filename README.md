# GrandTheftClipper

Automated GTA VI streamer-clip pipeline: find moments → edit 9:16 clips →
3 safety checks → Telegram review → post to YouTube Shorts, Instagram and Facebook.

- **Plan:** [PLAN.md](PLAN.md) (research, unique formats, all phases)
- **Setup:** [SETUP.md](SETUP.md)

## Status
| Phase | State |
|---|---|
| 0 Foundations: project, config, database, brand kit | ✅ built (accounts/keys: your part, see SETUP.md) |
| 1 Telegram review bot | ✅ built and tested (needs your bot token) |
| 2 Source finder: watchlist, YouTube/Twitch scan, GTA chapters, segment downloader | ✅ built and running |
| 3 Moment finder: hype scan, Whisper, Claude ranking (your Claude plan) | ✅ built and running |
| 4 Editing engine (animated captions, layouts, translation) | ⏳ next |
| 5–9 | planned |

## Layout
```
gtc/
  config.py   settings.yaml + .env loader
  db.py       SQLite: clips, posts, settings, bleep words, event log
  brand.py    brand overlays (heading, Case #, Wanted Level stars, watermark, end card)
  render.py   ffmpeg: 9:16 layout, overlays, bleeps, loudness, export
  review.py   review commands (approve/reject/title/bleep/schedule…)
  bot.py      Telegram bot: renders, sends clips for review, handles buttons, scans every 20 min
  sources.py  source finder: watches streamers, finds GTA VI streams/clips, ranks them
  download.py downloads only the needed part of a stream (+ YouTube chat replay)
  ytdlp.py    yt-dlp wrapper
  signals.py  hype curve from audio loudness + YouTube chat rate
  transcribe.py  Whisper speech-to-text on the Mac GPU (word timestamps)
  ranker.py   Claude picks moments, writes heading/caption/spice (subscription or API)
  moments.py  source → candidates → Claude → clips queued for review
config/watchlist.yaml  streamers to watch + permission (campaign/allowed/unknown/blocked)
config/settings.yaml   brand colours/fonts, posting slots, bleep style
data/                  database, downloads, renders (not in git)
scripts/install_autostart.sh   start the bot automatically on login
tests/                 pytest suite
```

Note: Homebrew's ffmpeg has no text filters (drawtext/libass), so all text is
drawn with Pillow as transparent PNGs and laid over with ffmpeg `overlay`.
