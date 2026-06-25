"""
Slack Screen Flash — flashes your screen on Slack DMs/@-mentions, with a
menu bar icon and a preferences window.

Architecture:
- SocketModeClient runs on background threads and receives Slack events.
- The flash (Cocoa) and the menu bar/preferences UI run on the main thread.
- The socket thread requests a flash via AppHelper.callAfter(...).
"""

import datetime
import os
import sys
import time

from AppKit import (
    NSApp,
    NSApplication,
    NSApplicationActivationPolicyAccessory,
    NSSound,
    NSWorkspace,
    NSWorkspaceDidActivateApplicationNotification,
    NSWorkspaceApplicationKey,
)
from Foundation import (
    NSObject,
    NSProcessInfo,
    NSActivityUserInitiatedAllowingIdleSystemSleep,
    NSTimer,
    NSRunLoop,
    NSRunLoopCommonModes,
)
from PyObjCTools import AppHelper

from slack_sdk.web import WebClient
from slack_sdk.socket_mode import SocketModeClient
from slack_sdk.socket_mode.request import SocketModeRequest
from slack_sdk.socket_mode.response import SocketModeResponse

import config
import message_filter
import flash
from settings import Settings
from menubar import MenuBarController
from preferences_window import PreferencesController

SLACK_BUNDLE_ID = "com.tinyspeck.slackmacgap"

# kept alive for the lifetime of the process
_activity = None
_keepalive = []


class _AppDelegate(NSObject):
    """Closes the Socket connection cleanly when the app shuts down."""
    client = None

    def applicationWillTerminate_(self, notification):
        print("\n👋 Disconnecting.")
        if _AppDelegate.client is not None:
            try:
                _AppDelegate.client.close()
            except Exception:
                pass

    def appActivated_(self, note):
        # Clear a sticky overlay as soon as Slack comes to the foreground.
        info = note.userInfo()
        app = info.objectForKey_(NSWorkspaceApplicationKey) if info else None
        if app is not None and app.bundleIdentifier() == SLACK_BUNDLE_ID:
            flash.clear_sticky()


def _slack_is_frontmost():
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    return app is not None and app.bundleIdentifier() == SLACK_BUNDLE_ID


def _in_quiet_hours(qh):
    if not qh or not qh.get("enabled"):
        return False
    try:
        sh, sm = (int(x) for x in qh.get("start", "22:00").split(":"))
        eh, em = (int(x) for x in qh.get("end", "08:00").split(":"))
        now = datetime.datetime.now().time()
        start, end = datetime.time(sh, sm), datetime.time(eh, em)
    except Exception:
        return False
    if start <= end:
        return start <= now <= end
    return now >= start or now <= end  # overnight wrap (e.g. 22:00 -> 08:00)


def _play_sound(sound_cfg, is_mention=False):
    # A distinct, more prominent sound for @-mentions when enabled.
    if is_mention and sound_cfg.get("different_for_mention"):
        name = "Hero"
    else:
        name = sound_cfg.get("name") or "Glass"
    snd = NSSound.soundNamed_(name)
    if snd is None:
        return
    snd.setVolume_(float(sound_cfg.get("volume", 0.7)))
    snd.stop()  # allow rapid re-triggering
    snd.play()


