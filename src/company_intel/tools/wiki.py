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

    # A disambiguation page (e.g. "Block", "Apple", "Square") DOES exist, so
    # page.exists() is True — but its "summary" is a stub like "Block or
    # blocked may refer to:". Returning that as a company history is the
    # classic "tool succeeded, payload is junk" failure. Detect and reject it
    # so the agent gets a usable signal instead of garbage.
    if _is_disambiguation(page):
        return {
            "query": company_name,
            "title": page.title,
            "summary": None,
            "url": page.fullurl,
            "found": False,
            "error": (
                f"'{company_name}' resolves to a Wikipedia disambiguation page, "
                f"not a single company. Retry with a more specific name "
                f"(e.g. 'Block, Inc.' instead of 'Block')."
            ),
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


def _is_disambiguation(page) -> bool:
    """True if `page` is a Wikipedia disambiguation page rather than an article.

    Two signals, either is sufficient:
      1. The lead almost always ends with "may refer to:".
      2. The page is filed under a "...disambiguation..." category.
    The category list isn't always populated (and is a MagicMock under test),
    so it's guarded — the summary signal alone catches the common cases.
    """
    summary = (page.summary or "").strip().lower()
    if summary.endswith("may refer to:"):
        return True
    try:
        return any("disambiguation" in key.lower() for key in (page.categories or {}))
    except (TypeError, AttributeError):
        return False


if __name__ == "__main__":
    import json
    import sys

    q = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "NVIDIA"
    print(json.dumps(get_company_history(q), indent=2))
