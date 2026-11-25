"""Lightweight secret scanner (NFR-5, CI "secret scanning"; complements gitleaks in CI).

Scans tracked text files for Google API keys, OAuth tokens, client secrets and private keys.
Exit code 1 if anything is found. Usage: python scripts/scan_secrets.py [paths...]
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PATTERNS = {
    "google_api_key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "google_access_token": re.compile(r"ya29\.[0-9A-Za-z_\-]{20,}"),
    "google_refresh_token": re.compile(r"1//0[0-9A-Za-z_\-]{30,}"),
    "oauth_client_secret": re.compile(r"GOCSPX-[0-9A-Za-z_\-]{20,}"),
    "private_key": re.compile(r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----"),
    "client_secret_json": re.compile(r'"client_secret"\s*:\s*"(?!x"|test|<)[^"]{12,}"'),
}
SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "dist",
    "build",
}
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".sqlite3", ".pyc", ".docx", ".whl"}
FORBIDDEN_FILES = re.compile(r"(client_secret.*\.json|oauth_token\.json|\.env)$")


def tracked_files() -> list[Path]:
    try:
        out = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return [ROOT / line for line in out.splitlines() if line]
    except (subprocess.CalledProcessError, FileNotFoundError):
        return [p for p in ROOT.rglob("*") if p.is_file() and not SKIP_DIRS & set(p.parts)]


def scan(paths: list[Path]) -> list[str]:
    findings = []
    for path in paths:
        if not path.is_file() or path.suffix.lower() in SKIP_SUFFIX or SKIP_DIRS & set(path.parts):
            continue
        rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        if FORBIDDEN_FILES.search(path.name) and "test" not in path.name:
            findings.append(f"{rel}: credential file must not be committed")
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for name, pattern in PATTERNS.items():
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                findings.append(f"{rel}:{line}: possible {name}")
    return findings


def main(argv: list[str]) -> int:
    paths = [Path(a).resolve() for a in argv] if argv else tracked_files()
    findings = scan(paths)
    for f in findings:
        print(f)
    print(f"secret scan: {len(findings)} finding(s) in {len(paths)} file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
