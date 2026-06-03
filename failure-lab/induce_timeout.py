r"""Failure-mode lab — (a) TIMEOUT.

Drives the REAL get_10k_risk_factors against SEC EDGAR, but forces every
HTTP call to use a sub-millisecond timeout so the server physically cannot
answer in time. This produces a genuine requests.Timeout from the network
stack — not a faked exception — and lets us watch how the tool copes.

Run:  .venv\Scripts\python.exe failure-lab\induce_timeout.py
"""
from __future__ import annotations

import json
import sys

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

from company_intel.tools import edgar

# --- the sabotage -----------------------------------------------------------
# edgar.py calls session.get(url, timeout=15|60). We wrap Session.get so that
# no matter what timeout the tool asks for, it gets 0.001s — far too short for
# a real round-trip to sec.gov. Everything else about the call is untouched.
_real_get = requests.Session.get


def _impatient_get(self, url, **kwargs):
    kwargs["timeout"] = 0.001
    return _real_get(self, url, **kwargs)


requests.Session.get = _impatient_get
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print(">>> Calling get_10k_risk_factors('NVDA') with a 1ms timeout...\n")
    result = edgar.get_10k_risk_factors("NVDA")

    # Trim the giant risk_factors field if (somehow) present, for readability.
    if result.get("risk_factors"):
        result["risk_factors"] = result["risk_factors"][:200] + "…"

    print(json.dumps(result, indent=2))
    print("\n--- what the agent actually sees ---")
    print(f"error field: {result['error']!r}")
    print(f"risk_factors: {result['risk_factors']!r}")
