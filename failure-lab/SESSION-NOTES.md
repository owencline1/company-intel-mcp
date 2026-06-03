# Session handoff — Week 4 failure-mode lab

_Last worked: 2026-06-03. Resume target: 2026-06-04. Friday senior review: 2026-06-05._

## Where this stands
Failure-mode lab is **done and green (37 tests pass)** but **NOT yet committed**.
All work is on branch `week4-failure-lab` (branched off `main`).

To resume the live chat: `claude --resume` from this repo and pick the
"failure-mode lab" session. Or just read this file + `failure-lab/README.md`.

## What changed (uncommitted, on branch `week4-failure-lab`)
- `src/company_intel/tools/edgar.py` — `_get()` retry-once-on-timeout wrapper +
  classified `Timeout`/`ConnectionError` handling (above the generic `except`).
- `src/company_intel/tools/wiki.py` — `_is_disambiguation()`; disambiguation
  pages now return `found: False` with a recovery hint instead of junk.
- `tests/test_edgar.py` — `test_timeout_is_classified_and_retried` (asserts
  classified message + exactly 2 calls = 1 retry).
- `tests/test_wiki.py` — `test_disambiguation_page_rejected_as_not_found`.
- `failure-lab/` (new): `induce_timeout.py`, `induce_junk.py`,
  `induce_disagreement.py`, `README.md` (the writeup deliverable), this file.

## The three failures (one-line each)
- (a) **Timeout** — EDGAR; bare `except` made a transient timeout look like
  "no risk factors". Fixed: retry + classified error.
- (b) **Junk** — Wikipedia disambiguation ("Block") passed as success
  (`found: True`). Fixed: detect + reject. Also demoed the naive-EDGAR-regex
  TOC-junk bug (already fixed in repo) by contrast.
- (c) **Disagreement** — NVDA TTM EPS 6.53 vs summed-quarters 5.84 (P/E 33 vs 37).
  Not a bug — judgment call. Trust same-basis source; verify against the filing.

## Next steps (pick up here)
1. **Decide on the commit.** Work is uncommitted — that's the only real risk.
   Suggested: commit this branch as the Week-4 deliverable checkpoint.
2. Optional: fold the deeper "how I debugged it" walkthroughs (from the chat)
   into `failure-lab/README.md` so the committed doc carries the reasoning, not
   just results.
3. Decide whether to merge `week4-failure-lab` into `main` or keep separate.
4. **Friday gate (the one that matters):** read a fresh 10-K cold in <30 min and
   name the 3 risks that matter — unassisted. The lab doesn't prepare you for
   this; reading filings does. Don't let polishing the lab crowd that out.

## Honest note to self
The lab is solid engineering, but it's the *agent/tooling* half of the week.
The resume-defining deliverable is the finance judgment (esp. failure (c) and
the cold 10-K read). Don't over-invest more time in the tool code.
