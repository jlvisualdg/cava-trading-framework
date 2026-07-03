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
ADX_TREND_THRESHOLD = 30   # above = TRENDING
ADX_RANGE_THRESHOLD = 20   # below = RANGING

# GEX parameters (Module 3)
GEX_DTE_MAX = 45           # max days-to-expiry to include in GEX calc

# Sentiment thresholds (Module 4)
VIX_HIGH = 25              # above = fear
VIX_LOW = 15               # below = greed
PC_RATIO_HIGH = 1.0        # above = contrarian bullish
PC_RATIO_LOW = 0.7         # below = contrarian bearish

# Cache TTL
CACHE_TTL_SECONDS = 3600   # 1 hour
