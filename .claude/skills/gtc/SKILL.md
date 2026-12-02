---
name: gtc
description: Open the Grand Theft Clipper live dashboard (what the bot is running, clips being made/rendered/reviewed, research, upcoming schedule and plan). Use when the user types /gtc or asks to see the bot dashboard.
---

Open the dashboard the bot serves at http://127.0.0.1:8787 in the built-in browser pane
(`preview_start` with that `url`, or `navigate` if the pane is already open).

If the page doesn't load, the bot isn't running: check with
`launchctl list | grep grandtheftclipper` and the log `~/Library/Logs/GrandTheftClipper/bot.log`,
tell the user, and offer to restart it with
`launchctl kickstart -k gui/$(id -u)/com.grandtheftclipper.bot`.

After opening it, give a 2–3 line summary from http://127.0.0.1:8787/api (fetch it with curl):
what's running now, what's in the pipeline, and how many empty slots still need clips.
