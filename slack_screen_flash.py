"""
Slack Screen Flash — flashes your entire screen when a DM or mention (@) reaches you.

Architecture:
- SocketModeClient runs on background threads and receives Slack events.
- The flash (Cocoa) must run on the main thread, so the socket thread requests
  it via AppHelper.callAfter(...).
- The main thread runs the Cocoa event loop (AppHelper.runEventLoop).

Run:   ./venv/bin/python slack_screen_flash.py
Stop:  Ctrl+C
"""

import sys

from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
from Foundation import (
    NSObject,
    NSProcessInfo,
    NSActivityUserInitiatedAllowingIdleSystemSleep,
)
from PyObjCTools import AppHelper

from slack_sdk.web import WebClient
from slack_sdk.socket_mode import SocketModeClient
from slack_sdk.socket_mode.request import SocketModeRequest
from slack_sdk.socket_mode.response import SocketModeResponse

import config
import message_filter
import flash

# Reference to the activity that prevents App Nap (so it isn't collected by the GC)
_activity = None


class _AppDelegate(NSObject):
    """Closes the Socket connection cleanly when the app shuts down (including Ctrl+C)."""
    client = None

    def applicationWillTerminate_(self, notification):
        print("\n👋 Disconnecting.")
        if _AppDelegate.client is not None:
            try:
                _AppDelegate.client.close()
            except Exception:
                pass


def main():
    app_token, user_token = config.load_tokens()

    # --- Slack connection ---
    web = WebClient(token=user_token)
    auth, my_user_id = config.whoami(web)  # validates the token with error handling
    print(f"✅ Connected as {auth.get('user')} ({my_user_id}) in workspace {auth.get('team')}")
    print("   Listening for messages... a flash will appear on every DM/mention. (Ctrl+C to exit)")

    client = SocketModeClient(app_token=app_token, web_client=web)

    def process(client: SocketModeClient, req: SocketModeRequest):
        # ACK first, always — otherwise Slack resends the event (up to 3 times).
        if req.type != "events_api":
            return
        client.send_socket_mode_response(SocketModeResponse(envelope_id=req.envelope_id))

        # A resent event (retry) = we already handled it; ACK only, no double flash.
        if req.retry_attempt:
            return

        event = req.payload.get("event", {})
        if message_filter.should_flash(event, my_user_id):
            ch = event.get("channel_type")
            print(f"⚡ Flash — message in {ch} from {event.get('user')}")
            # The flash must run on Cocoa's main thread
            AppHelper.callAfter(flash.flash)

    client.socket_mode_request_listeners.append(process)
    client.connect()  # runs the socket on background threads

    # --- Cocoa loop on the main thread (required for drawing the flash) ---
    app = NSApplication.sharedApplication()
    # Accessory = no Dock icon, no focus stealing, but can still show windows
    app.setActivationPolicy_(NSApplicationActivationPolicyAccessory)

    # Prevents App Nap (which suspends timers) so the flash stays responsive —
    # AllowingIdleSystemSleep = still lets the Mac go to sleep (battery friendly).
    global _activity
    _activity = NSProcessInfo.processInfo().beginActivityWithOptions_reason_(
        NSActivityUserInitiatedAllowingIdleSystemSleep, "Slack screen flash listener"
    )

    # delegate for cleanup on shutdown (runEventLoop exits via terminate_ on Ctrl+C,
    # so applicationWillTerminate_ is the right place to close the socket)
    _AppDelegate.client = client
    delegate = _AppDelegate.alloc().init()
    app.setDelegate_(delegate)

    AppHelper.runEventLoop(installInterrupt=True)  # Ctrl+C stops it


if __name__ == "__main__":
    sys.exit(main())
