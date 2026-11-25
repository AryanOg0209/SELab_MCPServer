#!/usr/bin/env bash
# Full live end-to-end demo: credential checks -> live tests -> Google sign-in (browser) -> demo.
# Reads secrets from ~/.yt-mcp/env and ~/.yt-mcp/client_secret.json; never prints them.
#
#   scripts/run_full_demo.sh [--interactive] [demo.py options, e.g. --video URL --channel @h --topic "..."]
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python

if [[ ! -f ~/.yt-mcp/env ]]; then echo "Missing ~/.yt-mcp/env"; exit 1; fi
# shellcheck disable=SC1090
source ~/.yt-mcp/env

echo "== 1/4 Credential check (values are never shown)"
$PY - <<'EOF'
import json, os, pathlib, re, sys
key = os.environ.get("YT_MCP_API_KEY", "")
ok_key = bool(re.fullmatch(r"AIza[0-9A-Za-z_\-]{35}", key))
p = pathlib.Path(os.environ.get("YT_MCP_CLIENT_SECRETS", ""))
ok_client = False
if p.is_file():
    data = json.loads(p.read_text())
    ok_client = bool((data.get("installed") or {}).get("client_id"))
    if "web" in data:
        print("  OAuth client is type 'Web'; create a 'Desktop app' client instead.")
print(f"  API key: {'ok' if ok_key else 'MISSING/INVALID'}")
print(f"  OAuth desktop client: {'ok' if ok_client else 'MISSING/INVALID'}")
sys.exit(0 if ok_key and ok_client else 1)
EOF

echo "== 2/4 Live API smoke tests (budget 20 units)"
$PY -m pytest -m live tests/live -q -p no:cacheprovider 2>&1 | tail -1

echo "== 3/4 Google sign-in"
if $PY - <<'EOF'
import sys
from yt_mcp.auth.oauth import GoogleOAuth
from yt_mcp.config import Settings
st = GoogleOAuth(Settings.from_env()).status()
sys.exit(0 if st["can_create_playlists"] else 1)
EOF
then
  echo "  already signed in with write scope"
else
  echo "  Opening your browser for Google consent (approve it yourself; nothing is shared here)."
  $PY scripts/oauth_login.py
fi

echo "== 4/4 End-to-end demo (FR-1..FR-5)"
$PY scripts/demo.py --live "$@"
