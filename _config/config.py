# CAVA CONFIG — edit tickers and risk parameters here

TICKERS = ["SPY", "QQQ"]
DEFAULT_TICKER = "SPY"

# Risk management
RISK_PCT = 1.0          # % of account to risk per trade
ACCOUNT_SIZE = 10_000   # default account size in USD

# MACD parameters (Module 1)
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9

# ADX parameters (Module 2)
ADX_PERIOD = 14
ADX_TREND_THRESHOLD = 30
ADX_RANGE_THRESHOLD = 20

# GEX parameters (Module 3)
GEX_DTE_MAX = 45

# Sentiment thresholds (Module 4)
VIX_HIGH = 25
VIX_LOW  = 15
PC_RATIO_HIGH = 1.0
PC_RATIO_LOW  = 0.7

# AAII thresholds (Module 4 — Sprint 6)
AAII_BEAR_HIGH = 40.0     # above = crowd fearful = Cava Confirmed candidate
AAII_BULL_HIGH = 50.0     # above = crowd complacent = potential top

# TGA thresholds (Module 4 — Sprint 6)
TGA_DRAIN_SIGNAL_BN = -50  # weekly TGA drain > $50B = significant liquidity injection

# Yield spread (Module 4 — Sprint 6)
SPREAD_CUTS_THRESHOLD  = -0.25  # 2Y below Fed Funds > 25bp = market pricing cuts
SPREAD_HIKES_THRESHOLD =  0.25  # 2Y above Fed Funds > 25bp = market pricing hikes

# Cava Confirmed tier (Module 5 — Sprint 6)
# Fires when: MACD BULL + AAII bearish > threshold (or VIX elevated)
CAVA_CONFIRMED_VIX_MIN  = 18.0  # VIX proxy if AAII unavailable
CAVA_CONFIRMED_AAII_MIN = 38.0  # AAII bear% that qualifies as "crowd wrong"

# Cache TTL
CACHE_TTL_SECONDS = 3600      # 1 hour (price data)
WEEKLY_CACHE_TTL  = 86400 * 7 # 1 week (AAII, COT)
DAILY_CACHE_TTL   = 86400     # 1 day  (TGA, yield spread)

# Displaced MA parameters (Module 2 — Sprint 2)
DMA_FAST         = 20
DMA_SLOW         = 40
DMA_DISPLACEMENT = 5

# Drawdown rules (Sprint 2)
DRAWDOWN_LOSS_THRESHOLD  = 3
DRAWDOWN_RISK_MULTIPLIER = 0.5

# Barrida v2 + smart money (Sprint 10)
# Cava: the algorithm sweeps SPECIFIC levels before reversing — origin of the last
# upleg, unfilled gaps, prior swing lows. And smart money shows up in options blocks.
SWEEP_APPROACH_PCT  = 2.5    # within this % above a named level = approaching sweep
SWEEP_POST_PCT      = 1.5    # within this % above after dipping below = post-sweep recovery
GAP_MIN_PCT         = 0.6    # min gap size (% ) to register as a named gap
SWING_PIVOT_WINDOW  = 5      # bars each side for a swing-low pivot
UNUSUAL_OI_MULT     = 4.0    # strike OI/volume > this × median = unusual (smart money)
OPTIONS_SKEW_STRONG = 1.5    # call OI / put OI above this = bullish positioning (or inverse)

# Relative strength / ratio engine (Sprint 9)
# Cava allocates by RATIO: "I go where the ratio is rising — same exposure, better risk."
RS_BENCHMARK = "SPY"
RS_PAIRS = [
    # (numerator, denominator, plain-english framing)
    ["WGMI", "BTC-USD", "Bitcoin miners vs Bitcoin"],
    ["GDXJ", "GDX",     "Junior miners vs large miners"],
    ["GDXJ", "GLDM",    "Gold miners vs physical gold"],
    ["GLDM", "BNO",     "Gold vs oil (Cava ratio — base 43.5, target 69)"],  # Sprint 11 Jun-16
    ["URA",  "SPY",     "Uranium vs market"],
    ["SMH",  "QQQ",     "Semiconductors vs NASDAQ"],
    ["RSP",  "SPY",     "Equal-weight vs cap-weight S&P500 (rotation health — RSP rising = broad bull, RSP falling = fragile concentration)"],  # Jul-07
]
RS_RISING_MIN_PCT = 1.0   # ratio 1m change above this = numerator clearly leading

# Global liquidity + currency (Sprint 8)
# Cava: a deep market fall requires the Fed/global central banks. Watch the dollar
# (EUR/USD) and China (yuan) — dollar strength + China tightening = bearish pressure.
EURUSD_TRIGGER      = 1.1640   # below this = false breakout, dollar strengthening (bearish)
EURUSD_TARGET       = 1.1575   # downside target if trigger breaks
CNYUSD_RESISTANCE   = 0.15     # yuan/USD resistance — rising yuan = China tightening = global liq drag
CNY_TIGHTEN_PCT     = 2.0      # CNY/USD up >2% over 3mo = China withdrawing liquidity
# 3-conditions top check (Cava): a top needs ALL of euphoria + tightening + trap/barrida
TOP_EUPHORIA_AAII_BULL = 45.0  # AAII bull% above this = euphoria condition met
TOP_EUPHORIA_VIX_LOW   = 13.0  # VIX below this = complacency = euphoria condition

# Feedback loop + selectivity (Sprint 7)
# Cava: win rate determines minimum risk/reward you may accept.
# 20% win rate → demand 1:4 | 60% win rate → 1:2 is fine.
WINRATE_SELECTIVITY_THRESHOLD = 40.0  # below this hit-rate, enforce strict R:R
MIN_RR_LOW_WINRATE  = 3.0   # required reward:risk when hit-rate < threshold
MIN_RR_NORMAL       = 1.5   # required reward:risk when hit-rate healthy
SIGNAL_RESOLVE_MIN_DAYS = 1 # min age (days) before a signal can be resolved win/loss

# Fixed allocation rules — permanent % targets for hedge positions
GLDM_TARGET_PCT    = 0.08   # 8% of account always in GLDM (gold hedge)
# Rule: trim GLDM when > 10% | add GLDM when < 6% (on VIX spike or fear.py alert)
# Buy trigger: VIX > 25 OR fear.py CAUTION on 3+ holdings
# Sell trigger: GLDM drifts above 10% of account (profit taking)
# Current at 8%: target ~1.97sh | at $1,996 account = ~$160 target value

# Schedule trigger thresholds (schedule.py — Sprint 6)
TRIGGER_VIX_SPIKE       = 20.0   # VIX above this → run fear scanner
TRIGGER_HOLDING_DROP    = 5.0    # intraday % drop → run fear on that ticker
TRIGGER_MARKET_CORRECT  = 8.0    # SPY % from 52w high → run Dhandho buylist
TRIGGER_BTC_DROP        = 5.0    # BTC daily % drop → run fear on BTC
