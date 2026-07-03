# GEX Specification — Layer 3 Reference

## GEX Formula (per strike)
```
GEX_call = gamma × OI × 100 × spot²
GEX_put  = gamma × OI × 100 × spot² × (-1)   ← puts are negative
Net_GEX  = sum(GEX_call + GEX_put) across all strikes
```

## Zero Gamma Level
The strike price where cumulative GEX crosses zero (sorted low→high).
Fallback: strike with minimum absolute cumulative GEX.

## Walls (OI-based when gamma unavailable)
- **Call Wall**: highest OI strike *above* spot → acts as price ceiling
- **Put Wall**: highest OI strike *below* spot → acts as price floor / support

## Regime Rules
| Condition | Regime | Behavior |
|---|---|---|
| Spot > Zero Gamma | GAMMA_POS | Dealers absorb moves, mean-reversion |
| Spot < Zero Gamma | GAMMA_NEG | Dealers amplify moves, trend acceleration |

## GAMMA_NEG Implications (Sprint 1)
When GAMMA_NEG: widen stop-loss by 1.5× and expect larger candles.
CTAs (trend-following algorithms) pile on in this regime — do not fade the move.

## Data Quality Note
yfinance rarely returns populated gamma values. OI-concentration walls are used
as a reliable fallback and are historically well-correlated with true GEX walls.
