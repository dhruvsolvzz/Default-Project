"""Simple embedding utilities for ingestion pipeline.

Provides a real sentence-transformers-based embedding function as the
default, with a deterministic fallback (feature hashing) for when a
transformers model is unavailable or too heavy.  The interchange point
is :func:`embed_text` / :func:`embed_batch` — swap the implementation
without changing the surrounding pipeline code (Qdrant store, ingestion
endpoints, etc.).

Default model: ``all-MiniLM-L6-v2`` ( ~87 MB, 384 dims, fast CPU ).
"""

from __future__ import annotations

import hashlib
import re

import numpy as np

# ---------------------------------------------------------------------------
# Real embedding model (sentence-transformers)
# ---------------------------------------------------------------------------

try:
    from sentence_transformers import SentenceTransformer

    _MODEL = SentenceTransformer("all-MiniLM-L6-v2")
    _DIM = _MODEL.get_sentence_embedding_dimension()
    _HAS_ST = True

except Exception:  # pragma: no cover – fallback when deps missing
    _MODEL = None  # type: ignore
    _DIM = 256
    _HAS_ST = False

# ---------------------------------------------------------------------------
# Deterministic fallback (feature hashing) – identical API, used when
# sentence-transformers cannot be loaded.
# ---------------------------------------------------------------------------

_VOCAB_SIZE = 256  # size of the binary feature vector


def _word_ngrams(text: str, n: int = 3) -> list[str]:
    """Extract word-level n-grams from *text*."""
    words = text.split()
    return [" ".join(words[i : i + n]) for i in range(max(0, len(words) - n + 1))]


def embed_text(text: str, dim: int = _DIM) -> list[float]:
    """Return a real-valued embedding vector for *text*.

    If sentence-transformers is available, the vector comes from
    ``all-MiniLM-L6-v2`` (dimension *dim* = 384).  Otherwise falls back
    to the deterministic feature-hashing version (dimension *dim* = 256
    default).

    The vector is normalized to [0, 1) floats.
    """
    if _HAS_ST:
        # Real model: encode and normalize
        vec = _MODEL.encode([text], normalize_embeddings=True)[0]
        # sentence-transformers already returns float lists; ensure correct dim
        if len(vec) != dim:
            # pad or truncate
            vec = list(vec[:dim]) + [0.0] * (dim - len(vec))
        return vec.tolist()

    # Deterministic fallback
    # Normalise text
    text_norm = re.sub(r"\s+", " ", text.strip()).lower()

    # Accumulator over n-grams
    acc = np.zeros(dim, dtype=np.int64)
    for gram in _word_ngrams(text_norm, n=3):
        idx = int(hashlib.md5(gram.encode()).hexdigest(), 16) % dim
        acc[idx] ^= 1  # toggle bit

    # Normalise to [0, 1) – if all bits are 0, return uniform(ish) values
    if acc.sum() == 0:
        return [0.5] * dim

    # Map int bits {0, 1} -> floats {0.0, 1.0} then scale
    floats = acc.astype(float) * 2 - 1  # -1 or 1
    # Map -1..1 -> 0..1
    floats = (floats + 1) / 2
    return floats.tolist()


def embed_batch(texts: list[str], dim: int = _DIM) -> list[list[float]]:
    """Embed a batch of texts, returning one vector per input string."""
    if _HAS_ST:
        # Batch encode with sentence-transformers
        vectors = _MODEL.encode(texts, normalize_embeddings=True)
        # Ensure consistent dimension
        result = []
        for v in vectors:
            if len(v) != dim:
                v = list(v[:dim]) + [0.0] * (dim - len(v))
            result.append(v.tolist())
        return result

    # Deterministic fallback
    return [embed_text(t, dim=dim) for t in texts]