def main():
    app_token, user_token = config.load_tokens()
    settings = Settings()
    runtime = {"paused": False, "last_flash": 0.0}

    # --- Slack connection ---
    web = WebClient(token=user_token)
    auth, my_user_id = config.whoami(web)
    print(f"✅ Connected as {auth.get('user')} ({my_user_id}) in workspace {auth.get('team')}")
    print("   Listening — click the ⚡ in the menu bar for settings. (Ctrl+C to exit)")

    # --- notification (runs on the Cocoa main thread) ---
    def do_flash(is_mention=False, test=False):
        ap = settings.data["appearance"]
        color = ap.get("color_mention") if (is_mention and ap.get("color_mention")) else ap.get("color")
        style = ap.get("style", "flash")
        flash.notify(
            style=style,
            color=color,
            intensity=ap.get("intensity", 0.55),
            fade=ap.get("fade", 0.45),
            screens=ap.get("screens", "all"),
            # in a test, auto-clear a sticky overlay so it doesn't get left on screen
            sticky_auto_clear=3.0 if (test and style == "sticky") else None,
        )
        snd = settings.data["sound"]
        if snd.get("enabled"):
            _play_sound(snd, is_mention)

    def emit_notification(is_mention):
        now = time.time()
        if runtime["paused"]:
            return
        snooze_until = settings.get("smart", "snooze_until")
        if snooze_until and now < snooze_until:
            return
        if _in_quiet_hours(settings.get("smart", "quiet_hours", default={})):
            return
        if settings.get("smart", "skip_when_slack_focused") and _slack_is_frontmost():
            return
        throttle = settings.get("smart", "throttle_seconds", default=0) or 0
        if throttle and (now - runtime["last_flash"]) < throttle:
            return
        runtime["last_flash"] = now
        do_flash(is_mention)

    # --- Socket listener ---
    client = SocketModeClient(app_token=app_token, web_client=web)

    def process(client: SocketModeClient, req: SocketModeRequest):
        if req.type != "events_api":
            return
        client.send_socket_mode_response(SocketModeResponse(envelope_id=req.envelope_id))
        if req.retry_attempt:
            return
        event = req.payload.get("event", {})
        if message_filter.should_flash(event, my_user_id, settings):
            # a real @-mention is the literal "<@my_id>" in the text (drives mention color/sound)
            is_mention = message_filter._is_mention(event.get("text") or "", my_user_id)
            AppHelper.callAfter(lambda: emit_notification(is_mention))

    client.socket_mode_request_listeners.append(process)
    client.connect()

    # --- Cocoa app + UI on the main thread ---
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)

    global _activity
    _activity = NSProcessInfo.processInfo().beginActivityWithOptions_reason_(
        NSActivityUserInitiatedAllowingIdleSystemSleep, "Slack screen flash listener"
    )

    _AppDelegate.client = client
    delegate = _AppDelegate.alloc().init()
    app.setDelegate_(delegate)

    # clear a sticky overlay when Slack is brought to the foreground
    NSWorkspace.sharedWorkspace().notificationCenter().addObserver_selector_name_object_(
        delegate, "appActivated:", NSWorkspaceDidActivateApplicationNotification, None
    )

    # preferences window controller (Test flash bypasses gating)
    prefs = PreferencesController.alloc().init()
    prefs._settings = settings
    prefs._test_cb = lambda: do_flash(False, test=True)

    def do_snooze(mins):
        if mins is None:
            return
        if mins < 0:
            tomorrow = (datetime.datetime.now() + datetime.timedelta(days=1)).replace(
                hour=8, minute=0, second=0, microsecond=0
            )
            settings.set(tomorrow.timestamp(), "smart", "snooze_until")
        else:
            settings.set(time.time() + mins * 60, "smart", "snooze_until")
        settings.save()
        print(f"💤 Snoozed for {('until tomorrow' if mins < 0 else str(mins) + ' min')}")

    # menu bar
    mb = MenuBarController.alloc().init()
    mb._settings = settings
    mb._on_test = lambda: do_flash(False, test=True)
    mb._on_pause_toggle = lambda paused: runtime.__setitem__("paused", paused)
    mb._on_snooze = do_snooze
    mb._on_prefs = prefs.show
    mb._on_quit = lambda: NSApp().terminate_(None)
    mb.build()

    # Notch-proof opener: `./open-preferences.sh` touches this file; we poll for it
    # and open Preferences. Lets you open settings without finding the menu bar icon.
    trigger_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".open_prefs")

    def _check_trigger(timer):
        if os.path.exists(trigger_path):
            try:
                os.remove(trigger_path)
            except OSError:
                pass
            prefs.show()

    trigger_timer = NSTimer.timerWithTimeInterval_repeats_block_(1.0, True, _check_trigger)
    NSRunLoop.currentRunLoop().addTimer_forMode_(trigger_timer, NSRunLoopCommonModes)

    _keepalive.extend([delegate, prefs, mb, trigger_timer])

    AppHelper.runEventLoop(installInterrupt=True)


if __name__ == "__main__":
    sys.exit(main())
