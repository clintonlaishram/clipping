#!/bin/zsh
# Makes the review bot start automatically when you log in to your Mac,
# and restart if it crashes. Run once, after .env is filled in:
#   zsh scripts/install_autostart.sh
# Undo with:
#   launchctl unload ~/Library/LaunchAgents/com.grandtheftclipper.bot.plist
#
# The project lives in ~/Documents, which macOS protects. launchd itself can't
# open files there, so: logs go to ~/Library/Logs, launchd starts in $HOME and
# runs the real Python binary (which must have Full Disk Access), and Python
# finds the project + venv packages through PYTHONPATH.
set -e
DIR="$(cd "$(dirname "$0")/.." && pwd)"
PY="$(realpath "$DIR/.venv/bin/python")"
SITE="$("$DIR/.venv/bin/python" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')"
LOGDIR="$HOME/Library/Logs/GrandTheftClipper"
PLIST="$HOME/Library/LaunchAgents/com.grandtheftclipper.bot.plist"
mkdir -p "$LOGDIR" "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.grandtheftclipper.bot</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY</string><string>-m</string><string>gtc</string><string>bot</string>
  </array>
  <key>WorkingDirectory</key><string>$HOME</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
    <key>PYTHONPATH</key><string>$DIR:$SITE</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>30</integer>
  <key>StandardOutPath</key><string>$LOGDIR/bot.log</string>
  <key>StandardErrorPath</key><string>$LOGDIR/bot.log</string>
</dict>
</plist>
EOF
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "Bot installed and started. Logs: $LOGDIR/bot.log"
