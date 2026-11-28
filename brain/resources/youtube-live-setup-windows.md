---
title: YouTube live setup on Windows
type: research
status: distilled
created: 2026-11-28
updated: 2026-11-28
tags: [youtube, windows, testing]
requirements: [FR-6, TQ-5]
sources: [https://developers.google.com/youtube/data/guides/authentication]
ai_assisted: true
---

# YouTube live setup on Windows

Enable YouTube Data API v3 in the team Cloud project. Create an API key under
APIs & Services > Credentials and restrict it to YouTube Data API v3.

## Public smoke test

Open PowerShell in the repository with the project Python environment active.

```powershell
$env:YT_MCP_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'YouTube API key' -AsSecureString)).Password
python -m pytest -m live tests/live -q
Remove-Item Env:YT_MCP_API_KEY
```

Three passes verify public video lookup, similar-video search and the smoke
budget. A skip mentioning `YT_MCP_API_KEY` means the test process did not
receive the key. If Google rejects the key, check the selected Cloud project,
API enablement and key restrictions. Keep credentials out of notes and Git.

## Private playlist check

Use a Desktop app OAuth client in the same Cloud project. Store its JSON
outside Git, set `YT_MCP_CLIENT_SECRETS` to its path, and run
`python scripts/oauth_login.py`. Complete consent as the channel owner.
An API key grants public reads only. See [[oauth-installed-app-pkce]],
[[oauth-testing-mode-7-day-expiry]] and [[playlist-write-recovery]].

## Troubleshooting from the live run

- If pytest cannot import yt_mcp, run python -m pip install -e ".[dev]"
  using the same Python interpreter that runs python -m pytest.
- If Google blocks consent for the app in Testing, check Google Auth Platform
  > Audience > Test users in the Cloud project that issued the Desktop client.
  Add the exact Google account that owns the YouTube channel, then retry consent.
- A successful login prints can_create_playlists=True. For the live session,
  use auth_start with revoke=true afterward. Check revoked_at_google and
  local_tokens_deleted, then verify get_server_status reports unauthorised.
  The next protected test session starts with fresh consent.

See [[live-acceptance]] for results. Google documents test access at
https://support.google.com/cloud/answer/15549945.
