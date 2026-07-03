# Elliott Wave Detector — Stage Contract
> Layer 2 · Stage 7 of 7 · Last Updated: 2026-05-30

## Inputs
- Layer 4: yfinance daily OHLCV (1yr lookback)
- Layer 3: `references/ew_spec.md` — Fibonacci rules and wave validation

## Process
1. Find last 10 significant swing highs/lows using peak/trough detection
2. Label alternating swings as wave points W0→W5
3. Validate Fibonacci relationships between waves (Wave 2 retraces 50–78.6% of W1, etc.)
4. Classify current wave position (W1, W3, W5, or corrective)
5. Detect throw-over: W5 extends above the W1–W3 channel → terminal signal
6. Project Fibonacci targets for next wave

## Outputs
- Returns dict → `{wave_position, confidence, throw_over, fib_target, note}`
- wave_position: W1 | W3 | W5 | CORRECTIVE | UNCLEAR
- confidence: HIGH | MEDIUM | LOW
- throw_over: bool — if True, reversal imminent

## Constraints
- Minimum 6 months of daily data required
- Min 5 significant swings needed for valid count
- Confidence degrades if Fibonacci ratios are off by >15%
- Wave 3 can NEVER be the shortest wave — violates EW rules, count is invalid

## Change Log
| Date | Change |
|------|--------|
| 2026-05-30 | Sprint 4 — new stage |
