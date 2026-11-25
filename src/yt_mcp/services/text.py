"""Tokenisation, TF-IDF and cosine similarity (FR-1.3, FR-2.2, FR-5.2, ADR-004).

Implemented from scratch (no scikit-learn) so every step is explainable in review:

  tf(t, d)   = 1 + ln(count of t in d)                (sublinear term frequency)
  idf(t)     = ln((1 + N) / (1 + df(t))) + 1          (smoothed, as in scikit-learn)
  w(t, d)    = tf(t, d) * idf(t), then the vector is L2-normalised
  cosine     = sum over shared terms of w(t, a) * w(t, b)   (vectors are unit length)
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable

_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
# URLs, emails and @mentions in descriptions are links, not topic words (DEF-005).
_NOISE_RE = re.compile(
    r"(?:https?://|www\.)\S+|\S+@\S+\.\S+|@\w+|\b\w+\.(?:com|be|ly|gg|io|in|org)\S*", re.I
)

# Link and social-media boilerplate that survives URL stripping (DEF-005).
LINK_NOISE = frozenset(
    [
        "http",
        "https",
        "www",
        "com",
        "youtu",
        "youtube",
        "org",
        "net",
        "ly",
        "bit",
        "click",
        "link",
        "links",
        "subscribe",
        "instagram",
        "facebook",
        "twitter",
        "telegram",
        "discord",
        "whatsapp",
        "linkedin",
        "tiktok",
        "follow",
        "join",
        "channel",
        "playlist",
        "video",
        "videos",
        "watch",
        "shorts",
        "short",
    ]
)

# Small English stop-word list plus YouTube boilerplate words that carry no topic signal.
STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "for",
        "from",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "our",
        "so",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "was",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
        "yours",
        "my",
        "me",
        "about",
        "all",
        "any",
        "can",
        "do",
        "does",
        "did",
        "done",
        "just",
        "more",
        "most",
        "new",
        "not",
        "now",
        "only",
        "other",
        "out",
        "over",
        "own",
        "same",
        "should",
        "some",
        "such",
        "too",
        "very",
        "via",
        "vs",
        "up",
        "down",
        "off",
        "again",
        "also",
        "get",
        "got",
        "here",
        "make",
        "made",
        "way",
        "ways",
        "using",
        "use",
        "used",
        "one",
        "two",
        "three",
        "first",
        "part",
        "ep",
        "episode",
        "video",
        "videos",
        "channel",
        "subscribe",
        "like",
        "comment",
        "watch",
        "full",
        "official",
        "hd",
        "4k",
        "shorts",
        "short",
        "minutes",
        "minute",
    ]
)


def tokenize(text: str | None) -> list[str]:
    if not text:
        return []
    tokens = []
    for raw in _TOKEN_RE.findall(_NOISE_RE.sub(" ", text).lower()):
        if len(raw) < 2 or raw.isdigit() or raw in STOPWORDS or raw in LINK_NOISE:
            continue
        tokens.append(raw)
    return tokens


Vector = dict[str, float]


class TfidfModel:
    """Fit IDF weights over a small corpus (source + candidates) and vectorise documents."""

    def __init__(self, documents: Iterable[list[str]]):
        docs = list(documents)
        self.n_docs = len(docs)
        df: Counter = Counter()
        for tokens in docs:
            df.update(set(tokens))
        self.idf = {
            term: math.log((1 + self.n_docs) / (1 + count)) + 1.0 for term, count in df.items()
        }
        self._default_idf = math.log(1 + self.n_docs) + 1.0  # unseen term

    def vector(self, tokens: list[str]) -> Vector:
        counts = Counter(tokens)
        vec = {
            t: (1.0 + math.log(c)) * self.idf.get(t, self._default_idf) for t, c in counts.items()
        }
        norm = math.sqrt(sum(w * w for w in vec.values()))
        return {t: w / norm for t, w in vec.items()} if norm else {}


def cosine(a: Vector, b: Vector) -> float:
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    return max(0.0, min(1.0, sum(w * b.get(t, 0.0) for t, w in a.items())))


def shared_terms(a: Vector, b: Vector, k: int = 4) -> list[str]:
    """Terms contributing most to the cosine score (used in 'why similar' reasons)."""
    contrib = {t: w * b[t] for t, w in a.items() if t in b}
    return [t for t, _ in sorted(contrib.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]


def top_terms(vec: Vector, k: int = 6) -> list[str]:
    return [t for t, _ in sorted(vec.items(), key=lambda kv: (-kv[1], kv[0]))[:k]]


def centroid(vectors: list[Vector]) -> Vector:
    """Average of unit vectors, re-normalised (used for the FR-3 interest profile)."""
    total: Counter = Counter()
    for v in vectors:
        total.update(v)
    norm = math.sqrt(sum(w * w for w in total.values()))
    return {t: w / norm for t, w in total.items()} if norm else {}


def build_search_query(title: str, tags: list[str], max_terms: int = 6) -> str:
    """Build a safe search query from untrusted metadata (NFR-6).

    Only plain word tokens are kept, so search operators such as ``-`` or ``|`` and any
    instruction-like punctuation in titles cannot alter the request.
    """
    terms: list[str] = []
    for token in tokenize(title) + [t for tag in tags[:3] for t in tokenize(tag)]:
        if token not in terms:
            terms.append(token)
        if len(terms) >= max_terms:
            break
    return " ".join(terms)


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)
