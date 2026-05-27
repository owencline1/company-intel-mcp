"""Tests for company_intel.tools.stock — yfinance is mocked."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

from company_intel.tools.stock import get_stock_price


def _ticker_with_info(info: dict) -> MagicMock:
    t = MagicMock()
    t.info = info
    return t


def test_happy_path_populates_all_fields():
    info = {
        "currentPrice": 100.5,
        "longName": "NVIDIA Corporation",
        "currency": "USD",
        "regularMarketChange": 2.5,
        "regularMarketChangePercent": 2.55,
        "marketCap": 3_000_000_000_000,
        "trailingPE": 80.0,
        "trailingEps": 1.25,
        "fiftyTwoWeekLow": 50.0,
        "fiftyTwoWeekHigh": 150.0,
        "regularMarketVolume": 10_000_000,
        "exchange": "NMS",
    }
    with patch(
        "company_intel.tools.stock.yf.Ticker",
        return_value=_ticker_with_info(info),
    ):
        result = get_stock_price("nvda")

    assert result["ticker"] == "NVDA"
    assert result["name"] == "NVIDIA Corporation"
    assert result["price"] == 100.5
    assert result["market_cap"] == 3_000_000_000_000
    assert result["pe_ratio"] == 80.0
    assert result["exchange"] == "NMS"
    assert result["error"] is None


def test_falls_back_to_regular_market_price():
    info = {"regularMarketPrice": 42.0, "shortName": "Short"}
    with patch(
        "company_intel.tools.stock.yf.Ticker",
        return_value=_ticker_with_info(info),
    ):
        result = get_stock_price("X")
    assert result["price"] == 42.0
    assert result["name"] == "Short"


def test_missing_price_returns_error():
    with patch(
        "company_intel.tools.stock.yf.Ticker",
        return_value=_ticker_with_info({}),
    ):
        result = get_stock_price("ZZZZ")
    assert result["price"] is None
    assert "No price data" in result["error"]
    assert result["ticker"] == "ZZZZ"


def test_exception_returns_error_with_empty_shape():
    with patch(
        "company_intel.tools.stock.yf.Ticker",
        side_effect=RuntimeError("network down"),
    ):
        result = get_stock_price("nvda")
    assert result["price"] is None
    assert result["error"] == "network down"
    assert result["ticker"] == "NVDA"
    assert result["market_cap"] is None
