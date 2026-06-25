"""
Stage 0 — connection test (no GUI, no flash).

Connects to Slack in Socket Mode, ACKs every event, and prints what arrived +
whether the filter *would have* flashed. Goal: verify the tokens are valid and that
DM/mention events actually arrive, before wiring up the flash.

Run:  ./venv/bin/python smoke_test.py
Send yourself a DM from another user, and ask someone to mention you in a channel — then check it shows up here.
Stop: Ctrl+C
"""

import signal
import sys
from threading import Event

from slack_sdk.web import WebClient
from slack_sdk.socket_mode import SocketModeClient
from slack_sdk.socket_mode.request import SocketModeRequest
from slack_sdk.socket_mode.response import SocketModeResponse

import config
import message_filter


def main():
    app_token, user_token = config.load_tokens()

    web = WebClient(token=user_token)
    auth, my_user_id = config.whoami(web)  # validates the user token with error handling
    print(f"✅ Connected as {auth.get('user')} ({my_user_id}) in workspace {auth.get('team')}")
    print("   Waiting for events... (Ctrl+C to exit)\n")

    client = SocketModeClient(app_token=app_token, web_client=web)

    def process(client: SocketModeClient, req: SocketModeRequest):
        # Always ACK first — Slack re-sends any event not acknowledged within ~3 seconds.
        if req.type == "events_api":
            client.send_socket_mode_response(SocketModeResponse(envelope_id=req.envelope_id))
            event = req.payload.get("event", {})
            if event.get("type") != "message":
                return
            flash = message_filter.should_flash(event, my_user_id)
            mark = "⚡ FLASH" if flash else "·  skip "
            text = (event.get("text") or "")[:60].replace("\n", " ")
            print(
                f"{mark} | ch_type={event.get('channel_type')} "
                f"subtype={event.get('subtype')} user={event.get('user')} "
                f"| {text}"
            )
        else:
            print(f"(req.type={req.type})")

    client.socket_mode_request_listeners.append(process)
    client.connect()

    # Clean exit on Ctrl+C
    stop = Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    stop.wait()
    print("\n👋 Disconnecting.")
    client.close()


if __name__ == "__main__":
    sys.exit(main())
