"""Tests for company_intel.tools.news — requests is mocked."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from company_intel.tools.news import _parse_rss_date, get_recent_news


def _resp(payload=None, content=None) -> MagicMock:
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    if payload is not None:
        resp.json.return_value = payload
    if content is not None:
        resp.content = content
    return resp


NEWSAPI_PAYLOAD = {
    "articles": [
        {
            "title": "NVIDIA hits new high",
            "source": {"name": "Reuters"},
            "publishedAt": "2026-01-01T12:00:00Z",
            "url": "https://example.com/1",
            "description": "Big move.",
        },
        {
            "title": "Chip demand surges",
            "source": {"name": "Bloomberg"},
            "publishedAt": "2026-01-02T09:30:00Z",
            "url": "https://example.com/2",
            "description": "Datacenter.",
        },
    ]
}


def test_newsapi_path_when_key_set(monkeypatch):
    monkeypatch.setenv("NEWS_API_KEY", "abc123")
    with patch(
        "company_intel.tools.news.requests.get",
        return_value=_resp(payload=NEWSAPI_PAYLOAD),
    ) as g:
        result = get_recent_news("NVIDIA", max_results=2)

    assert result["source"] == "newsapi"
    assert result["error"] is None
    assert len(result["articles"]) == 2
    assert result["articles"][0]["source"] == "Reuters"
    assert result["articles"][1]["title"] == "Chip demand surges"
    # Sanity-check we actually called NewsAPI
    called_url = g.call_args.args[0]
    assert "newsapi.org" in called_url


def test_google_rss_fallback_when_key_missing(monkeypatch):
    monkeypatch.delenv("NEWS_API_KEY", raising=False)
    rss = (
        b'<?xml version="1.0"?>'
        b"<rss><channel>"
        b"<item>"
        b"<title>headline one</title>"
        b"<link>https://news.example/1</link>"
        b"<pubDate>Mon, 01 Jan 2026 12:00:00 GMT</pubDate>"
        b"<source>BBC</source>"
        b"<description>desc1</description>"
        b"</item>"
        b"</channel></rss>"
    )
    with patch(
        "company_intel.tools.news.requests.get",
        return_value=_resp(content=rss),
    ) as g:
        result = get_recent_news("NVIDIA", max_results=5)

    assert result["source"] == "google_rss"
    assert result["error"] is None
    assert len(result["articles"]) == 1
    assert result["articles"][0]["title"] == "headline one"
    assert result["articles"][0]["source"] == "BBC"
    assert result["articles"][0]["url"] == "https://news.example/1"
    called_url = g.call_args.args[0]
    assert "news.google.com" in called_url


def test_blank_key_treated_as_missing(monkeypatch):
    """Whitespace-only NEWS_API_KEY should fall through to RSS."""
    monkeypatch.setenv("NEWS_API_KEY", "   ")
    rss = b'<?xml version="1.0"?><rss><channel></channel></rss>'
    with patch(
        "company_intel.tools.news.requests.get",
        return_value=_resp(content=rss),
    ) as g:
        result = get_recent_news("X")
    assert result["source"] == "google_rss"
    assert "news.google.com" in g.call_args.args[0]


def test_error_captured_in_result(monkeypatch):
    monkeypatch.delenv("NEWS_API_KEY", raising=False)
    with patch(
        "company_intel.tools.news.requests.get",
        side_effect=RuntimeError("connection refused"),
    ):
        result = get_recent_news("NVIDIA")
    assert result["articles"] == []
    assert result["error"] == "connection refused"
    assert result["source"] == "google_rss"


def test_parse_rss_date_valid_returns_iso():
    iso = _parse_rss_date("Mon, 01 Jan 2026 12:00:00 GMT")
    assert iso is not None
    assert iso.startswith("2026-01-01T12:00:00")


def test_parse_rss_date_handles_none_and_garbage():
    assert _parse_rss_date(None) is None
    # Unparseable strings are returned as-is so callers can still display them
    assert _parse_rss_date("not a real date") == "not a real date"
