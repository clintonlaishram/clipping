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
| 4 Editing engine: layouts (title → gameplay → reaction), word-by-word captions, translation, auto-bleep, zoom punch, emoji headings | ✅ built and running |
| 5 Quality & safety gate: content (Claude vision), quality (ffmpeg + vision), risk score, auto-fix, drops | ✅ built and running |
| 6 Auto-posting: YouTube Shorts, Instagram Reels, Facebook Reels, staggered, retries, copyright monitor | ✅ built (connect accounts: SETUP.md 5–6) |
| 7 Signature formats | ⏳ next |
| 8–9 | planned |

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
  layout.py   finds the webcam → split (gameplay + reaction) / face crop / fit
  captions.py word-by-word captions, translation (Claude), swear detection + censoring
  edit.py     prepares a clip once (layout, captions, bleeps, punch) and renders it
  qa.py       safety gate: content, quality and risk checks → drop / fix / pass
  youtube.py  YouTube login, Shorts upload, status/claim check, delete
  meta.py     Facebook Page + Instagram login, Reels upload (resumable), delete
  publisher.py  posting scheduler, platform texts, retries, monitor, /claim, /delete
config/watchlist.yaml  streamers to watch + permission (campaign/allowed/unknown/blocked)
config/settings.yaml   brand colours/fonts, posting slots, bleep style
config/bleep_words.yaml  swear/slur lists (en, es, pt, hi, de, id) by severity
data/                  database, downloads, renders (not in git)
scripts/install_autostart.sh   start the bot automatically on login
tests/                 pytest suite
```

Note: Homebrew's ffmpeg has no text filters (drawtext/libass), so all text is
drawn with Pillow as transparent PNGs and laid over with ffmpeg `overlay`.
