---
title: TF-IDF and cosine similarity
type: research
status: distilled
created: 2026-11-25
updated: 2026-11-25
authors: [Kabir Ahuja]
tags: [similarity, algorithm]
requirements: [FR-1, FR-2, FR-3, FR-5, TQ-1]
sources: [https://scikit-learn.org/stable/modules/feature_extraction.html#tfidf-term-weighting, https://nlp.stanford.edu/IR-book/html/htmledition/tf-idf-weighting-1.html]
ai_assisted: true
---
# TF-IDF and cosine similarity

## Key points

- **TF-IDF** weights a term by how often it appears in a document (TF) and how rare it is across the corpus (IDF).
- Sublinear TF `1 + ln(count)` stops long descriptions dominating through repetition.
- Smoothed IDF `ln((1 + N) / (1 + df)) + 1` (scikit-learn default) avoids division by zero and keeps every weight positive.
- After L2-normalising the vectors, **cosine similarity** is just the dot product: 1 means the same direction and 0 means no shared terms.
- With a corpus of tens of documents (the source plus candidates), IDF is fitted per request. That is cheap and means "python" is down-weighted when every candidate mentions it.
- The terms contributing most to the dot product make good human-readable reasons ("shares key terms: decorators, closures").

## Implications for YT-MCP

- Implemented from scratch in `services/text.py` (about 60 lines) so every team member can explain it, with no scikit-learn dependency.
- Title tokens are counted twice so titles outweigh long descriptions.
- Final score = weighted combination of text cosine, tag Jaccard, category match and duration ratio. Weights are renormalised when a feature is missing, so missing tags never fail ([[FR-1]]).
- Weights and thresholds are tuned on fixtures (ADR-004).

## Related requirements

[[FR-1]] [[FR-2]] [[FR-3]] [[FR-5]] [[TQ-1]]

## Sources

- https://scikit-learn.org/stable/modules/feature_extraction.html#tfidf-term-weighting
- https://nlp.stanford.edu/IR-book/html/htmledition/tf-idf-weighting-1.html
