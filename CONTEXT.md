# CAVA — Task Routing
> Layer 1 · Last Updated: 2026-06-05

## Identity
- **Owner:** Personal trading tool — Hapi broker, fractional shares
- **Account:** ~$1,969.32 total | ~$261.75 cash (est.) | 17 active + 3 watchlist
- **Entry points:** `cava.py` · `portfolio.py` · `snapshot.py` · `fear.py` · `schedule.py`
- **Data:** yfinance (equities + FX) · CBOE · CFTC · FRED (AAII/2Y/Fed WALCL) · Treasury API · Polymarket (all free)

## Objective
Run every morning. Scan all holdings, output BUY/SELL/NO_TRADE with entry zone,
stop-loss, take-profit, and position size. Check schedule.py for triggered modules.
Every Friday after 4pm run snapshot.py.

## Commands
```
python schedule.py                              → check triggers, auto-fire due modules
python portfolio.py --risk 2.0                 → daily portfolio brief
python portfolio.py --risk 2.0 --no-cache      → force fresh data

python cava.py --ticker CRWD --account 2078 --risk 2.0          → single ticker
python cava.py --ticker CRWD --account 2078 --risk 2.0 --no-cache

python fear.py                   → fear+flush scan on full portfolio
python fear.py MSTR BTC-USD      → fear scan on specific tickers
python signals_log.py --report   → resolve signal outcomes + hit-rate by type (feedback loop)
python rs.py                     → relative-strength: Cava ratio pairs + portfolio RS vs SPY
python rs.py WGMI BTC-USD        → single custom ratio pair
python snapshot.py               → Friday weekly snapshot + dashboard rebuild
python dhandho.py --buylist      → Dhandho long-term buy list (separate tool)

python portfolio.py --update TICKER SHARES PRICE   → log confirmed trade
python portfolio.py --cash AMOUNT                  → update cash balance
python cava.py --ticker X --log WIN|LOSS           → log trade outcome
```

## Stage Sequence (11 modules)
| Stage | Module | What it does |
|---|---|---|
| 01 | Macro Semaphore | Weekly MACD → BULL/BEAR/NEUTRAL + divergence detection |
| 02 | Regime Classifier | ADX + displaced MAs + Bollinger Bands |
| 03 | GEX Calculator | Black-Scholes gamma, Zero Gamma, Call/Put Walls |
| 04 | Sentiment Pulse | VIX + P/C + COT + AAII + TGA + 2Y-FF + Polymarket + Currency + Fed + Global Liq + Top-check |
| 05 | Signal Compiler | All votes → BUY/SELL/NO_TRADE + Cava Confirmed tier |
| 06 | Breakout Validator | 15m chart — genuine vs fake breakout |
| 07 | Elliott Wave | Wave position, throw-over, Fibonacci targets |
| 09 | Volume Profile | POC, HVN/LVN, sequential targets, Barrida detection |
| 10 | Relative Strength | Ratio engine — leading/lagging vs benchmark + Cava pairs |
| 11 | Smart Levels | Barrida v2 (named sweep levels) + smart-money options blocks |

## Standalone Tools
- `fear.py` — Fear + Flush / Barrida scanner. On demand, not daily.
- `schedule.py` — Auto-trigger intelligence. Checks 8 conditions, fires modules.
- `snapshot.py` — Friday weekly equity curve + CAVA state logger. Dashboard (performance/dashboard.html)
  is decision-validation focused: equity curve, signal hit-rate by type, holdings P&L, open-signals table,
  and a SYSTEM verdict line driven by the feedback-loop hit-rate.
- `signals_log.py` — Feedback loop. Auto-records every BUY/SELL from portfolio.py,
  resolves outcomes (WIN if tp1 hit before stop), reports real hit-rate by signal type.
  Cached hit-rate feeds the compiler's selectivity gate.
- `rs.py` — Relative strength. Cava ratio pairs (WGMI/BTC, GDXJ/GDX, etc.) + portfolio
  RS ranking vs SPY. Cava's allocation logic: rotate to whatever ratio is rising.

