# Breakout Validator — Stage Contract
> Layer 2 · Stage 6 of 6 · Last Updated: 2026-05-30

## Inputs
- Layer 4: yfinance 15-minute OHLCV (last 3 days)
- Layer 4: resistance_level from Stage 3 GEX (Call Wall) or recent daily high
- Layer 3: `references/breakout_spec.md` — fake vs genuine breakout rules

## Process
After Stage 5 issues a BUY signal, drop to 15-minute chart.
1. Check if price recently broke above the resistance level
2. If breakout detected: wait for pullback retest of that level
3. If price holds above on 15m close → GENUINE_BREAK (confirm signal)
4. If price closes back below → FAKE_BREAK (kill signal, trap detected)
5. If no recent breakout → NO_BREAK (level not yet tested, signal is pre-breakout)

## Outputs
- Returns dict → `{status, level_tested, last_close, retest_held, note}`
- status: GENUINE_BREAK | FAKE_BREAK | AWAITING_RETEST | NO_BREAK | SKIPPED
- Only runs when Stage 5 signal == BUY and call_wall is available

## Constraints
- Only runs for TRENDING and TRANSITIONING regimes — RANGING uses BB, not breakouts
- 15-minute data: last 3 days only (avoids large downloads)
- Breakout window: price must have crossed level within last 8 bars (2 hours)
- If yfinance has no 15m data → return SKIPPED gracefully

## Change Log
| Date | Change |
|------|--------|
| 2026-05-30 | Sprint 3 — new stage |
