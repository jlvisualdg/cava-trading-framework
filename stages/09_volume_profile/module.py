# CAVA-MODULE-9 — Volume Profile
# Contract: stages/09_volume_profile/CONTEXT.md
# Spec:     stages/09_volume_profile/references/vp_spec.md
#
# Builds a real volume profile from daily OHLCV.
# Identifies POC, HVNs (support/resistance), LVNs (fast-move zones).
# Detects Barrida (flush+recovery) — Cava's highest-conviction reversal setup.

import numpy as np
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import fetch_ohlcv, cache_read, cache_write

N_BUCKETS = 100    # price buckets per profile
HVN_PCT   = 0.20   # top 20% volume = HVN
LVN_PCT   = 0.20   # bottom 20% volume = LVN
FLUSH_LOOKBACK = 30  # days to look back for a flush event
FLUSH_THRESHOLD = 0.005  # 0.5% tolerance for "at the HVN" detection


def _build_profile(df) -> tuple[np.ndarray, np.ndarray]:
    """
    Build volume profile arrays from OHLCV dataframe.
    Returns (prices_array, volumes_array) — 100 buckets.
    """
    low_col  = df["Low"].squeeze()
    high_col = df["High"].squeeze()
    vol_col  = df["Volume"].squeeze()

    p_min = float(low_col.min())
    p_max = float(high_col.max())
    if p_max <= p_min:
        return np.array([]), np.array([])

    bucket_size = (p_max - p_min) / N_BUCKETS
    prices      = np.linspace(p_min, p_max, N_BUCKETS + 1)
    volumes     = np.zeros(N_BUCKETS + 1)

    for i in range(len(df)):
        try:
            l = float(low_col.iloc[i])
            h = float(high_col.iloc[i])
            v = float(vol_col.iloc[i])
        except Exception:
            continue
        if v == 0 or h <= l:
            continue
        lo_idx = max(0, int((l - p_min) / bucket_size))
        hi_idx = min(N_BUCKETS, int((h - p_min) / bucket_size) + 1)
        n = hi_idx - lo_idx
        if n > 0:
            volumes[lo_idx:hi_idx] += v / n

    return prices, volumes


def run(ticker: str) -> dict:
    """
    Full volume profile analysis for a ticker.
    Returns POC, HVNs above/below spot, LVNs, sequential targets, flush status.
    """
    cache_key = f"vp_{ticker}"
    cached    = cache_read(cache_key)
    if cached:
        return cached

    try:
        df   = fetch_ohlcv(ticker, period="6mo", interval="1d")
        spot = float(df["Close"].squeeze().iloc[-1])
    except Exception as e:
        return {"error": str(e), "spot": None}

    prices, volumes = _build_profile(df)
    if len(prices) == 0:
        return {"error": "Insufficient price data", "spot": spot}

    # POC — highest volume level
    poc_idx = int(np.argmax(volumes))
    poc     = round(float(prices[poc_idx]), 2)

    # HVN / LVN thresholds
    vol_sorted = np.sort(volumes)
    hvn_thresh = vol_sorted[int(len(vol_sorted) * (1 - HVN_PCT))]
    lvn_thresh = vol_sorted[int(len(vol_sorted) * LVN_PCT)]

    hvn_prices = [round(float(p), 2) for p, v in zip(prices, volumes)
                  if v >= hvn_thresh]
    lvn_prices = [round(float(p), 2) for p, v in zip(prices, volumes)
                  if v <= lvn_thresh and v > 0]

    # Split above / below spot
    hvns_above = sorted([p for p in hvn_prices if p > spot * 1.005])
    hvns_below = sorted([p for p in hvn_prices if p < spot * 0.995], reverse=True)
    lvns_above = sorted([p for p in lvn_prices if p > spot * 1.01])

    # Sequential targets T1 T2 T3 — HVNs above spot
    targets = hvns_above[:3]

    # Nearest structural stop — highest HVN below spot
    structural_stop = hvns_below[0] if hvns_below else None

    # ── Flush / Barrida detection ──────────────────────────────────────────
    flush = _detect_flush(df, hvns_below, spot)

    result = {
        "spot":             round(spot, 2),
        "poc":              poc,
        "hvns_above":       hvns_above[:5],
        "hvns_below":       hvns_below[:5],
        "lvns_above":       lvns_above[:3],
        "targets":          targets,              # sequential T1 T2 T3
        "structural_stop":  round(structural_stop, 2) if structural_stop else None,
        "flush":            flush,
    }
    cache_write(cache_key, result)
    return result


def _detect_flush(df, hvns_below: list, spot: float) -> dict:
    """
    Detect if a Barrida (flush below HVN → recovery) recently occurred.
    Cava's highest-conviction reversal setup.
    """
    if not hvns_below:
        return {"status": "NO_HVN", "hvn": None, "days_ago": None}

    nearest_hvn = hvns_below[0]
    closes      = df["Close"].squeeze().iloc[-FLUSH_LOOKBACK:]

    flush_day = None
    for i in range(len(closes) - 1, -1, -1):
        if float(closes.iloc[i]) < nearest_hvn * (1 - FLUSH_THRESHOLD):
            flush_day = i
            break

    if flush_day is None:
        # Check if price is currently sitting right on HVN (potential sweep forming)
        if abs(spot - nearest_hvn) / nearest_hvn < 0.02:
            return {"status": "AT_HVN", "hvn": round(nearest_hvn, 2), "days_ago": 0}
        return {"status": "CLEAN", "hvn": round(nearest_hvn, 2), "days_ago": None}

    # Did it recover above HVN after the flush?
    post = closes.iloc[flush_day + 1:]
    recovered = any(float(c) > nearest_hvn * (1 + FLUSH_THRESHOLD) for c in post)
    days_ago  = len(closes) - flush_day - 1

    if recovered and spot > nearest_hvn:
        return {"status": "POST_FLUSH",  "hvn": round(nearest_hvn, 2), "days_ago": days_ago}
    elif not recovered and days_ago == 0:
        return {"status": "FLUSH_ACTIVE","hvn": round(nearest_hvn, 2), "days_ago": 0}
    elif not recovered:
        return {"status": "BELOW_HVN",   "hvn": round(nearest_hvn, 2), "days_ago": days_ago}
    else:
        return {"status": "CLEAN",       "hvn": round(nearest_hvn, 2), "days_ago": days_ago}