## Active Framework Overrides (2026-06-16)
These are manual overrides where Cava's explicit video framework contradicts a system signal.
Remove once condition is resolved.

| Ticker | System Signal | Override | Reason |
|--------|--------------|---------|--------|
| GLDM | EXIT | HOLD — 8% fixed allocation | Gold barrida confirmed (Jun 15 video). Two supply shocks resolved. Bottom likely formed. |
| GDXJ | EXIT | HOLD — no new adds yet | Wait for $28.5 GDX sweep + recovery before adding per HOPLA rule |
| MSTR | EXIT | HOLD — BTC amplifier play | User-confirmed. BTC bounce thesis intact. |
| GOOGL | EXIT | HOLD (core) / SELL LIMIT $400 (tactical) | Long-term core override. Exit only applies to tactical 0.19857sh via existing limit order. |

## Turbulence Window — May → September 2026 (Cava's predicted correction)
Source: Cava June 18 video. Friday's tech/crypto/gold selloff = the turbulence Cava forecast since Jan.
**This is a DIP, not a top.** No euphoria+tightening+barrida triple = not a regime change. Stay constructive.

| Signal | Level | Meaning | Action |
|--------|-------|---------|--------|
| SOX semiconductor index | **588 support** | Broken Friday → corrective phase (proportional to prior rise) | Wait for reclaim of 588 OR next uptrend line to hold before adding semis |
| FOMC / Kevin Warsh | June 17 meeting | Market fears 2 hikes; Cava says exaggerated | Bond-market overreaction = contrarian opportunity if inflation stays calm |
| Semi leadership | SMH → SEMI rotation | Mega-cap concentration broadening to global semis | Our NVDA/AMD/TSM mega-cap tilt may lag a broader basket |
| Underlying thesis | Economy 2.7% GDP, earnings strong | BULLISH underneath the turbulence | The correction is the setup to redeploy cash, not exit core |

**Reframe for the all-EXIT signal streak (Jun 16-18):** the system reading every holding as EXIT is the
turbulence, NOT a top. Per the 3-conditions check, we lack the euphoria+tightening+barrida triple.
Protect winners with trailing stops; do not panic-sell core. Cash reserve is for buying this dip's bottom.

## Oil Risk Watch — Summer 2026 (63-day window)
Source: Cava June 16 video. Critical near-term risk for all equity positions.

| Signal | Level | Due | Action |
|--------|-------|-----|--------|
| NYMEX Cushing inventory | <20M barrels = critical threshold | ~June 19-20 (est.) | If breached → oil short squeeze risk → equities risk-off |
| Brent support | $80.00 | Live | Hold = market still optimistic on deal. Break = oil spike coming. |
| Iran MOU timeline | 60 days from signing | ~Aug 2026 | Not a treaty. Negotiations can fail. Each week = potential headline risk. |
| SPR depletion | Near 1983 lows | Now | Trump has no more price suppression tool |

**Rule**: Do NOT deploy cash reserve into equities until Cushing situation resolves. The $272 cash is the August correction fund.

