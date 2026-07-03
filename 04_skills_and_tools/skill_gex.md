# Skill: GEX Computation
> Layer 3 · Atomic Capability · Version 1

## Description
Computes Gamma Exposure from options chain. Finds Zero Gamma, Call Wall, Put Wall.
Falls back to OI concentration when gamma values are missing (common with yfinance).

## When to Use
Stage 03_gex_calculator.

## Inputs Required
- `ticker`: str — yfinance Ticker object
- `spot`: float — current price
- `dte_max`: int — max days to expiry (default 45)

## Process (gamma path)
1. Filter expirations to DTE ≤ 45
2. For each expiry: pull calls + puts, extract strike/gamma/OI
3. GEX per row = gamma × OI × 100 × spot² (puts negative)
4. Filter to strikes within ±25% of spot
5. Cumulative GEX by strike → find sign change = Zero Gamma
6. Call Wall = highest call OI strike above spot
7. Put Wall = highest put OI strike below spot

## Process (OI fallback, < 10 gamma rows)
1. Same wall logic using OI concentration only
2. Zero Gamma = round(spot) — set to current price as neutral assumption

## Output Format
```python
{"spot": float, "zero_gamma": float, "call_wall": float,
 "put_wall": float, "gamma_regime": "GAMMA_POS"|"GAMMA_NEG",
 "total_gex_bn": float, "note": str (optional)}
```

## Constraints
- Cache result for 1hr (options data doesn't change intraday frequently)
- Ignore put/call walls more than 8% from spot in Stage 5 stop calculations
