"""Recent news via NewsAPI (with key) or Google News RSS (fallback)."""
from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote_plus

import requests
from dotenv import load_dotenv

# Look for .env at the project root: tools/news.py → company_intel → src → ROOT
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(_PROJECT_ROOT / ".env")

USER_AGENT = "company-intel-mcp/0.1"


def get_recent_news(query: str, max_results: int = 10) -> dict:
    """Fetch recent news articles for a query string.

    Uses NewsAPI when NEWS_API_KEY is set; otherwise Google News RSS.

    Returns:
        Dict with: query, source ("newsapi" or "google_rss"), articles, error.
        Each article: {title, source, published_at, url, description}.
    """
    api_key = os.getenv("NEWS_API_KEY", "").strip()
    if api_key:
        return _fetch_newsapi(query, max_results, api_key)
    return _fetch_google_rss(query, max_results)


def _fetch_newsapi(query: str, max_results: int, api_key: str) -> dict:
    try:
        resp = requests.get(
            "https://newsapi.org/v2/everything",
            params={
                "q": query,
                "sortBy": "publishedAt",
                "pageSize": max_results,
                "language": "en",
                "apiKey": api_key,
            },
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        articles = [
            {
                "title": a.get("title"),
                "source": (a.get("source") or {}).get("name"),
                "published_at": a.get("publishedAt"),
                "url": a.get("url"),
                "description": a.get("description"),
            }
            for a in data.get("articles", [])
        ]
        return {"query": query, "source": "newsapi", "articles": articles, "error": None}
    except Exception as exc:
        return {"query": query, "source": "newsapi", "articles": [], "error": str(exc)}


def _fetch_google_rss(query: str, max_results: int) -> dict:
    try:
        url = (
            f"https://news.google.com/rss/search?q={quote_plus(query)}"
            "&hl=en-US&gl=US&ceid=US:en"
        )
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=15)
        resp.raise_for_status()

        root = ET.fromstring(resp.content)
        items = root.findall(".//item")[:max_results]

        articles = []
        for item in items:
            articles.append({
                "title": (item.findtext("title") or "").strip(),
                "source": (item.findtext("source") or "").strip() or None,
                "published_at": _parse_rss_date(item.findtext("pubDate")),
                "url": (item.findtext("link") or "").strip(),
                "description": (item.findtext("description") or "").strip() or None,
            })
        return {"query": query, "source": "google_rss", "articles": articles, "error": None}
    except Exception as exc:
        return {"query": query, "source": "google_rss", "articles": [], "error": str(exc)}


def _parse_rss_date(s: str | None) -> str | None:
    if not s:
        return None
    try:
        dt = datetime.strptime(s.strip(), "%a, %d %b %Y %H:%M:%S %Z")
        return dt.replace(tzinfo=timezone.utc).isoformat()
    except (ValueError, TypeError):
        return s


if __name__ == "__main__":
    import json
    import sys

    q = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "NVIDIA"
    print(json.dumps(get_recent_news(q, max_results=5), indent=2))
