# CAVA-MODULE-4 — Sentiment Pulse (Sprint 6 expanded)
# Contract: stages/04_sentiment_pulse/CONTEXT.md
# Spec:     stages/04_sentiment_pulse/references/sentiment_spec.md
#
# Data sources (all free, no key required):
#   VIX         — yfinance ^VIX
#   Put/Call    — CBOE public CSV
#   COT         — CFTC public TXT
#   AAII        — FRED public CSV (weekly, Thursday)
#   TGA Balance — US Treasury Fiscal Data API (daily)
#   Yield Spread— FRED public CSV (2Y Treasury - Fed Funds)
#   Polymarket  — Gamma API (macro prediction markets)

import io as _io
import requests
import yfinance as yf
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from utils import cache_read, cache_write
from _config import config


# ── VIX ───────────────────────────────────────────────────────────────────────

def _vix() -> dict:
    key = "vix_daily"
    if c := cache_read(key):
        return c
    df    = yf.download("^VIX", period="5d", interval="1d", progress=False, auto_adjust=True)
    close = df["Close"].squeeze()
    last, prev = float(close.iloc[-1]), float(close.iloc[-2])
    result = {"level": round(last, 2), "direction": "falling" if last < prev else "rising"}
    cache_write(key, result)
    return result


# ── Put/Call Ratio ─────────────────────────────────────────────────────────────

def _pcr() -> dict:
    key = "pcr_daily"
    if c := cache_read(key):
        return c
    url = "https://www.cboe.com/publish/scheduledtask/mktdata/datahouse/equitypc.csv"
    try:
        lines  = requests.get(url, timeout=10).text.strip().split("\n")
        data   = [l for l in lines[2:] if l.strip()]
        ratio  = float(data[-1].split(",")[2])
        result = {"ratio": round(ratio, 3), "source": "cboe"}
    except Exception:
        result = {"ratio": None, "source": "unavailable"}
    cache_write(key, result)
    return result


# ── COT Report ────────────────────────────────────────────────────────────────

_COT_MAP = {
    "SPY": "S&P 500 MINI", "SPX": "S&P 500 MINI", "^GSPC": "S&P 500 MINI",
    "QQQ": "NASDAQ-100 MINI", "NDX": "NASDAQ-100 MINI",
    "GLD": "GOLD", "GLDM": "GOLD",
    "TLT": "U.S. TREASURY BONDS",
    "USO": "CRUDE OIL", "CL=F": "CRUDE OIL",
}


def _cot(ticker: str) -> dict:
    key      = "cot_weekly"
    cached   = cache_read(key)
    raw_data = cached
    if not raw_data:
        try:
            resp     = requests.get("https://www.cftc.gov/dea/newcot/FinFutWk.txt", timeout=15)
            raw_data = resp.text
            cache_write(key, raw_data)
        except Exception:
            return {"cot_signal": "UNAVAILABLE", "comm_net": None, "spec_net": None}
    keyword = next((v for k, v in _COT_MAP.items()
                    if ticker.upper() in k.upper() or k.upper() in ticker.upper()), None)
    if not keyword:
        return {"cot_signal": "N/A", "comm_net": None, "spec_net": None}
    try:
        for line in raw_data.strip().split("\n")[1:]:
            parts = line.split("|")
            if len(parts) < 13 or keyword.upper() not in parts[0].upper():
                continue
            cl = int(parts[11].replace(",", "").strip())
            cs = int(parts[12].replace(",", "").strip())
            sl = int(parts[8].replace(",", "").strip())
            ss = int(parts[9].replace(",", "").strip())
            cn, sn = cl - cs, sl - ss
            sig = ("CONTRARIAN_BULL" if cn > 0 and sn < 0 else
                   "CONTRARIAN_BEAR" if cn < 0 and sn > 0 else "NEUTRAL")
            return {"cot_signal": sig, "comm_net": cn, "spec_net": sn, "source": "cftc"}
    except Exception:
        pass
    return {"cot_signal": "PARSE_ERROR", "comm_net": None, "spec_net": None}


# ── AAII Investor Sentiment (Sprint 6) ────────────────────────────────────────

