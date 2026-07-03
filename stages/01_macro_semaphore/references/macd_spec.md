# MACD Specification — Layer 3 Reference

## Formula
```
EMA_fast  = EMA(close, 12)
EMA_slow  = EMA(close, 26)
MACD_line = EMA_fast - EMA_slow
Signal    = EMA(MACD_line, 9)
Histogram = MACD_line - Signal
```

## Classification Rules
| Condition | Regime |
|---|---|
| MACD > Signal AND Histogram > 0 | BULL |
| MACD < Signal AND Histogram < 0 | BEAR |
| Anything else | NEUTRAL |

## Histogram Direction
- `rising` → hist[-1] > hist[-2]
- `falling` → hist[-1] < hist[-2]

## Veto Rule
BEAR on weekly timeframe = hard block on all BUY signals downstream.
A rising histogram while still negative = weakening bear (do not override veto, but flag it).
