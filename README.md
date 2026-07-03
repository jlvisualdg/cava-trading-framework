# CAVA — Daily Trading Brief
### José Luis Cava Framework · Hapi Broker · Fractional Shares

CAVA runs every morning and answers one question: **should I trade today, and if so, how?**

It analyzes the market through 7 modules and outputs a clear action plan: entry zone,
stop-loss, take-profit targets, position size — all calculated from your real account size.

---

## Quick Setup (Multi-PC Sync)

### On a new PC (or fresh clone)

```bash
# Clone the repository
git clone https://github.com/jlvisualdg/cava-trading-framework.git
cd cava-trading-framework

# Install dependencies
pip install -r requirements.txt

# Copy your personal portfolio config (from another PC)
# The .gitignore excludes _config/portfolio.json for security
# Copy it manually from your main PC: _config/portfolio.json

# Test the system
python portfolio.py --account 2055 --risk 2.0
```

### Sync latest changes between PCs

After making updates on one PC:
```bash
cd H:\Vibes\Investing\cava
git add .
git commit -m "Update: [describe your change]"
git push origin master
```

On another PC:
```bash
cd path/to/cava-trading-framework
git pull origin master
```

**⚠️ Important**: `portfolio.json` is excluded from git (in `.gitignore`) to protect your real account data.
Copy it manually between PCs or keep it in sync via Dropbox/OneDrive.

---

## Daily routine

```bash
# Every morning
python portfolio.py --risk 2.0

# After a trade in Hapi
python portfolio.py --update AMD 0.27 516.00   # bought 0.27 shares at $516
python portfolio.py --cash 175                  # update cash balance

# Log the outcome when you close
python cava.py --ticker AMD --log WIN
python cava.py --ticker AMD --log LOSS

# Deep analysis on a single ticker
python cava.py --ticker CRWD --account 2055 --risk 2.0

# Every Friday after 4pm ET
python snapshot.py
```

---

## Flags

| Flag | What it does | Example |
|---|---|---|
| `--ticker` | Stock or ETF to analyse | `--ticker CRWD` |
| `--account` | Total account in USD | `--account 2055` |
| `--risk` | % of account to risk per trade | `--risk 2.0` |
| `--no-cache` | Force fresh data fetch | `--no-cache` |
| `--log WIN\|LOSS` | Log a trade result | `--log WIN` |
| `--update T S P` | Update position (ticker, shares, price) | `--update AMD 0.27 516` |
| `--cash N` | Update available cash | `--cash 250` |
| `--force` | Overwrite this week's snapshot | *(snapshot.py only)* |
| `--html-only` | Rebuild dashboard without new data fetch | *(snapshot.py only)* |

---

## Reading the output

```
═══════════════════ CAVA DAILY BRIEF ═══════════════════
Date: 2026-05-30 | Ticker: SPY
═════════════════════════════════════════════════════════
[MACRO]    Weekly MACD: BULL ✓  (hist rising: +7.24)
[REGIME]   ADX: 28.89 → TRANSITIONING | DI+ 39.08 / DI- 16.15 ▲  [↑ above MAs]
[EW]       W5_START [MEDIUM] — W5 starting — Fib target ~$785.00
[GEX]      Zero Gamma: 756 | Spot: 756.48 → GAMMA_POS ✓
           Call Wall: 760 | Put Wall: 700 | Net GEX: +2.84B
[SENTIMENT] VIX: 15.32 (falling) [NEUTRAL] | P/C: N/A [UNKNOWN]
[SEASONAL]  Month bias: -0.1 → NEUTRAL
═════════════════════════════════════════════════════════
SIGNAL: ✅ BUY
ENTRY:  748.92 – 754.59
STOP:   733.79
SIZE:   $41 risk / ~$20.80 per lot = 1.97 lots
TP1:    760.00  (50% — Call Wall)
TP2:    785.79  (50% — 1.5R target)
BREAK:  → NO_BREAK — Price approaching resistance, no break yet
[CONFLICTS] None
═════════════════════════════════════════════════════════
```

---

## The 7 modules

| Module | What it does | Output |
|---|---|---|
| 1. Macro Semaphore | Weekly MACD + divergence detection | BULL/BEAR/NEUTRAL + divergence flag |
| 2. Regime Classifier | Daily ADX + displaced MAs + Bollinger Bands | TRENDING/RANGING + MA state |
| 3. GEX Calculator | Black-Scholes gamma from IV + OI walls | Zero Gamma, Call/Put Walls, regime |
| 4. Sentiment Pulse | VIX + Put/Call ratio + COT report | Fear/greed + contrarian signals |
| 5. Signal Compiler | Votes from 1–4 + seasonality | BUY/SELL/NO_TRADE + entry/stop/TP/size |
| 6. Breakout Validator | 15-minute chart — fake vs genuine break | GENUINE/FAKE/AWAITING/NO_BREAK |
| 7. Elliott Wave | 5-wave count + throw-over detection | Wave position + Fib target |

---

## Signal logic

