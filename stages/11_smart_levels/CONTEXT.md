# Module 11 — Barrida v2 + Smart Money
> Layer 2 · Sprint 10

## Purpose
Cava names the levels the algorithm sweeps before reversing, and reads smart money
in options blocks. This module computes both.

## API
- `named_levels(ticker)` → {spot, upleg_origin, gaps[], swing_lows[], nearest_level,
  nearest_kind, dist_pct, status}
  - status: APPROACHING_SWEEP (price near a named level above it) /
            POST_SWEEP (dipped below then recovered — barrida) / CLEAN
- `unusual_options(ticker)` → {available, call_oi, put_oi, skew, bias, top_strikes[]}
  - bias: CALL_HEAVY (bullish) / PUT_HEAVY (bearish/hedge) / BALANCED
  - top_strikes: largest open-interest concentrations (the "51,700 calls" pattern)

## Named levels (the ones Cava points to)
- **upleg_origin** — swing low where the last rally began. Best sweep target: "they
  push price below the origin of the last upleg to expel everyone, then reverse."
- **gaps** — unfilled price gaps act as magnets.
- **swing_lows** — prior pivot lows where stop-losses cluster.

## Consumers
- `fear.py` — enriches the Barrida scan with the nearest named sweep level.
- `cava.py` — [SWEEP] line (named level + status) and [SMART $] line (options skew).

## Notes
- Options unavailable for crypto / many ETFs → {available: False}, handled gracefully.
- Fresh fetch each run (Live Data Rule).
