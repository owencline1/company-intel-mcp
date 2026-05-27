# Installing the earnings-brief skill into Hermes

Copy `SKILL.md` into your Hermes skills directory under any category.
The recommended location:

**Windows:**
```powershell
$dst = "$env:LOCALAPPDATA\hermes\skills\research\earnings-brief"
New-Item -ItemType Directory -Force $dst | Out-Null
Copy-Item .\SKILL.md $dst\SKILL.md
```

**macOS / Linux:**
```bash
dst=~/.local/share/hermes/skills/research/earnings-brief
mkdir -p "$dst"
cp ./SKILL.md "$dst/SKILL.md"
```

Then verify Hermes picked it up:

```bash
hermes skills list | grep earnings-brief
```

You should see it under the `research` category. The skill requires:

- The `company-intel` MCP server registered (see the main README)
- Hermes' `memory` and `session_search` tools enabled (default)
- Optional: Telegram configured if you want phone delivery

## Invoke it

```bash
hermes -z "earnings brief for NVDA"
```

The first run on a ticker establishes a baseline in memory. Subsequent runs
will populate the "Since last brief" section with what changed.
