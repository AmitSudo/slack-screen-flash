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


def run():
    passed = 0
    for desc, event, expected in CASES:
        got = should_flash(event, ME)
        ok = got == expected
        passed += ok
        status = "✅" if ok else "❌"
        print(f"{status} {desc}: expected={expected} got={got}")
    print(f"\n{passed}/{len(CASES)} passed")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    raise SystemExit(run())