**GDXJ entry plan (HOPLA):** Watch GDX (not GDXJ) for sweep of $28.5 institutional level (Cava's named level from Jun 16 video). Entry on quick recovery, stop below $23.82.

## Macro Watch Levels (Sprint 8)
| Indicator | Trigger | Meaning |
|-----------|---------|---------|
| EUR/USD | below **1.1640** | Dollar strengthening → bearish for stocks/BTC (target 1.1575) |
| Yuan/USD | rising >2% / 3mo | China central bank tightening → global liquidity drag → BTC anchored |
| Fed balance (WALCL) | weekly change | Expanding = liquidity injection (bullish) |
| Global Liq composite | CONTRACTING | TGA + Fed + rate path + China + dollar net negative |
| Top-check | euphoria + tightening both ✓ | 2/2 macro top conditions — confirm barrida (3rd) per-ticker before shorting |

Currency signals vote in the compiler: DOLLAR_STRONG and CHINA_TIGHTENING each add a
bear vote. Both firing together = strong pullback warning (Cava's "presiones bajistas").

## Selectivity Gate (Sprint 7 — Cava's R:R rule)
Compiler now requires a minimum reward:risk before issuing BUY:
- Hit-rate < 40% → demand ≥ 1:3 (strict). Hit-rate ≥ 40% → ≥ 1:1.5.
- Setups below the bar are downgraded to NO_TRADE with a "Selectivity gate" note.
- Thresholds in `_config/config.py`. Hit-rate read from `_config/signals_log.json`.
- Run `python signals_log.py --report` periodically to refresh the cached hit-rate.

## Current State — 2026-06-05
**Active:** All 9 modules + schedule system live. Sprint 6 complete.

**Portfolio (synced from Hapi 2026-06-05):**
- Cash: $212.22 (confirmed Hapi 2026-06-09 — fully settled)
- Account total: ~$1,996.20
- 17 active positions | watchlist: WGMI, XOVR, CRWD, ASML

**Trades confirmed 2026-06-12:**
- GLDM trimmed to 1.9104sh (8% target) → proceeds into GDXJ
- GDXJ opened: 0.36821sh @ $104.53, cost $38.49 (HOPLA gold split: GLDM floor + GDXJ amplifier)
- AVGO SOLD: 0.15721sh, +$28.70 (+92%). Rebuy plan: Put Wall $330 / POC $333 in Aug correction.
- Cash: ESTIMATE $272 — not confirmed by user, needs verification

**Trades confirmed 2026-06-09:**
- AMZN SOLD: 0.1758sh @ ~$248.51, proceeds $43.69, P&L +$8.31 ✅
- AMD ADD: +$90 @ $455.71 → 0.19752sh new | Total: 0.37099sh @ $296.20 avg | Cost $109.89
- LEN OPENED: 0.32449sh @ $92.45, cost $30 | Hybrid long-term + CAVA swing
- No stops set yet on AMD or LEN

**GOOGL — Long-Term Core (reclassified 2026-06-05):**
  → Core tranche: 0.70029sh — hold forever, no stop-loss
  → Tactical tranche: 0.19857sh — SELL LIMIT active @ $400 (expires 2026-08-30)
  → Stop $366 CANCELLED (was speculation stop, not suitable for long-term hold)
  → Re-entry ladder when $400 fires: Zone A $345–350 | Zone B $320–325 | Zone C $300–310

**Open recommendations (not confirmed — do NOT update portfolio):**
- XOVR: watchlist — buy window THURSDAY June 12 (SpaceX IPO day), entry ~$20.45
- WGMI: watchlist — wait for pullback to $58–60 or post-$72 shakeout
- TSM: ADD signal — entry $426–430, stop $417.87 (unconfirmed, not yet purchased)
- MSTR: HOLD — BTC bounce play, target $140–150, stop $119

## Hybrid Long-Term + CAVA Swing Positions
These tickers use both frameworks: Dhandho for the core (DCA, hold forever) + CAVA for the tactical tranche (trim tops, rebuy dips).

| Ticker | Core Strategy | Tactical Swing | Status |
|--------|--------------|----------------|--------|
| GOOGL | Core 0.70029sh — no stop, hold forever | Tactical 0.19857sh — sell limit $400, re-entry Zone A/B/C | Active |
| LEN | DCA builds over time, Dhandho 6.5× FCF | Sell Call Wall $100, rebuy Put Wall $86 / POC $89 / flush zones | Watchlist — Monday starter pending |

**LEN CAVA state (2026-06-06):**
- Barrida: ✅ 5-star (swept $89.65 level 9d ago — highest conviction)
- Entry: $89.59–$90.26 | Stop: $89.20 | TP1: $91.34 | Call Wall: $100 | Put Wall: $86
- Monday action: ~$20–30 fractional starter to open the position

## SpaceX IPO Strategy (Cava framework)
- Encoded in `_config/seasonality.json` as event overrides
- NOW → June 11: hold all positions, inclusion rally coming
- June 12 → July 15: BULLISH bias (+0.3) — passive fund forced buying lifts NASDAQ
- July 15 → Sept 30: HIGH RISK (-0.4) — lockup unlock, Cava forecasts deep August crash
- Action: tighten stops on VGT/AMD/TSM/NVDA in July per schedule.py triggers
- Cash target for August rebuying: $289.66 (after NU settles) + AMZN exit (~$43) = ~$333 available
- GOOGL re-entry: when $400 sell limit fires (+$79) → deploy at Zone A/B/C ladder

## Schedule Triggers
| Condition | Module fires |
|---|---|
| Every Thursday | AAII refresh (inside portfolio.py --no-cache) |
| Every Friday 4pm | snapshot.py |
| VIX ≥ 20 and rising | fear.py --all |
| Any holding -5% intraday | fear.py TICKER |
| BTC -5% in a day | fear.py BTC-USD |
| SPY -8% from 52w high | dhandho.py --buylist |
| SpaceX window active | XOVR monitor |
| GOOGL near stop ($366) | alert |

## Fixed Allocation Rules
| Ticker | Target | Logic | Buy trigger | Sell trigger |
|--------|--------|-------|-------------|--------------|
| GLDM | **8% of account** | Permanent gold hedge | VIX > 25 OR fear.py CAUTION on 3+ holdings | Drifts above 10% |

**GLDM current state:** 11.1% — overweight. Target ~1.97sh (~$160). Trim ~0.40sh (~$32) when rebalancing tomorrow.

## Shared Reference Material
- `_config/config.py`        — all thresholds + sprint 6 constants
- `_config/portfolio.json`   — live holdings (update only on confirmed trades)
- `_config/risk_rules.md`    — position sizing rules (never override)
- `_config/seasonality.json` — monthly bias + SpaceX event calendar
- `_config/trade_log.json`   — win/loss log for drawdown tracker
- `_config/schedule_log.json`— last-run timestamps for scheduled modules

## Cava Insights Ledger
- `cava_insights.md` — append-only record of framework concepts as Cava reveals them in videos.
  Covers: EUR/USD triggers, HOPLA gold split, 3-conditions top-check, Barrida methodology,
  ratio allocation, 18-24mo bull thesis, win-rate selectivity, hybrid strategy.
  **Update after every Cava video session.** This is the WHY behind every config threshold.

## Sprints Completed
- **Sprint 1:** Bollinger Bands, dynamic stop widening, take-profit targets
- **Sprint 2:** MACD divergence, displaced MAs, drawdown tracker
- **Sprint 3:** COT parser, 15m breakout validator, seasonality
- **Sprint 4:** Black-Scholes gamma, Elliott Wave, portfolio P&L tracking
- **Sprint 5:** Volume Profile (POC/HVN), Barrida detector, fear.py, sequential targets
- **Sprint 6:** AAII + TGA + 2Y-FF + Polymarket + Cava Confirmed tier +
               SpaceX event calendar + schedule.py auto-trigger system
- **Sprint 7:** Feedback loop — signals_log.py attribution engine, win-rate-adaptive
               selectivity gate in compiler, snapshot fetch-failure fix (no more
               corrupted totals), W23 corrupted snapshot purged
- **Sprint 8:** Global liquidity + currency — EUR/USD (1.1640 trigger) + yuan
               (China tightening) in Module 4, Fed balance sheet (WALCL), global
               liquidity composite, Cava's 3-conditions top-check. Currency votes
               feed compiler — dollar strength + China tightening = bearish pressure.
- **Sprint 9:** Relative-strength engine (Module 10 + rs.py) — ratio_trend +
               rank_vs_benchmark. Cava pairs, portfolio RS vs SPY, [REL STR] line
               in single-ticker brief. Cava's allocation-by-ratio logic.
- **Sprint 10:** Barrida v2 + smart money (Module 11) — named sweep levels (upleg
               origin, unfilled gaps, swing lows) + unusual options blocks. [SWEEP]
               and [SMART $] lines in cava.py; named levels enrich fear.py conviction.
- **Sprint 11:** Historical lesson capture — (1) `signals_log.record()` now saves full
               compiler context at signal time: conflicts list, VIX, EUR/USD, dollar/china
               signals, global liquidity state, top-check flags. (2) `signals_log --report`
               adds conflict-analysis section (activates at 20 decided signals): shows which
               compiler warnings most correlate with LOSS outcomes. (3) `cava_insights.md`
               created — append-only ledger of Cava's framework concepts with the WHY behind
               every config threshold. Update after every Cava video.

## Sprint 12 — Watchlist Entry Radar
- **Sprint 12:** The daily brief previously scanned holdings only (stages 1-5); the
               watchlist was inert prose. Now: (1) holdings AND watchlist run the deep
               entry-detection pipeline (stage 9 volume-profile flush + stage 11 named-level
               sweeps) — `_deep()` in portfolio.py. (2) Watchlist items support a structured
               `entry` schema (`zone`, `sweep_level`, `stop`, `require_exhaustion`) so the
               system compares live price to Cava's documented levels. (3) New WATCHLIST
               ENTRY RADAR section classifies each item FIRING / APPROACHING / DORMANT via
               Cava's 2-condition entry: price IN zone (hard gate) + fresh barrida (≤7d
               POST_FLUSH or POST_SWEEP). (4) Holdings rows now show barrida tags.
               Flags: `--no-watchlist` (skip radar), `--watchlist-only` (radar only).
               EU/Freedom24 tickers (CSKR/RAM/IUCS) not on Yahoo — flagged as NO DATA.

## Change Log
| Date | Change |
|---|---|
| 2026-07-06 | Sprint 12: Watchlist Entry Radar. Deep pipeline (stage 9+11) now runs on holdings + watchlist. Structured `entry` triggers on watchlist items. FIRING/APPROACHING/DORMANT classification via price-in-zone + fresh barrida. RSP/SPY rotation pair added to RS engine. |
| 2026-06-18 | Cava insights: turbulence window confirmed (May-Sep). SpaceX NOT the cause (rotation, $75B=0.1%). Real driver = FOMC/Warsh inflation fears (Cava says overdone). SOX 588 broke Fri = semi correction. SMH→SEMI leadership rotation. This is a DIP not a top. |
| 2026-06-16 | Cava insights: gold bottom confirmed (barrida + sentiment extreme + transitory sellers). Oil summer trap (NYMEX Cushing <20M est Jun 19-20). Gold/Brent RS pair added. Framework overrides table added. |
| 2026-06-12 | Sprint 11: signal context enrichment (conflicts/VIX/EUR-USD/global-liq saved per signal) + conflict-analysis in --report + cava_insights.md ledger |
| 2026-06-12 | Dashboard rebuilt: validation-focused (hit-rate by type + open signals + verdict). SELL signals now get a downside target so they're trackable. |
| 2026-06-12 | Sprint 10: Barrida v2 named sweep levels + smart-money options (Module 11) |
| 2026-06-12 | Sprint 9: relative-strength engine (Module 10 + rs.py) — ratio allocation logic |
| 2026-06-12 | Sprint 8: global liquidity + currency (EUR/USD, yuan, Fed WALCL) + top-check |
| 2026-06-12 | Sprint 7: feedback loop (signals_log.py) + selectivity gate + snapshot fix |
| 2026-06-12 | GLDM→GDXJ split + AVGO sale logged (confirmed) | URA + WCLD watchlist added |
| 2026-06-09 | AMZN sold +$8.31 | AMD +$90 added | LEN opened $30 | WGMI watchlist |
| 2026-06-06 | End-of-week sync: cash $203.38 confirmed, NU proceeds $86.28 settling |
| 2026-06-05 | Portfolio synced: NU closed, ADAUSD added, CEG/VRT/CCJ removed from watchlist |
| 2026-06-05 | GOOGL reclassified as long-term core. Stop $366 cancelled. Sell limit $400 kept. |
| 2026-06-05 | GOOGL re-entry ladder defined: Zone A $345-350, Zone B $320-325, Zone C $300-310 |
| 2026-06-04 | Sprint 6 complete — schedule system + SpaceX risk + new sentiment data |
| 2026-06-01 | Portfolio synced with real Hapi data (17 positions) |
| 2026-05-30 | Sprint 5: Volume Profile, Barrida, fear.py |
| 2026-05-30 | Sprints 1–4: all base modules complete |
| 2026-05-28 | Initial CAVA build |
