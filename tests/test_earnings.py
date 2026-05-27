"""Tests for company_intel.tools.earnings — yfinance is mocked."""
from __future__ import annotations

import math
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from company_intel.tools.earnings import get_earnings_history


def _ticker_with_earnings(df) -> MagicMock:
    t = MagicMock()
    t.earnings_history = df
    return t


def _sample_df() -> pd.DataFrame:
    """Oldest-first, like yfinance returns. surprisePercent is a fraction
    (0.0333 == 3.33%), which the tool normalizes into percent units."""
    idx = pd.to_datetime(
        ["2024-04-30", "2024-07-31", "2024-10-31", "2025-01-31"]
    )
    return pd.DataFrame(
        {
            "epsEstimate": [0.60, 0.65, 0.75, 0.85],
            "epsActual": [0.62, 0.68, 0.81, 0.84],
            "epsDifference": [0.02, 0.03, 0.06, -0.01],
            "surprisePercent": [0.0333, 0.0462, 0.0800, -0.0118],
        },
        index=idx,
    )


def test_happy_path_returns_newest_first():
    df = _sample_df()
    with patch(
        "company_intel.tools.earnings.yf.Ticker",
        return_value=_ticker_with_earnings(df),
    ):
        result = get_earnings_history("nvda", limit=8)

    assert result["ticker"] == "NVDA"
    assert result["error"] is None
    assert len(result["history"]) == 4
    # Newest first
    assert result["history"][0]["quarter"].startswith("2025-01-31")
    assert result["history"][-1]["quarter"].startswith("2024-04-30")
    assert result["history"][0]["eps_actual"] == 0.84
    # Verify the fraction-to-percent normalization: -0.0118 → -1.18.
    # Newest first means index 1 is 2024-10-31 (0.0800 → 8.00%).
    assert result["history"][0]["surprise_pct"] == pytest.approx(-1.18)
    assert result["history"][1]["surprise_pct"] == pytest.approx(8.00)


def test_limit_is_respected():
    with patch(
        "company_intel.tools.earnings.yf.Ticker",
        return_value=_ticker_with_earnings(_sample_df()),
    ):
        result = get_earnings_history("NVDA", limit=2)
    assert len(result["history"]) == 2
    # Newest two
    assert result["history"][0]["quarter"].startswith("2025-01-31")
    assert result["history"][1]["quarter"].startswith("2024-10-31")


def test_empty_dataframe_returns_error():
    with patch(
        "company_intel.tools.earnings.yf.Ticker",
        return_value=_ticker_with_earnings(pd.DataFrame()),
    ):
        result = get_earnings_history("ZZZZ")
    assert result["history"] == []
    assert "No earnings history" in result["error"]


def test_none_earnings_history_returns_error():
    with patch(
        "company_intel.tools.earnings.yf.Ticker",
        return_value=_ticker_with_earnings(None),
    ):
        result = get_earnings_history("ZZZZ")
    assert result["history"] == []
    assert "No earnings history" in result["error"]


def test_nan_values_become_none():
    """yfinance sometimes returns NaN for missing fields — these must become null."""
    idx = pd.to_datetime(["2025-01-31"])
    df = pd.DataFrame(
        {
            "epsEstimate": [math.nan],
            "epsActual": [1.0],
            "epsDifference": [math.nan],
            "surprisePercent": [math.nan],
        },
        index=idx,
    )
    with patch(
        "company_intel.tools.earnings.yf.Ticker",
        return_value=_ticker_with_earnings(df),
    ):
        result = get_earnings_history("NVDA")
    q = result["history"][0]
    assert q["eps_actual"] == 1.0
    assert q["eps_estimate"] is None
    assert q["surprise"] is None
    assert q["surprise_pct"] is None


def test_exception_returns_error():
    with patch(
        "company_intel.tools.earnings.yf.Ticker",
        side_effect=RuntimeError("rate limited"),
    ):
        result = get_earnings_history("NVDA")
    assert result["history"] == []
    assert result["error"] == "rate limited"
    assert result["ticker"] == "NVDA"
