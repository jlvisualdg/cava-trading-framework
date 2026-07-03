# CAVA-MODULE-1 — Macro Semaphore
# Contract: stages/01_macro_semaphore/CONTEXT.md
# Spec:     stages/01_macro_semaphore/references/macd_spec.md
from enum import Enum
import numpy as np
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import fetch_ohlcv
from _config import config


class MacroRegime(Enum):
    BULL    = "BULL"
    BEAR    = "BEAR"
    NEUTRAL = "NEUTRAL"


def _find_peaks(series, min_gap: int = 5) -> list[int]:
    """Return indices of local peaks (higher than neighbours), min_gap apart."""
    peaks = []
    s = series.values
    for i in range(1, len(s) - 1):
        if s[i] > s[i - 1] and s[i] > s[i + 1]:
            if not peaks or (i - peaks[-1]) >= min_gap:
                peaks.append(i)
    return peaks


def _find_troughs(series, min_gap: int = 5) -> list[int]:
    """Return indices of local troughs (lower than neighbours), min_gap apart."""
    troughs = []
    s = series.values
    for i in range(1, len(s) - 1):
        if s[i] < s[i - 1] and s[i] < s[i + 1]:
            if not troughs or (i - troughs[-1]) >= min_gap:
                troughs.append(i)
    return troughs


def detect_divergence(ticker: str) -> dict:
    """
    Detect MACD divergence on daily candles.
    BEARISH_DIV: price higher highs, MACD lower highs  → exhaustion warning
    BULLISH_DIV: price lower lows,  MACD higher lows   → reversal setup
    Spec: stages/01_macro_semaphore/references/macd_spec.md
    """
    df    = fetch_ohlcv(ticker, period="6mo", interval="1d")
    close = df["Close"].squeeze()
    ema_f = close.ewm(span=config.MACD_FAST,   adjust=False).mean()
    ema_s = close.ewm(span=config.MACD_SLOW,   adjust=False).mean()
    macd  = ema_f - ema_s
    sig   = macd.ewm(span=config.MACD_SIGNAL,  adjust=False).mean()
    hist  = macd - sig

    # Use last 3 price peaks for bearish divergence check
    price_peaks = _find_peaks(close)[-3:]
    macd_peaks  = [macd.iloc[i] for i in price_peaks]
    bearish_div = False
    if len(price_peaks) >= 2:
        # Price making higher highs but MACD making lower highs
        if (close.iloc[price_peaks[-1]] > close.iloc[price_peaks[-2]] and
                macd_peaks[-1] < macd_peaks[-2]):
            bearish_div = True

    # Use last 3 price troughs for bullish divergence check
    price_troughs = _find_troughs(close)[-3:]
    macd_troughs  = [macd.iloc[i] for i in price_troughs]
    bullish_div = False
    if len(price_troughs) >= 2:
        # Price making lower lows but MACD making higher lows
        if (close.iloc[price_troughs[-1]] < close.iloc[price_troughs[-2]] and
                macd_troughs[-1] > macd_troughs[-2]):
            bullish_div = True

    # Double divergence: both MACD line AND histogram confirm
    hist_peaks  = [hist.iloc[i] for i in price_peaks]
    double_bear = (bearish_div and len(hist_peaks) >= 2 and
                   hist_peaks[-1] < hist_peaks[-2])

    if double_bear:
        div_type = "DOUBLE_BEARISH"
    elif bearish_div:
        div_type = "BEARISH"
    elif bullish_div:
        div_type = "BULLISH"
    else:
        div_type = "NONE"

    return {"divergence": div_type, "double_confirmed": double_bear}


def run(ticker: str) -> dict:
    """Weekly MACD → MacroRegime. BEAR = hard veto on all BUY signals.
    Also runs daily divergence scan and attaches result."""
    df    = fetch_ohlcv(ticker, period="2y", interval="1wk")
    close = df["Close"].squeeze()

    ema_f  = close.ewm(span=config.MACD_FAST,   adjust=False).mean()
    ema_s  = close.ewm(span=config.MACD_SLOW,   adjust=False).mean()
    macd   = ema_f - ema_s
    signal = macd.ewm(span=config.MACD_SIGNAL,  adjust=False).mean()
    hist   = macd - signal

    lm, ls, lh = float(macd.iloc[-1]), float(signal.iloc[-1]), float(hist.iloc[-1])
    ph = float(hist.iloc[-2])

    if lm > ls and lh > 0:
        regime = MacroRegime.BULL
    elif lm < ls and lh < 0:
        regime = MacroRegime.BEAR
    else:
        regime = MacroRegime.NEUTRAL

    result = {"regime": regime, "macd": round(lm, 4), "signal": round(ls, 4),
              "histogram": round(lh, 4),
              "hist_direction": "rising" if lh > ph else "falling"}

    # Attach daily divergence scan
    try:
        result["divergence"] = detect_divergence(ticker)
    except Exception:
        result["divergence"] = {"divergence": "NONE", "double_confirmed": False}

    return result
