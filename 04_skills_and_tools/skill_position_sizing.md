# Skill: Position Sizing
> Layer 3 · Atomic Capability · Version 1

## Description
Computes exact fractional lot size based on account risk, entry, and stop-loss.
The core risk management formula — hardcoded, never bypassed.

## When to Use
Stage 05_signal_compiler, after entry and stop are determined.

## Inputs Required
- `account_size`: float — total account in USD
- `risk_pct`: float — % of account to risk (e.g. 1.0)
- `entry_price`: float — upper bound of entry zone
- `stop_price`: float — stop-loss level

## Formula
```
risk_dollars = account_size × (risk_pct / 100)
risk_per_lot = entry_price - stop_price
lots         = risk_dollars / risk_per_lot
```

## Output Format
```python
{"risk_dollars": float, "lots": float}
```
Lots is fractional — works with brokers supporting fractional shares (e.g. Hapi).

## Constraints
- If risk_per_lot ≤ 0 (stop above entry) → return None, flag as error
- Minimum meaningful trade: lots ≥ 0.01
- Account tiers per `_config/risk_rules.md`

## Example
```
Account: $2,500 | Risk: 2% → risk_dollars = $50
Entry: $516 | Stop: $500 → risk_per_lot = $16
Lots = $50 / $16 = 3.125 shares (fractional ✓)
```
