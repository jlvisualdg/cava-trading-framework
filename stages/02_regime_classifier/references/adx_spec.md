# ADX Specification — Layer 3 Reference

## Formula
```
TR      = max(High-Low, |High-PrevClose|, |Low-PrevClose|)
+DM     = max(High - PrevHigh, 0) if > -DM else 0
-DM     = max(PrevLow - Low, 0)   if > +DM else 0
ATR     = EMA(TR, period)
+DI     = 100 × EMA(+DM, period) / ATR
-DI     = 100 × EMA(-DM, period) / ATR
DX      = 100 × |+DI - -DI| / (+DI + -DI)
ADX     = EMA(DX, period)
```

## Regime Thresholds
| ADX | Regime | Strategy Mode |
|---|---|---|
| > 30 | TRENDING | MA crossover + MACD momentum |
| 20–30 | TRANSITIONING | Reduced confidence, smaller size |
| < 20 | RANGING | Bollinger Bands / mean reversion |

## Bias Rules
- DI+ > DI- → bullish momentum
- DI- > DI+ → bearish momentum
- Used as a tiebreaker vote in Stage 5
