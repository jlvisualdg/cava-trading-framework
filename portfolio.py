#!/usr/bin/env python3
"""
CAVA Portfolio Brief (slim runner)
Context:  CONTEXT.md (Layer 1)
Holdings: _config/portfolio.json (Layer 4)
Risk:     _config/risk_rules.md (Layer 3)
Run:      python portfolio.py [--risk 2.0] [--no-cache]
"""
import argparse
import io
import json
import os
import sys
from datetime import datetime

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from colorama import Fore, Style, init as colorama_init
import yfinance as yf

import importlib.util, os

def _load(rel):
    path = os.path.join(os.path.dirname(__file__), rel)
    spec = importlib.util.spec_from_file_location(rel, path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

import _config.config as config
from utils import clear_cache
_m1 = _load("stages/01_macro_semaphore/module.py")
_m2 = _load("stages/02_regime_classifier/module.py")
_m3 = _load("stages/03_gex_calculator/module.py")
_m4 = _load("stages/04_sentiment_pulse/module.py")
_m5 = _load("stages/05_signal_compiler/module.py")

macro_run     = _m1.run;  MacroRegime = _m1.MacroRegime
regime_run    = _m2.run;  TrendRegime = _m2.TrendRegime
gex_run       = _m3.run
sentiment_run = _m4.run
signal_run    = _m5.run;  Signal      = _m5.Signal

colorama_init(autoreset=True)

PORTFOLIO_FILE = os.path.join(os.path.dirname(__file__), "_config", "portfolio.json")


def load_portfolio():
    with open(PORTFOLIO_FILE) as f:
        return json.load(f)


def save_portfolio(data: dict):
    with open(PORTFOLIO_FILE, "w") as f:
        json.dump(data, f, indent=2)


def update_position(ticker: str, shares: float, cost_per_share: float):
    """Log a new or updated position. Updates shares + cost_per_share in portfolio.json."""
    portfolio = load_portfolio()
    ticker    = ticker.upper()
    found     = False
    for h in portfolio["holdings"]:
        if h["ticker"] == ticker:
            h["shares"]         = shares
            h["cost_per_share"] = cost_per_share
            h["cost_basis"]     = round(shares * cost_per_share, 2)
            found = True
            break
    if not found:
        portfolio["holdings"].append({
            "ticker": ticker, "shares": shares,
            "cost_per_share": cost_per_share,
            "cost_basis": round(shares * cost_per_share, 2), "notes": ""
        })
    save_portfolio(portfolio)
    print(f"Updated {ticker}: {shares} shares @ ${cost_per_share:.2f} "
          f"= ${shares * cost_per_share:,.2f} invested")


def _pnl_dollar(h: dict, spot: float) -> tuple:
    """Returns (unrealized_dollars, pnl_pct, cost_basis_total)."""
    shares         = h.get("shares")
    cost_per_share = h.get("cost_per_share") or h.get("cost_basis")
    if not shares or not cost_per_share or not spot:
        return None, None, None
    cost_total   = shares * cost_per_share
    current_val  = shares * spot
    unrealized   = current_val - cost_total
    pnl_pct      = (unrealized / cost_total) * 100 if cost_total else None
    return round(unrealized, 2), round(pnl_pct, 1), round(cost_total, 2)


def _spot_fallback(ticker):
    try:
        return float(yf.Ticker(ticker).fast_info["lastPrice"])
    except Exception:
        return None


def _record_signal(ticker, result, gex, regime, macro, spot, sentiment=None):
    """Sprint 7+11 — log actionable BUY/SELL signals with full compiler context."""
    try:
        sig = result["signal"]
        sig = sig.value if hasattr(sig, "value") else str(sig)
        if sig not in ("BUY", "SELL"):
            return
        import signals_log
        tags = [regime["regime"].value, gex.get("gamma_regime", ""),
                macro["regime"].value]
        if result.get("cava_confirmed"):
            tags.append("cava_confirmed")
        tags = [t for t in tags if t]

        # Sprint 11: save full compiler context so outcomes can be diagnosed later
        ctx = {"conflicts": result.get("conflicts", []), "rr": result.get("rr")}
        if sentiment:
            ctx["vix"] = sentiment.get("vix_level")
            currency   = sentiment.get("currency", {})
            ctx["eurusd"]     = currency.get("eurusd")
            ctx["dollar_sig"] = currency.get("dollar_signal")
            ctx["china_sig"]  = currency.get("china_signal")
            gliq = sentiment.get("global_liquidity", {})
            ctx["global_liq"] = gliq.get("state")
            top = sentiment.get("top_check", {})
            ctx["top_euphoria"]   = top.get("euphoria")
            ctx["top_tightening"] = top.get("tightening")

        signals_log.record(ticker, sig, spot, result.get("entry_high"),
                           result.get("stop"), result.get("take_profit_1"), tags,
                           context=ctx)
    except Exception:
        pass


def _action(a):
    if not a["ok"]:
        return "error"
    sig  = a["result"]["signal"]
    if sig == Signal.BUY:   return "buy"
    if sig == Signal.SELL:  return "sell"
    if a["macro"]["regime"] == MacroRegime.BEAR: return "caution"
    if a["regime"]["bias"] == "bearish" and a["regime"]["adx"] > 25: return "watch"
    return "hold"


def _pnl(h: dict, spot: float) -> str:
    """Show dollar P&L if shares known, else % only from cost_per_share."""
    unrealized, pct, _ = _pnl_dollar(h, spot)
    if unrealized is not None:
        col  = Fore.GREEN if unrealized >= 0 else Fore.RED
        sign = "+" if unrealized >= 0 else ""
        return f"{col}{sign}${unrealized:,.0f} ({sign}{pct:.1f}%){Style.RESET_ALL}"
    # Fallback: pct only from cost_per_share or cost_basis
    cost = h.get("cost_per_share") or h.get("cost_basis")
    if not cost or not spot: return ""
    pct2 = ((spot - cost) / cost) * 100
    col  = Fore.GREEN if pct2 >= 0 else Fore.RED
    return f"{col}{'+' if pct2 >= 0 else ''}{pct2:.1f}%{Style.RESET_ALL}"


def _c(color, text):
    return f"{color}{text}{Style.RESET_ALL}"


def print_brief(portfolio, analyses, risk_pct):
    cash  = portfolio["cash"]
    total = portfolio["account_total"]
    hmap  = {h["ticker"]: h for h in portfolio["holdings"]}
    pri   = {"buy": 0, "sell": 1, "caution": 2, "watch": 3, "hold": 4, "error": 5}
    analyses.sort(key=lambda a: (pri.get(_action(a), 9),
                                 -(a["regime"]["adx"] if a["ok"] else 0)))

    buys    = [a for a in analyses if _action(a) == "buy"]
    sells   = [a for a in analyses if _action(a) == "sell"]
    caution = [a for a in analyses if _action(a) == "caution"]
    watches = [a for a in analyses if _action(a) == "watch"]
    holds   = [a for a in analyses if _action(a) == "hold"]
    errors  = [a for a in analyses if not a["ok"]]

    W = 63
    print()
    print(_c(Fore.CYAN, f"{'═'*17} CAVA PORTFOLIO BRIEF {'═'*17}"))
    print(_c(Fore.WHITE, f"Date: {datetime.today().strftime('%Y-%m-%d')}  |  "
                         f"Holdings: {len(analyses)}  |  "
                         f"Cash: ${cash:,.2f}  |  Account: ${total:,.2f}"))
    print(_c(Fore.CYAN, "═" * W))

    # Compute portfolio totals
    total_invested = 0.0
    total_value    = 0.0
    for a in analyses:
        if not a["ok"] or not a["spot"]:
            continue
        h = hmap.get(a["ticker"], {})
        _, _, cost_t = _pnl_dollar(h, a["spot"])
        if cost_t:
            total_invested += cost_t
            total_value    += h.get("shares", 0) * a["spot"] if h.get("shares") else 0

    if total_invested > 0 and total_value > 0:
        port_pnl = total_value - total_invested
        port_pct = (port_pnl / total_invested) * 100
        pnl_col  = Fore.GREEN if port_pnl >= 0 else Fore.RED
        print(_c(pnl_col, f"Portfolio P&L: {'+' if port_pnl >= 0 else ''}${port_pnl:,.2f} "
                           f"({'+' if port_pnl >= 0 else ''}{port_pct:.1f}%)  "
                           f"| Value: ${total_value:,.2f} / Invested: ${total_invested:,.2f}"))
        print(_c(Fore.CYAN, "─" * W))

    def _row(a, color):
        tkr  = a["ticker"]
        spot = a["spot"]
        h    = hmap.get(tkr, {})
        pnl  = _pnl(h, spot)
        return tkr, spot, pnl, color

    if buys:
        print(_c(Fore.GREEN, "\n  ADD — consider buying more of these"))
        for a in buys:
            tkr, spot, pnl, _ = _row(a, Fore.GREEN)
            r   = a["result"]
            adx = f"ADX {a['regime']['adx']} ({a['regime']['regime'].value})"
            ent = (f"entry ${r['entry_low']:,.2f}–{r['entry_high']:,.2f}  stop ${r['stop']:,.2f}"
                   if r["entry_low"] else "")
            print(f"  {_c(Fore.GREEN, tkr):8}  spot ${spot:>8,.2f}  {pnl:12}  {adx:22}  {ent}")

    if sells:
        print(_c(Fore.RED, "\n  EXIT — signal has flipped"))
        for a in sells:
            tkr, spot, pnl, _ = _row(a, Fore.RED)
            print(f"  {_c(Fore.RED, tkr):8}  spot ${spot:>8,.2f}  {pnl}")

    if caution:
        print(_c(Fore.YELLOW, "\n  CAUTION — macro turned bearish, don't add more"))
        for a in caution:
            tkr, spot, pnl, _ = _row(a, Fore.YELLOW)
            reason = ", ".join(a["result"]["conflicts"]) if a["result"]["conflicts"] else "macro BEAR"
            print(f"  {_c(Fore.YELLOW, tkr):8}  spot ${spot:>8,.2f}  {pnl:12}  {reason}")

    if watches:
        print(_c(Fore.WHITE, "\n  WATCH — momentum weakening"))
        for a in watches:
            tkr, spot, pnl, _ = _row(a, Fore.WHITE)
            print(f"  {_c(Fore.WHITE, tkr):8}  spot ${spot:>8,.2f}  {pnl:12}  "
                  f"ADX {a['regime']['adx']} ({a['regime']['bias']})")

    if holds:
        print(_c(Fore.CYAN, "\n  HOLD — thesis intact"))
        for a in holds:
            tkr, spot, pnl, _ = _row(a, Fore.CYAN)
            print(f"  {_c(Fore.CYAN, tkr):8}  spot ${spot:>8,.2f}  {pnl}")

    if errors:
        print(_c(Fore.WHITE, "\n  SKIPPED — no data"))
        for a in errors:
            print(f"  {a['ticker']:8}  {str(a.get('error',''))[:50]}")

    # Cash deployment
    print()
    print(_c(Fore.CYAN, "═" * W))
    print(_c(Fore.WHITE, f"  CASH DEPLOYMENT  (${cash:,.2f} available)"))
    print(_c(Fore.CYAN, "─" * W))
    if not buys:
        print(_c(Fore.YELLOW, "  No BUY signals today — keep cash, wait for better setup"))
    else:
        best    = max(buys, key=lambda a: a["regime"]["adx"])
        r       = best["result"]
        deploy  = round(cash * 0.70, 2)
        reserve = round(cash - deploy, 2)
        risk_amt = round(total * (risk_pct / 100), 2)
        print(f"  Best opportunity : {_c(Fore.GREEN, best['ticker'])} "
              f"(ADX {best['regime']['adx']} — {best['regime']['regime'].value})")
        if r["entry_low"]:
            print(f"  Entry zone       : ${r['entry_low']:,.2f} – ${r['entry_high']:,.2f}")
            print(f"  Stop-loss        : ${r['stop']:,.2f}")
        print(f"  Suggested deploy : {_c(Fore.GREEN, f'${deploy:,.2f}')} fractional  |  "
              f"Keep ${reserve:,.2f} reserve")
        print(f"  Max risk         : ${risk_amt:,.2f} ({risk_pct}% of account)")
        others = [a["ticker"] for a in buys if a["ticker"] != best["ticker"]]
        if others:
            print(f"  Also signaling   : {', '.join(others)}")
    print(_c(Fore.CYAN, "═" * W))
    print()


def main():
    p = argparse.ArgumentParser(description="CAVA Portfolio Brief")
    p.add_argument("--risk",     type=float, default=config.RISK_PCT)
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--update",   nargs=3, metavar=("TICKER", "SHARES", "PRICE"),
                   help="Log a position: --update AMD 5.5 514.00")
    p.add_argument("--cash",     type=float, help="Update available cash: --cash 300")
    args = p.parse_args()

    # Handle position update and exit
    if args.update:
        ticker, shares, price = args.update
        update_position(ticker, float(shares), float(price))
        return

    # Handle cash update and exit
    if args.cash is not None:
        portfolio = load_portfolio()
        portfolio["cash"] = args.cash
        save_portfolio(portfolio)
        print(f"Cash updated to ${args.cash:,.2f}")
        return

    portfolio = load_portfolio()
    tickers   = [h["ticker"] for h in portfolio["holdings"]]

    if args.no_cache:
        clear_cache()

    print(f"\nScanning {len(tickers)} holdings", end="", flush=True)
    sentiment = sentiment_run("SPY")   # COT uses SPY/QQQ proxy for broad market
    analyses  = []

    for ticker in tickers:
        try:
            macro  = macro_run(ticker)
            regime = regime_run(ticker)
            gex    = gex_run(ticker)
            result = signal_run(macro, regime, gex, sentiment,
                                args.risk, portfolio["account_total"])
            spot   = gex.get("spot") or _spot_fallback(ticker)
            analyses.append({"ticker": ticker, "ok": True, "macro": macro,
                              "regime": regime, "gex": gex, "result": result, "spot": spot})
            _record_signal(ticker, result, gex, regime, macro, spot, sentiment)
        except Exception as e:
            analyses.append({"ticker": ticker, "ok": False, "error": str(e),
                              "regime": {"adx": 0}})
        print(".", end="", flush=True)

    print(" done\n")
    print_brief(portfolio, analyses, args.risk)


if __name__ == "__main__":
    main()
