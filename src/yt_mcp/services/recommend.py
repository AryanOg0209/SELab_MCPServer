"""Personalised recommendations from likes, subscriptions and playlists (FR-3).

1. Collect signals (OAuth). If none are usable -> informative no-data response (FR-3.3).
2. Build an interest profile: TF-IDF centroid of liked + playlist videos (or subscribed
   channel names when no video signals exist).
3. Search for the two strongest topic queries, drop videos the user already liked/saved.
4. Score = 0.75 * cosine(profile, video) + 0.15 * subscribed-channel + 0.10 * liked-category.
   Each recommendation carries short explanations (FR-3.2).
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..context import AppContext
from ..quota import QuotaPlan, quota_workflow
from .discovery import UNTRUSTED_NOTICE
from .signals import WATCH_HISTORY_NOTICE, collect_signals, no_data_response, plan_signals
from .similarity import SCORE_LABEL, video_doc
from .text import TfidfModel, centroid, cosine, shared_terms, tokenize, top_terms

SEARCH_PER_QUERY = 25
W_TEXT, W_SUBSCRIBED, W_CATEGORY = 0.75, 0.15, 0.10


@quota_workflow
def recommend_videos(ctx: AppContext, max_results: int = 10) -> dict[str, Any]:
    plan = plan_signals(QuotaPlan()).add("search.list", 2).add("videos.list", 1)
    estimated = ctx.ledger.require(plan)

    sig = collect_signals(ctx)
    if sig.is_empty:
        return no_data_response(sig, "recommendations")

    content = sig.content_videos
    subscribed = {s.channel_id: s.title for s in sig.subscriptions}
    known_ids = {v.id for v in content} | {i.video_id for i, _ in sig.playlist_entries}

    profile_docs = [video_doc(v) for v in content]
    if not profile_docs:  # only subscriptions available
        profile_docs = [tokenize(title) for title in subscribed.values()]
    base_model = TfidfModel(profile_docs)
    interest_terms = top_terms(centroid([base_model.vector(d) for d in profile_docs]), 6)
    queries = [q for q in (" ".join(interest_terms[:3]), " ".join(interest_terms[3:6])) if q]

    candidate_ids: list[str] = []
    for q in queries:
        for vid in ctx.provider.search_videos(q, SEARCH_PER_QUERY, cache_result=False):
            if vid not in known_ids and vid not in candidate_ids:
                candidate_ids.append(vid)
    candidates = (
        [v for v in ctx.provider.get_videos(candidate_ids) if v.is_available]
        if candidate_ids
        else []
    )

    model = TfidfModel(profile_docs + [video_doc(v) for v in candidates])
    profile = centroid([model.vector(d) for d in profile_docs])
    liked_categories = Counter(v.category_id for v in content if v.category_id)
    top_cats = {c for c, _ in liked_categories.most_common(2)}

    scored = []
    for v in candidates:
        vec = model.vector(video_doc(v))
        text = cosine(profile, vec)
        sub = 1.0 if v.channel_id in subscribed else 0.0
        cat = 1.0 if v.category_id in top_cats else 0.0
        score = round(W_TEXT * text + W_SUBSCRIBED * sub + W_CATEGORY * cat, 4)
        reasons = []
        terms = shared_terms(profile, vec, 3)
        if terms:
            reasons.append("matches interests from your likes/playlists: " + ", ".join(terms))
        if sub:
            reasons.append(f"from a channel you subscribe to ({subscribed[v.channel_id]})")
        if cat and v.category_name:
            reasons.append(f"in a category you often like ({v.category_name})")
        if score > 0:
            scored.append(
                (score, v, reasons, {"text": round(text, 4), "subscribed": sub, "category": cat})
            )
    scored.sort(key=lambda t: (-t[0], t[1].id))

    results = []
    for score, v, reasons, comps in scored[:max_results]:
        item = v.to_public()
        item.update({"relevance": score, "score_components": comps, "why_recommended": reasons})
        results.append(item)

    top_channels = Counter(v.channel_title for v in content).most_common(5)
    return {
        "status": "ok",
        "recommendations": results,
        "result_count": len(results),
        "interest_profile": {
            "top_terms": interest_terms,
            "top_channels_in_likes_and_playlists": [
                {"channel": c, "count": n} for c, n in top_channels
            ],
            "subscribed_channels_considered": len(subscribed),
        },
        "signal_sources": sig.sources,
        "notice": WATCH_HISTORY_NOTICE,
        "score_label": SCORE_LABEL.replace("similarity", "relevance"),
        "quota_estimate": estimated,
        "untrusted_text_notice": UNTRUSTED_NOTICE,
    }
