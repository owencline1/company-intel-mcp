"""SEC 10-K Risk Factors via EDGAR.

Patterns adapted from sec-analyzer/edgar.py.
EDGAR requires a User-Agent header with a contact email — see
https://www.sec.gov/os/accessing-edgar-data
"""
from __future__ import annotations

import re
import time
import requests
from bs4 import BeautifulSoup

USER_AGENT = "company-intel-mcp/0.1 owen@sleuthco.ai"
EDGAR_HEADERS = {"User-Agent": USER_AGENT}

MAX_RISK_CHARS = 200_000

# SEC EDGAR is a live network dependency and occasionally slow. A timeout is
# transient (retry it), unlike "ticker not in EDGAR" (permanent). Retry once
# with a short backoff before giving up.
TIMEOUT_RETRIES = 1
RETRY_BACKOFF_SEC = 1.0


def _make_session() -> requests.Session:
    """One Session per call: keeps the UA in one place and pools the
    three chained sec.gov calls onto a single TCP connection."""
    s = requests.Session()
    s.headers.update(EDGAR_HEADERS)
    return s


def _get(session: requests.Session, url: str, *, timeout: int) -> requests.Response:
    """session.get with one retry on a transient timeout. Connection/read
    timeouts to sec.gov are common and usually clear on a second try; a
    genuine outage will still raise after the retry is exhausted."""
    last_exc: Exception | None = None
    for attempt in range(TIMEOUT_RETRIES + 1):
        try:
            return session.get(url, timeout=timeout)
        except requests.exceptions.Timeout as exc:
            last_exc = exc
            if attempt < TIMEOUT_RETRIES:
                time.sleep(RETRY_BACKOFF_SEC)
    raise last_exc  # type: ignore[misc]


def get_10k_risk_factors(ticker: str) -> dict:
    """Fetch the most recent 10-K filing and extract Item 1A (Risk Factors).

    Args:
        ticker: Stock ticker, e.g. "NVDA".

    Returns:
        Dict with: ticker, company_name, filing_date, accession,
        risk_factors (str), risk_factors_truncated (bool), url, error.
    """
    ticker = ticker.upper().strip()
    try:
        session = _make_session()
        cik, name = _resolve_cik(ticker, session)
        filing = _find_latest_10k(cik, session)
        if not filing:
            return _empty(ticker, error=f"No 10-K filing found for {ticker}.", company_name=name)

        text, url = _download_filing_text(cik, filing, session)
        risks = _extract_risk_factors(text)

        if not risks:
            return _empty(
                ticker,
                error="10-K downloaded but Item 1A (Risk Factors) section not located.",
                company_name=name,
                filing_date=filing["date"],
                accession=filing["accession"],
                url=url,
            )

        truncated = False
        if len(risks) > MAX_RISK_CHARS:
            risks = risks[:MAX_RISK_CHARS] + "\n\n[…truncated]"
            truncated = True

        return {
            "ticker": ticker,
            "company_name": name,
            "filing_date": filing["date"],
            "accession": filing["accession"],
            "risk_factors": risks,
            "risk_factors_truncated": truncated,
            "url": url,
            "error": None,
        }
    except requests.exceptions.Timeout:
        # Classified so the agent knows this is transient (no data == network
        # was slow), NOT "this company has no risk factors". Safe to retry.
        return _empty(
            ticker,
            error=(
                "TIMEOUT: SEC EDGAR did not respond in time after a retry. "
                "This is transient — retry shortly. (Not a sign the filing "
                "is missing.)"
            ),
        )
    except requests.exceptions.ConnectionError:
        return _empty(
            ticker,
            error="CONNECTION ERROR: could not reach SEC EDGAR. Check network and retry.",
        )
    except Exception as exc:
        return _empty(ticker, error=str(exc))


def _resolve_cik(ticker: str, session: requests.Session) -> tuple[str, str]:
    resp = _get(
        session,
        "https://www.sec.gov/files/company_tickers.json",
        timeout=15,
    )
    resp.raise_for_status()
    for entry in resp.json().values():
        if entry["ticker"].upper() == ticker:
            return str(entry["cik_str"]), entry["title"]
    raise ValueError(f"Ticker '{ticker}' not in SEC EDGAR.")


def _find_latest_10k(cik: str, session: requests.Session) -> dict | None:
    url = f"https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json"
    resp = _get(session, url, timeout=15)
    resp.raise_for_status()
    recent = resp.json().get("filings", {}).get("recent", {})

    for form, date, acc, doc in zip(
        recent.get("form", []),
        recent.get("filingDate", []),
        recent.get("accessionNumber", []),
        recent.get("primaryDocument", []),
    ):
        if form == "10-K" and doc:
            return {"form": form, "date": date, "accession": acc, "primary_doc": doc}
    return None


def _download_filing_text(cik: str, filing: dict, session: requests.Session) -> tuple[str, str]:
    acc_nodash = filing["accession"].replace("-", "")
    doc = filing["primary_doc"]
    url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nodash}/{doc}"

    resp = _get(session, url, timeout=60)
    resp.raise_for_status()

    if doc.lower().endswith((".htm", ".html")):
        soup = BeautifulSoup(resp.content, "html.parser")
        text = soup.get_text(separator="\n", strip=True)
    else:
        text = resp.text

    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" {3,}", " ", text)
    return text, url


def _extract_risk_factors(text: str) -> str | None:
    """Pull 'Item 1A. Risk Factors' through 'Item 1B'.

    10-Ks contain "Item 1A. Risk Factors" in three contexts:
      1. Table of Contents (followed by a page number)
      2. Cross-references in other sections ("see Item 1A. Risk Factors")
      3. The actual section header

    Strategy: find the LAST occurrence of "Item 1A" before each "Item 1B"
    boundary, then pick the longest such (start, end) pair. The real header
    is always the closest "Item 1A" preceding "Item 1B" — cross-references
    in Item 1 (Business) come earlier and are followed by the real header.
    """
    start_pat = re.compile(r"ITEM\s+1A[\.\s—–\-]+RISK\s+FACTORS", re.IGNORECASE)
    end_pat = re.compile(r"ITEM\s+1B\b", re.IGNORECASE)

    starts = [m.start() for m in start_pat.finditer(text)]
    ends = [m.start() for m in end_pat.finditer(text)]
    if not starts or not ends:
        return None

    best: tuple[int, int] | None = None
    best_len = 0
    for s in starts:
        later_ends = [e for e in ends if e > s]
        if not later_ends:
            continue
        e = min(later_ends)
        # Only keep (s, e) if no other 1A start sits between them — that
        # guarantees s is the immediate predecessor of this 1B.
        if any(s < other_s < e for other_s in starts):
            continue
        if e - s > best_len:
            best_len = e - s
            best = (s, e)

    if not best or best_len < 1000:
        return None
    return text[best[0]:best[1]].strip()


def _empty(ticker: str, error: str, **extra) -> dict:
    base = {
        "ticker": ticker,
        "company_name": None,
        "filing_date": None,
        "accession": None,
        "risk_factors": None,
        "risk_factors_truncated": False,
        "url": None,
        "error": error,
    }
    base.update(extra)
    return base


if __name__ == "__main__":
    import json
    import sys

    sym = sys.argv[1] if len(sys.argv) > 1 else "NVDA"
    result = get_10k_risk_factors(sym)
    if result.get("risk_factors") and len(result["risk_factors"]) > 1500:
        result["risk_factors"] = result["risk_factors"][:1500] + "…[preview]"
    print(json.dumps(result, indent=2))
