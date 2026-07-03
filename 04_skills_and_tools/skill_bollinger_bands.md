# Skill: Bollinger Bands (Ranging Market Strategy)
> Layer 3 · Atomic Capability · Version 1 · Sprint 1 — PENDING

## Description
Computes Bollinger Bands for mean-reversion signals when ADX < 20 (RANGING regime).
Activates only when Stage 02 returns RANGING — replaces MA crossover logic entirely.

## When to Use
Stage 05_signal_compiler when regime = RANGING (ADX < 20).

## Inputs Required
- `close`: pd.Series — daily closing prices
- `period`: int — lookback (default 20)
- `std_dev`: float — band width multiplier (default 2.0)

## Formula
```
middle = SMA(close, period)
std    = rolling_std(close, period)
upper  = middle + (std × std_dev)
lower  = middle - (std × std_dev)
%B     = (close - lower) / (upper - lower)
```

## Signal Logic (RANGING only)
- Price touches lower band (%B < 0.05) → BUY signal (mean reversion up)
- Price touches upper band (%B > 0.95) → SELL signal (mean reversion down)
- Entry = current price, Stop = band extreme × 0.995
- Target = middle band (not Call Wall — GEX walls less relevant in ranging)

## Output Format
```python
{"upper": float, "middle": float, "lower": float,
 "pct_b": float, "signal": "BUY"|"SELL"|"NEUTRAL"}
```

## Constraints
- ONLY active when ADX < 20
- Do NOT use in TRENDING or TRANSITIONING regimes
- Bands expand during news events — check VIX before entering