def _aaii() -> dict:
    """
    AAII weekly survey: % Bullish / % Bearish / % Neutral.
    Published every Thursday. Source: FRED public CSV (no API key required).
    Cava's signal: rising BEAR% while market uptrends = Sentiment Paradox = highest conviction buy.
    """
    key    = "aaii_weekly"
    cached = cache_read(key)
    if cached:
        return cached

    try:
        # FRED public CSV endpoints — no API key needed
        r_bull = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=AAIIBULL",
                              timeout=10)
        r_bear = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=AAIIBEAR",
                              timeout=10)
        df_bull = pd.read_csv(_io.StringIO(r_bull.text), na_values=".")
        df_bear = pd.read_csv(_io.StringIO(r_bear.text), na_values=".")
        df_bull.columns = ["date", "bull"]
        df_bear.columns = ["date", "bear"]
        df_bull = df_bull.dropna()
        df_bear = df_bear.dropna()

        bull_pct = round(float(df_bull["bull"].iloc[-1]), 1)
        bear_pct = round(float(df_bear["bear"].iloc[-1]), 1)
        # 4-week avg bear for trend detection
        bear_avg4 = round(float(df_bear["bear"].tail(4).mean()), 1)
        bear_trend = "rising" if bear_pct > bear_avg4 else "falling"

        # Sentiment paradox: market up AND bears increasing
        paradox = bear_pct >= config.CAVA_CONFIRMED_AAII_MIN

        result = {
            "bull_pct":    bull_pct,
            "bear_pct":    bear_pct,
            "bear_4w_avg": bear_avg4,
            "bear_trend":  bear_trend,
            "paradox":     paradox,   # True = crowd wrong = Cava Confirmed candidate
            "source":      "fred_aaii",
        }
        cache_write(key, result)
        return result
    except Exception:
        return {"bull_pct": None, "bear_pct": None, "paradox": False,
                "source": "unavailable"}


# ── TGA Balance — Bessent Liquidity Tracker (Sprint 6) ───────────────────────

def _tga() -> dict:
    """
    US Treasury General Account balance (daily).
    Bessent controls this. Declining TGA = liquidity injected into system = bullish.
    Source: fiscaldata.treasury.gov — completely free, no key required.
    """
    key    = "tga_daily"
    cached = cache_read(key)
    if cached:
        return cached

    url = ("https://api.fiscaldata.treasury.gov/services/api/v1/accounting/core/"
           "operating_cash_balance/?fields=record_date,close_today_bal"
           "&sort=-record_date&limit=8")
    try:
        data    = requests.get(url, timeout=15).json()["data"]
        current = float(data[0]["close_today_bal"])
        week_ago= float(data[-1]["close_today_bal"])
        change  = current - week_ago          # negative = draining = liquidity injection
        signal  = ("BULLISH" if change < config.TGA_DRAIN_SIGNAL_BN * 1e9
                   else "NEUTRAL" if change < 0 else "DRAINING_SLOW")
        result  = {
            "balance_bn":      round(current / 1e9, 1),
            "weekly_change_bn":round(change  / 1e9, 1),
            "direction":       "draining" if change < 0 else "filling",
            "signal":          signal,
            "source":          "us_treasury",
        }
        cache_write(key, result)
        return result
    except Exception:
        return {"balance_bn": None, "direction": "unavailable",
                "signal": "UNKNOWN", "source": "unavailable"}


# ── 2Y Treasury – Fed Funds Spread (Sprint 6) ─────────────────────────────────

def _yield_spread() -> dict:
    """
    2-Year Treasury minus effective Fed Funds rate.
    Negative spread = market pricing in rate cuts = bullish for equities.
    Cava: use this to measure how many cuts are priced in.
    Source: FRED public CSV (no API key required).
    """
    key    = "yield_spread_daily"
    cached = cache_read(key)
    if cached:
        return cached

    try:
        r2y = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2",
                           timeout=10)
        rff = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=FEDFUNDS",
                           timeout=10)
        df2 = pd.read_csv(_io.StringIO(r2y.text), na_values=".").dropna()
        dff = pd.read_csv(_io.StringIO(rff.text), na_values=".").dropna()
        df2.columns = ["date", "rate"]
        dff.columns = ["date", "rate"]

        rate_2y   = round(float(df2["rate"].iloc[-1]), 2)
        fed_funds  = round(float(dff["rate"].iloc[-1]), 2)
        spread     = round(rate_2y - fed_funds, 2)
        cuts_priced= round(-spread / 0.25, 1) if spread < 0 else 0

        if spread <= config.SPREAD_CUTS_THRESHOLD:
            signal = "CUTS_PRICED"       # market expects easing = bullish
        elif spread >= config.SPREAD_HIKES_THRESHOLD:
            signal = "HIKES_PRICED"      # market expects tightening = bearish
        else:
            signal = "NEUTRAL"

        result = {
            "rate_2y":    rate_2y,
            "fed_funds":  fed_funds,
            "spread":     spread,
            "signal":     signal,
            "cuts_priced":cuts_priced,
            "source":     "fred",
        }
        cache_write(key, result)
        return result
    except Exception:
        return {"spread": None, "signal": "UNAVAILABLE",
                "rate_2y": None, "fed_funds": None, "source": "unavailable"}


