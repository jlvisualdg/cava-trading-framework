# CAVA-MODULE-7 — Elliott Wave Detector
# Contract: stages/07_elliott_wave/CONTEXT.md
# Spec:     stages/07_elliott_wave/references/ew_spec.md
import sys, os
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import fetch_ohlcv

# Fibonacci tolerance — within this % counts as valid
FIB_TOL = 0.15

# Fibonacci ratios
FIB_W2_RETRACE = (0.50, 0.786)    # W2 retraces 50–78.6% of W1
FIB_W3_EXTEND  = (1.50, 2.618)    # W3 extends 150–261.8% of W1
FIB_W4_RETRACE = (0.236, 0.50)    # W4 retraces 23.6–50% of W3
FIB_W5_EQUAL   = (0.618, 1.00)    # W5 ≈ 61.8–100% of W1


def _find_swings(close: pd.Series, min_gap: int = 5) -> list[tuple]:
    """
    Find alternating significant swing highs and lows.
    Returns list of (index, price, 'high'|'low').
    """
    s = close.values
    n = len(s)
    raw = []
    for i in range(1, n - 1):
        is_high = s[i] > s[i-1] and s[i] > s[i+1]
        is_low  = s[i] < s[i-1] and s[i] < s[i+1]
        if is_high:
            raw.append((i, s[i], "high"))
        elif is_low:
            raw.append((i, s[i], "low"))

    # Keep only alternating swings (remove consecutive highs/lows, keep extreme)
    filtered = []
    for pt in raw:
        if not filtered:
            filtered.append(pt)
            continue
        if pt[2] == filtered[-1][2]:
            # Same type — keep the more extreme one
            if pt[2] == "high" and pt[1] > filtered[-1][1]:
                filtered[-1] = pt
            elif pt[2] == "low" and pt[1] < filtered[-1][1]:
                filtered[-1] = pt
        else:
            # Enforce minimum gap between swings
            if pt[0] - filtered[-1][0] >= min_gap:
                filtered.append(pt)

    return filtered


def _fib_check(move: float, reference: float, ratio_range: tuple) -> bool:
    """Check if move / reference falls within the Fibonacci ratio range (with tolerance)."""
    if reference == 0:
        return False
    ratio = abs(move) / abs(reference)
    lo = ratio_range[0] * (1 - FIB_TOL)
    hi = ratio_range[1] * (1 + FIB_TOL)
    return lo <= ratio <= hi


def _channel_throwover(swings: list, close: pd.Series) -> bool:
    """
    Check if Wave 5 has thrown over the W1-W3 channel.
    Channel upper line: through W1-end and W3-end, extended forward.
    """
    if len(swings) < 6:
        return False
    try:
        # swings[-6...-1] = W0, W1, W2, W3, W4, W5 ends
        w0_i, w0_p, _ = swings[-6]
        w1_i, w1_p, _ = swings[-5]
        w2_i, w2_p, _ = swings[-4]
        w3_i, w3_p, _ = swings[-3]
        w4_i, w4_p, _ = swings[-2]
        w5_i, w5_p, _ = swings[-1]

        if w1_i == w3_i:
            return False

        # Upper channel slope through W1 end and W3 end
        slope = (w3_p - w1_p) / (w3_i - w1_i)
        # Project to W5 index
        channel_at_w5 = w3_p + slope * (w5_i - w3_i)

        return w5_p > channel_at_w5
    except Exception:
        return False


def run(ticker: str) -> dict:
    """
    Detect Elliott Wave position on daily chart.
    Returns wave position, confidence, throw-over flag, and Fibonacci target.
    """
    try:
        df    = fetch_ohlcv(ticker, period="1y", interval="1d")
        close = df["Close"].squeeze()
        swings = _find_swings(close, min_gap=5)
    except Exception as e:
        return {"wave_position": "UNCLEAR", "confidence": "LOW",
                "throw_over": False, "note": f"Data error: {str(e)[:40]}"}

    if len(swings) < 6:
        return {"wave_position": "UNCLEAR", "confidence": "LOW",
                "throw_over": False, "note": "Insufficient swing points"}

    # Take the last 6 swings as W0→W5
    w = swings[-6:]
    w0_p, w1_p, w2_p, w3_p, w4_p, w5_p = [s[1] for s in w]

    # Wave lengths (directional)
    w1_len = w1_p - w0_p
    w2_len = w2_p - w1_p
    w3_len = w3_p - w2_p
    w4_len = w4_p - w3_p
    w5_len = w5_p - w4_p

    # Infer direction from W1
    bullish = w1_len > 0

    # Fibonacci checks
    checks_passed = 0
    w2_ok = _fib_check(w2_len, w1_len, FIB_W2_RETRACE)   # W2 retraces W1
    w3_ok = _fib_check(w3_len, w1_len, FIB_W3_EXTEND)     # W3 extends W1
    w4_ok = _fib_check(w4_len, w3_len, FIB_W4_RETRACE)    # W4 retraces W3
    checks_passed = sum([w2_ok, w3_ok, w4_ok])

    # EW Rule 2: Wave 3 must not be the shortest
    w3_not_shortest = abs(w3_len) >= abs(w1_len) or abs(w3_len) >= abs(w5_len)

    # Confidence
    if checks_passed >= 3 and w3_not_shortest:
        confidence = "HIGH"
    elif checks_passed >= 2:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"

    # Wave position: where is price NOW relative to the last wave structure?
    last_swing_type = swings[-1][2]
    if last_swing_type == "low" and bullish:
        # Price just bounced from a low
        if checks_passed >= 2:
            wave_position = "W5_START"    # W4 complete, W5 beginning
        else:
            wave_position = "CORRECTIVE"
    elif last_swing_type == "high" and bullish:
        wave_position = "W5_PEAK"        # Could be topping
    else:
        wave_position = "UNCLEAR"

    # Fibonacci target for W5 (equals W1)
    fib_target = None
    if wave_position in ("W5_START", "CORRECTIVE") and bullish:
        fib_target = round(w4_p + abs(w1_len), 2)   # W5 ≈ W1 in length

    # Throw-over check
    throw_over = _channel_throwover(swings, close)

    # Build note
    if throw_over:
        note = "THROW-OVER detected — W5 terminal, reversal imminent"
    elif wave_position == "W5_PEAK" and confidence in ("HIGH", "MEDIUM"):
        note = "Potential W5 peak — watch for reversal signal"
    elif wave_position == "W5_START":
        note = f"W5 starting — Fib target ~${fib_target:,.2f}" if fib_target else "W5 starting"
    elif confidence == "LOW":
        note = "Wave structure unclear — low confidence count"
    else:
        note = f"Wave count: {checks_passed}/3 Fib checks passed"

    return {"wave_position": wave_position, "confidence": confidence,
            "throw_over": throw_over, "fib_target": fib_target,
            "checks_passed": checks_passed, "bullish": bullish, "note": note}
