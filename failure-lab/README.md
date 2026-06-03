# Failure-Mode Lab — when a tool fails, and how I debugged it

**Week 4 deliverable.** I deliberately broke `company-intel-mcp`'s tools three
ways — (a) timeout, (b) return junk, (c) disagree with another source — watched
each fail with *real* output, and debugged them. Two turned out to be genuine
bugs and are now fixed with tests; the third is a finance-judgment call, not a
code bug, and the lesson is about which number to trust.

Every failure below is reproducible. The scripts drive the **real** tools (real
SEC/Yahoo/Wikipedia calls), not mocks.

```bash
.venv\Scripts\python.exe failure-lab\induce_timeout.py
.venv\Scripts\python.exe failure-lab\induce_junk.py
.venv\Scripts\python.exe failure-lab\induce_disagreement.py
```

---

## (a) Timeout — `get_10k_risk_factors` → SEC EDGAR

**How I broke it.** `induce_timeout.py` wraps `requests.Session.get` so every
call to sec.gov uses a 1 ms timeout — far too short for a real round trip. This
is a *genuine* network timeout, not a faked exception.

**What happened (before the fix):**

```
"error": "HTTPSConnectionPool(host='www.sec.gov', port=443): Max retries
 exceeded with url: /files/company_tickers.json (Caused by
 ConnectTimeoutError(... 'Connection to www.sec.gov timed out. ...'))"
"risk_factors": null
```

**Why it matters.** The tool *did* catch the error — good — but it funneled the
timeout through a bare `except Exception` into a raw stack-trace string, and
returned `risk_factors: null`. To an agent, that null is **indistinguishable
from "this company discloses no risk factors."** A transient SEC hiccup could
make the agent tell an analyst "NVDA has no 10-K risks," which is dangerously
wrong.

**The debug / fix** (`src/company_intel/tools/edgar.py`):
1. Added `_get()`, a wrapper that **retries once** on `requests.exceptions.Timeout`
   with a short backoff — most SEC timeouts clear on the second try.
2. Caught `Timeout` and `ConnectionError` *specifically*, ahead of the generic
   `except`, and returned a **classified, actionable** error:

```
"error": "TIMEOUT: SEC EDGAR did not respond in time after a retry. This is
 transient — retry shortly. (Not a sign the filing is missing.)"
```

Now the agent can tell "the network was slow" (retryable) apart from "no filing
exists" (permanent). Covered by `test_timeout_is_classified_and_retried`
(asserts the classified message *and* that it retried exactly once).

---

## (b) Return junk — two flavours

### b1. EDGAR regex grabs the Table of Contents

**How I broke it.** `induce_junk.py` runs a naive extractor — "first `Item 1A`
to first `Item 1B`" — beside the repo's hardened `_extract_risk_factors`, on the
**same** downloaded NVIDIA 10-K (360,460 chars).

**What happened:**

```
NAIVE regex result  ->        24 chars   'Item 1A.\nRisk Factors\n12'
HARDENED extractor  ->   114,916 chars   'Item 1A. Risk Factors\nThe following risk factors...'
```

The naive regex returned **"Item 1A. Risk Factors 12"** — the Table-of-Contents
line plus a *page number*. It looks like a successful extraction; it's garbage.

**Why.** A 10-K says "Item 1A. Risk Factors" three times: in the TOC, in
cross-references ("see Item 1A…"), and at the real header. The first hit is
always the TOC. **Already fixed in the repo** — `_extract_risk_factors` finds
the `(Item 1A → Item 1B)` span that is longest *and* has no other `Item 1A`
between, so the real body wins. This demo is here to show the bug class I
designed around, and to prove the hardened version still beats it on a live
filing.

### b2. Wikipedia disambiguation page passes as success

**What happened (before the fix):**

```
get_company_history('Block'):
  found = True   error = None   summary = 'Block or blocked may refer to:'
```

`found: True, error: None` — but the "summary" is a Wikipedia **disambiguation
stub**, not the company. "Block" (the payments company, ticker XYZ) collides
with the dictionary word, and `page.exists()` is `True` for the disambiguation
page, so the tool had no idea it returned junk.

**The debug / fix** (`src/company_intel/tools/wiki.py`): added
`_is_disambiguation(page)` — a page is a disambiguation if its summary ends with
"may refer to:" or it sits in a "…disambiguation…" category. On a hit, the tool
now returns `found: False` with a useful message:

```
"'Block' resolves to a Wikipedia disambiguation page, not a single company.
 Retry with a more specific name (e.g. 'Block, Inc.' instead of 'Block')."
```

Covered by `test_disambiguation_page_rejected_as_not_found`.

---

## (c) Two tools disagree — NVDA EPS

**No sabotage.** Two *healthy* tools report different EPS for NVDA:

```
Source A  get_stock_price.eps (TTM)        = 6.53   -> P/E 33.1
Source B  sum of last 4 quarters' actual   = 5.84   -> P/E 37.0
          (1.87 + 1.62 + 1.30 + 1.05)
```

A 0.69 EPS gap swings the P/E from **33 to 37** — material for a valuation call.

**Debugging the disagreement (this is the finance judgment, not a code fix):**

- **Source A is internally consistent.** Yahoo's reported P/E (33.06) = price ÷
  its *own* TTM EPS (215.91 / 6.53 = 33.07 ✓). The multiple and its denominator
  come from the same pipeline.
- **The two numbers aren't the same measure.** `get_earnings_history`'s
  `eps_actual` is the **estimate-comparable** quarterly EPS (the figure consensus
  beats/misses are scored against — typically a non-GAAP/adjusted basis).
  `get_stock_price.eps` is the **headline TTM EPS** Yahoo pairs with its P/E.
  Different endpoints, different bases, possibly slightly different windows — they
  were never contracted to reconcile.
- **Who's right?** For a P/E, use the EPS on the *same basis as the price
  multiple* (Source A) — never staple a GAAP price to an adjusted EPS. When the
  number actually drives a decision, **go to the primary source**: the income
  statement in the 10-K/10-Q (which this very toolkit can pull via
  `get_10k_risk_factors`'s sibling filing). Treat both Yahoo numbers as
  secondary.
- **Takeaway for the agent:** do **not** sum `eps_actual` across quarters and
  call it TTM — that silently mixes bases. If two tools disagree, surface *both*
  and name the basis, don't average them.

---

## Scorecard

| Failure | Induced how | Was it a bug? | Fix |
|---|---|---|---|
| (a) Timeout | 1 ms timeout on EDGAR | Yes — unclassified, looked like "no data" | Retry once + classified error (`edgar.py`) |
| (b1) Junk regex | naive first-match extractor | Already fixed in repo | demo proves hardened extractor wins |
| (b2) Junk Wikipedia | query "Block" | Yes — disambiguation passed as success | `_is_disambiguation` → `found: False` (`wiki.py`) |
| (c) Disagreement | TTM vs summed-quarter EPS | No — judgment call | Trust same-basis source; verify against the filing |

**Tests:** 37 pass (`pytest tests -q`), including the two new regression tests.
