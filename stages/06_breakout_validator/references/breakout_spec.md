# Breakout Validation Rules — Layer 3 Reference

## The Core Problem
Market makers create traps: price spikes above resistance to trigger stop-losses
and retail FOMO buys, then immediately reverses. The 15-minute validator
catches these traps before you enter.

## Detection Logic
```
1. breakout_bar    = first 15m bar that CLOSES above resistance_level
2. retest_bar      = subsequent bar where LOW touches resistance_level (±0.3%)
3. confirmation    = retest_bar closes ABOVE resistance_level
```

## Status Definitions
| Status | Meaning | Action |
|---|---|---|
| NO_BREAK | Price hasn't reached resistance yet | Pre-breakout setup — entry zone valid |
| AWAITING_RETEST | Break confirmed, waiting for pullback | Hold — don't chase, let it come back |
| GENUINE_BREAK | Break + retest + hold confirmed | Full confidence — execute entry |
| FAKE_BREAK | Broke above then closed back below | Kill signal — this is a trap |
| SKIPPED | No 15m data or RANGING regime | Stage didn't run |

## Breakout Window
Only flag a breakout if it occurred within the last 8 × 15m bars (2 hours).
Older breaks have already played out — the signal is stale.

## Tolerance Band
±0.3% of the resistance level counts as "at the level" to account for
spread and slippage noise.

## Impact on Signal
- GENUINE_BREAK → size_multiplier × 1.0 (full size, confirmed)
- AWAITING_RETEST → size_multiplier × 0.5 (half size, wait for confirmation)
- NO_BREAK → size_multiplier × 1.0 (pre-breakout, entry zone approach valid)
- FAKE_BREAK → signal BLOCKED (add to conflicts)
