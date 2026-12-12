"""Web URL fetching and content extraction adapter.

Fetches HTML from a given URL, strips boilerplate, and returns clean text
content. Includes SSRF protection (blocking localhost/private IPs) as
defined in the M2B prompt.

Exported helpers:
- fetch_html: low-level HTTP GET with timeout and SSRF guard
- extract_main_text: strips navigation/footers using heuristics
- fetch_and_extract: convenience that calls both
"""

import re

import requests
from bs4 import BeautifulSoup

# --- SSRF-protected fetch ---

SCHEMES_ALLOWED = {"http", "https"}
BLOCKED_HOSTS = {"localhost", "127.0.0.1", "::1"}
BLOCKED_PREFIXES = ("10.", "172.16.", "172.31.", "192.168.")


def _is_blocked_host(hostname: str) -> bool:
    """Return True if the hostname should be blocked for SSRF safety."""
    if hostname in BLOCKED_HOSTS:
        return True
    for prefix in BLOCKED_PREFIXES:
        if hostname.startswith(prefix):
            return True
    return False


def fetch_html(url: str, timeout: float = 15.0) -> tuple[str | None, str | None]:
    """Fetch HTML from *url* with SSRF protection.

    Returns (html_text, error_msg).  error_msg is None on success.
    """
    try:
        parsed = requests.utils.urlparse(url)
        if parsed.scheme not in SCHEMES_ALLOWED:
            return None, f"Unsupported scheme {parsed.scheme}"
        if _is_blocked_host(parsed.hostname or ""):
            return None, "Blocked localhost/private host (SSRF protection)"
        resp = requests.get(url, timeout=timeout, headers={"User-Agent": "Cranberry/1.0"})
        resp.raise_for_status()
        return resp.text, None
    except Exception as exc:  # noqa: BLE001
        return None, str(exc)


def _strip_node(node: BeautifulSoup) -> None:
    """Remove a node and its children from the soup (in-place)."""
    node.decompose()


def extract_main_text(html: str, max_chars: int = 50000) -> str:
    """Extract the main readable text from HTML using heuristics.

    Removes typical boilerplate: <nav>, <footer>, <script>, <style>,
    and elements with common class names related to navigation/advertising.
    Returns up to *max_chars* of clean text.
    """
    if not html:  # pragma: no cover
        return ""
    soup = BeautifulSoup(html, "html.parser")

    # Remove script and style elements
    for element in soup(["script", "style", "header", "nav", "footer"]):
        _strip_node(element)

    # Remove elements with common boilerplate classes/ids
    for selector in [
        ".ads",
        ".advertisement",
        ".sidebar",
        ".navigation",
        "#main-nav",
        "#side-bar",
        "#footer",
        "#header",
    ]:
        for match in soup.select(selector):
            _strip_node(match)

    # Get text, normalising whitespace
    text = soup.get_text(" ")
    text = re.sub(r"\s+", " ", text)
    text = text.strip()
    return text[:max_chars]


def fetch_and_extract(url: str, timeout: float = 15.0) -> tuple[str | None, str | None]:
    """Fetch *url* and return its main textual content.

    Returns (text, error_msg).  On success, error_msg is None and text
    contains the extracted main content (up to 50k characters).
    """
    html, err = fetch_html(url, timeout=timeout)
    if err:
        return None, err
    text = extract_main_text(html)
    return (text if text else None, None)
