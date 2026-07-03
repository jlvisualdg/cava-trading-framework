# Sentiment Specification — Layer 3 Reference

## VIX Classification
| VIX Level | Flag | Trading Implication |
|---|---|---|
| > 25 | FEAR | Panic conditions. If also falling → contrarian buy setup |
| 15–25 | NEUTRAL | Normal conditions |
| < 15 | GREED | Complacency. Reduces conviction on BUY signals |

## VIX Direction
- Falling VIX = fear unwinding = bullish vote (+1)
- Rising VIX = fear building = bearish caution

## Put/Call Ratio Classification
| P/C | Signal | Logic |
|---|---|---|
| > 1.0 | CONTRARIAN_BULL | Crowd is too bearish → fade them → BUY |
| 0.7–1.0 | NEUTRAL | Normal hedging |
| < 0.7 | CONTRARIAN_BEAR | Crowd is too bullish → fade them → SELL |

## Voting Weight in Stage 5
- VIX falling → +1 bull vote
- CONTRARIAN_BULL → +1 bull vote
- CONTRARIAN_BEAR → +1 bear vote, adds CONFLICT flag
- FEAR + CONTRARIAN_BULL together → +1 additional bull vote (extreme fear = high-conviction bottom)

## COT Integration (Sprint 3 — pending)
Commercials net long + Large Speculators net short = strongest contrarian bull signal.
Will add as a third data point in this module when CFTC parser is built.
