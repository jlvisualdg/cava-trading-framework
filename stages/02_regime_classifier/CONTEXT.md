# Regime Classifier — Stage Contract
> Layer 2 · Stage 2 of 5 · Last Updated: 2026-05-30

## Inputs
- Layer 4: yfinance daily OHLCV (1yr lookback, cached in `.cache/`)
- Layer 3: `references/adx_spec.md` — ADX formula and thresholds

## Process
Compute ADX(14) on daily candles. Classify regime.
Also compute DI+ and DI- to determine directional bias (bullish/bearish).

## Outputs
- Returns dict → `{regime, adx, di_plus, di_minus, bias}`
- Regime feeds Stage 5 decision tree and activates correct strategy module:
  - TRENDING → MA crossover + MACD momentum logic
  - RANGING → Bollinger Bands / mean reversion (Sprint 1)
  - TRANSITIONING → reduced confidence, tighter signal requirements

## Constraints
- ADX period: 14 (from `_config/config.py`)
- TRENDING threshold: ADX > 30
- RANGING threshold: ADX < 20
- Do not use ADX for direction — only for trend strength

## Change Log
| Date | Change |
|------|--------|
| 2026-05-30 | Extracted to ICM stage |
| 2026-05-28 | Initial build |
