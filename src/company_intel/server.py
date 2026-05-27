"""MCP server exposing the four company-research tools over stdio.

Any MCP client (Claude Code, Claude Desktop, Hermes, Cursor, etc.) can connect
and call these tools. The tool functions themselves live in company_intel/tools/
and are also used by cli.py — so adding a web front-end later is a sibling file,
not a rewrite.

Run with:
    company-intel-mcp                          # via console script
    python -m company_intel.server             # via module
"""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from company_intel.tools.earnings import get_earnings_history as _get_earnings_history
from company_intel.tools.edgar import get_10k_risk_factors as _get_10k_risk_factors
from company_intel.tools.news import get_recent_news as _get_recent_news
from company_intel.tools.stock import get_stock_price as _get_stock_price
from company_intel.tools.wiki import get_company_history as _get_company_history

mcp = FastMCP("company-intel")


@mcp.tool()
def get_stock_price(ticker: str) -> dict:
    """Get current stock price and key financials for a US-listed ticker.

    Returns price, daily change (absolute + percent), market cap, P/E ratio,
    EPS, 52-week range, volume, and exchange. Any field may be null if
    the data source doesn't provide it.

    Args:
        ticker: Stock ticker symbol (e.g. "NVDA", "AAPL", "BRK-B").
    """
    return _get_stock_price(ticker)


@mcp.tool()
def get_company_history(company_name: str) -> dict:
    """Look up a company on Wikipedia and return a summary of its history.

    Best used with the full company name from get_stock_price's `name` field
    (e.g. "NVIDIA Corporation") rather than the ticker.

    Args:
        company_name: Company name (e.g. "NVIDIA", "Apple Inc.").
    """
    return _get_company_history(company_name)


@mcp.tool()
def get_recent_news(query: str, max_results: int = 10) -> dict:
    """Fetch recent news articles for a query string.

    Uses NewsAPI when the NEWS_API_KEY env var is set; otherwise falls back
    to Google News RSS (no key required, less metadata).

    Args:
        query: Search query — usually a company name or ticker.
        max_results: Max number of articles to return (default 10).
    """
    return _get_recent_news(query, max_results=max_results)


@mcp.tool()
def get_earnings_history(ticker: str, limit: int = 8) -> dict:
    """Fetch recent quarterly earnings: actual EPS vs analyst estimate.

    Returns up to `limit` quarters (newest first) with the
    analyst-consensus EPS estimate, the reported EPS actual, and the
    surprise (both absolute and percent). Useful for gauging how a
    company tends to land vs. consensus heading into the next print.

    Important: Yahoo Finance typically only exposes ~4 quarters of
    estimate-vs-actual EPS, so requesting more is harmless but won't
    return more rows. Treat the returned `history` list length as
    authoritative, not `limit`.

    Args:
        ticker: Stock ticker (e.g. "NVDA").
        limit: Cap on quarters to return (default 8; upstream usually
            returns ~4).
    """
    return _get_earnings_history(ticker, limit=limit)


@mcp.tool()
def get_10k_risk_factors(ticker: str) -> dict:
    """Fetch the most recent SEC 10-K filing's Item 1A "Risk Factors" section.

    US-listed companies only. Returns the full risk factors text (capped at
    200k chars), filing date, accession number, and EDGAR URL. Useful for
    understanding the management-disclosed risks facing a company.

    Args:
        ticker: Stock ticker (e.g. "NVDA").
    """
    return _get_10k_risk_factors(ticker)


def main() -> None:
    """Run the MCP server over stdio (the transport Claude Code expects)."""
    mcp.run()


if __name__ == "__main__":
    main()
