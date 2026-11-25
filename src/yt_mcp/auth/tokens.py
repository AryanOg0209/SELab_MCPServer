"""Protected token storage (NFR-5, NFR-7).

Tokens are stored in a JSON file in the user's data directory (default ``~/.yt-mcp``),
which is outside the repository. The file is created with mode 0600 (owner read/write only)
on POSIX systems. Tokens are never logged or returned in tool output.
"""

from __future__ import annotations

import contextlib
import json
import os
import stat
from pathlib import Path
from typing import Any


class TokenStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> dict[str, Any] | None:
        if not self.path.exists():
            return None
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def save(self, token: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(token, fh)
        os.replace(tmp, self.path)
        with contextlib.suppress(OSError):  # e.g. some Windows filesystems
            os.chmod(self.path, stat.S_IRUSR | stat.S_IWUSR)

    def delete(self) -> bool:
        try:
            self.path.unlink()
            return True
        except FileNotFoundError:
            return False

    def permissions_ok(self) -> bool:
        if os.name != "posix" or not self.path.exists():
            return True
        mode = stat.S_IMODE(self.path.stat().st_mode)
        return mode & (stat.S_IRWXG | stat.S_IRWXO) == 0
