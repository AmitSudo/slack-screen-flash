"""
Decision logic: should an incoming Slack message trigger a flash.

A pure function (no dependency on Slack/Cocoa) so it can be tested in isolation.
Based on Slack's official message event documentation.
"""

from typing import Optional

# subtypes that are never a "new message" worth flashing on:
# edits/deletions/history bookkeeping + channel system events + bot/file messages etc.
IGNORED_SUBTYPES = {
    # edits / deletions / history bookkeeping
    "message_changed", "message_deleted", "message_replied",
    "pinned_item", "unpinned_item", "reminder_add",
    "file_comment", "file_mention", "document_mention", "ekm_access_denied",
    # bot / system
    "bot_message", "assistant_app_thread",
    # system events in a public channel
    "channel_join", "channel_leave", "channel_archive", "channel_unarchive",
    "channel_name", "channel_topic", "channel_purpose",
    "channel_convert_to_private", "channel_convert_to_public",
    "channel_posting_permissions",
    # system events in a private channel (group)
    "group_join", "group_leave", "group_archive", "group_unarchive",
    "group_name", "group_topic", "group_purpose",
}

# subtypes that do represent new human content we want to flash on.
# None = a regular message with no subtype. me_message = a "/me" message (human).
ALLOWED_SUBTYPES = {None, "thread_broadcast", "reply_broadcast", "file_share", "me_message"}


def _is_mention(text, my_user_id):
    # A user mention is literally "<@USERID>". @here/@channel are "<!here>"/"<!channel>"
    # and a user group is "<!subteam^ID>" — those don't contain "<@my_id>".
    return f"<@{my_user_id}>" in text


def _is_broadcast(text):
    return "<!channel>" in text or "<!here>" in text or "<!everyone>" in text


def should_flash(event: dict, my_user_id: str, settings=None) -> bool:
    """Returns True only for a new incoming message worth flashing on.

    my_user_id = auth.test()['user_id'] of the user token (xoxp).
    settings   = a Settings instance, or None for the default DM+mention behavior.
    """
    if event.get("type") != "message":
        return False

    # Edit/delete/history records are marked hidden=true — never flash.
    if event.get("hidden"):
        return False

    subtype = event.get("subtype")  # absent for a regular message
    if subtype in IGNORED_SUBTYPES:
        return False
    if subtype not in ALLOWED_SUBTYPES:
        # unknown/future subtype -> be conservative, don't flash
        return False

    # A real human message has a top-level author. No 'user' => skip
    # (bot_message uses bot_id; system subtypes have no user).
    author: Optional[str] = event.get("user")
    if not author:
        return False

    # Don't flash on messages I sent myself (from another device).
    if author == my_user_id:
        return False

    channel_type = event.get("channel_type")  # im | mpim | channel | group
    text = event.get("text") or ""

    # --- default behavior (no settings): DM/group-DM always, channel on mention ---
    if settings is None:
        if channel_type in ("im", "mpim"):
            return True
        return _is_mention(text, my_user_id)

    # --- settings-aware filtering ---
    flt = settings.get("filters", default={}) or {}
    triggers = flt.get("triggers", {}) or {}
    mute_users = set(flt.get("mute_user_ids", []) or [])
    mute_channels = set(flt.get("mute_channel_ids", []) or [])
    vip = set(flt.get("vip_user_ids", []) or [])
    keywords = [k.lower() for k in (flt.get("keywords", []) or []) if k]

    # mute overrides everything
    if author in mute_users:
        return False
    if event.get("channel") in mute_channels:
        return False

    has_keyword = any(k in text.lower() for k in keywords)

    # VIP and keyword always flash — anywhere, regardless of the trigger toggles.
    if author in vip:
        return True
    if has_keyword:
        return True

    # DM and group-DM: governed by their trigger toggles (they're inherently personal).
    if channel_type == "im":
        return bool(triggers.get("dm", True))
    if channel_type == "mpim":
        return bool(triggers.get("mpim", True))

    # public / private channel: direct mention or broadcast (per toggles).
    if _is_mention(text, my_user_id) and triggers.get("mention", True):
        return True
    if _is_broadcast(text) and triggers.get("broadcast", False):
        return True
    return False
