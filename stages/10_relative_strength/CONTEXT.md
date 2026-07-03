# Module 10 — Relative Strength / Ratio Engine
> Layer 2 · Sprint 9

## Purpose
Cava allocates by ratio, not by absolute signal. He asks "is X stronger than the
alternative?" and rotates to whatever ratio is rising. This module computes that.

## API
- `ratio_trend(num, den)` → {ratio, trend RISING/FALLING, leader, chg_1m_pct, chg_3m_pct, strength}
- `rank_vs_benchmark(tickers, benchmark="SPY")` → list sorted by RS (3m ratio change), each {ticker, rs_1m, rs_3m, leading}

## Cava pairs (config.RS_PAIRS)
- WGMI / BTC-USD — miners vs bitcoin (Cava prefers miners when ratio rising)
- GDXJ / GDX — juniors vs large miners (juniors lead in gold uplegs)
- GDXJ / GLDM — miners vs physical (miners lead in uptrends, lag in lateral/down)
- URA / SPY — uranium vs market
- SMH / QQQ — semis vs nasdaq (semis led the SpaceX-rebalance fall)

## Consumers
- `rs.py` — standalone ratio dashboard + portfolio RS ranking
- `cava.py` — [REL STR] line: is this ticker leading or lagging SPY

## Data
yfinance daily closes, aligned on common dates. Fresh fetch each run (Live Data Rule).
