"""Smoke tests for company_intel.cli — tool functions are patched."""
from __future__ import annotations

import json
import sys
from unittest.mock import patch

from company_intel import cli
from company_intel.cli import fmt_float, fmt_large, render, run_brief


FAKE_STOCK = {
    "ticker": "NVDA",
    "name": "NVIDIA Corporation",
    "currency": "USD",
    "price": 100.0,
    "change": 1.0,
    "change_pct": 1.0,
    "market_cap": 3_000_000_000_000,
    "pe_ratio": 80.0,
    "eps": 1.25,
    "fifty_two_week_low": 50.0,
    "fifty_two_week_high": 150.0,
    "volume": 10_000_000,
    "exchange": "NMS",
    "error": None,
}

FAKE_WIKI = {
    "query": "NVIDIA Corporation",
    "title": "Nvidia",
    "summary": "Founded 1993.",
    "url": "https://en.wikipedia.org/wiki/Nvidia",
    "found": True,
    "error": None,
}

FAKE_NEWS = {
    "query": "NVIDIA Corporation",
    "source": "google_rss",
    "articles": [
        {
            "title": "Test headline",
            "source": "BBC",
            "published_at": "2026-01-01T00:00:00+00:00",
            "url": "https://example.com/1",
            "description": None,
        }
    ],
    "error": None,
}

FAKE_EARNINGS = {
    "ticker": "NVDA",
    "history": [
        {"quarter": "2025-01-31", "eps_estimate": 0.85, "eps_actual": 0.84, "surprise": -0.01, "surprise_pct": -1.18},
        {"quarter": "2024-10-31", "eps_estimate": 0.75, "eps_actual": 0.81, "surprise": 0.06, "surprise_pct": 8.00},
    ],
    "error": None,
}

FAKE_RISKS = {
    "ticker": "NVDA",
    "company_name": "NVIDIA CORP",
    "filing_date": "2026-02-01",
    "accession": "0001045810-26-000001",
    "risk_factors": "risk paragraph. " * 100,
    "risk_factors_truncated": False,
    "url": "https://www.sec.gov/Archives/...",
    "error": None,
}


def test_fmt_large_handles_scales_and_none():
    assert fmt_large(None) == "N/A"
    assert fmt_large(500) == "$500"
    assert fmt_large(1_500_000) == "$1.50M"
    assert fmt_large(2_300_000_000) == "$2.30B"
    assert fmt_large(3_100_000_000_000) == "$3.10T"


def test_fmt_float_handles_none_and_garbage():
    assert fmt_float(None) == "N/A"
    assert fmt_float("oops") == "N/A"
    assert fmt_float(1.234, prefix="$") == "$1.23"
    assert fmt_float(5, suffix="%") == "5.00%"


def test_run_brief_calls_all_tools():
    with patch("company_intel.cli.get_stock_price", return_value=FAKE_STOCK) as p_stock, \
         patch("company_intel.cli.get_company_history", return_value=FAKE_WIKI) as p_wiki, \
         patch("company_intel.cli.get_recent_news", return_value=FAKE_NEWS) as p_news, \
         patch("company_intel.cli.get_earnings_history", return_value=FAKE_EARNINGS) as p_earn, \
         patch("company_intel.cli.get_10k_risk_factors", return_value=FAKE_RISKS) as p_risks:
        results = run_brief("nvda", include_risks=True)

    p_stock.assert_called_once_with("NVDA")
    p_wiki.assert_called_once_with("NVIDIA Corporation")
    p_news.assert_called_once_with("NVIDIA Corporation", max_results=8)
    p_earn.assert_called_once_with("NVDA", limit=8)
    p_risks.assert_called_once_with("NVDA")
    assert results["stock"]["ticker"] == "NVDA"
    assert results["wiki"]["title"] == "Nvidia"
    assert results["news"]["source"] == "google_rss"
    assert results["earnings"]["history"][0]["quarter"] == "2025-01-31"
    assert results["risks"]["filing_date"] == "2026-02-01"


def test_run_brief_skips_risks_when_disabled():
    with patch("company_intel.cli.get_stock_price", return_value=FAKE_STOCK), \
         patch("company_intel.cli.get_company_history", return_value=FAKE_WIKI), \
         patch("company_intel.cli.get_recent_news", return_value=FAKE_NEWS), \
         patch("company_intel.cli.get_earnings_history", return_value=FAKE_EARNINGS), \
         patch("company_intel.cli.get_10k_risk_factors") as p_risks:
        results = run_brief("NVDA", include_risks=False)
    p_risks.assert_not_called()
    assert "risks" not in results
    # Earnings stays — it's fast and always included
    assert "earnings" in results


def test_render_does_not_raise():
    results = {
        "stock": FAKE_STOCK,
        "wiki": FAKE_WIKI,
        "news": FAKE_NEWS,
        "earnings": FAKE_EARNINGS,
        "risks": FAKE_RISKS,
    }
    render(results, include_risks=True)


def test_render_handles_errors_gracefully():
    results = {
        "stock": {**FAKE_STOCK, "error": "bad ticker", "price": None},
        "wiki": {**FAKE_WIKI, "found": False, "summary": None, "error": "no page"},
        "news": {**FAKE_NEWS, "articles": [], "error": "rate limited"},
        "earnings": {**FAKE_EARNINGS, "history": [], "error": "rate limited"},
        "risks": {**FAKE_RISKS, "risk_factors": None, "error": "no filing"},
    }
    render(results, include_risks=True)


def test_main_json_path_serializes_cleanly(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["company-intel", "NVDA", "--json", "--no-risks"])
    with patch("company_intel.cli.get_stock_price", return_value=FAKE_STOCK), \
         patch("company_intel.cli.get_company_history", return_value=FAKE_WIKI), \
         patch("company_intel.cli.get_recent_news", return_value=FAKE_NEWS), \
         patch("company_intel.cli.get_earnings_history", return_value=FAKE_EARNINGS):
        cli.main()
    out = capsys.readouterr().out
    parsed = json.loads(out)
    assert parsed["stock"]["ticker"] == "NVDA"
    assert "risks" not in parsed
    assert parsed["earnings"]["history"][0]["surprise_pct"] == -1.18
