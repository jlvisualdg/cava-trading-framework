# Decision Tree — Layer 3 Reference

## Vote Sources
| Source | Bull Vote | Bear Vote |
|---|---|---|
| Stage 1 Macro | BULL regime = +1 | BEAR = hard veto |
| Stage 2 Regime | bias=bullish = +1 | bias=bearish = +1 bear |
| Stage 3 GEX | GAMMA_POS = +1 | GAMMA_NEG = +1 bear + CONFLICT |
| Stage 4 VIX | direction=falling = +1 | — |
| Stage 4 P/C | CONTRARIAN_BULL = +1 | CONTRARIAN_BEAR = +1 bear + CONFLICT |

## Signal Thresholds
| Condition | Signal |
|---|---|
| bull_votes ≥ 3 AND bear_votes = 0 | BUY (high confidence) |
| bull_votes ≥ 2 AND bear_votes ≤ 1 | BUY (moderate confidence) |
| bear_votes ≥ 3 | SELL |
| Everything else | NO_TRADE |

## Entry Zone (BUY)
```
entry_high = spot - (spot × 0.0025)     ← 0.25% below spot
entry_low  = spot - (spot × 0.010)      ← 1.0% below spot
```

## Stop-Loss (BUY)
```
If put_wall >= spot × 0.92:
    stop = put_wall × 0.992
Else:
    stop = spot × 0.97    ← 3% floor cap
```

## GAMMA_NEG Stop Adjustment (Sprint 1 — pending)
```
stop = stop × (1 - 0.015)   ← widen by 1.5% when gamma is negative
```

## Conflict Flags
- Added to output when GAMMA_NEG, CONTRARIAN_BEAR, or mixed votes (bull=2, bear=2)
- Macro BEAR veto = immediate NO_TRADE, no further processing
