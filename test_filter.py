"""
Unit tests for the should_flash logic (without Slack).
Run:  ./venv/bin/python test_filter.py
"""

from message_filter import should_flash

ME = "U_ME"
OTHER = "U_OTHER"

CASES = [
    # (description, event, expected)
    ("DM from someone else", {"type": "message", "channel_type": "im", "user": OTHER, "text": "hi"}, True),
    ("DM from myself", {"type": "message", "channel_type": "im", "user": ME, "text": "note to self"}, False),
    ("group DM from someone else", {"type": "message", "channel_type": "mpim", "user": OTHER, "text": "yo"}, True),
    ("channel without a mention", {"type": "message", "channel_type": "channel", "user": OTHER, "text": "general chat"}, False),
    ("channel with a mention of me", {"type": "message", "channel_type": "channel", "user": OTHER, "text": f"hey <@{ME}> look"}, True),
    ("channel with a mention of someone else", {"type": "message", "channel_type": "channel", "user": OTHER, "text": f"hey <@{OTHER}>"}, False),
    ("channel with @channel only", {"type": "message", "channel_type": "channel", "user": OTHER, "text": "<!channel> hi"}, False),
    ("private channel with a mention of me", {"type": "message", "channel_type": "group", "user": OTHER, "text": f"<@{ME}>?"}, True),
    ("message edit (hidden)", {"type": "message", "subtype": "message_changed", "hidden": True, "channel_type": "im"}, False),
    ("message deletion", {"type": "message", "subtype": "message_deleted", "hidden": True, "channel_type": "channel"}, False),
    ("bot message in a DM", {"type": "message", "subtype": "bot_message", "channel_type": "im", "bot_id": "B1", "text": "auto"}, False),
    ("channel join", {"type": "message", "subtype": "channel_join", "channel_type": "channel", "user": OTHER}, False),
    ("file share in a DM", {"type": "message", "subtype": "file_share", "channel_type": "im", "user": OTHER, "text": "file"}, True),
    ("/me message in a DM from someone else", {"type": "message", "subtype": "me_message", "channel_type": "im", "user": OTHER, "text": "waves"}, True),
    ("/me message from myself", {"type": "message", "subtype": "me_message", "channel_type": "im", "user": ME, "text": "waves"}, False),
    ("message without a user", {"type": "message", "channel_type": "im", "text": "??"}, False),
    ("non-message event", {"type": "reaction_added", "user": OTHER}, False),
    ("unknown subtype", {"type": "message", "subtype": "some_future_thing", "channel_type": "im", "user": OTHER, "text": "x"}, False),
]


class FakeSettings:
    def __init__(self, data):
        self._d = data

    def get(self, *path, default=None):
        node = self._d
        for k in path:
            if isinstance(node, dict) and k in node:
                node = node[k]
            else:
                return default
        return node

    @property
    def data(self):
        return self._d


SETTINGS = FakeSettings({
    "filters": {
        "triggers": {"dm": True, "mpim": True, "mention": True, "broadcast": False},
        "keywords": ["deploy"],
        "vip_user_ids": ["U_VIP"],
        "mute_user_ids": ["U_MUTE"],
        "mute_channel_ids": ["C_MUTE"],
    }
})

SETTINGS_DM_OFF = FakeSettings({
    "filters": {
        "triggers": {"dm": False, "mpim": True, "mention": True, "broadcast": True},
        "vip_user_ids": ["U_VIP"],
        "keywords": ["urgent"],
    }
})

CASES_S = [
    ("keyword in channel (no mention)", {"type": "message", "channel_type": "channel", "user": OTHER, "text": "time to deploy"}, SETTINGS, True),
    ("VIP in channel (no mention)", {"type": "message", "channel_type": "channel", "user": "U_VIP", "text": "hi"}, SETTINGS, True),
    ("muted person in DM", {"type": "message", "channel_type": "im", "user": "U_MUTE", "text": "hey"}, SETTINGS, False),
    ("muted channel with mention", {"type": "message", "channel_type": "channel", "channel": "C_MUTE", "user": OTHER, "text": f"<@{ME}>"}, SETTINGS, False),
    ("plain channel msg, no trigger", {"type": "message", "channel_type": "channel", "user": OTHER, "text": "hello"}, SETTINGS, False),
    ("DM with dm trigger off", {"type": "message", "channel_type": "im", "user": OTHER, "text": "hi"}, SETTINGS_DM_OFF, False),
    ("VIP in DM even with dm off", {"type": "message", "channel_type": "im", "user": "U_VIP", "text": "hi"}, SETTINGS_DM_OFF, True),
    ("keyword in DM even with dm off", {"type": "message", "channel_type": "im", "user": OTHER, "text": "urgent please"}, SETTINGS_DM_OFF, True),
    ("broadcast with broadcast on", {"type": "message", "channel_type": "channel", "user": OTHER, "text": "<!channel> standup"}, SETTINGS_DM_OFF, True),
    ("mention with mention on", {"type": "message", "channel_type": "channel", "user": OTHER, "text": f"<@{ME}> ping"}, SETTINGS, True),
]


def run():
    passed = total = 0
    for desc, event, expected in CASES:
        got = should_flash(event, ME)
        ok = got == expected
        passed += ok
        total += 1
        print(f"{'✅' if ok else '❌'} {desc}: expected={expected} got={got}")
    for desc, event, st, expected in CASES_S:
        got = should_flash(event, ME, st)
        ok = got == expected
        passed += ok
        total += 1
        print(f"{'✅' if ok else '❌'} [settings] {desc}: expected={expected} got={got}")
    print(f"\n{passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(run())
