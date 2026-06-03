r"""Failure-mode lab — (c) TWO TOOLS DISAGREE.

No sabotage here: two healthy tools in the same toolkit report different
numbers for the same company, and the agent has to decide who to trust.

  - get_stock_price.eps   -> Yahoo's trailing-twelve-month (TTM) EPS, used
                             for the P/E it also returns.
  - get_earnings_history  -> the last four *quarterly* actual EPS figures.

If the toolkit were internally consistent, the four quarters would sum to
the TTM EPS. They don't — and the gap moves the P/E enough to matter.

Run:  .venv\Scripts\python.exe failure-lab\induce_disagreement.py
"""
from __future__ import annotations

import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

from company_intel.tools.earnings import get_earnings_history
from company_intel.tools.stock import get_stock_price

TICKER = "NVDA"

if __name__ == "__main__":
    stock = get_stock_price(TICKER)
    earnings = get_earnings_history(TICKER)

    price = stock["price"]
    ttm_eps = stock["eps"]
    reported_pe = stock["pe_ratio"]

    quarters = earnings["history"][:4]
    summed_eps = sum(q["eps_actual"] for q in quarters if q["eps_actual"] is not None)

    print(f"Ticker: {TICKER}   price=${price}")
    print(f"\nSource A  get_stock_price.eps (TTM)      = {ttm_eps}")
    print(f"          implied/reported P/E            = {reported_pe:.2f}")

    print(f"\nSource B  get_earnings_history last 4 Qs actual EPS:")
    for q in quarters:
        print(f"            {q['quarter'][:10]}  {q['eps_actual']}")
    print(f"          sum of 4 quarters               = {summed_eps:.2f}")
    print(f"          P/E if you used this EPS         = {price / summed_eps:.2f}")

    gap = ttm_eps - summed_eps
    print(f"\nDISAGREEMENT: TTM EPS {ttm_eps} vs summed quarters {summed_eps:.2f} "
          f"(gap {gap:+.2f})")
    print(f"That swings the P/E from {reported_pe:.1f} to {price / summed_eps:.1f}.")
