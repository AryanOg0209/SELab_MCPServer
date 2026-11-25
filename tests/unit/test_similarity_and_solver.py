"""TQ-1: similarity scoring (FR-1.3, FR-2.3) and playlist constraint logic (FR-5.2, FR-5.8)."""

from dataclasses import replace

import pytest

from yt_mcp.config import DEFAULT_CHANNEL_WEIGHTS, DEFAULT_VIDEO_WEIGHTS
from yt_mcp.models import Channel, Video
from yt_mcp.services.playlist import canonical_hash, select_videos
from yt_mcp.services.similarity import (
    _combine,
    duration_similarity,
    rank_channels,
    rank_videos,
    size_similarity,
)


def vid(i, title, tags=(), cat="27", dur=600, views=0):
    return Video(
        id=i, title=title, tags=list(tags), category_id=cat, duration_seconds=dur, view_count=views
    )


def test_combine_renormalises_missing_features():
    w = {"text": 0.5, "tags": 0.5}
    assert _combine({"text": 0.8, "tags": None}, w) == 0.8
    assert _combine({"text": None, "tags": None}, w) == 0.0


def test_rank_videos_orders_by_relevance_and_explains():
    src = vid("src00000001", "Python decorators explained", ["python", "decorators"])
    good = vid("good0000001", "Python decorators tutorial", ["python", "decorators"])
    meh = vid("meh00000001", "Python lists", ["python"])
    off = vid("off00000001", "Sourdough bread baking", ["bread"], cat="26")
    ranked = rank_videos(src, [off, meh, good], DEFAULT_VIDEO_WEIGHTS, 0.05)
    assert [r.item_id for r in ranked][:2] == ["good0000001", "meh00000001"]
    assert all(0 <= r.score <= 1 for r in ranked)
    top = ranked[0]
    assert any("shared tag" in reason for reason in top.reasons)
    assert any("same category" in reason for reason in top.reasons)


def test_missing_tags_do_not_fail_and_are_explained():
    src = vid("src00000001", "Python file handling", tags=())
    cand = vid("cand0000001", "Python file handling with pathlib", tags=())
    ranked = rank_videos(src, [cand], DEFAULT_VIDEO_WEIGHTS, 0.0)
    assert ranked and ranked[0].components["tags"] is None
    assert any("tags unavailable" in r for r in ranked[0].reasons)


def test_duration_and_size_similarity():
    assert duration_similarity(600, 1200) == 0.5
    assert duration_similarity(None, 10) is None
    assert size_similarity(1000, 1000) == 1.0
    assert size_similarity(None, 1000) is None
    assert size_similarity(1_000, 1_000_000) == 0.0


def test_rank_channels_with_hidden_statistics():
    src = Channel(
        "UC" + "s" * 22,
        "ML Mentor",
        "machine learning neural networks",
        subscriber_count=None,
        topic_categories=["https://en.wikipedia.org/wiki/Technology"],
    )
    cand = Channel(
        "UC" + "c" * 22,
        "Data Dojo",
        "machine learning with python",
        subscriber_count=5000,
        topic_categories=["https://en.wikipedia.org/wiki/Technology"],
    )
    ranked = rank_channels(
        src, ["neural nets"], [(cand, ["machine learning basics"])], DEFAULT_CHANNEL_WEIGHTS, 0.0
    )
    assert ranked[0].components["size"] is None
    assert any("hidden" in r for r in ranked[0].reasons)


# ---- playlist solver ------------------------------------------------------------------


@pytest.mark.parametrize("target", [60, 600, 1200, 3600, 7200])
def test_selection_never_exceeds_total(target):
    cands = [
        (vid(f"v{i:010d}", "t", dur=d), 1.0 - i / 100)
        for i, d in enumerate([700, 650, 1200, 300, 45, 1500, 900, 240, 2000, 61])
    ]
    chosen, used = select_videos(cands, target)
    assert used <= target
    assert used == sum(v.duration_seconds for v, _ in chosen)


def test_selection_ignores_popularity():
    a = vid("aaaaaaaaaaa", "x", dur=600, views=10)
    b = vid("bbbbbbbbbbb", "x", dur=600, views=10_000_000)
    chosen1, _ = select_videos([(a, 0.5), (b, 0.5)], 600)
    chosen2, _ = select_videos(
        [(replace(a, view_count=10**9), 0.5), (replace(b, view_count=1), 0.5)], 600
    )
    assert [v.id for v, _ in chosen1] == [v.id for v, _ in chosen2] == ["aaaaaaaaaaa"]


def test_selection_prefers_relevance_then_fills():
    hi = vid("hi000000001", "x", dur=1000)
    lo_short = vid("lo000000001", "x", dur=200)
    lo_long = vid("lo000000002", "x", dur=900)
    chosen, used = select_videos([(lo_long, 0.2), (hi, 0.9), (lo_short, 0.3)], 1200)
    assert [v.id for v, _ in chosen] == ["hi000000001", "lo000000001"]
    assert used == 1200


def test_selection_skips_zero_duration():
    chosen, used = select_videos([(vid("live0000001", "x", dur=0), 1.0)], 600)
    assert chosen == [] and used == 0


def test_canonical_hash_is_order_independent_for_keys_but_detects_changes():
    a = {"x": 1, "videos": [{"video_id": "a"}]}
    b = {"videos": [{"video_id": "a"}], "x": 1}
    assert canonical_hash(a) == canonical_hash(b)
    assert canonical_hash(a) != canonical_hash({"x": 1, "videos": [{"video_id": "b"}]})
