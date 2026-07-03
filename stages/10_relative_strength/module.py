# CAVA-MODULE-10 — Relative Strength / Ratio Engine (Sprint 9)
# Contract: stages/10_relative_strength/CONTEXT.md
#
# Cava's allocation logic is RATIO-driven. He doesn't ask "is X good?" — he asks
# "is X stronger than the alternative?" and goes where the ratio is rising.
#   "Es más interesante estar en el ETF de mineras porque tiene una tendencia
#    alcista muy fuerte con respecto a Bitcoin." — Cava
#
# ratio_trend(num, den)  → is num leading den? trend + 1m/3m change
# rank_vs_benchmark(...)  → rank tickers by relative strength vs a benchmark

import yfinance as yf
import pandas as pd


def _closes(tickers, lookback="6mo"):
    """Download aligned daily closes for a list of tickers."""
    data = yf.download(tickers, period=lookback, interval="1d",
                       progress=False, auto_adjust=True)["Close"]
    if isinstance(data, pd.Series):           # single ticker
        data = data.to_frame(tickers[0] if isinstance(tickers, list) else tickers)
    return data.dropna(how="all")


def ratio_trend(num: str, den: str, lookback: str = "6mo") -> dict:
    """
    Trend of num/den ratio. Rising ratio = num outperforming = allocate to num.
    Returns trend, 1m/3m % change, and which side is leading.
    """
    try:
        data = _closes([num, den], lookback)
        if num not in data.columns or den not in data.columns:
            return {"error": "ticker not found", "num": num, "den": den}
        ratio = (data[num] / data[den]).dropna()
        if len(ratio) < 50:
            return {"error": "insufficient history", "num": num, "den": den}

        now   = float(ratio.iloc[-1])
        sma20 = float(ratio.tail(20).mean())
        sma50 = float(ratio.tail(50).mean())
        chg_1m = round((now / float(ratio.iloc[-21]) - 1) * 100, 1) if len(ratio) > 21 else None
        chg_3m = round((now / float(ratio.iloc[-63]) - 1) * 100, 1) if len(ratio) > 63 else None

        rising  = now > sma20 and sma20 >= sma50
        leader  = num if rising else den
        # Strength label from 1m momentum of the ratio
        if chg_1m is None:
            strength = "—"
        elif chg_1m >= 3:   strength = "strong"
        elif chg_1m >= 1:   strength = "moderate"
        elif chg_1m <= -3:  strength = "strong (reversed)"
        else:               strength = "flat"

        return {
            "num": num, "den": den,
            "ratio": round(now, 4),
            "trend": "RISING" if rising else "FALLING",
            "leader": leader,
            "chg_1m_pct": chg_1m,
            "chg_3m_pct": chg_3m,
            "strength": strength,
        }
    except Exception as e:
        return {"error": str(e), "num": num, "den": den}


def rank_vs_benchmark(tickers, benchmark: str = "SPY", lookback: str = "6mo") -> list:
    """
    Rank tickers by relative strength vs a benchmark (ratio 3m % change).
    Leaders (positive) are outperforming the market; laggards (negative) trailing.
    """
    syms = list(dict.fromkeys([t for t in tickers if t] + [benchmark]))
    try:
        data = _closes(syms, lookback)
    except Exception as e:
        return [{"error": str(e)}]
    if benchmark not in data.columns:
        return [{"error": f"benchmark {benchmark} not found"}]

    rows = []
    for t in tickers:
        if t == benchmark or t not in data.columns:
            continue
        r = (data[t] / data[benchmark]).dropna()
        if len(r) < 22:
            continue
        now = float(r.iloc[-1])
        chg_1m = round((now / float(r.iloc[-21]) - 1) * 100, 1) if len(r) > 21 else None
        chg_3m = round((now / float(r.iloc[-63]) - 1) * 100, 1) if len(r) > 63 else None
        sma20  = float(r.tail(20).mean())
        rows.append({
            "ticker": t,
            "rs_1m": chg_1m,
            "rs_3m": chg_3m,
            "leading": now > sma20,
        })
    rows.sort(key=lambda x: (x["rs_3m"] if x["rs_3m"] is not None else -999), reverse=True)
    return rows


def run(num: str, den: str) -> dict:
    """Single-pair convenience wrapper."""
    return ratio_trend(num, den)