- **BUY** — ≥3 bull votes, 0 bear votes (high confidence) OR ≥2 bull, ≤1 bear
- **SELL** — ≥3 bear votes
- **NO_TRADE** — mixed signals, macro BEAR veto, or RANGING with price mid-band
- **Macro BEAR** — hard veto, blocks all BUY signals regardless of other modules

### Automatic size reductions
| Condition | Size multiplier |
|---|---|
| Double bearish divergence | 0.5× |
| Single bearish divergence | 0.75× |
| GAMMA_NEG (stop widened) | stop ×1.5, size unchanged |
| EW throw-over | 0.25× |
| EW W5 peak (medium+ confidence) | 0.5× |
| 15m AWAITING_RETEST | 0.5× |
| 15m FAKE_BREAK | signal blocked |
| 3+ consecutive losses (drawdown mode) | 0.5× until next WIN |

---

## Terminology guide (plain English)

| Term | Plain English |
|---|---|
| MACD | Compares fast vs slow price momentum — tells you if trend is building or fading |
| ADX | How *strong* the trend is (0–100). Above 30 = strong trend. Below 20 = choppy |
| Displaced MA | Moving average shifted forward — filters out false crossover signals |
| Bollinger Bands | Price "envelope" — buy at lower band, sell at upper band in choppy markets |
| GEX / Gamma Exposure | How options dealers are positioned — shapes whether market moves are calm or violent |
| Zero Gamma | Price level where dealer hedging flips from stabilising to amplifying |
| Call Wall | Resistance level — heavy options activity acts as a ceiling |
| Put Wall | Support level — heavy options activity acts as a floor |
| GAMMA_POS | Above Zero Gamma — dealers absorb volatility, calmer moves |
| GAMMA_NEG | Below Zero Gamma — dealers amplify volatility, bigger swings |
| COT | CFTC weekly report — shows if institutional "smart money" is long or short |
| VIX | Fear gauge — above 25 = fear, below 15 = complacency |
| Put/Call Ratio | High = crowd is too bearish (contrarian buy). Low = crowd too bullish |
| Divergence | Price makes new high but MACD doesn't — momentum is fading |
| Elliott Wave | Price moves in 5-wave cycles. Wave 3 = strongest. Wave 5 = late, watch out |
| Throw-over | Wave 5 spikes above the channel — terminal move, reversal imminent |
| Pullback zone | Price retesting MAs after a crossover — the ideal entry point |
| Stop-loss | Your exit price if the trade goes wrong — set before you enter, always |
| Take-profit | Your exit price when the trade goes right — sell in 2 tranches |
| Position sizing | Formula: (account × risk%) ÷ (entry − stop) = exact shares to buy |
| Drawdown mode | 3+ losses in a row → system halves your position size automatically |
| Lot | One share (fractional lots supported via Hapi) |

---

## Position sizing example

```
Account: $2,055  |  Risk: 2%  →  Risk dollars: $41
Entry: $754      |  Stop: $733  →  Risk per share: $21
Lots = $41 / $21 = 1.95 shares (fractional ✓)
```

Never risk more than 2% per trade until you have 6+ months of consistent results.

---

## File structure

```
cava/
├── CLAUDE.md                    ← Layer 0: workspace identity
├── CONTEXT.md                   ← Layer 1: routing + current state  ← YOU ARE HERE
├── cava.py                      ← Single-ticker runner
├── portfolio.py                 ← Full portfolio scanner
├── snapshot.py                  ← Weekly logger + dashboard generator
├── utils.py                     ← Shared cache helpers
├── _config/
│   ├── config.py                ← All system parameters
│   ├── portfolio.json           ← Live holdings (update after every Hapi trade)
│   ├── risk_rules.md            ← Position sizing rules (Layer 3)
│   ├── seasonality.json         ← Monthly bias vectors
│   └── trade_log.json           ← Win/loss history (powers drawdown mode)
├── stages/
│   ├── 01_macro_semaphore/      ← Weekly MACD + divergence
│   ├── 02_regime_classifier/    ← ADX + MAs + Bollinger Bands
│   ├── 03_gex_calculator/       ← Black-Scholes GEX
│   ├── 04_sentiment_pulse/      ← VIX + P/C + COT
│   ├── 05_signal_compiler/      ← Decision engine
│   ├── 06_breakout_validator/   ← 15m chart validation
│   └── 07_elliott_wave/         ← EW count + throw-over
├── 04_skills_and_tools/         ← Math specs for each indicator
│   ├── skill_macd.md
│   ├── skill_adx.md
│   ├── skill_gex.md
│   ├── skill_position_sizing.md
│   └── skill_bollinger_bands.md
└── performance/
    ├── holdings_history.csv     ← Per-holding weekly CAVA state
    ├── portfolio_summary.csv    ← Portfolio-level weekly summary
    └── dashboard.html           ← Open in browser — no server needed
```

---

## What CAVA is NOT

- It does **not** place trades — you execute manually in Hapi
- It is **not** always right — the stop-loss is how you handle being wrong
- It is **not** financial advice — it is a structured framework to eliminate emotional bias

---

*Built on José Luis Cava's speculation framework.*
*Architecture: VanClief ICM (Interpretable Context Methodology).*
