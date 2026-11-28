"""Owner-protected local OAuth token storage (NFR-5, NFR-7)."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import stat
import tempfile
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Any

if os.name == "nt":
    import ntsecuritycon
    import pywintypes
    import win32api
    import win32con
    import win32crypt
    import win32event
    import win32security

_WINDOWS = os.name == "nt"
_STORAGE_ERRORS = (OSError, ValueError, pywintypes.error) if _WINDOWS else (OSError, ValueError)
_DPAPI_FIELD = "windows_dpapi"


def _user_sid():
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    try:
        return win32security.GetTokenInformation(token, win32security.TokenUser)[0]
    finally:
        token.Close()


def _restrict_acl(path: Path) -> None:
    # Elevated Windows sessions can default new files to a group owner.
    owner = _user_sid()
    acl = win32security.ACL()
    acl.AddAccessAllowedAce(win32security.ACL_REVISION, ntsecuritycon.FILE_ALL_ACCESS, owner)
    win32security.SetNamedSecurityInfo(
        str(path),
        win32security.SE_FILE_OBJECT,
        win32security.OWNER_SECURITY_INFORMATION
        | win32security.DACL_SECURITY_INFORMATION
        | win32security.PROTECTED_DACL_SECURITY_INFORMATION,
        owner,
        None,
        acl,
        None,
    )


@contextmanager
def _windows_lock(path: Path):
    key = hashlib.sha256(os.path.normcase(str(path.resolve())).encode()).hexdigest()
    mutex = win32event.CreateMutex(None, False, "Local\\yt-mcp-token-" + key)
    try:
        if win32event.WaitForSingleObject(mutex, 10_000) not in (
            win32event.WAIT_OBJECT_0,
            win32event.WAIT_ABANDONED,
        ):
            raise OSError("Timed out waiting for local OAuth token storage")
        try:
            yield
        finally:
            win32event.ReleaseMutex(mutex)
    finally:
        mutex.Close()


class TokenStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def load(self) -> dict[str, Any] | None:
        try:
            with _windows_lock(self.path) if _WINDOWS else nullcontext():
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    return None
                if _WINDOWS:
                    if _DPAPI_FIELD in data:
                        if not self.permissions_ok():
                            return None
                        _, plaintext = win32crypt.CryptUnprotectData(
                            base64.b64decode(data[_DPAPI_FIELD], validate=True), None, None, None, 1
                        )
                        return json.loads(plaintext)
                    if not data.get("access_token"):
                        return None
                    self._save(data)  # migrate a legacy plaintext file before using it
                return data
        except _STORAGE_ERRORS:
            return None

    def save(self, token: dict[str, Any]) -> None:
        with _windows_lock(self.path) if _WINDOWS else nullcontext():
            self._save(token)

    def _save(self, token: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps(token).encode()
        if _WINDOWS:
            protected = win32crypt.CryptProtectData(data, "YT-MCP OAuth", None, None, None, 1)
            data = json.dumps({_DPAPI_FIELD: base64.b64encode(protected).decode("ascii")}).encode()
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as file:
            tmp = Path(file.name)
        try:
            if _WINDOWS:
                _restrict_acl(tmp)
            tmp.write_bytes(data)
            tmp.replace(self.path)
        finally:
            tmp.unlink(missing_ok=True)

    def delete(self) -> bool:
        with _windows_lock(self.path) if _WINDOWS else nullcontext():
            try:
                self.path.unlink()
                return True
            except FileNotFoundError:
                return False

    def permissions_ok(self) -> bool:
        if not self.path.exists():
            return True
        if _WINDOWS:
            try:
                descriptor = win32security.GetNamedSecurityInfo(
                    str(self.path),
                    win32security.SE_FILE_OBJECT,
                    win32security.OWNER_SECURITY_INFORMATION
                    | win32security.DACL_SECURITY_INFORMATION,
                )
                acl = descriptor.GetSecurityDescriptorDacl()
                control, _ = descriptor.GetSecurityDescriptorControl()
                if (
                    acl is None
                    or acl.GetAceCount() != 1
                    or not control & win32security.SE_DACL_PROTECTED
                ):
                    return False
                (ace_type, _), mask, sid = acl.GetAce(0)
                return (
                    ace_type == win32security.ACCESS_ALLOWED_ACE_TYPE
                    and mask == ntsecuritycon.FILE_ALL_ACCESS
                    and sid == descriptor.GetSecurityDescriptorOwner() == _user_sid()
                )
            except _STORAGE_ERRORS:
                return False
        mode = stat.S_IMODE(self.path.stat().st_mode)
        return mode & (stat.S_IRWXG | stat.S_IRWXO) == 0
