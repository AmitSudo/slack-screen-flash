#!/usr/bin/env bash
#
# Uninstalls the Slack Screen Flash LaunchAgent (does not touch venv or .env).
#
set -euo pipefail

LABEL="com.slack-screen-flash.agent"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
U="$(id -u)"

echo "==> Stopping and removing LaunchAgent: $LABEL"
launchctl bootout "gui/$U/$LABEL" 2>/dev/null || true
rm -f "$PLIST"
echo "==> Done. (venv/ and .env were left in place — delete them manually if you want.)"