# ── Polymarket Macro (Sprint 6) ───────────────────────────────────────────────

def _polymarket() -> dict:
    """
    Cava: "I use Polymarket to estimate what the crowd is thinking.
    If it aligns with the technical trend, I go in."
    Fetch top macro prediction markets. Free Gamma API, no key.
    """
    key    = "polymarket_6h"
    cached = cache_read(key)
    if cached:
        return cached

    try:
        resp    = requests.get(
            "https://gamma-api.polymarket.com/markets?active=true&closed=false&limit=100",
            timeout=10)
        markets = resp.json()
        keywords = ["rate cut", "fed", "recession", "s&p", "nasdaq",
                    "market crash", "rate hike", "inflation"]
        found = []
        for m in markets:
            q = m.get("question", "").lower()
            if any(k in q for k in keywords):
                prices = m.get("outcomePrices", [])
                found.append({
                    "question": m.get("question", "")[:70],
                    "yes_pct":  round(float(prices[0]) * 100, 1) if prices else None,
                })
        result = {"markets": found[:6], "source": "polymarket"}
        cache_write(key, result)
        return result
    except Exception:
        return {"markets": [], "source": "unavailable"}


# ── Currency: Dollar (EUR/USD) + Yuan (Sprint 8) ──────────────────────────────

def _currency() -> dict:
    """
    Cava: watch the dollar (EUR/USD) and the yuan.
    EUR/USD below 1.1640 = false breakout = dollar strengthening = bearish for stocks/BTC.
    Yuan strengthening (CNY/USD rising) = China central bank tightening = global liquidity drag.
    Source: yfinance FX pairs (free).
    """
    key = "currency_daily"
    if c := cache_read(key):
        return c
    try:
        eur = yf.download("EURUSD=X", period="5d", interval="1d",
                          progress=False, auto_adjust=True)["Close"].squeeze()
        eur_last = round(float(eur.iloc[-1]), 4)
        dollar_signal = ("DOLLAR_STRONG" if eur_last < config.EURUSD_TRIGGER
                         else "DOLLAR_WEAK")

        # CNY=X is USD/CNY (yuan per dollar); invert for CNY/USD
        usdcny = yf.download("CNY=X", period="3mo", interval="1d",
                             progress=False, auto_adjust=True)["Close"].squeeze()
        cny_usd_now = 1.0 / float(usdcny.iloc[-1])
        cny_usd_3mo = 1.0 / float(usdcny.iloc[0])
        cny_chg_pct = round((cny_usd_now - cny_usd_3mo) / cny_usd_3mo * 100, 2)
        china_signal = ("CHINA_TIGHTENING" if cny_chg_pct > config.CNY_TIGHTEN_PCT
                        else "NEUTRAL")

        result = {
            "eurusd":          eur_last,
            "eurusd_trigger":  config.EURUSD_TRIGGER,
            "dollar_signal":   dollar_signal,
            "cny_usd":         round(cny_usd_now, 4),
            "cny_3mo_chg_pct": cny_chg_pct,
            "china_signal":    china_signal,
            "source":          "yfinance_fx",
        }
        cache_write(key, result)
        return result
    except Exception:
        return {"dollar_signal": "UNKNOWN", "china_signal": "UNKNOWN",
                "eurusd": None, "source": "unavailable"}


# ── Fed Balance Sheet — global liquidity (Sprint 8) ───────────────────────────

def _fed_balance() -> dict:
    """
    Fed total assets (WALCL, weekly). Expanding = liquidity injection = bullish.
    Cava: only the Fed (and global central banks) can cause a DEEP fall.
    Source: FRED public CSV (no key).
    """
    key = "fed_balance_weekly"
    if c := cache_read(key):
        return c
    try:
        r  = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=WALCL",
                          timeout=10)
        df = pd.read_csv(_io.StringIO(r.text), na_values=".").dropna()
        df.columns = ["date", "val"]
        last = float(df["val"].iloc[-1])      # millions of USD
        prev = float(df["val"].iloc[-2])
        chg_bn = round((last - prev) / 1000, 1)
        signal = "EXPANDING" if chg_bn > 0 else "CONTRACTING"
        result = {"balance_tn": round(last / 1e6, 2),
                  "weekly_change_bn": chg_bn, "signal": signal, "source": "fred_walcl"}
        cache_write(key, result)
        return result
    except Exception:
        return {"signal": "UNAVAILABLE", "balance_tn": None, "source": "unavailable"}


