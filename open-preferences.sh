#!/usr/bin/env bash
#
# Opens the Slack Screen Flash preferences window (works even if the menu bar
# icon is hidden behind the notch / a crowded menu bar).
#
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
touch "$DIR/.open_prefs"
echo "Opening Slack Screen Flash preferences…"
