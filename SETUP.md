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

## 5. YouTube (Phase 6) — about 10 min
1. Go to **console.cloud.google.com** → top bar project picker → **New project** → name `GrandTheftClipper` → Create.
2. **APIs & Services → Library** → search **YouTube Data API v3** → **Enable**.
3. **APIs & Services → OAuth consent screen** (Google Auth Platform):
   - App name `GrandTheftClipper`, your email as support + developer contact.
   - Audience: **External**.
   - **Test users → Add users**: the Google account that owns your YouTube channel.
   - **Audience → Publish app → In production.** In *Testing* mode Google expires the
     login after 7 days and the bot stops uploading. You don't need Google's verification
     for your own use: you just click past the "unverified app" warning once.
4. **Credentials → Create credentials → OAuth client ID** → Application type **Desktop app** → Create →
   **Download JSON**. Save it as `config/youtube_client_secret.json` in this project.
5. Connect:
   ```bash
   cd ~/Documents/GrandTheftClipper && .venv/bin/python -m gtc youtube-login
   ```
   A browser opens → pick your channel's account → "Google hasn't verified this app" → **Continue** → **Allow**.

**Note:** until Google audits the app (free form, a few weeks), uploads arrive **private** — the bot
tells you, and you flip them to Public in YouTube Studio. Apply for the audit at
support.google.com/youtube/contact/yt_api_form once the channel has a few videos.

## 6. Instagram + Facebook (Phase 6) — about 15 min
Before: Instagram must be a **Creator/Professional** account **linked to your Facebook Page** (step 4).
1. **developers.facebook.com** → My Apps → **Create app** → use case **Other** → type **Business** →
   name `GrandTheftClipper`.
2. In the app: **App settings → Basic** → copy **App ID** and **App secret** into `.env`
   (`META_APP_ID=`, `META_APP_SECRET=`).
3. Add products: **Instagram** (API setup with Facebook login) and **Facebook Login for Business**.
4. Open **Tools → Graph API Explorer**:
   - Meta App: `GrandTheftClipper` · User or Page: **Get User Access Token**
   - Add permissions: `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`,
     `business_management`, `instagram_basic`, `instagram_content_publish`, `publish_video`
   - **Generate Access Token** → log in → select your **GrandTheftClipper Page** and Instagram account → allow.
   - Copy the token into `.env` as `META_USER_TOKEN=` (don't paste it anywhere else).
5. Connect:
   ```bash
   cd ~/Documents/GrandTheftClipper && .venv/bin/python -m gtc meta-login
   ```
   It saves a **non-expiring Page token** (in `data/`, never committed). You can then empty `META_USER_TOKEN`.

The app can stay in **Development mode**: it can post to accounts of people who have a role on the app (you).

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
