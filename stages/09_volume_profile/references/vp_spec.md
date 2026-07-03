# Volume Profile Specification — Layer 3 Reference

## Construction Method
Use percentage-based buckets (0.5% of price range) to normalize across
different price levels (ASML $1,681 vs RIVN $17 both get 100 meaningful buckets).

For each daily candle: distribute volume proportionally across the candle's
High-Low range into the price buckets it covers.

## Key Levels
| Level | Definition | Trading Implication |
|---|---|---|
| POC | Price bucket with highest total volume | Strongest magnet — price returns here |
| HVN | Top 20% buckets by volume | Resistance above spot, support below |
| LVN | Bottom 20% buckets by volume | Price moves fast through here |

## Sequential Target Logic (Cava)
When price breaks above an HVN, short sellers at that level cover → momentum
carries to next HVN. T1→T2→T3 are the sequential HVNs above current spot.

## Flush/Barrida Detection
A "barrida" occurs when price closes BELOW a major HVN then RECOVERS above it.
The HVN that was swept = now confirmed support. High-conviction buy.

## Stop Anchor Improvement
Nearest HVN below spot (from volume profile) is a stronger stop anchor
than put_wall × 0.992 because it represents where real buyers defended price.
