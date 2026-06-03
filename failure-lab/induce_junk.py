r"""Failure-mode lab — (b) RETURN JUNK.

Two flavours of "the call succeeded but the payload is garbage":

  1. EDGAR regex: a naive "first Item 1A" extractor grabs the Table-of-
     Contents line (a page number) instead of the real Risk Factors
     section. We run it beside the repo's hardened _extract_risk_factors
     on the SAME downloaded text, so the difference is purely the regex.

  2. Wikipedia disambiguation: get_company_history("Block") returns a
     "may refer to:" stub with found=True, error=None — no signal to the
     agent that it got a disambiguation page instead of the company.

Run:  .venv\Scripts\python.exe failure-lab\induce_junk.py
"""
from __future__ import annotations

import re
import sys

# Match cli.py: Windows console defaults to cp1252 and blows up on the IPA
# characters in some Wikipedia summaries. Force UTF-8 before printing.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

from company_intel.tools import edgar
from company_intel.tools.wiki import get_company_history


def naive_extract(text: str) -> str:
    """The bug we all write first: grab from the FIRST 'Item 1A' to the
    FIRST 'Item 1B'. In a real 10-K the first 'Item 1A' is the Table of
    Contents entry, so this returns a few chars of page-number junk."""
    start = re.search(r"Item\s+1A", text, re.IGNORECASE)
    end = re.search(r"Item\s+1B", text, re.IGNORECASE)
    if not start or not end:
        return "(no match)"
    return text[start.start():end.start()].strip()


def demo_edgar_regex() -> None:
    print("=" * 70)
    print("JUNK #1 — EDGAR: naive regex vs hardened extractor (same text)")
    print("=" * 70)

    session = edgar._make_session()
    cik, name = edgar._resolve_cik("NVDA", session)
    filing = edgar._find_latest_10k(cik, session)
    text, url = edgar._download_filing_text(cik, filing, session)
    print(f"Downloaded {name} 10-K ({len(text):,} chars) from\n  {url}\n")

    naive = naive_extract(text)
    fixed = edgar._extract_risk_factors(text) or "(none)"

    print(f"NAIVE regex result  ->  {len(naive):>7,} chars")
    print(f"  first 300 chars: {naive[:300]!r}\n")
    print(f"HARDENED extractor  ->  {len(fixed):>7,} chars")
    print(f"  first 300 chars: {fixed[:300]!r}\n")


def demo_wiki_disambiguation() -> None:
    print("=" * 70)
    print("JUNK #2 — Wikipedia disambiguation page passes as success")
    print("=" * 70)
    for q in ["Block", "NVIDIA Corporation"]:
        r = get_company_history(q)
        print(f"\nget_company_history({q!r}):")
        print(f"  found   = {r['found']}")
        print(f"  error   = {r['error']!r}")
        print(f"  title   = {r['title']!r}")
        summary = (r["summary"] or "")[:120]
        print(f"  summary = {summary!r}")


if __name__ == "__main__":
    demo_edgar_regex()
    demo_wiki_disambiguation()
