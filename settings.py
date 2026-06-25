"""
Settings store: defaults in code, user overrides persisted to settings.json.

Provides load/save, dotted-path get/set, and change observers so the running
listener picks up edits immediately (same process as the preferences window).
"""

import copy
import json
import os

DIR = os.path.dirname(os.path.abspath(__file__))
SETTINGS_PATH = os.path.join(DIR, "settings.json")

DEFAULTS = {
    "appearance": {
        "style": "flash",          # flash | edge_glow | corner_banner | sticky
        "color": [1.0, 1.0, 1.0],  # RGB 0..1 (default white)
        "color_mention": None,     # optional separate color for @-mentions
        "intensity": 0.55,         # peak alpha 0..1
        "fade": 0.45,              # fade-out seconds
        "screens": "all",          # all | cursor | main
    },
    "sound": {
        "enabled": False,
        "name": "Glass",           # macOS system sound name
        "file": None,              # path to a custom sound file (overrides name)
        "volume": 0.7,             # 0..1
        "different_for_mention": False,
    },
    "smart": {
        "skip_when_slack_focused": True,
        "quiet_hours": {"enabled": False, "start": "22:00", "end": "08:00"},
        "snooze_until": None,      # epoch seconds; None = not snoozed
        "throttle_seconds": 5,     # minimum gap between flashes (0 = no limit)
    },
    "filters": {
        "triggers": {"dm": True, "mpim": True, "mention": True, "broadcast": False},
        "keywords": [],            # flash when message text contains any of these
        # Names entered in the UI (resolved to IDs at runtime via the Slack directory):
        "vip_names": [],           # always flash from these people (even without mention)
        "mute_names": [],          # never flash from these people
        "mute_channel_names": [],  # never flash in these channels
        # Resolved at runtime from the names above (used by the message filter):
        "vip_user_ids": [],
        "mute_user_ids": [],
        "mute_channel_ids": [],
    },
}


def _deep_merge(base, override):
    """Recursively merge override into a copy of base (override wins on leaves)."""
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


class Settings:
    def __init__(self):
        self._data = copy.deepcopy(DEFAULTS)
        self._observers = []
        self.load()

    def load(self):
        if os.path.exists(SETTINGS_PATH):
            try:
                with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
                    user = json.load(f)
                # merge onto defaults so new keys appear after upgrades
                self._data = _deep_merge(DEFAULTS, user)
            except Exception as e:
                print(f"⚠️  settings.json is invalid, using defaults: {e}")
                self._data = copy.deepcopy(DEFAULTS)

    def save(self):
        tmp = SETTINGS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2)
        os.replace(tmp, SETTINGS_PATH)
        self._notify()

    # --- dotted-path access, e.g. get("appearance", "color") ---
    def get(self, *path, default=None):
        node = self._data
        for key in path:
            if isinstance(node, dict) and key in node:
                node = node[key]
            else:
                return default
        return node

    def set(self, value, *path):
        # NOTE: the message filter reads these values from the socket background thread
        # while the main thread writes them here. This is safe ONLY because we always
        # ASSIGN a fresh value (swap), never mutate a contained list/dict in place.
        # Keep it that way (don't do e.g. data["filters"]["keywords"].append(...)).
        node = self._data
        for key in path[:-1]:
            node = node.setdefault(key, {})
        node[path[-1]] = value

    @property
    def data(self):
        return self._data

    def on_change(self, callback):
        """Register callback(data) invoked after every save()."""
        self._observers.append(callback)

    def _notify(self):
        for cb in list(self._observers):
            try:
                cb(self._data)
            except Exception as e:
                print(f"⚠️  settings observer error: {e}")
