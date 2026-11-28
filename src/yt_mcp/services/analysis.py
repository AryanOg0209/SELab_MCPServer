"""Engagement analysis of the user's own likes, subscriptions and playlists (FR-4).

FR-4.1  top channels, top categories, video-duration preferences
FR-4.2  monthly trends and period comparison using subscription dates and playlist-addition
        dates (like timestamps are not exposed by videos.list(myRating=like)); never presented
        as watch history or watch time
FR-4.3  missing/inaccessible data is labelled; every section says whether it is
        "app-computed" or "reported by YouTube"
"""

from __future__ import annotations

import statistics
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from ..context import AppContext
from ..quota import QuotaPlan, quota_workflow
from .signals import WATCH_HISTORY_NOTICE, collect_signals, no_data_response, plan_signals

APP = "app-computed"
YT = "reported by YouTube"


def _parse_ts(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _bucket(minutes: float) -> str:
    if minutes < 4:
        return "short (<4 min)"
    if minutes <= 20:
        return "medium (4-20 min)"
    return "long (>20 min)"


def _monthly(stamps: list[datetime]) -> dict[str, int]:
    counts = Counter(ts.strftime("%Y-%m") for ts in stamps)
    return dict(sorted(counts.items()))


def _compare(stamps: list[datetime], now: datetime, days: int) -> dict[str, Any]:
    cur_start = now - timedelta(days=days)
    prev_start = now - timedelta(days=2 * days)
    current = sum(1 for t in stamps if cur_start < t <= now)
    previous = sum(1 for t in stamps if prev_start < t <= cur_start)
    change = None if previous == 0 else round(100.0 * (current - previous) / previous, 1)
    return {
        "current_period": {
            "from": cur_start.date().isoformat(),
            "to": now.date().isoformat(),
            "count": current,
        },
        "previous_period": {
            "from": prev_start.date().isoformat(),
            "to": cur_start.date().isoformat(),
            "count": previous,
        },
        "change_percent": change,
    }


@quota_workflow
def analyze_engagement(ctx: AppContext, period_days: int = 90) -> dict[str, Any]:
    estimated = ctx.ledger.require(plan_signals(QuotaPlan()))
    sig = collect_signals(ctx)
    if sig.is_empty:
        return no_data_response(sig, "analysis")

    now = datetime.fromtimestamp(ctx.clock(), tz=UTC)
    content = sig.content_videos
    missing: list[str] = [
        f"{name}: {info['reason']}"
        for name, info in sig.sources.items()
        if info["status"] in ("unavailable", "partial")
    ]

    # FR-4.1 top channels / categories (from liked + playlist videos)
    top_channels = Counter(v.channel_title for v in content if v.channel_title).most_common(5)
    categories = Counter(v.category_name or "Unknown" for v in content).most_common(5)
    durations = [v.duration_minutes for v in content if v.duration_minutes]
    duration_pref: dict[str, Any] = {"source": APP, "videos_with_duration": len(durations)}
    if durations:
        buckets = Counter(_bucket(m) for m in durations)
        duration_pref.update(
            {
                "median_minutes": round(statistics.median(durations), 1),
                "mean_minutes": round(statistics.mean(durations), 1),
                "buckets": {
                    b: buckets.get(b, 0)
                    for b in ("short (<4 min)", "medium (4-20 min)", "long (>20 min)")
                },
                "preferred_bucket": buckets.most_common(1)[0][0],
            }
        )
    else:
        duration_pref["note"] = "No duration data available."

    # FR-4.2 trends from timestamps YouTube actually reports
    sub_ts = [t for t in (_parse_ts(s.subscribed_at) for s in sig.subscriptions) if t]
    add_ts = [t for t in (_parse_ts(i.added_at) for i, _ in sig.playlist_entries) if t]
    trends = {
        "source": APP + " from timestamps " + YT,
        "coverage": "Trends reflect available timestamps within the reported sample limits.",
        "subscriptions_with_timestamps": len(sub_ts),
        "playlist_additions_with_timestamps": len(add_ts),
        "subscriptions_by_month": _monthly(sub_ts),
        "playlist_additions_by_month": _monthly(add_ts),
        "period_comparison": {
            "period_days": period_days,
            "new_subscriptions": _compare(sub_ts, now, period_days),
            "playlist_additions": _compare(add_ts, now, period_days),
        },
        "likes": "Like timestamps are not exposed by the API, so likes are not trended.",
    }

    return {
        "status": "ok",
        "notice": WATCH_HISTORY_NOTICE,
        "summary": {
            "liked_videos_analysed": len(sig.liked),
            "subscriptions_analysed": len(sig.subscriptions),
            "playlists_analysed": len(sig.playlists),
            "playlist_items_analysed": len(sig.playlist_entries),
            "source": APP,
        },
        "top_channels": {
            "source": APP + " (counts of liked and playlist videos per channel)",
            "items": [{"channel": c, "videos": n} for c, n in top_channels],
        },
        "top_categories": {
            "source": APP + " (category IDs " + YT + ")",
            "items": [{"category": c, "videos": n} for c, n in categories],
        },
        "duration_preferences": duration_pref,
        "trends": trends,
        "subscriptions": {
            "source": YT,
            "items": [
                {"channel": s.title, "subscribed_at": s.subscribed_at}
                for s in sig.subscriptions[:20]
            ],
        },
        "playlists": {
            "source": YT,
            "items": [
                {"title": p.title, "item_count": p.item_count, "privacy": p.privacy_status}
                for p in sig.playlists[:20]
            ],
        },
        "data_availability": {"sources": sig.sources, "missing_or_inaccessible": missing},
        "quota_estimate": estimated,
    }
