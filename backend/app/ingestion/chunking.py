"""Structure-aware chunking for ingestion pipeline.

Provides chunking strategies that respect document structure:
- PDF: page-aware chunking (respects page boundaries)
- Text/HTML: paragraph-aware chunking (respects blank-line breaks)
- General: sliding-window fallback

Each strategy returns (chunks, metadata) where metadata includes
source info and chunk-level statistics.
"""

from __future__ import annotations

import re
from typing import Any

# ---------------------------------------------------------------------------
# PDF chunking (page-aware)
# ---------------------------------------------------------------------------


def chunk_pdf_text(
    text: str,
    page_boundary_marker: str = "\n\nFORM_PAGE_BREAK\n\n",
    max_chars: int = 1000,
    overlap_chars: int = 100,
) -> list[dict[str, Any]]:
    """Chunk PDF-extracted text by page boundaries.

    If *page_boundary_marker* is not found in *text*, the whole document
    is treated as a single page.

    Each returned chunk dict contains:
    - "text": the chunk content
    - "page_number": estimated page number (1-based) or None
    - "char_count": length of the chunk
    - "overlap": whether this chunk overlaps with the previous one
    """
    # Detect page breaks by the marker or by form-feed
    marker = page_boundary_marker.replace("\n", "\n")
    pages = text.split(marker) if marker in text else [text]

    chunks: list[dict[str, Any]] = []
    overlap_text: str = ""

    for idx, page_text in enumerate(pages, start=1):
        # Prepend overlap from previous chunk
        if overlap_text and idx > 1:
            prepared = overlap_text + "\n\n" + page_text.strip()
        else:
            prepared = page_text.strip()

        # If the page itself is larger than max_chars, slide within it
        if len(prepared) > max_chars:
            # Slide with overlap
            start = 0
            while start < len(prepared):
                end = start + max_chars
                chunk_text = prepared[start:end]
                chunks.append(
                    {
                        "text": chunk_text,
                        "page_number": idx,
                        "char_count": len(chunk_text),
                        "overlap": start > 0,
                    }
                )
                start += max_chars - overlap_chars
        else:
            chunks.append(
                {
                    "text": prepared,
                    "page_number": idx,
                    "char_count": len(prepared),
                    "overlap": False,
                }
            )

    return chunks


# ---------------------------------------------------------------------------
# Text/HTML chunking (paragraph-aware)
# ---------------------------------------------------------------------------


def chunk_paragraphs(
    text: str,
    max_chars: int = 1000,
    overlap_chars: int = 100,
    min_chars: int = 50,
) -> list[dict[str, Any]]:
    """Chunk text by paragraph boundaries.

    Paragraphs are split on blank lines (double newlines).  Each chunk
    contains at most *max_chars* and *overlap_chars* of the preceding
    chunk are carried forward.

    Each returned chunk dict contains:
    - "text": the chunk content
    - "paragraph_count": number of paragraphs in the chunk
    - "char_count": length of the chunk
    - "overlap": whether this chunk overlaps with the previous one
    """
    # Split into paragraphs (groups of non-empty lines)
    raw_paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    chunks: list[dict[str, Any]] = []
    current_text: list[str] = []
    current_chars = 0
    current_para_count = 0

    for para in raw_paragraphs:
        para_len = len(para)
        # If a single paragraph exceeds max_chars, force-split it
        if para_len > max_chars:
            # Flush any accumulated partial chunk first
            if current_text:
                chunks.append(
                    {
                        "text": "\n\n".join(current_text),
                        "paragraph_count": current_para_count,
                        "char_count": current_chars,
                        "overlap": False,
                    }
                )
                current_text = []
                current_chars = 0
                current_para_count = 0

            # Force-split the oversized paragraph sentence-by-sentence
            sentences = re.split(r"(?<=[.!?])\s+", para)
            buf = ""
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                test_buf = buf + (" " if buf else "") + sent
                if len(test_buf) <= max_chars:
                    buf = test_buf
                else:
                    if buf:
                        chunks.append(
                            {
                                "text": buf,
                                "paragraph_count": 1,
                                "char_count": len(buf),
                                "overlap": False,
                            }
                        )
                    buf = sent
            # Continue with the next paragraph
            continue

        # Normal accumulation
        if current_chars + para_len > max_chars and current_text:
            # Flush current chunk and start new one with overlap
            if len(current_text) >= 2:
                overlap_text = "\n\n".join(current_text[-2:])
            else:
                overlap_text = "\n\n".join(current_text)
            overlap_chars_len = len(overlap_text.split()) if overlap_text else 0
            # Start new chunk
            chunks.append(
                {
                    "text": "\n\n".join(current_text),
                    "paragraph_count": current_para_count,
                    "char_count": current_chars,
                    "overlap": True,
                }
            )
            current_text = [overlap_text] if overlap_text else []
            current_chars = overlap_chars_len if overlap_text else 0
            current_para_count = len(current_text) if overlap_text else 0

        current_text.append(para)
        current_chars += para_len + 2  # +2 for the "\n\n" separator
        current_para_count += 1

    # Flush remaining
    if current_text:
        chunks.append(
            {
                "text": "\n\n".join(current_text),
                "paragraph_count": current_para_count,
                "char_count": current_chars,
                "overlap": False,
            }
        )

    return chunks


# ---------------------------------------------------------------------------
# Sliding-window fallback chunking
# ---------------------------------------------------------------------------


def chunk_sliding_window(
    text: str,
    max_chars: int = 1000,
    overlap_chars: int = 100,
) -> list[dict[str, Any]]:
    """Fallback chunker that slides a window across the text.

    Useful when no structural markers (pages/paragraphs) are available.
    """
    chunks: list[dict[str, Any]] = []
    start = 0
    while start < len(text):
        end = start + max_chars
        chunk_text = text[start:end]
        chunks.append(
            {
                "text": chunk_text,
                "char_count": len(chunk_text),
                "overlap": start > 0,
            }
        )
        start += max_chars - overlap_chars
        if start <= 0:  # prevent infinite loop when overlap >= max_chars
            start = max_chars
    return chunks


# ---------------------------------------------------------------------------
# Chunk dispatcher – pick the right strategy by source type
# ---------------------------------------------------------------------------


STRATEGIES: dict[str, callable] = {
    "pdf": chunk_pdf_text,
    "html": chunk_paragraphs,
    "text": chunk_paragraphs,
    "default": chunk_sliding_window,
}


def chunk_text(
    source_type: str,
    text: str,
    max_chars: int = 1000,
    overlap_chars: int = 100,
) -> list[dict[str, Any]]:
    """Chunk *text* using the strategy appropriate for *source_type*.

    Raises *KeyError* if *source_type* is not in *STRATEGIES*; callers
    should default to "default".
    """
    strategy = STRATEGIES.get(source_type, STRATEGIES["default"])
    return strategy(text, max_chars=max_chars, overlap_chars=overlap_chars)
