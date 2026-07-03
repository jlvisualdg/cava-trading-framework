# CAVA-MODULE-3 — GEX Calculator
# Contract: stages/03_gex_calculator/CONTEXT.md
# Spec:     stages/03_gex_calculator/references/gex_spec.md
import math
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import cache_read, cache_write
from _config import config

RISK_FREE_RATE = 0.05   # approximate — update in config if rates change


def _norm_pdf(x: float) -> float:
    """Standard normal probability density function."""
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def _bs_gamma(S: float, K: float, T: float, sigma: float,
              r: float = RISK_FREE_RATE) -> float:
    """
    Black-Scholes gamma. No external dependencies — pure math.
    S=spot, K=strike, T=years-to-expiry, sigma=implied_vol (decimal).
    Returns 0.0 on any invalid input.
    """
    if T <= 0 or sigma <= 0 or K <= 0 or S <= 0:
        return 0.0
    try:
        d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
        return _norm_pdf(d1) / (S * sigma * math.sqrt(T))
    except Exception:
        return 0.0


def run(ticker: str) -> dict:
    """Options chain → GEX, Zero Gamma, Call/Put Walls, regime."""
    key    = f"gex_{ticker}"
    cached = cache_read(key)
    if cached:
        return cached

    tkr  = yf.Ticker(ticker)
    spot = float(tkr.fast_info["lastPrice"])
    exps = tkr.options
    if not exps:
        result = {"error": "No options data", "spot": spot}
        cache_write(key, result)
        return result

    rows, today = [], datetime.today()
    for exp in exps:
        exp_date = datetime.strptime(exp, "%Y-%m-%d")
        dte = (exp_date - today).days
        if dte < 0 or dte > config.GEX_DTE_MAX:
            continue
        T = max(dte / 365.0, 1 / 365.0)   # years to expiry, min 1 day
        try:
            chain = tkr.option_chain(exp)
        except Exception:
            continue
        for _, r in chain.calls.iterrows():
            g  = r.get("gamma", 0) or 0
            iv = r.get("impliedVolatility", 0) or 0
            # Use BS gamma when yfinance gamma is missing but IV is available
            if g == 0 and iv > 0:
                g = _bs_gamma(spot, r["strike"], T, iv)
            rows.append({"strike": r["strike"], "gamma": g,
                         "oi": r.get("openInterest", 0) or 0, "type": "call"})
        for _, r in chain.puts.iterrows():
            g  = r.get("gamma", 0) or 0
            iv = r.get("impliedVolatility", 0) or 0
            if g == 0 and iv > 0:
                g = _bs_gamma(spot, r["strike"], T, iv)
            rows.append({"strike": r["strike"], "gamma": g,
                         "oi": r.get("openInterest", 0) or 0, "type": "put"})

    if not rows:
        result = {"error": "No chain rows", "spot": spot}
        cache_write(key, result)
        return result

    df = pd.DataFrame(rows)

    if (df["gamma"] > 0).sum() >= 10:
        # Real GEX path
        df["gex"] = df["gamma"] * df["oi"] * 100 * (spot ** 2)
        df.loc[df["type"] == "put", "gex"] *= -1
        near      = df[(df["strike"] >= spot * 0.75) & (df["strike"] <= spot * 1.25)]
        by_strike = near.groupby("strike")["gex"].sum().sort_index()
        cum       = by_strike.cumsum()
        cross     = cum.apply(np.sign)
        cross     = cross[cross.diff() != 0].iloc[1:]
        zero_g    = float(cross.index[0]) if not cross.empty else float(cum.abs().idxmin())
        calls_ab  = near[(near["type"] == "call") & (near["strike"] > spot)]
        puts_be   = near[(near["type"] == "put")  & (near["strike"] < spot)]
        call_wall = float(calls_ab.groupby("strike")["oi"].sum().idxmax()) if not calls_ab.empty else None
        put_wall  = float(puts_be.groupby("strike")["oi"].sum().idxmax())  if not puts_be.empty else None
        total_gex = float(by_strike.sum())
        note      = None
    else:
        # OI-only fallback
        near      = df[(df["strike"] >= spot * 0.80) & (df["strike"] <= spot * 1.20)]
        calls_ab  = near[(near["type"] == "call") & (near["strike"] >= spot)]
        puts_be   = near[(near["type"] == "put")  & (near["strike"] <= spot)]
        call_wall = float(calls_ab.groupby("strike")["oi"].sum().idxmax()) if not calls_ab.empty else None
        put_wall  = float(puts_be.groupby("strike")["oi"].sum().idxmax())  if not puts_be.empty else None
        zero_g    = round(spot, 0)
        total_gex = 0.0
        note      = "OI-only (no IV data for BS calculation)"

    result = {
        "spot":        round(spot, 2),
        "zero_gamma":  round(zero_g, 2),
        "call_wall":   round(call_wall, 2) if call_wall else None,
        "put_wall":    round(put_wall, 2)  if put_wall  else None,
        "gamma_regime": "GAMMA_POS" if spot > zero_g else "GAMMA_NEG",
        "total_gex_bn": round(total_gex / 1e9, 3),
    }
    if note:
        result["note"] = note
    cache_write(key, result)
    return result
