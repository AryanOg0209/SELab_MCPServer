"""ISO 8601 duration parsing (FR-5.7).

YouTube returns ``contentDetails.duration`` as an ISO 8601 duration such as ``PT1H5M30S``
(or ``P1DT2H`` for very long streams, ``P0D`` for upcoming live streams).
"""

from __future__ import annotations

import re

_DURATION_RE = re.compile(
    r"^P(?:(?P<weeks>\d+)W)?(?:(?P<days>\d+)D)?"
    r"(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+(?:\.\d+)?)S)?)?$"
)


def parse_iso8601_duration(value: str | None) -> int | None:
    """Return the duration in whole seconds, or ``None`` if missing/unparseable.

    >>> parse_iso8601_duration("PT1H5M30S")
    3930
    >>> parse_iso8601_duration("PT45S")
    45
    """
    if not value or not isinstance(value, str):
        return None
    text = value.strip().upper()
    match = _DURATION_RE.match(text)
    if not match or text in ("P", "PT") or text.endswith("T"):
        return None
    parts = {k: float(v) if v else 0.0 for k, v in match.groupdict().items()}
    total = (
        parts["weeks"] * 7 * 86400
        + parts["days"] * 86400
        + parts["hours"] * 3600
        + parts["minutes"] * 60
        + parts["seconds"]
    )
    return int(round(total))


def seconds_to_minutes(seconds: int | None) -> float | None:
    """Convert seconds to minutes rounded to 2 decimals (used for every duration constraint)."""
    if seconds is None:
        return None
    return round(seconds / 60.0, 2)


def format_hms(seconds: int | None) -> str:
    if seconds is None:
        return "unknown"
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
