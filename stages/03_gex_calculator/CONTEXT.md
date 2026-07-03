# GEX Calculator — Stage Contract
> Layer 2 · Stage 3 of 5 · Last Updated: 2026-05-30

## Inputs
- Layer 4: yfinance options chain (all expirations ≤ 45 DTE, cached 1hr)
- Layer 3: `references/gex_spec.md` — GEX formula and wall definitions

## Process
Pull options chain. If gamma data available (>10 non-zero rows) → compute real GEX.
If gamma missing (common with yfinance) → fall back to OI concentration for walls.
Find Zero Gamma, Call Wall, Put Wall. Classify GAMMA_POS or GAMMA_NEG.

## Outputs
- Returns dict → `{spot, zero_gamma, call_wall, put_wall, gamma_regime, total_gex_bn}`
- Optional `note` field if OI-only fallback was used
- Optional `error` field if no options data available at all

## Constraints
- Only use strikes within ±25% of spot for GEX computation
- Put/Call walls must be within ±20% of spot or they are ignored by Stage 5
- DTE max: 45 days (from `_config/config.py`)

## Change Log
| Date | Change |
|------|--------|
| 2026-05-30 | Extracted to ICM stage; added OI fallback sanity checks |
| 2026-05-28 | Initial build |
