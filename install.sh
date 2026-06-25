#!/usr/bin/env bash
#
# Installs Slack Screen Flash: sets up a virtualenv, installs dependencies, and
# registers a LaunchAgent that auto-starts at login and restarts on crash.
#
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LABEL="com.slack-screen-flash.agent"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
PY="$DIR/venv/bin/python"

echo "==> Project: $DIR"

# 1. Virtualenv + dependencies
if [ ! -x "$PY" ]; then
    echo "==> Creating virtualenv"
    python3 -m venv "$DIR/venv"
fi
echo "==> Installing dependencies"
"$DIR/venv/bin/pip" install --quiet --upgrade pip
"$DIR/venv/bin/pip" install --quiet -r "$DIR/requirements.txt"

# 2. Tokens
if [ ! -f "$DIR/.env" ]; then
    echo "==> No .env found — creating one from .env.example"
    cp "$DIR/.env.example" "$DIR/.env"
    chmod 600 "$DIR/.env"
    echo "!!  Edit $DIR/.env and add your SLACK_APP_TOKEN (xapp-) and SLACK_USER_TOKEN (xoxp-),"
    echo "!!  then re-run ./install.sh"
    exit 1
fi
chmod 600 "$DIR/.env"

# 3. LaunchAgent
echo "==> Writing LaunchAgent: $PLIST"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PLISTEOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$PY</string>
        <string>$DIR/slack_screen_flash.py</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$DIR</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>ThrottleInterval</key>
    <integer>10</integer>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PYTHONUNBUFFERED</key>
        <string>1</string>
    </dict>
    <key>StandardOutPath</key>
    <string>$DIR/launchagent.out.log</string>
    <key>StandardErrorPath</key>
    <string>$DIR/launchagent.err.log</string>
</dict>
</plist>
PLISTEOF

# 4. (Re)load it — bootout is async, so settle then fall back to kickstart on a race
U="$(id -u)"
launchctl bootout "gui/$U/$LABEL" 2>/dev/null || true
sleep 1
launchctl bootstrap "gui/$U" "$PLIST" || launchctl kickstart -k "gui/$U/$LABEL"
launchctl enable "gui/$U/$LABEL" 2>/dev/null || true

echo "==> Done. Status:"
launchctl list | grep slack-screen-flash || true
echo "    Logs: tail -f $DIR/launchagent.out.log"
