# CAVA-MODULE-11 — Barrida v2 + Smart Money (Sprint 10)
# Contract: stages/11_smart_levels/CONTEXT.md
#
# Cava names the levels the algorithm sweeps before reversing:
#   "Lo expulsan del mercado situando el precio por debajo o muy cerca del
#    ORIGEN DEL ÚLTIMO TRAMO AL ALZA." — Cava
# He also reads SMART MONEY in options blocks (the 51,700 MSTR calls).
#
# named_levels(ticker)    → upleg origin, unfilled gaps, swing lows + sweep status
# unusual_options(ticker) → large OI/volume strikes + call/put skew

import numpy as np
import pandas as pd
import yfinance as yf

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from _config import config

_YF_MAP = {"ADAUSD": "ADA-USD", "BTCUSD": "BTC-USD", "ETHUSD": "ETH-USD"}


def _sym(t):
    return _YF_MAP.get(t.upper(), t)


# ── Named sweep levels ────────────────────────────────────────────────────────

def named_levels(ticker: str, lookback: str = "1y") -> dict:
    """
    Identify the levels Cava says the algorithm hunts:
      • upleg_origin — swing low where the most recent rally began
      • gaps         — unfilled price gaps (magnets)
      • swing_lows   — prior pivot lows (stop clusters)
    Then classify current price: APPROACHING_SWEEP / POST_SWEEP / CLEAN.
    """
    try:
        df = yf.download(_sym(ticker), period=lookback, interval="1d",
                         progress=False, auto_adjust=True)
        if hasattr(df.columns, "get_level_values"):
            df.columns = df.columns.get_level_values(0)
        df = df.dropna()
        if len(df) < 60:
            return {"error": "insufficient history"}
    except Exception as e:
        return {"error": str(e)}

    high = df["High"].values
    low  = df["Low"].values
    spot = float(df["Close"].iloc[-1])

    # ── Upleg origin: lowest low in the 90 bars preceding the recent peak ──────
    win = min(90, len(df) - 1)
    recent = df.tail(win)
    peak_pos = int(np.argmax(recent["High"].values))
    pre_peak = recent.iloc[:peak_pos + 1]
    upleg_origin = round(float(pre_peak["Low"].min()), 2) if len(pre_peak) else None

    # ── Unfilled gaps (last ~120 bars) ─────────────────────────────────────────
    gaps = []
    scan = df.tail(min(120, len(df)))
    h = scan["High"].values; l = scan["Low"].values
    for i in range(1, len(scan)):
        # gap up: today's low above yesterday's high
        if l[i] > h[i-1] * (1 + config.GAP_MIN_PCT / 100):
            edge = round(float(h[i-1]), 2)            # gap fills down to here
            if min(l[i:]) > h[i-1]:                   # never traded back = unfilled
                gaps.append({"type": "up", "level": edge})
        # gap down: today's high below yesterday's low
        elif h[i] < l[i-1] * (1 - config.GAP_MIN_PCT / 100):
            edge = round(float(l[i-1]), 2)            # gap fills up to here
            if max(h[i:]) < l[i-1]:
                gaps.append({"type": "down", "level": edge})

    # ── Swing-low pivots (stop clusters) ───────────────────────────────────────
    k = config.SWING_PIVOT_WINDOW
    swing_lows = []
    lows = df["Low"].values
    for i in range(k, len(lows) - k):
        seg = lows[i-k:i+k+1]
        if lows[i] == seg.min():
            swing_lows.append(round(float(lows[i]), 2))
    swing_lows = sorted(set(swing_lows))

    # ── Build candidate named levels below spot → sweep targets ────────────────
    candidates = []
    if upleg_origin and upleg_origin < spot:
        candidates.append(("upleg_origin", upleg_origin))
    for g in gaps:
        if g["level"] < spot:
            candidates.append((f"gap_{g['type']}", g["level"]))
    for sl in swing_lows:
        if sl < spot:
            candidates.append(("swing_low", sl))

    nearest = max(candidates, key=lambda c: c[1]) if candidates else None

    # ── Classify current price vs the nearest named level ──────────────────────
    status = "CLEAN"
    nearest_level = nearest_kind = None
    dist_pct = None
    if nearest:
        nearest_kind, nearest_level = nearest
        dist_pct = round((spot - nearest_level) / nearest_level * 100, 2)
        recent_low = float(df["Low"].tail(10).min())
        if recent_low <= nearest_level < spot:
            # price dipped below the level in last 10 bars then recovered above it
            status = "POST_SWEEP"
        elif 0 <= dist_pct <= config.SWEEP_APPROACH_PCT:
            status = "APPROACHING_SWEEP"

    return {
        "spot":          round(spot, 2),
        "upleg_origin":  upleg_origin,
        "gaps":          gaps[:4],
        "swing_lows":    swing_lows[-4:],
        "nearest_level": nearest_level,
        "nearest_kind":  nearest_kind,
        "dist_pct":      dist_pct,
        "status":        status,
    }


# ── Smart money: unusual options activity ─────────────────────────────────────

def unusual_options(ticker: str) -> dict:
    """
    Detect smart-money positioning the way Cava reads it: large open-interest /
    volume concentration at single strikes, plus overall call/put skew.
    Returns N/A for tickers without listed options (crypto, many ETFs).
    """
    try:
        tk   = yf.Ticker(_sym(ticker))
        exps = list(tk.options or [])[:3]
        if not exps:
            return {"available": False}
    except Exception:
        return {"available": False}

    call_oi = put_oi = 0
    unusual = []
    for exp in exps:
        try:
            ch = tk.option_chain(exp)
        except Exception:
            continue
        for side, frame in (("CALL", ch.calls), ("PUT", ch.puts)):
            if frame is None or frame.empty:
                continue
            oi  = frame["openInterest"].fillna(0)
            vol = frame.get("volume", pd.Series(dtype=float)).fillna(0)
            if side == "CALL": call_oi += float(oi.sum())
            else:              put_oi  += float(oi.sum())
            med_oi = float(oi.median()) or 0
            for _, row in frame.iterrows():
                o = float(row.get("openInterest") or 0)
                v = float(row.get("volume") or 0)
                if med_oi > 0 and o >= med_oi * config.UNUSUAL_OI_MULT and o >= 1000:
                    unusual.append({
                        "side":   side,
                        "strike": float(row["strike"]),
                        "oi":     int(o),
                        "vol":    int(v),
                        "exp":    exp,
                    })

    unusual.sort(key=lambda x: x["oi"], reverse=True)
    skew = round(call_oi / put_oi, 2) if put_oi else None
    if skew is None:
        bias = "UNKNOWN"
    elif skew >= config.OPTIONS_SKEW_STRONG:
        bias = "CALL_HEAVY"     # bullish positioning
    elif skew <= 1 / config.OPTIONS_SKEW_STRONG:
        bias = "PUT_HEAVY"      # bearish / hedging positioning
    else:
        bias = "BALANCED"

    return {
        "available":   True,
        "call_oi":     int(call_oi),
        "put_oi":      int(put_oi),
        "skew":        skew,
        "bias":        bias,
        "top_strikes": unusual[:5],
    }


def run(ticker: str) -> dict:
    return {"named_levels": named_levels(ticker),
            "smart_money":  unusual_options(ticker)}
