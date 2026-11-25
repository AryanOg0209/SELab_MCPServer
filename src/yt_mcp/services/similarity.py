"""Local similarity scoring for videos (FR-1.3) and channels (FR-2.2, FR-2.3). ADR-004.

score = sum(w_f * s_f for available features f) / sum(w_f for available features f)

Features that cannot be computed (no tags, unknown category, missing duration, hidden
subscriber counts) are skipped and the remaining weights are renormalised, so missing data
never causes failure (FR-1.3, FR-2.3). Scores are application-computed, not YouTube scores
(SRS 5.5).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..durations import seconds_to_minutes
from ..models import Channel, Video
from .text import TfidfModel, cosine, jaccard, shared_terms, tokenize

SCORE_LABEL = "application-computed similarity (0-1); not a YouTube metric"


@dataclass
class Scored:
    item_id: str
    score: float
    components: dict[str, float | None]
    reasons: list[str] = field(default_factory=list)


def _combine(components: dict[str, float | None], weights: dict[str, float]) -> float:
    total_w = sum(weights[k] for k, v in components.items() if v is not None and k in weights)
    if total_w <= 0:
        return 0.0
    raw = sum(weights[k] * v for k, v in components.items() if v is not None and k in weights)
    return round(raw / total_w, 4)


def video_doc(video: Video) -> list[str]:
    # Title is repeated so it weighs more than a long description.
    return tokenize(video.title) * 2 + tokenize(video.description) + tokenize(" ".join(video.tags))


def duration_similarity(a: int | None, b: int | None) -> float | None:
    if not a or not b:
        return None
    return round(min(a, b) / max(a, b), 4)


def rank_videos(
    source: Video, candidates: list[Video], weights: dict[str, float], min_score: float
) -> list[Scored]:
    docs = {v.id: video_doc(v) for v in [source, *candidates]}
    model = TfidfModel(docs.values())
    src_vec = model.vector(docs[source.id])
    src_tags = {t.lower() for t in source.tags}
    results: list[Scored] = []
    for cand in candidates:
        vec = model.vector(docs[cand.id])
        text = round(cosine(src_vec, vec), 4)
        cand_tags = {t.lower() for t in cand.tags}
        tags = round(jaccard(src_tags, cand_tags), 4) if src_tags and cand_tags else None
        category = (
            (1.0 if cand.category_id == source.category_id else 0.0)
            if source.category_id and cand.category_id
            else None
        )
        duration = duration_similarity(source.duration_seconds, cand.duration_seconds)
        comps = {"text": text, "tags": tags, "category": category, "duration": duration}
        score = _combine(comps, weights)
        if score < min_score:
            continue
        reasons = []
        terms = shared_terms(src_vec, vec)
        if terms:
            reasons.append("shares key terms: " + ", ".join(terms))
        if tags:
            common = sorted(src_tags & cand_tags)[:5]
            reasons.append(f"{len(src_tags & cand_tags)} shared tag(s): " + ", ".join(common))
        elif tags is None:
            reasons.append("tags unavailable for comparison (scored without tags)")
        if category == 1.0 and cand.category_name:
            reasons.append(f"same category ({cand.category_name})")
        if duration is not None and duration >= 0.6:
            reasons.append(
                f"similar length ({seconds_to_minutes(cand.duration_seconds)} vs "
                f"{seconds_to_minutes(source.duration_seconds)} min)"
            )
        results.append(Scored(cand.id, score, comps, reasons))
    results.sort(key=lambda s: (-s.score, s.item_id))
    return results


def channel_doc(channel: Channel, recent_titles: list[str]) -> list[str]:
    return (
        tokenize(channel.title) * 2
        + tokenize(channel.description)
        + tokenize(channel.keywords) * 2
        + tokenize(" ".join(recent_titles))
    )


def size_similarity(a: int | None, b: int | None) -> float | None:
    """Similarity of audience size on a log scale; None if either count is hidden."""
    if a is None or b is None or a <= 0 or b <= 0:
        return None
    return round(1.0 - min(1.0, abs(math.log10(a) - math.log10(b)) / 3.0), 4)


def _topics(channel: Channel) -> set[str]:
    return {t.rsplit("/", 1)[-1].lower() for t in channel.topic_categories}


def rank_channels(
    source: Channel,
    source_recent: list[str],
    candidates: list[tuple[Channel, list[str]]],
    weights: dict[str, float],
    min_score: float,
) -> list[Scored]:
    docs = {source.id: channel_doc(source, source_recent)}
    for ch, recent in candidates:
        docs[ch.id] = channel_doc(ch, recent)
    model = TfidfModel(docs.values())
    src_vec = model.vector(docs[source.id])
    src_topics = _topics(source)
    results: list[Scored] = []
    for ch, _recent in candidates:
        vec = model.vector(docs[ch.id])
        text = round(cosine(src_vec, vec), 4)
        ch_topics = _topics(ch)
        topics = round(jaccard(src_topics, ch_topics), 4) if src_topics and ch_topics else None
        size = size_similarity(source.subscriber_count, ch.subscriber_count)
        comps = {"text": text, "topics": topics, "size": size}
        score = _combine(comps, weights)
        if score < min_score:
            continue
        reasons = []
        terms = shared_terms(src_vec, vec)
        if terms:
            reasons.append("similar content themes: " + ", ".join(terms))
        if topics:
            common = sorted(src_topics & ch_topics)
            reasons.append(
                "shared YouTube topic categories: " + ", ".join(common).replace("_", " ")
            )
        if size is None:
            reasons.append("subscriber statistics hidden or unavailable (size not compared)")
        elif size >= 0.7:
            reasons.append("comparable audience size")
        results.append(Scored(ch.id, score, comps, reasons))
    results.sort(key=lambda s: (-s.score, s.item_id))
    return results
