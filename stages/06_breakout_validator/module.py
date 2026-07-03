# CAVA-MODULE-6 — Breakout Validator (15-minute)
# Contract: stages/06_breakout_validator/CONTEXT.md
# Spec:     stages/06_breakout_validator/references/breakout_spec.md
import yfinance as yf
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import cache_read, cache_write


TOLERANCE = 0.003   # ±0.3% counts as "at the level"
WINDOW    = 8       # bars = 2 hours of 15m data


def run(ticker: str, resistance_level: float, spot: float) -> dict:
    """
    Validate breakout on 15-minute chart.
    Only called when Stage 5 = BUY and a resistance level exists.
    """
    if not resistance_level or not spot:
        return {"status": "SKIPPED", "note": "No resistance level provided"}

    # Skip if price is far below resistance — no breakout possible yet
    if spot < resistance_level * (1 - TOLERANCE * 3):
        return {"status": "NO_BREAK",
                "level_tested": resistance_level,
                "last_close": spot,
                "note": f"Price ${spot:,.2f} below resistance ${resistance_level:,.2f}"}

    key = f"15m_{ticker}"
    cached = cache_read(key)
    if cached:
        import pandas as pd
        df = pd.DataFrame(cached)
        df.index = pd.to_datetime(df.index)
    else:
        try:
            df = yf.download(ticker, period="3d", interval="15m",
                             progress=False, auto_adjust=True)
            if isinstance(df.columns, df.columns.__class__) and hasattr(df.columns, 'levels'):
                df.columns = df.columns.get_level_values(0)
            if df.empty:
                return {"status": "SKIPPED", "note": "No 15m data available"}
            serializable = {str(col): {str(k): v for k, v in df[col].items()}
                            for col in df.columns}
            cache_write(key, serializable)
        except Exception as e:
            return {"status": "SKIPPED", "note": f"15m fetch failed: {str(e)[:40]}"}

    closes = df["Close"].squeeze()
    highs  = df["High"].squeeze()
    lows   = df["Low"].squeeze()
    level  = resistance_level
    tol    = level * TOLERANCE

    # Scan last WINDOW bars for a breakout
    recent = closes.iloc[-WINDOW:]
    breakout_idx = None
    for i, (idx, close_val) in enumerate(recent.items()):
        if close_val > level + tol:
            breakout_idx = i
            break

    if breakout_idx is None:
        # No close above resistance in recent window
        return {"status": "NO_BREAK",
                "level_tested": level,
                "last_close": round(float(closes.iloc[-1]), 2),
                "note": "Price approaching resistance, no break yet"}

    # Breakout found — check for retest
    post_break = list(zip(
        lows.iloc[-WINDOW + breakout_idx:],
        closes.iloc[-WINDOW + breakout_idx:]
    ))

    fake_break = False
    retest_held = False
    for low_val, close_val in post_break[1:]:   # skip the breakout bar itself
        if low_val <= level + tol:               # price came back to test the level
            if close_val > level - tol:          # closed above → genuine
                retest_held = True
                break
            else:                                # closed below → fake
                fake_break = True
                break

    last_close = round(float(closes.iloc[-1]), 2)

    if fake_break:
        status = "FAKE_BREAK"
        note   = f"Broke ${level:,.2f} then closed back below — trap detected"
    elif retest_held:
        status = "GENUINE_BREAK"
        note   = f"Break of ${level:,.2f} confirmed with successful retest"
    else:
        status = "AWAITING_RETEST"
        note   = f"Above ${level:,.2f} — waiting for pullback retest to confirm"

    return {"status": status, "level_tested": round(level, 2),
            "last_close": last_close, "retest_held": retest_held, "note": note}
