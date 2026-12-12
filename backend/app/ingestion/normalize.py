"""Content normalization and deduplication utilities.

Provides functions to clean extracted text, normalize whitespace,
remove repetitive content, and compute a simple fingerprint for
deduplication across sources.
"""

import re


def normalize_whitespace(text: str) -> str:
    """Collapse runs of whitespace into single spaces, trim edges."""
    return re.sub(r"\s+", " ", text).strip()


def strip_markup_residue(text: str) -> str:
    """Remove leftover HTML-like artifacts that sometimes survive extraction.

    e.g. "&#160;", "&amp;", stray angle brackets.
    """
    text = re.sub(r"\s*&\w+;\s*", " ", text)  # HTML entities
    text = re.sub(r"\s*<\s*/?\s*[^>]+\s*>\s*", " ", text)  # residual tags
    return normalize_whitespace(text)


def simple_dedup_fingerprint(text: str, size: int = 128) -> str:
    """Compute a quick 'fingerprint' hash for approximate deduplication.

    Uses a rolling hash over word-level n-grams (window=3) and returns
    a hex string of the given *size* (must be even).  Not cryptographically
    secure; intended only for quick equality checks within a source list.
    """
    if not text:  # pragma: no cover
        return "0" * size
    words = text.split()
    if len(words) < 3:  # pragma: no cover
        return hash(text) % (2**size)  # type: ignore[return-value]
    # Simple rolling hash over word n-grams
    h = 0
    for i in range(len(words) - 2):
        ngram = " ".join(words[i : i + 3])
        h = (h * 31 + hash(ngram)) % (2**32)
    return format(h, f"0{size}x")


def normalize_content_for_ingest(raw_text: str) -> dict:
    """Produce a normalized dict from raw extracted text.

    Returns keys: 'clean', 'fingerprint', 'char_count'.
    """
    clean = strip_markup_residue(raw_text)
    clean = normalize_whitespace(clean)
    fp = simple_dedup_fingerprint(clean)
    return {
        "clean": clean,
        "fingerprint": fp,
        "char_count": len(clean),
    }
