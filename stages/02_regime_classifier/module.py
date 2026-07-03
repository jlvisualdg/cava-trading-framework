# CAVA-MODULE-2 — Regime Classifier
# Contract: stages/02_regime_classifier/CONTEXT.md
# Spec:     stages/02_regime_classifier/references/adx_spec.md
from enum import Enum
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import fetch_ohlcv
from _config import config


class TrendRegime(Enum):
    TRENDING      = "TRENDING"
    RANGING       = "RANGING"
    TRANSITIONING = "TRANSITIONING"


def _adx(df: pd.DataFrame, period: int):
    h, l, c = df["High"].squeeze(), df["Low"].squeeze(), df["Close"].squeeze()
    tr  = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    dmp = (h - h.shift()).clip(lower=0)
    dmm = (l.shift() - l).clip(lower=0)
    dmp = dmp.where(dmp > dmm, 0)
    dmm = dmm.where(dmm > dmp, 0)
    a   = 1 / period
    atr = tr.ewm(alpha=a, adjust=False).mean()
    dip = 100 * dmp.ewm(alpha=a, adjust=False).mean() / atr
    dim = 100 * dmm.ewm(alpha=a, adjust=False).mean() / atr
    dx  = (100 * (dip - dim).abs() / (dip + dim)).fillna(0)
    return dx.ewm(alpha=a, adjust=False).mean(), dip, dim


def displaced_ma(ticker: str, fast: int = 20, slow: int = 40,
                 displacement: int = 5) -> dict:
    """
    Displaced Moving Averages + pullback wait state.
    Shifts MAs forward to reduce false crossover signals.
    Returns MA zone state and whether price is in ideal entry zone.
    Spec: 04_skills_and_tools/skill_adx.md (MA section)
    """
    df    = fetch_ohlcv(ticker, period="1y", interval="1d")
    close = df["Close"].squeeze()

    ma_f = close.rolling(fast).mean()
    ma_s = close.rolling(slow).mean()

    # Displace forward: today's displaced value = MA calculated `displacement` bars ago
    dma_f = ma_f.shift(displacement)
    dma_s = ma_s.shift(displacement)

    last_price = float(close.iloc[-1])
    lf = float(dma_f.iloc[-1])
    ls = float(dma_s.iloc[-1])

    # Detect bullish crossover in the last `displacement` bars
    recent_bull_cross = False
    recent_bear_cross = False
    for i in range(-displacement - 1, -1):
        if (ma_f.iloc[i - 1] < ma_s.iloc[i - 1] and ma_f.iloc[i] >= ma_s.iloc[i]):
            recent_bull_cross = True
        if (ma_f.iloc[i - 1] > ma_s.iloc[i - 1] and ma_f.iloc[i] <= ma_s.iloc[i]):
            recent_bear_cross = True

    ma_zone_high = max(lf, ls)
    ma_zone_low  = min(lf, ls)
    trend        = "bullish" if lf > ls else "bearish"

    # Determine state
    if recent_bull_cross and last_price > ma_zone_high:
        ma_state = "WAIT_FOR_PULLBACK"   # crossed up, price still running — wait
    elif ma_zone_low <= last_price <= ma_zone_high:
        ma_state = "PULLBACK_ZONE"       # ideal entry — price retesting the MA band
    elif last_price > ma_zone_high:
        ma_state = "ABOVE_MAS"           # trend intact, extended
    else:
        ma_state = "BELOW_MAS"           # below both MAs — bearish

    return {"ma_fast": round(lf, 2), "ma_slow": round(ls, 2),
            "ma_state": ma_state, "trend": trend,
            "recent_bull_cross": recent_bull_cross,
            "recent_bear_cross": recent_bear_cross}


def bollinger_bands(ticker: str, period: int = 20, std_dev: float = 2.0) -> dict:
    """
    Bollinger Bands for RANGING markets (ADX < 20).
    Spec: 04_skills_and_tools/skill_bollinger_bands.md
    """
    df    = fetch_ohlcv(ticker, period="6mo", interval="1d")
    close = df["Close"].squeeze()
    mid   = close.rolling(period).mean()
    std   = close.rolling(period).std()
    upper = mid + std * std_dev
    lower = mid - std * std_dev
    last  = float(close.iloc[-1])
    u, m, l = float(upper.iloc[-1]), float(mid.iloc[-1]), float(lower.iloc[-1])
    pct_b = (last - l) / (u - l) if (u - l) > 0 else 0.5

    if pct_b < 0.05:
        bb_signal = "BUY"    # price at lower band → mean reversion up
    elif pct_b > 0.95:
        bb_signal = "SELL"   # price at upper band → mean reversion down
    else:
        bb_signal = "NEUTRAL"

    return {"upper": round(u, 2), "middle": round(m, 2), "lower": round(l, 2),
            "pct_b": round(pct_b, 3), "bb_signal": bb_signal}


def run(ticker: str) -> dict:
    """Daily ADX → TrendRegime + directional bias. Includes BB when RANGING."""
    df             = fetch_ohlcv(ticker, period="1y", interval="1d")
    adx, dip, dim  = _adx(df, config.ADX_PERIOD)
    val, dp, dm    = float(adx.iloc[-1]), float(dip.iloc[-1]), float(dim.iloc[-1])

    if val > config.ADX_TREND_THRESHOLD:
        regime = TrendRegime.TRENDING
    elif val < config.ADX_RANGE_THRESHOLD:
        regime = TrendRegime.RANGING
    else:
        regime = TrendRegime.TRANSITIONING

    result = {"regime": regime, "adx": round(val, 2),
              "di_plus": round(dp, 2), "di_minus": round(dm, 2),
              "bias": "bullish" if dp > dm else "bearish"}

    # Attach BB when RANGING, displaced MAs when TRENDING/TRANSITIONING
    if regime == TrendRegime.RANGING:
        result["bollinger"] = bollinger_bands(ticker)
    else:
        result["displaced_ma"] = displaced_ma(ticker)

    return result
