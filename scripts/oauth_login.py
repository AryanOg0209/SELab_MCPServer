"""One-time Google sign-in for live mode (FR-6.1), outside any MCP client.

Opens the Google consent page, waits for the loopback redirect, and stores the token in
YT_MCP_DATA_DIR (default ~/.yt-mcp/oauth_token.json, mode 0600). Later server processes
(Claude Desktop, scripts/demo.py --live) reuse it. Never prints token values.

    YT_MCP_CLIENT_SECRETS=~/.yt-mcp/client_secret.json python scripts/oauth_login.py [--read-only]
"""

from __future__ import annotations

import argparse
import sys
import time
import webbrowser

from yt_mcp.auth.oauth import FLOW_TIMEOUT_SECONDS, GoogleOAuth
from yt_mcp.config import Settings
from yt_mcp.errors import YtMcpError


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--read-only", action="store_true", help="request youtube.readonly only")
    a = ap.parse_args()
    settings = Settings.from_env()
    auth = GoogleOAuth(settings)
    try:
        out = auth.start("read" if a.read_only else "read_write")
    except YtMcpError as err:
        print(f"{err.code}: {err.message}\n{err.next_action}")
        return 1
    print("Requested scopes:", ", ".join(out["requested_scopes"]))
    print("Opening your browser. If it does not open, visit:\n", out["authorization_url"])
    webbrowser.open(out["authorization_url"])
    deadline = time.time() + FLOW_TIMEOUT_SECONDS
    while time.time() < deadline:
        if auth._pending and auth._pending.get("done"):
            break
        if auth.last_error and auth.last_error != "authorization_timed_out":
            break
        time.sleep(0.5)
    status = auth.status()
    if status["authorized"] and not auth.last_error:
        print(
            f"Signed in. Scopes: {', '.join(status['scopes'])}; token stored in {settings.token_path}"
        )
        print(f"can_create_playlists={status['can_create_playlists']}")
        return 0
    print(f"Sign-in did not complete ({auth.last_error or 'timed out'}). Run the script again.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
