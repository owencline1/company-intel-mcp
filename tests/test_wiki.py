"""Tests for company_intel.tools.wiki — wikipedia-api is mocked."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from company_intel.tools.wiki import get_company_history


def _wiki_with_page(
    exists: bool,
    title: str = "NVIDIA",
    summary: str = "NVIDIA Corporation, founded in 1993, is a technology company.",
    url: str = "https://en.wikipedia.org/wiki/NVIDIA",
) -> MagicMock:
    page = MagicMock()
    page.exists.return_value = exists
    page.title = title
    page.summary = summary
    page.fullurl = url
    wiki = MagicMock()
    wiki.page.return_value = page
    return wiki


def test_found_page_returns_summary():
    with patch(
        "company_intel.tools.wiki.wikipediaapi.Wikipedia",
        return_value=_wiki_with_page(True),
    ):
        result = get_company_history("NVIDIA")
    assert result["found"] is True
    assert result["title"] == "NVIDIA"
    assert "founded in 1993" in result["summary"]
    assert result["url"].startswith("https://en.wikipedia.org")
    assert result["error"] is None


def test_missing_page_returns_error():
    with patch(
        "company_intel.tools.wiki.wikipediaapi.Wikipedia",
        return_value=_wiki_with_page(False),
    ):
        result = get_company_history("Nonexistent Co")
    assert result["found"] is False
    assert result["summary"] is None
    assert result["title"] is None
    assert "No Wikipedia page" in result["error"]


def test_summary_is_truncated_at_word_boundary():
    long_summary = "word " * 1000  # 5000 chars
    with patch(
        "company_intel.tools.wiki.wikipediaapi.Wikipedia",
        return_value=_wiki_with_page(True, summary=long_summary),
    ):
        result = get_company_history("NVIDIA", max_chars=200)
    assert result["summary"].endswith("…")
    # We truncate at the last space before max_chars, then add "…"
    assert len(result["summary"]) <= 201
    # The truncation happens at a word boundary, so no partial words
    assert "wordword" not in result["summary"]


def test_short_summary_not_truncated():
    with patch(
        "company_intel.tools.wiki.wikipediaapi.Wikipedia",
        return_value=_wiki_with_page(True, summary="Tiny."),
    ):
        result = get_company_history("X", max_chars=100)
    assert result["summary"] == "Tiny."
    assert not result["summary"].endswith("…")
