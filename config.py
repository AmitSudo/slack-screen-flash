"""
Loads tokens and authenticates against Slack.
- Loading: first from a .env file (if present), then from environment variables.
- No external dependency (does not require python-dotenv).
"""

import os
import re
import sys

from slack_sdk.errors import SlackApiError

ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def _load_dotenv(path=ENV_PATH):
    if not os.path.exists(path):
        return
    # utf-8-sig strips the BOM if the file was saved with one (some editors add it)
    with open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()

            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                # Quoted value — take the inside as-is
                value = value[1:-1]
            else:
                # Unquoted value — strip an inline comment starting with " #"
                value = re.split(r"\s+#", value, maxsplit=1)[0].strip()

            # Load from .env if the variable is missing or empty; a non-empty value in the environment takes precedence
            if not os.environ.get(key):
                os.environ[key] = value


def load_tokens():
    """Returns (app_token, user_token). Exits with a clear message if missing."""
    _load_dotenv()
    app_token = os.environ.get("SLACK_APP_TOKEN", "").strip()
    user_token = os.environ.get("SLACK_USER_TOKEN", "").strip()

    missing = []
    if not app_token.startswith("xapp-"):
        missing.append("SLACK_APP_TOKEN (xapp-...)")
    if not user_token.startswith("xoxp-"):
        missing.append("SLACK_USER_TOKEN (xoxp-...)")

    if missing:
        print("❌ Missing/invalid tokens:", ", ".join(missing), file=sys.stderr)
        print("   Create a .env file (see .env.example) or set environment variables.", file=sys.stderr)
        sys.exit(1)

    return app_token, user_token


def whoami(web):
    """Validates the user token and returns (auth_dict, my_user_id) with clear error handling."""
    try:
        auth = web.auth_test()
    except SlackApiError as e:
        err = e.response.get("error", str(e)) if getattr(e, "response", None) else str(e)
        print(f"❌ Authentication with Slack failed: {err}", file=sys.stderr)
        print("   Check that the User Token (xoxp-) is valid, installed, and not revoked.", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"❌ Network/connection error in auth.test: {e}", file=sys.stderr)
        sys.exit(1)

    user_id = (auth.get("user_id") or "").strip()
    if not user_id:
        print("❌ Slack did not return a user_id — cannot continue.", file=sys.stderr)
        sys.exit(1)

    return auth, user_id
