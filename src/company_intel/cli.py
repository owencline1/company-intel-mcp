"""Terminal CLI for the company-intel toolkit.

Usage:
    company-intel NVDA
    company-intel NVDA --no-risks      # skip slow 10-K fetch
    company-intel NVDA --json          # raw JSON instead of pretty output
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor

# Python 3.14 on Windows still defaults stdio to cp1252; unicode arrows etc. blow up
# when the output is piped/redirected. Reconfigure to UTF-8 before anything prints.
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except (AttributeError, OSError):
    pass

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from company_intel.tools.earnings import get_earnings_history
from company_intel.tools.edgar import get_10k_risk_factors
from company_intel.tools.news import get_recent_news
from company_intel.tools.stock import get_stock_price
from company_intel.tools.wiki import get_company_history

console = Console()


def fmt_large(n) -> str:
    if n is None:
        return "N/A"
    if n >= 1e12:
        return f"${n / 1e12:.2f}T"
    if n >= 1e9:
        return f"${n / 1e9:.2f}B"
    if n >= 1e6:
        return f"${n / 1e6:.2f}M"
    return f"${n:,.0f}"


def fmt_float(v, prefix="", suffix="") -> str:
    if v is None:
        return "N/A"
    try:
        return f"{prefix}{float(v):.2f}{suffix}"
    except (TypeError, ValueError):
        return "N/A"


def run_brief(ticker: str, include_risks: bool = True) -> dict:
    """Run the four tools for a ticker. Stock first (we need the company name)."""
    ticker = ticker.upper().strip()

    with console.status(f"[dim]Fetching price for {ticker}…[/dim]"):
        stock = get_stock_price(ticker)

    company_name = stock.get("name") or ticker

    tasks = {
        "wiki": lambda: get_company_history(company_name),
        "news": lambda: get_recent_news(company_name, max_results=8),
        "earnings": lambda: get_earnings_history(ticker, limit=8),
    }
    if include_risks:
        tasks["risks"] = lambda: get_10k_risk_factors(ticker)

    status_msg = f"[dim]Pulling history, news, earnings{', and 10-K' if include_risks else ''}…[/dim]"
    with console.status(status_msg):
        with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
            futures = {key: executor.submit(fn) for key, fn in tasks.items()}
            results = {key: f.result() for key, f in futures.items()}

    results["stock"] = stock
    return results


def render(results: dict, include_risks: bool) -> None:
    stock = results["stock"]
    wiki = results["wiki"]
    news = results["news"]
    earnings = results.get("earnings")
    risks = results.get("risks")

    ticker = stock["ticker"]
    name = stock.get("name") or ticker

    console.rule(f"[bold cyan]{name}  ({ticker})[/bold cyan]")

    if stock.get("error"):
        console.print(f"[red]Price unavailable:[/red] {stock['error']}")
    else:
        price = stock.get("price") or 0
        change = stock.get("change") or 0
        change_pct = stock.get("change_pct") or 0
        color = "green" if change >= 0 else "red"
        arrow = "▲" if change >= 0 else "▼"
        console.print(
            f"[bold white]${price:.2f}[/bold white]  "
            f"[{color}]{arrow} {change:+.2f} ({change_pct:+.2f}%)[/{color}]"
        )
        tbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
        tbl.add_column(style="dim")
        tbl.add_column()
        tbl.add_row("Market Cap", fmt_large(stock.get("market_cap")))
        tbl.add_row("P/E (TTM)", fmt_float(stock.get("pe_ratio")))
        tbl.add_row("EPS (TTM)", fmt_float(stock.get("eps"), prefix="$"))
        tbl.add_row(
            "52-Week Range",
            f"{fmt_float(stock.get('fifty_two_week_low'), prefix='$')} – "
            f"{fmt_float(stock.get('fifty_two_week_high'), prefix='$')}",
        )
        tbl.add_row("Exchange", stock.get("exchange") or "N/A")
        console.print(tbl)

    console.print("\n[bold]History[/bold] [dim](Wikipedia)[/dim]")
    if wiki.get("found"):
        console.print(Panel(
            wiki["summary"],
            border_style="dim",
            title=wiki["title"],
            title_align="left",
        ))
        console.print(f"  [dim]{wiki['url']}[/dim]")
    else:
        console.print(f"  [dim]{wiki.get('error', 'No Wikipedia data.')}[/dim]")

    console.print(f"\n[bold]Recent News[/bold] [dim](via {news.get('source', '?')})[/dim]")
    articles = news.get("articles", [])
    if articles:
        for a in articles[:8]:
            source = a.get("source") or "?"
            console.print(f"  • [dim]{source}[/dim]  {a.get('title')}")
    elif news.get("error"):
        console.print(f"  [dim]{news['error']}[/dim]")
    else:
        console.print("  [dim]No news found.[/dim]")

    if earnings:
        console.print("\n[bold]Earnings vs Estimate[/bold] [dim](last 8 quarters)[/dim]")
        if earnings.get("error"):
            console.print(f"  [dim]{earnings['error']}[/dim]")
        elif earnings.get("history"):
            etbl = Table(box=box.SIMPLE, padding=(0, 2))
            etbl.add_column("Quarter", style="dim")
            etbl.add_column("Estimate", justify="right")
            etbl.add_column("Actual", justify="right")
            etbl.add_column("Surprise", justify="right")
            for q in earnings["history"]:
                surprise_pct = q.get("surprise_pct")
                if surprise_pct is None:
                    surprise_str = "[dim]N/A[/dim]"
                else:
                    color = "green" if surprise_pct >= 0 else "red"
                    surprise_str = f"[{color}]{surprise_pct:+.2f}%[/{color}]"
                etbl.add_row(
                    (q["quarter"] or "")[:10],
                    fmt_float(q.get("eps_estimate"), prefix="$"),
                    fmt_float(q.get("eps_actual"), prefix="$"),
                    surprise_str,
                )
            console.print(etbl)
        else:
            console.print("  [dim]No earnings history available.[/dim]")

    if include_risks and risks:
        console.print("\n[bold]10-K Risk Factors[/bold] [dim](most recent filing)[/dim]")
        if risks.get("error"):
            console.print(f"  [dim]{risks['error']}[/dim]")
        else:
            rf = risks.get("risk_factors") or ""
            preview = rf[:2000]
            if len(rf) > 2000:
                preview += "\n\n[… truncated. Full text in the filing.]"
            console.print(Panel(
                preview,
                border_style="dim",
                title=f"{risks.get('accession', '')}  •  filed {risks.get('filing_date', '')}",
                title_align="left",
            ))
            console.print(f"  [dim]{risks.get('url', '')}[/dim]")

    console.print()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="company-intel",
        description="Brief a company: price, history, news, and 10-K risk factors.",
    )
    parser.add_argument("ticker", help="Stock ticker, e.g. NVDA")
    parser.add_argument(
        "--no-risks",
        action="store_true",
        help="Skip the SEC 10-K fetch (faster, useful for non-US tickers).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print raw JSON instead of formatted output.",
    )
    args = parser.parse_args()

    results = run_brief(args.ticker, include_risks=not args.no_risks)

    if args.json:
        # Cap the risk-factor text so a JSON dump stays readable
        if results.get("risks") and results["risks"].get("risk_factors"):
            rf = results["risks"]["risk_factors"]
            if len(rf) > 5000:
                results["risks"]["risk_factors"] = rf[:5000] + "…[truncated]"
        print(json.dumps(results, indent=2, default=str))
        return

    render(results, include_risks=not args.no_risks)


if __name__ == "__main__":
    main()