# ── Global Liquidity composite + 3-conditions top check (Sprint 8) ────────────

def _global_liquidity(tga, spread, fed, currency) -> dict:
    """Composite: US (TGA + Fed) + China (yuan) + rate path. >0 = expanding."""
    score = 0
    drivers = []
    if tga.get("signal") == "BULLISH":
        score += 1; drivers.append("TGA draining")
    if fed.get("signal") == "EXPANDING":
        score += 1; drivers.append("Fed expanding")
    if spread.get("signal") == "CUTS_PRICED":
        score += 1; drivers.append("cuts priced")
    if currency.get("china_signal") == "CHINA_TIGHTENING":
        score -= 1; drivers.append("China tightening")
    if currency.get("dollar_signal") == "DOLLAR_STRONG":
        score -= 1; drivers.append("dollar strong")
    state = ("EXPANDING" if score >= 1 else
             "CONTRACTING" if score <= -1 else "NEUTRAL")
    return {"score": score, "state": state, "drivers": drivers}


def _top_conditions(aaii, vix_level, global_liq) -> dict:
    """
    Cava's 3 conditions for a market TOP — needs ALL three:
      1. Euphoria      (AAII bull% high OR VIX complacent-low)
      2. Tightening    (global liquidity contracting)
      3. Trap/Barrida  (sweep of prior highs — confirmed PER-TICKER via fear.py/EW)
    Macro layer evaluates 1 & 2; trap is the 3rd, assessed at the ticker level.
    """
    bull = aaii.get("bull_pct")
    euphoria = ((bull is not None and bull >= config.TOP_EUPHORIA_AAII_BULL) or
                (vix_level is not None and vix_level <= config.TOP_EUPHORIA_VIX_LOW))
    tightening = global_liq["state"] == "CONTRACTING"
    macro_count = int(euphoria) + int(tightening)
    return {
        "euphoria":    euphoria,
        "tightening":  tightening,
        "macro_count": macro_count,      # 0-2 (trap is the 3rd, per-ticker)
        "macro_ready": macro_count == 2, # both macro conditions met → watch for trap
    }


# ── Main run ──────────────────────────────────────────────────────────────────

def run(ticker: str = "") -> dict:
    """
    Full sentiment pulse — all data sources.
    VIX + P/C + COT + AAII + TGA + Yield Spread + Polymarket
    + Currency + Fed balance + Global liquidity + Top-conditions (Sprint 8)
    """
    vix, pcr = _vix(), _pcr()
    v        = vix["level"]

    vix_flag = ("FEAR"   if v > config.VIX_HIGH else
                "GREED"  if v < config.VIX_LOW  else "NEUTRAL")

    r = pcr.get("ratio")
    pc_signal = ("UNKNOWN"         if r is None         else
                 "CONTRARIAN_BULL" if r > config.PC_RATIO_HIGH else
                 "CONTRARIAN_BEAR" if r < config.PC_RATIO_LOW  else "NEUTRAL")

    cot      = _cot(ticker) if ticker else {"cot_signal": "N/A"}
    aaii     = _aaii()
    tga      = _tga()
    spread   = _yield_spread()
    poly     = _polymarket()
    currency = _currency()
    fed      = _fed_balance()
    glob_liq = _global_liquidity(tga, spread, fed, currency)
    top_chk  = _top_conditions(aaii, v, glob_liq)

    # ── Sentiment Paradox detection (Cava's master signal) ─────────────────
    # Paradox = AAII bearish > threshold OR VIX elevated while market is in uptrend
    # Module 5 evaluates against MACD regime to fire "Cava Confirmed" tier
    aaii_paradox = aaii.get("paradox", False)
    vix_paradox  = (v >= config.CAVA_CONFIRMED_VIX_MIN and
                    vix["direction"] == "rising")
    paradox_active = aaii_paradox or vix_paradox

    return {
        # Core (existing)
        "vix_level":     v,
        "vix_direction": vix["direction"],
        "vix_flag":      vix_flag,
        "pc_ratio":      r,
        "pc_signal":     pc_signal,
        "cot":           cot,
        # Sprint 6 additions
        "aaii":          aaii,
        "tga":           tga,
        "yield_spread":  spread,
        "polymarket":    poly,
        "paradox_active":paradox_active,  # passed to Module 5 for Cava Confirmed
        # Sprint 8 additions
        "currency":         currency,
        "fed_balance":      fed,
        "global_liquidity": glob_liq,
        "top_check":        top_chk,
    }
