# company-intel-mcp

An **MCP (Model Context Protocol) server** that exposes five company-research tools to any MCP client (Claude Code, Claude Desktop, Hermes, Cursor, etc.). Also runs as a plain terminal CLI for use without an LLM.

Given a ticker, it pulls a one-shot brief on the company — price, history, news, earnings, and 10-K risk factors — in parallel.

| Tool                   | Source         | Key needed?         |
|------------------------|----------------|---------------------|
| `get_stock_price`      | Yahoo Finance  | No                  |
| `get_company_history`  | Wikipedia      | No                  |
| `get_recent_news`      | NewsAPI / RSS  | Free key (optional) |
| `get_earnings_history` | Yahoo Finance  | No                  |
| `get_10k_risk_factors` | SEC EDGAR      | No                  |

## Install

You need Python 3.11+.

```bash
git clone https://github.com/<your-user>/company-intel-mcp.git
cd company-intel-mcp
python -m venv .venv
```

Activate the venv:
- **Windows (PowerShell):** `.\.venv\Scripts\Activate.ps1`
- **macOS / Linux:** `source .venv/bin/activate`

Then install:

```bash
pip install -e .
```

## Use it three ways

### 1. As a CLI

```bash
company-intel NVDA              # full brief: price + history + news + earnings + 10-K
company-intel NVDA --no-risks   # skip the slow 10-K fetch
company-intel NVDA --json       # raw JSON
```

### 2. As an MCP server

The repo ships `.mcp.json`. From any MCP-aware client launched in this directory, the server auto-registers. To register manually elsewhere:

**Claude Code:**
```bash
claude mcp add company-intel /path/to/.venv/bin/company-intel-mcp
```

**Hermes:**
```bash
hermes mcp add company-intel --command /path/to/.venv/bin/company-intel-mcp
```

**Claude Desktop or any other MCP client:** point `command` at `.venv/bin/company-intel-mcp` (or on Windows, `.venv\Scripts\company-intel-mcp.exe`) — no args needed.

### 3. As a Hermes skill (memory-aware)

The `hermes/skills/earnings-brief/` folder ships a skill that orchestrates these tools into a structured analyst-comparison report that remembers prior runs and tells you what changed. Install it once:

```bash
cd hermes/skills/earnings-brief
# follow the platform-specific copy command in INSTALL.md
```

Then invoke:

```bash
hermes -z "earnings brief for NVDA"
```

The skill writes a memory entry after each run, so the next run on the same ticker has a "Since last brief" section that calls out what changed.

## Optional: better news with NewsAPI

`get_recent_news` works key-free (falls back to Google News RSS). For richer metadata, get a free key from [newsapi.org](https://newsapi.org) and:

```bash
cp .env.example .env
# edit .env: NEWS_API_KEY=your-key
```

## Run the tests

```bash
pip install -e ".[dev]"
pytest tests
```

35 tests, all mocked, runs in under a second.

## Architecture

```
src/company_intel/
├── tools/          # Plain Python functions — no MCP/CLI coupling
│   ├── stock.py
│   ├── wiki.py
│   ├── news.py
│   ├── earnings.py
│   └── edgar.py
├── cli.py          # Terminal entry point (rich-formatted brief)
└── server.py       # MCP server wrapper around the tools
hermes/skills/      # Hermes skill that orchestrates the MCP tools
tests/              # Pytest, all external calls mocked
```

The five tool functions are decoupled from any single front-end. Adding a FastAPI web server, a TUI, or a different agent framework is a sibling file — not a rewrite.

## License

MIT
