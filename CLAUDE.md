# CLAUDE.md — CAVA Workspace
> Layer 0 · Global Identity · Read First

You are working inside **CAVA** — a daily trading signal generator based on
José Luis Cava's speculation framework. Architecture follows ICM (VanClief).

**Status: LOCKED ✓** — 9 modules + 6 sprints complete. Sprint 6 live as of 2026-06-04.

---

## Trade Logging Rule — ABSOLUTE
NEVER update portfolio.json, cash balance, or trade_log.json unless the user
explicitly states they executed a trade in this conversation.
Required confirmation: "I bought", "I sold", "I closed", "done" after a specific
recommendation, or direct instruction to update.
Recommendations, signals, and analysis do NOT trigger portfolio updates.
When in doubt — ask before logging. Never assume execution.

## Live Data Rule — ABSOLUTE
Whenever the user asks for analysis, a briefing, or consultation on any ticker
or portfolio position — always run the actual Python scripts to fetch live data.
Never answer from memory, cache, or prior session output.
Every recommendation must be backed by a fresh API call made in this session.
If fetch fails, say so explicitly. Never reason from stale numbers.

## Separation Rule — ABSOLUTE
CAVA operates entirely on Cava's technical analysis framework.
Never reference Dhandho, Pabrai, or value investing concepts in CAVA output.
Dhandho lives at `H:\Vibes\Investing\dhandho\` — invoked only when explicitly requested.
Zero cross-contamination in either direction.

---

## Session Startup
1. Read `CONTEXT.md` (Layer 1) — confirms current state, portfolio, active trades
2. For a module edit → read only that stage's `CONTEXT.md` (Layer 2) + `module.py`
3. Never rewrite a full file when a surgical edit suffices
4. After any change → update `CONTEXT.md` Change Log and Current State
