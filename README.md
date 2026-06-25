# Slack Screen Flash ⚡

Flash your **entire macOS screen** whenever you get a Slack message — a direct message (DM),
a group DM, or an **@-mention** in a channel. Works over any app, regardless of which one is
focused.

Everything runs **locally** on your machine. No message ever leaves your computer — the
listener just watches your Slack events and flashes the screen.

![platform](https://img.shields.io/badge/platform-macOS-blue)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)

---

## How it works

- A private Slack app in **Socket Mode** (an outbound WebSocket — no public server, no webhook).
- A local Python listener (`slack_sdk` `SocketModeClient`) subscribes to your message events
  (`message.im` / `message.mpim` / `message.channels` / `message.groups`).
- On every DM/mention → a brief white overlay flashes across all screens (a Cocoa overlay
  window at screen-saver level via `pyobjc`), ignoring the mouse, then fades out.

Two tokens are used: an **app-level token** (`xapp-…`, opens the socket) and a **user token**
(`xoxp-…`, scopes event delivery to what *you* can see). No bot token is needed.

**Filtering:** DMs and group DMs always flash; channel/private-channel messages flash only
when they contain a literal `<@YOUR_USER_ID>` mention. Your own messages, edits, deletions,
bot messages, and system events are ignored.

---

## Requirements

- macOS, Python 3.10+
- A Slack workspace where you can install an app (some workspaces require admin approval)

---

## 1. Create the Slack app (one-time)

### a. From the manifest
Go to <https://api.slack.com/apps> → **Create New App** → **From a manifest** → pick your
workspace → paste the contents of [`slack_app_manifest.yaml`](slack_app_manifest.yaml) → **Create**.

### b. App-Level Token (`xapp-…`)
This token can't live in the manifest — create it manually:
**Basic Information** → **App-Level Tokens** → **Generate Token and Scopes** → add the
**`connections:write`** scope → **Generate** → copy the `xapp-…` token.

### c. Install & User Token (`xoxp-…`)
**OAuth & Permissions** → **Install to Workspace** → **Allow** → copy the **User OAuth Token**
(`xoxp-…`).

> ⚠️ You need the token starting with `xoxp-` (user), **not** `xoxb-` (bot).

---

## 2. Configure tokens

```bash
cp .env.example .env
# edit .env and paste your two tokens:
#   SLACK_APP_TOKEN=xapp-...
#   SLACK_USER_TOKEN=xoxp-...
chmod 600 .env
```

---

## 3. Install & run

### Quick install (recommended)
Sets up a virtualenv, installs dependencies, and registers a LaunchAgent that auto-starts at
login and restarts on crash:

```bash
./install.sh
```

### Run manually instead
```bash
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
./venv/bin/python slack_screen_flash.py     # Ctrl+C to stop
```

### Connectivity check (no flashing)
Prints every incoming message event and whether it *would* flash — handy to confirm delivery:
```bash
./venv/bin/python smoke_test.py
```

---

## Running as a LaunchAgent

`install.sh` installs `~/Library/LaunchAgents/com.slack-screen-flash.agent.plist`
(`RunAtLoad` + `KeepAlive`). It runs in the background, starts at login, reconnects after
sleep, and is **battery-friendly** (it does not keep the Mac awake; CPU is ~0 when idle).

```bash
U=$(id -u); LBL=com.slack-screen-flash.agent

launchctl list | grep slack-screen-flash                       # status
launchctl bootout gui/$U/$LBL                                   # stop
launchctl bootstrap gui/$U ~/Library/LaunchAgents/$LBL.plist    # start
launchctl kickstart -k gui/$U/$LBL                             # restart (after code changes)
tail -f ./launchagent.out.log                                  # live log
```

Uninstall everything: `./uninstall.sh`

---

## Configuration

Tune the flash at the top of [`flash.py`](flash.py):

| Setting | Meaning | Default |
|---|---|---|
| `PEAK_ALPHA` | Flash intensity (0–1) | `0.55` |
| `HOLD` | Seconds held at peak | `0.06` |
| `FADE_DURATION` | Fade-out duration (s) | `0.45` |
| `DEFAULT_COLOR` | RGB color (0–1 each) | white |

After changing the code while running as a LaunchAgent, run `launchctl kickstart -k gui/$U/$LBL`.

Preview the flash without Slack: `./venv/bin/python test_flash.py`

---

## Testing

```bash
./venv/bin/python test_filter.py   # unit tests for the DM/mention filter
```

---

## Troubleshooting

- **No flash appears:** grant Screen Recording / Accessibility to your terminal or Python under
  System Settings → Privacy & Security, then restart the listener. (Drawing the overlay normally
  needs no permission, but some setups are stricter.)
- **No events arrive (smoke test):** confirm the app is installed, Socket Mode is on, and the
  user scopes were approved. `channels:history` / `groups:history` are required for channel
  mentions.
- **Only want DMs:** remove `channels:history` + `groups:history` and `message.channels` +
  `message.groups` from the manifest, then reinstall the app.

---

## Privacy

All processing is local. Tokens live only in `.env` (git-ignored). To detect channel mentions
the listener receives messages from channels you're in, but it only flashes on DMs/mentions and
never stores or transmits anything.

---

## License

[MIT](LICENSE)
