"""PDF text extraction adapter using PyPDF2.

Extracts text from PDF files, handling multi-page documents and basic
layout extraction. Falls back to plain text extraction when advanced
layout analysis is not available.
"""

import io

try:
    import PyPDF2
except ImportError:  # pragma: no cover
    PyPDF2 = None  # type: ignore


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract text from PDF bytes using PyPDF2.

    Returns the concatenated text from all pages, with newlines between
    pages. If PyPDF2 cannot parse the PDF, returns an empty string.
    """
    if not PyPDF2:  # pragma: no cover
        return ""

    try:
        reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
        texts: list[str] = []
        for page in reader.pages:
            try:
                t = page.extract_text()
                if t:
                    texts.append(t.strip())
            except Exception:  # broad guard for per-page failures
                continue
        return "\n\n".join(texts)
    except Exception:  # pragma: no cover
        return ""


def detect_pdf_version(file_bytes: bytes) -> str | None:
    """Detect the PDF version string from the header byte sequence."""
    if file_bytes.startswith(b"%PDF-"):  # type: ignore
        # Grab the version number after %PDF-
        header = file_bytes.split(b"\n")[0]
        # e.g., %PDF-1.4
        return header.decode("ascii", errors="replace")
    return None
