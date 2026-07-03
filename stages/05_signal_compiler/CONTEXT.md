# Signal Compiler — Stage Contract
> Layer 2 · Stage 5 of 5 · Last Updated: 2026-05-30

## Inputs
- Layer 4: outputs from stages 1–4 (dicts passed in memory)
- Layer 3: `references/decision_tree.md` — voting logic and signal rules
- Layer 3: `../../_config/risk_rules.md` — position sizing formula

## Process
1. Check Stage 1 veto — if BEAR macro, return NO_TRADE immediately
2. Collect bull/bear votes from stages 2–4
3. Apply decision thresholds to determine BUY / SELL / NO_TRADE
4. If BUY: calculate entry zone, stop-loss, and position size
5. Collect all conflict flags into a list

## Outputs
- Returns dict → `{signal, entry_low, entry_high, stop, risk_dollars, lots, conflicts, rationale}`
- This dict feeds the terminal output formatter in `cava.py`

## Constraints
- Position size formula: `Capital × Risk% / (Entry - Stop)` — hardcoded, never bypass
- Stop must never be set more than 3% below entry (cap rule)
- Put wall ignored as stop anchor if > 8% from spot
- Take-profit targets (Sprint 1): Call Wall = primary target

## Change Log
| Date | Change |
|------|--------|
| 2026-05-30 | Extracted to ICM stage; stop sanity cap added |
| 2026-05-28 | Initial build |
