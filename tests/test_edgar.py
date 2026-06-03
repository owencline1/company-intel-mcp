"""Tests for company_intel.tools.edgar — SEC HTTP calls are mocked."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import requests

from company_intel.tools.edgar import _extract_risk_factors, get_10k_risk_factors


TICKERS_PAYLOAD = {
    "0": {"cik_str": 1045810, "ticker": "NVDA", "title": "NVIDIA CORP"},
    "1": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
}

SUBMISSIONS_PAYLOAD = {
    "filings": {
        "recent": {
            # First 10-K hit wins — earlier 10-Q should be skipped.
            "form": ["10-Q", "10-K", "8-K"],
            "filingDate": ["2026-04-01", "2026-02-01", "2026-01-15"],
            "accessionNumber": [
                "0001045810-26-000010",
                "0001045810-26-000001",
                "0001045810-26-000003",
            ],
            "primaryDocument": ["q.htm", "nvda-10k.htm", "8k.htm"],
        }
    }
}

# A realistic-shaped 10-K body: table of contents references Item 1A,
# the Business section cross-references it, and the real header sits
# right before the (long) risk factors body.
FILING_HTML = (
    "<html><body>"
    "<p>Table of Contents</p>"
    "<p>Item 1A. Risk Factors ......... 14</p>"
    "<p>Item 1B. Unresolved Staff Comments ......... 25</p>"
    "<p>Item 1. Business — see Item 1A. Risk Factors for additional detail.</p>"
    "<p>Item 1A. Risk Factors</p>"
    "<p>" + ("This is the genuine risk factors body. " * 200) + "</p>"
    "<p>Item 1B. Unresolved Staff Comments</p>"
    "<p>Nothing to report.</p>"
    "</body></html>"
)


def _resp(payload=None, content=None) -> MagicMock:
    resp = MagicMock()
    resp.raise_for_status = MagicMock()
    if payload is not None:
        resp.json.return_value = payload
    if content is not None:
        resp.content = content
        resp.text = content.decode() if isinstance(content, bytes) else content
    return resp


def _router_factory(submissions=SUBMISSIONS_PAYLOAD, filing_bytes=None):
    if filing_bytes is None:
        filing_bytes = FILING_HTML.encode()

    def _route(url, *args, **kwargs):
        if "company_tickers.json" in url:
            return _resp(payload=TICKERS_PAYLOAD)
        if "data.sec.gov/submissions" in url:
            return _resp(payload=submissions)
        return _resp(content=filing_bytes)

    return _route


def _patched_session(route_fn):
    """Patch _make_session to return a MagicMock whose .get routes by URL."""
    session = MagicMock()
    session.get.side_effect = route_fn
    return patch("company_intel.tools.edgar._make_session", return_value=session)


def test_happy_path_returns_risk_factors():
    with _patched_session(_router_factory()):
        result = get_10k_risk_factors("nvda")

    assert result["error"] is None
    assert result["ticker"] == "NVDA"
    assert result["company_name"] == "NVIDIA CORP"
    assert result["filing_date"] == "2026-02-01"
    assert result["accession"] == "0001045810-26-000001"
    assert "genuine risk factors body" in result["risk_factors"]
    # The TOC entry is short; the body should win and be substantial.
    assert len(result["risk_factors"]) > 1000
    assert result["url"].startswith("https://www.sec.gov/Archives/")


def test_unknown_ticker_returns_error():
    def router(url, *args, **kwargs):
        if "company_tickers.json" in url:
            return _resp(payload={})
        return _resp(payload={})

    with _patched_session(router):
        result = get_10k_risk_factors("ZZZZ")
    assert "not in SEC EDGAR" in result["error"]
    assert result["risk_factors"] is None


def test_no_10k_filing_in_submissions():
    no_10k = {
        "filings": {
            "recent": {
                "form": ["10-Q", "8-K"],
                "filingDate": ["2026-04-01", "2026-01-15"],
                "accessionNumber": ["a", "b"],
                "primaryDocument": ["q.htm", "8k.htm"],
            }
        }
    }
    with _patched_session(_router_factory(submissions=no_10k)):
        result = get_10k_risk_factors("NVDA")
    assert "No 10-K filing found" in result["error"]
    assert result["company_name"] == "NVIDIA CORP"


def test_risk_factors_truncated_when_too_long():
    huge_body = (
        "Item 1A. Risk Factors\n"
        + ("risk text " * 30_000)  # ~300k chars — over MAX_RISK_CHARS
        + "\nItem 1B. Unresolved Staff Comments"
    )
    with _patched_session(_router_factory(filing_bytes=huge_body.encode())):
        result = get_10k_risk_factors("NVDA")
    assert result["risk_factors_truncated"] is True
    assert "truncated" in result["risk_factors"]


def test_extractor_picks_body_over_toc():
    """The TOC entry is short ('Item 1A ... 14 \\n Item 1B ... 25'),
    so the regex finds (TOC-1A, TOC-1B) and (body-1A, body-1B) candidates.
    The longer body span must win.
    """
    text = (
        "Table of Contents\n"
        "Item 1A. Risk Factors ......... 14\n"
        "Item 1B. Unresolved Staff Comments ......... 25\n"
        "\n\n"
        "Item 1A. Risk Factors\n"
        + ("This is real risk text. " * 200)
        + "\nItem 1B. Unresolved Staff Comments"
    )
    extracted = _extract_risk_factors(text)
    assert extracted is not None
    assert "real risk text" in extracted
    assert len(extracted) > 1000


def test_extractor_skips_cross_references():
    """A cross-reference like 'see Item 1A. Risk Factors' inside Item 1
    (Business) appears BEFORE the real header. The extractor must pick
    the immediate predecessor of Item 1B, not the cross-ref.
    """
    text = (
        "Item 1. Business\n"
        "The company operates ... see Item 1A. Risk Factors for details.\n"
        + ("More business text. " * 100)
        + "\nItem 1A. Risk Factors\n"
        + ("Genuine risk content. " * 200)
        + "\nItem 1B. Unresolved Staff Comments"
    )
    extracted = _extract_risk_factors(text)
    assert extracted is not None
    assert "Genuine risk content" in extracted
    assert "see Item 1A" not in extracted


def test_extractor_returns_none_when_too_short():
    text = "Item 1A. Risk Factors\nshort\nItem 1B. Unresolved Staff Comments"
    assert _extract_risk_factors(text) is None


def test_extractor_returns_none_when_pattern_missing():
    assert _extract_risk_factors("nothing relevant here") is None


def test_timeout_is_classified_and_retried():
    """A transient SEC timeout must (1) be retried once and (2) come back as a
    classified TIMEOUT error — never as a silent 'no risk factors' result that
    an agent could misread as 'this company discloses no risks'."""
    session = MagicMock()
    session.get.side_effect = requests.exceptions.Timeout("read timed out")
    with patch("company_intel.tools.edgar._make_session", return_value=session), \
         patch("company_intel.tools.edgar.time.sleep"):  # don't actually wait
        result = get_10k_risk_factors("NVDA")

    assert result["risk_factors"] is None
    assert result["error"].startswith("TIMEOUT")
    # Initial attempt + one retry == two calls.
    assert session.get.call_count == 2
