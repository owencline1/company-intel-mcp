"""Stock price + key financials via yfinance.

Plain function returning a dict. Display lives elsewhere (cli.py).
"""
from __future__ import annotations

import yfinance as yf


def get_stock_price(ticker: str) -> dict:
    """Fetch current price + key financials for a US ticker.

    Args:
        ticker: Stock ticker symbol, e.g. "NVDA" or "BRK-B".

    Returns:
        Dict with: ticker, name, currency, price, change, change_pct,
        market_cap, pe_ratio, eps, fifty_two_week_low, fifty_two_week_high,
        volume, exchange, error (str or None).
    """
    ticker = ticker.upper().strip()
    try:
        stock = yf.Ticker(ticker)
        info = stock.info or {}
        price = info.get("currentPrice") or info.get("regularMarketPrice")

        if not price:
            return _empty(ticker, error=f"No price data found for ticker '{ticker}'.")

        return {
            "ticker": ticker,
            "name": info.get("longName") or info.get("shortName") or ticker,
            "currency": info.get("currency", "USD"),
            "price": price,
            "change": info.get("regularMarketChange"),
            "change_pct": info.get("regularMarketChangePercent"),
            "market_cap": info.get("marketCap"),
            "pe_ratio": info.get("trailingPE"),
            "eps": info.get("trailingEps"),
            "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
            "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
            "volume": info.get("regularMarketVolume"),
            "exchange": info.get("exchange") or info.get("fullExchangeName"),
            "error": None,
        }
    except Exception as exc:
        return _empty(ticker, error=str(exc))


def _empty(ticker: str, error: str) -> dict:
    return {
        "ticker": ticker,
        "name": None,
        "currency": None,
        "price": None,
        "change": None,
        "change_pct": None,
        "market_cap": None,
        "pe_ratio": None,
        "eps": None,
        "fifty_two_week_low": None,
        "fifty_two_week_high": None,
        "volume": None,
        "exchange": None,
        "error": error,
    }


if __name__ == "__main__":
    import json
    import sys

    sym = sys.argv[1] if len(sys.argv) > 1 else "NVDA"
    print(json.dumps(get_stock_price(sym), indent=2, default=str))
