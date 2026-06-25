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


def should_flash(event: dict, my_user_id: str) -> bool:
    """Returns True only for a new incoming message worth flashing on.

    my_user_id = auth.test()['user_id'] of the user token (xoxp).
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

    # DM and group-DM: every incoming human message counts.
    if channel_type in ("im", "mpim"):
        return True

    # Public/private channel: flash only on a direct mention of me.
    # A user mention is literally "<@USERID>". @here/@channel are "<!here>"/"<!channel>"
    # and a user group is "<!subteam^ID>" — those don't contain "<@my_id>".
    text = event.get("text") or ""
    return f"<@{my_user_id}>" in text
