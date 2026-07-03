# Macro Semaphore — Stage Contract
> Layer 2 · Stage 1 of 5 · Last Updated: 2026-05-30

## Inputs
- Layer 4: yfinance weekly OHLCV (2yr lookback, cached in `.cache/`)
- Layer 3: `references/macd_spec.md` — MACD parameters and interpretation rules

## Process
Fetch weekly candles for the ticker. Compute MACD(12,26,9).
Classify as BULL / BEAR / NEUTRAL based on MACD line vs signal line and histogram direction.
If BEAR → set a hard veto flag that blocks all BUY signals in Stage 5.

## Outputs
- Returns dict → `{regime, macd, signal, histogram, hist_direction}`
- BEAR regime = downstream veto (Stage 5 must respect this gate)

## Constraints
- Parameters: fast=12, slow=26, signal=9 (from `_config/config.py`)
- Weekly timeframe only — do not use daily candles here
- Do NOT override BEAR veto at any downstream stage

## Human Review Gate
No gate — this stage runs automatically every morning.

## Change Log
| Date | Change |
|------|--------|
| 2026-05-30 | Extracted to ICM stage |
| 2026-05-28 | Initial build |
