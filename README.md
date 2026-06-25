# Slack Screen Flash ⚡

Flash your **entire macOS screen** whenever you get a Slack message — a direct message (DM),
a group DM, or an **@-mention** in a channel. Works over any app, regardless of which one is
focused. A menu bar icon and a preferences window let you tune the look, sound, and filtering.

Everything runs **locally** on your machine. No message ever leaves your computer.

![platform](https://img.shields.io/badge/platform-macOS-blue)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)

---

## How it works

- A private Slack app in **Socket Mode** (an outbound WebSocket — no public server, no webhook).
- A local Python listener (`slack_sdk`, **user token**) receives your message events.
- On a matching message it shows a notification — one of four **styles**:
  full-screen flash · edge glow · corner banner · **sticky** (stays until you open Slack).
- A **menu bar ⚡** icon + a **preferences window** configure everything. Settings persist to
  `settings.json` and apply live.

Two tokens are used: an **app-level token** (`xapp-…`, opens the socket) and a **user token**
(`xoxp-…`, scopes event delivery to what you can see). No bot token is needed.

---

## Requirements

- macOS, Python 3.10+
- A Slack workspace where you can install an app (some require admin approval)

---

## 1. Create the Slack app (one-time)

**From the manifest:** <https://api.slack.com/apps> → **Create New App** → **From a manifest** →
pick your workspace → paste [`slack_app_manifest.yaml`](slack_app_manifest.yaml) → **Create**.

**App-Level Token (`xapp-…`):** Basic Information → App-Level Tokens → Generate Token and Scopes
→ add **`connections:write`** → copy the `xapp-…`.

**Install & User Token (`xoxp-…`):** OAuth & Permissions → Install to Workspace → Allow → copy
the **User OAuth Token** (`xoxp-…`, not `xoxb-`).

---

## 2. Configure tokens

```bash
cp .env.example .env     # then paste your two tokens; SLACK_APP_TOKEN + SLACK_USER_TOKEN
chmod 600 .env
```

---

## 3. Install & run

```bash
./install.sh             # venv + deps + LaunchAgent (auto-start at login, restart on crash)
```

Run manually instead: `./venv/bin/python slack_screen_flash.py` (Ctrl+C to stop).
Connectivity check (prints events, no flashing): `./venv/bin/python smoke_test.py`.

---

## Menu bar & preferences

A **⚡ icon** appears in the menu bar: **Pause · Snooze · Test flash · Preferences… · Quit**.

If the icon is hidden behind a crowded menu bar / the notch, open settings anytime with:

```bash
./open-preferences.sh
```

The preferences window has four tabs:

| Tab | Settings |
|---|---|
| **Appearance** | style (flash / edge glow / corner banner / sticky-until-opened), color, intensity, which screens |
| **Sound** | on/off, sound, volume, distinct sound for @-mentions |
| **Notify** | skip when Slack is focused, quiet hours, snooze, throttle |
| **Filters** | triggers (DMs / groups / mentions / @here·@channel), keywords, VIP people, mute people/channels |

Settings save to `settings.json` (git-ignored) and apply immediately.

### Name-based VIP / mute (needs extra scopes)

Flagging **VIP / mute by name** resolves names → IDs via the Slack directory, which needs
`users:read` (plus `channels:read` / `groups:read` for channels). These are already in the
manifest — after creating/updating the app, **reinstall** it and refresh `SLACK_USER_TOKEN`.
Keywords and the trigger toggles work without these scopes.

---

## Running as a LaunchAgent

`install.sh` installs `~/Library/LaunchAgents/com.slack-screen-flash.agent.plist`
(`RunAtLoad` + `KeepAlive`). It's battery-friendly (no wake lock; ~0 CPU when idle).

```bash
U=$(id -u); LBL=com.slack-screen-flash.agent
launchctl list | grep slack-screen-flash                       # status
launchctl bootout gui/$U/$LBL                                   # stop
launchctl bootstrap gui/$U ~/Library/LaunchAgents/$LBL.plist    # start
launchctl kickstart -k gui/$U/$LBL                            # restart (after changes)
tail -f ./launchagent.out.log                                  # live log
```

Uninstall: `./uninstall.sh`

---

## Advanced tuning

Most things live in the preferences window. Low-level defaults (edge-glow border width,
banner duration, sticky safety timeout, animation rate) are at the top of [`flash.py`](flash.py).

Preview the flash without Slack: `./venv/bin/python test_flash.py`

---

## Testing

```bash
./venv/bin/python test_filter.py   # unit tests for the DM/mention/keyword/VIP/mute filter
```

---

## Troubleshooting

- **Can't find the ⚡ icon:** it may be hidden behind the notch — use `./open-preferences.sh`,
  or ⌘-drag menu bar items to free space.
- **No flash:** grant Screen Recording / Accessibility to your terminal/Python under
  System Settings → Privacy & Security, then restart.
- **VIP/mute by name does nothing:** reinstall the app so the directory scopes
  (`users:read` etc.) are granted, then refresh `SLACK_USER_TOKEN`.
- **No events arrive:** confirm the app is installed, Socket Mode is on, and the user scopes
  were approved (`channels:history`/`groups:history` are required for channel mentions).

---

## Privacy

All processing is local. Tokens live only in `.env` (git-ignored). To detect channel mentions
the listener receives messages from channels you're in, but it only flashes on matches and never
stores or transmits anything.

---

## License

[MIT](LICENSE)
