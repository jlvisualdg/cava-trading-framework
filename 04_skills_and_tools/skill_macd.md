# Skill: MACD Computation
> Layer 3 · Atomic Capability · Version 1

## Description
Computes MACD(12,26,9) on a price series and returns macro regime classification.

## When to Use
Stage 01_macro_semaphore. Weekly candles only for macro gate.

## Inputs Required
- `close`: pd.Series of closing prices (weekly, 2yr minimum)
- `fast`, `slow`, `signal`: int parameters from `_config/config.py`

## Process
1. EMA(close, fast) - EMA(close, slow) = MACD line
2. EMA(MACD line, signal) = Signal line
3. MACD - Signal = Histogram
4. Classify: BULL if MACD > Signal and hist > 0, BEAR if both negative, else NEUTRAL

## Output Format
```python
{"regime": MacroRegime, "macd": float, "signal": float,
 "histogram": float, "hist_direction": "rising"|"falling"}
```

## Constraints
- Always use adjust=True on price download (split-adjusted)
- Weekly frame only — daily MACD is handled inside Stage 05 for divergence (Sprint 2)
