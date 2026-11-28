"""Logging to stderr with secret redaction (SRS 3.4, NFR-5, NFR-7).

MCP over stdio uses stdout for JSON-RPC messages, so diagnostics must go to stderr only
("Diagnostics shall not interrupt the stdio message stream"). A filter masks anything that
looks like a token, API key or authorization code before it is written.
"""

from __future__ import annotations

import logging
import re
import sys

_PATTERNS = [
    (re.compile(r"ya29\.[\w\-.]+"), "ya29.[REDACTED]"),  # Google access tokens
    (re.compile(r"1//[\w\-]+"), "1//[REDACTED]"),  # Google refresh tokens
    (re.compile(r"AIza[\w\-]{20,}"), "AIza[REDACTED]"),  # Google API keys
    (re.compile(r"(?i)\b(bearer)\s+[\w\-.~+/]+=*"), r"\1 [REDACTED]"),
    (
        re.compile(
            r'(?i)("?(?:access_token|refresh_token|client_secret|id_token)"?\s*[:=]\s*"?)[^"\s,&]+'
        ),
        r"\1[REDACTED]",
    ),
    (re.compile(r"(?i)\b((?:key|code|token)=)[^&\s]+"), r"\1[REDACTED]"),
]


def redact(text: str) -> str:
    for pattern, repl in _PATTERNS:
        text = pattern.sub(repl, text)
    return text


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        record.msg = redact(message)
        record.args = ()
        return True


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        # The formatter appends exception text after filters have run.
        return redact(super().format(record))


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stderr)  # never stdout
    handler.setFormatter(RedactingFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    handler.addFilter(RedactingFilter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # httpx logs full URLs incl. ?key=
