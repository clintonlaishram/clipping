# GrandTheftClipper — Setup (Phase 0)

Do these once. Steps 1–3 get the Telegram review bot running today; steps 4–7
are needed for later phases, so you can do them over the next few days.

## 1. Create your `.env`
```bash
cd ~/Documents/GrandTheftClipper && cp .env.example .env
```
Open `.env` in any text editor. You'll paste values into it in the steps below.
**Never share this file.**

## 2. Telegram bot (5 min)
1. In Telegram, open **@BotFather** → send `/newbot`.
2. Name: `GrandTheftClipper Review` · Username: something like `gtc_review_bot`.
3. BotFather replies with a **token** → paste it into `.env` as `TELEGRAM_BOT_TOKEN=`.
4. In BotFather: `/setprivacy` → choose your bot → **Disable** (so it sees `/commands` in the group).
5. Create a **new Telegram group** (e.g. "GTC Review") and add your bot to it.

## 3. Start the bot and connect the group
```bash
cd ~/Documents/GrandTheftClipper && .venv/bin/python -m gtc bot
```
1. In the group, send `/whoami`. The bot replies with **your user id** and **the chat id**.
2. Put them in `.env`:
   ```
   TELEGRAM_REVIEW_CHAT_ID=-100xxxxxxxxxx
   TELEGRAM_ALLOWED_USER_IDS=123456789
   ```
3. Stop the bot (Ctrl+C) and start it again.
4. In a **second terminal**, queue a test clip:
   ```bash
   cd ~/Documents/GrandTheftClipper && .venv/bin/python -m gtc demo
   ```
   Within ~20 s the group gets a branded test video with ✅ / ❌ / ✏️ buttons.
   Try the buttons and commands (`/help` lists them all).
5. When it works, make it start automatically with your Mac. Because the
   project is in Documents (protected by macOS), first give the Python binary
   **Full Disk Access** (System Settings → Privacy & Security → Full Disk
   Access → + → ⌘⇧G → paste the path printed by
   `realpath ~/Documents/GrandTheftClipper/.venv/bin/python`). Then:
   ```bash
   cd ~/Documents/GrandTheftClipper && zsh scripts/install_autostart.sh
   ```
   Logs: `~/Library/Logs/GrandTheftClipper/bot.log`. If Python is ever
   updated, re-add the new binary to Full Disk Access and re-run the script.

## 4. Social accounts (you do these; check @grandtheftclipper is free everywhere)
- **YouTube:** create a channel named GrandTheftClipper (handle `@grandtheftclipper`).
- **Facebook Page:** facebook.com/pages/create → name **GrandTheftClipper**,
  category *Video Creator* or *Gaming Video Creator*. (Must be a Page, not a
  profile; Meta's API can only post Reels to Pages.)
- **Instagram:** create `@grandtheftclipper` → Settings → *Account type* →
  switch to **Professional → Creator** → link it to the Facebook Page above
  (Accounts Center).

## 5. Google Cloud — YouTube API (Phase 6)
1. console.cloud.google.com → new project "GrandTheftClipper".
2. *APIs & Services → Library* → enable **YouTube Data API v3**.
3. *OAuth consent screen* → External → add yourself as a test user.
4. *Credentials* → *Create OAuth client ID* → **Desktop app** → download the
   JSON → save it as `config/youtube_client_secret.json`.
5. Uploads stay **private** until Google approves the app (free audit form,
   a few weeks). I'll help you fill it in during Phase 6.

## 6. Meta developer app — Instagram + Facebook (Phase 6)
1. developers.facebook.com → *My Apps* → **Create app** → type *Business*.
2. Add products: **Instagram Graph API** and **Facebook Login for Business**.
3. We'll generate the long-lived Page token together in Phase 6 (you'll click
   Allow yourself; I won't handle your password).

## 7. Claude (Phase 3 — moment finder)
By default the moment finder uses **your Claude plan** through Claude Code (no API key):
```bash
curl -fsSL https://claude.ai/install.sh | bash
env -i HOME=$HOME USER=$USER PATH=/usr/bin:/bin $HOME/.local/bin/claude auth login
```
(The `env -i` part makes sure the login is saved where the background bot looks,
not inside another Claude app's settings.) To use an API key instead, set
`backend: "api"` in `config/settings.yaml` and fill `ANTHROPIC_API_KEY` in `.env`.

## 8. Other keys
- **Twitch app** (Phase 2): dev.twitch.tv/console → Register app → client id + secret.
- **Clipping campaigns:** sign up on Content Rewards / Clipster to get paid
  per view for approved streamers.

---

## Daily use (once running)
| You want to… | Do this |
|---|---|
| Review clips | Open the Telegram group, tap ✅ / ❌ / ✏️ |
| Add your own video | `.venv/bin/python -m gtc add ~/Movies/clip.mp4 --heading "Speed LOST IT" --streamer IShowSpeed --spice 5` |
| Check brand look without Telegram | `.venv/bin/python -m gtc sample` → `data/renders/sample.mp4` |
| See the queue | `/queue` in Telegram or `.venv/bin/python -m gtc queue` |
| Stop everything | `/pause` in Telegram |
| Run tests | `.venv/bin/python -m pytest -q` |
