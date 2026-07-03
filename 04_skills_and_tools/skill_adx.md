# Skill: ADX Computation
> Layer 3 · Atomic Capability · Version 1

## Description
Computes ADX(14), DI+, DI- on daily OHLCV. Returns trend regime and directional bias.

## When to Use
Stage 02_regime_classifier. Daily candles only.

## Inputs Required
- `df`: pd.DataFrame with High, Low, Close columns
- `period`: int (default 14, from config)

## Process
1. True Range = max(H-L, |H-PrevC|, |L-PrevC|)
2. +DM / -DM directional movement
3. Smooth TR, +DM, -DM with EWM alpha=1/period
4. DI+ = 100 × smoothed(+DM) / ATR
5. DI- = 100 × smoothed(-DM) / ATR
6. DX = 100 × |DI+ - DI-| / (DI+ + DI-)
7. ADX = EWM(DX, alpha=1/period)

## Output Format
```python
{"regime": TrendRegime, "adx": float,
 "di_plus": float, "di_minus": float, "bias": "bullish"|"bearish"}
```

## Constraints
- ADX measures strength, not direction — never infer direction from ADX alone
- Use DI+ vs DI- for directional bias only
