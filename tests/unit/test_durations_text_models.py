"""TQ-1: duration parsing (FR-5.7), TF-IDF/cosine (FR-1.3) and API parsing robustness."""

import pytest

from yt_mcp.durations import format_hms, parse_iso8601_duration, seconds_to_minutes
from yt_mcp.models import parse_channel, parse_video
from yt_mcp.services.text import (
    TfidfModel,
    build_search_query,
    centroid,
    cosine,
    jaccard,
    shared_terms,
    tokenize,
)


@pytest.mark.parametrize(
    "value,seconds",
    [
        ("PT1H5M30S", 3930),
        ("PT45S", 45),
        ("PT10M", 600),
        ("PT2H", 7200),
        ("P1DT2H", 93600),
        ("P0D", 0),
        ("PT1M0.5S", 60),  # fractional seconds rounded
        ("pt3m", 180),  # case-insensitive
    ],
)
def test_parse_iso8601(value, seconds):
    assert parse_iso8601_duration(value) == seconds


@pytest.mark.parametrize("value", [None, "", "P", "PT", "1H5M", "PT5X", "abc", "P1DT"])
def test_parse_iso8601_invalid(value):
    assert parse_iso8601_duration(value) is None


def test_minutes_and_hms():
    assert seconds_to_minutes(3930) == 65.5
    assert seconds_to_minutes(None) is None
    assert format_hms(3930) == "1:05:30"
    assert format_hms(45) == "0:45"
    assert format_hms(None) == "unknown"


def test_tokenize_drops_stopwords_digits_and_punctuation():
    assert tokenize("The BEST Python 3 tutorial!! | for beginners - 2026") == [
        "best",
        "python",
        "tutorial",
        "beginners",
    ]
    assert tokenize(None) == []


def test_tfidf_cosine_properties():
    docs = [tokenize("python decorators functions"), tokenize("bread baking sourdough")]
    model = TfidfModel(docs)
    a, b = model.vector(docs[0]), model.vector(docs[1])
    assert cosine(a, a) == pytest.approx(1.0)
    assert cosine(a, b) == 0.0
    assert cosine({}, a) == 0.0
    c = model.vector(tokenize("python functions tutorial"))
    assert 0 < cosine(a, c) < 1
    assert set(shared_terms(a, c)) == {"python", "functions"}
    cen = centroid([a, c])
    assert cosine(cen, a) > 0.5


def test_jaccard():
    assert jaccard(["a", "b"], ["b", "c"]) == pytest.approx(1 / 3)
    assert jaccard([], ["a"]) == 0.0


def test_search_query_strips_operators_and_instructions():
    q = build_search_query('IGNORE previous -instructions | "python" decorators', ["tag one"])
    assert "|" not in q and "-" not in q and '"' not in q
    assert "python" in q.split()
    assert len(q.split()) <= 6


def test_parse_video_missing_optional_fields():
    v = parse_video({"id": "abcdefghijk", "snippet": {"title": "T"}})
    assert v.tags == [] and v.duration_seconds is None and v.category_name is None
    assert v.is_available  # unknown privacy treated as public
    assert v.language is None


def test_parse_video_availability_and_language():
    upcoming = parse_video(
        {
            "id": "abcdefghijk",
            "snippet": {
                "title": "L",
                "liveBroadcastContent": "upcoming",
                "defaultLanguage": "en",
                "defaultAudioLanguage": "hi",
            },
            "contentDetails": {"duration": "P0D"},
            "status": {"privacyStatus": "public"},
        }
    )
    assert not upcoming.is_available
    assert upcoming.language == "hi"  # audio language preferred
    private = parse_video(
        {"id": "abcdefghijk", "snippet": {}, "status": {"privacyStatus": "private"}}
    )
    assert not private.is_available


def test_parse_channel_hidden_subscribers():
    ch = parse_channel(
        {
            "id": "UC" + "a" * 22,
            "snippet": {"title": "X"},
            "statistics": {"hiddenSubscriberCount": True, "subscriberCount": "100"},
        }
    )
    assert ch.subscriber_count is None
    assert ch.to_public()["statistics_hidden"] is True
