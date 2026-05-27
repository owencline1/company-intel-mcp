"""Quarterly earnings history (actual vs analyst-estimate EPS) via yfinance.

Powers the analyst-comparison side of an earnings brief: did the company
beat, meet, or miss consensus, and by how much.
"""
from __future__ import annotations

import math

import yfinance as yf


def get_earnings_history(ticker: str, limit: int = 8) -> dict:
    """Fetch recent quarterly earnings: actual EPS vs analyst estimate.

    Args:
        ticker: Stock ticker, e.g. "NVDA".
        limit: Cap on quarters to return, most recent first. Note that
            Yahoo Finance typically only exposes ~4 quarters of
            estimate-vs-actual EPS, so requesting more is harmless but
            won't return more rows. Treat the returned list length as
            authoritative, not `limit`.

    Returns:
        Dict with: ticker, history (list, most-recent first), error.
        Each quarter: {quarter, eps_estimate, eps_actual, surprise, surprise_pct}.
        Any individual numeric field may be null when the source omits it.
    """
    ticker = ticker.upper().strip()
    try:
        df = yf.Ticker(ticker).earnings_history
        if df is None or df.empty:
            return _empty(ticker, error=f"No earnings history found for '{ticker}'.")

        # yfinance indexes by quarter end; newest first is more useful for a brief.
        df = df.sort_index(ascending=False).head(limit)

        history = []
        for idx, row in df.iterrows():
            # yfinance returns surprisePercent as a fraction (0.0554 = 5.54%).
            # Normalize to percent units so the field name matches its value.
            raw_pct = _safe_float(row.get("surprisePercent"))
            surprise_pct = raw_pct * 100 if raw_pct is not None else None
            history.append({
                "quarter": idx.isoformat() if hasattr(idx, "isoformat") else str(idx),
                "eps_estimate": _safe_float(row.get("epsEstimate")),
                "eps_actual": _safe_float(row.get("epsActual")),
                "surprise": _safe_float(row.get("epsDifference")),
                "surprise_pct": surprise_pct,
            })

        return {"ticker": ticker, "history": history, "error": None}
    except Exception as exc:
        return _empty(ticker, error=str(exc))


def _safe_float(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else f


def _empty(ticker: str, error: str) -> dict:
    return {"ticker": ticker, "history": [], "error": error}


if __name__ == "__main__":
    import json
    import sys

    sym = sys.argv[1] if len(sys.argv) > 1 else "NVDA"
    print(json.dumps(get_earnings_history(sym), indent=2, default=str))
