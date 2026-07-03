# Sentiment Pulse — Stage Contract
> Layer 2 · Stage 4 of 5 · Last Updated: 2026-05-30

## Inputs
- Layer 4: yfinance `^VIX` daily (5d lookback)
- Layer 4: CBOE equity put/call CSV (public URL, daily)
- Layer 3: `references/sentiment_spec.md` — thresholds and contrarian logic

## Process
Fetch VIX level and direction. Fetch put/call ratio (CBOE CSV primary, graceful fail).
Classify VIX as FEAR / NEUTRAL / GREED and P/C ratio as CONTRARIAN_BULL / NEUTRAL / CONTRARIAN_BEAR.

## Outputs
- Returns dict → `{vix_level, vix_direction, vix_flag, pc_ratio, pc_signal}`
- Shared across all tickers in a portfolio scan (fetch once, reuse)

## Constraints
- VIX thresholds: HIGH=25, LOW=15 (from `_config/config.py`)
- P/C thresholds: HIGH=1.0, LOW=0.7
- CBOE CSV URL may be unavailable — always handle gracefully, mark as UNKNOWN

## Change Log
| Date | Change |
|------|--------|
| 2026-05-30 | Extracted to ICM stage |
| 2026-05-28 | Removed ^PCCE fallback (delisted) |
