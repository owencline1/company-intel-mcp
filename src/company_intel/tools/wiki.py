"""Company history via Wikipedia.

Uses the wikipedia-api package (cleaner than the older wikipedia lib).
"""
from __future__ import annotations

import wikipediaapi

USER_AGENT = "company-intel-mcp/0.1 (owen@sleuthco.ai)"


def get_company_history(company_name: str, max_chars: int = 2500) -> dict:
    """Look up a company on Wikipedia and return its summary.

    Args:
        company_name: Company name to search (e.g. "NVIDIA", "Apple Inc.").
        max_chars: Max length of the returned summary text.

    Returns:
        Dict with: query, title, summary, url, found (bool), error.
    """
    wiki = wikipediaapi.Wikipedia(user_agent=USER_AGENT, language="en")
    page = wiki.page(company_name)

    if not page.exists():
        return {
            "query": company_name,
            "title": None,
            "summary": None,
            "url": None,
            "found": False,
            "error": f"No Wikipedia page found for '{company_name}'.",
        }

    summary = page.summary or ""
    if len(summary) > max_chars:
        summary = summary[:max_chars].rsplit(" ", 1)[0] + "…"

    return {
        "query": company_name,
        "title": page.title,
        "summary": summary,
        "url": page.fullurl,
        "found": True,
        "error": None,
    }


if __name__ == "__main__":
    import json
    import sys

    q = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "NVIDIA"
    print(json.dumps(get_company_history(q), indent=2))
