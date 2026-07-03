#!/usr/bin/env python3
"""
CAVA Relative Strength — ratio dashboard + portfolio RS ranking.

Cava's allocation engine: go where the ratio is rising.

Run:
  python rs.py                    → Cava pairs + portfolio RS vs SPY
  python rs.py WGMI BTC-USD       → single custom pair
  python rs.py --rank             → portfolio holdings ranked vs SPY only
"""
import argparse
import importlib.util
import io
import json
import os
import sys
from datetime import datetime

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from colorama import Fore, Style, init as colorama_init
colorama_init(autoreset=True)

ROOT = os.path.dirname(__file__)


def _load(rel):
    path = os.path.join(ROOT, rel)
    spec = importlib.util.spec_from_file_location(rel, path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


import _config.config as config
_rs = _load("stages/10_relative_strength/module.py")


def _c(color, text):
    return f"{color}{text}{Style.RESET_ALL}"


def _pct(v):
    if v is None:
        return "  —  "
    col = Fore.GREEN if v >= 0 else Fore.RED
    return _c(col, f"{v:+5.1f}%")


def show_pairs():
    print(_c(Fore.CYAN, "\n  CAVA RATIO PAIRS — go where the ratio is rising"))
    print("  " + "─" * 66)
    print(f"  {'pair':18} {'ratio':>9} {'trend':>8} {'1m':>7} {'3m':>7}  leader")
    print("  " + "─" * 66)
    for num, den, label in config.RS_PAIRS:
        r = _rs.ratio_trend(num, den)
        if r.get("error"):
            print(f"  {num+'/'+den:18} {_c(Fore.YELLOW, 'no data')}  ({r['error']})")
            continue
        tcol = Fore.GREEN if r["trend"] == "RISING" else Fore.RED
        lead = _c(Fore.GREEN, r["leader"])
        print(f"  {num+'/'+den:18} {r['ratio']:>9.4f} "
              f"{_c(tcol, r['trend']):>17} {_pct(r['chg_1m_pct'])} {_pct(r['chg_3m_pct'])}  "
              f"→ {lead} leading")
        print(_c(Fore.WHITE, f"       {label} — {r['strength']}"))


def show_rank():
    pf_path = os.path.join(ROOT, "_config", "portfolio.json")
    with open(pf_path) as f:
        pf = json.load(f)
    tickers = [h["ticker"] for h in pf["holdings"]
               if h.get("shares") and h["ticker"] != "ADAUSD"]
    bench = config.RS_BENCHMARK
    print(_c(Fore.CYAN, f"\n  PORTFOLIO RELATIVE STRENGTH vs {bench}"))
    print(_c(Fore.WHITE, "  Leaders outperform the market — laggards trail it"))
    print("  " + "─" * 50)
    print(f"  {'ticker':8} {'RS 1m':>8} {'RS 3m':>8}   status")
    print("  " + "─" * 50)
    rows = _rs.rank_vs_benchmark(tickers, bench)
    if rows and rows[0].get("error"):
        print(_c(Fore.YELLOW, f"  {rows[0]['error']}"))
        return
    for r in rows:
        status = _c(Fore.GREEN, "▲ leading") if r["leading"] else _c(Fore.RED, "▼ lagging")
        print(f"  {r['ticker']:8} {_pct(r['rs_1m'])} {_pct(r['rs_3m'])}   {status}")


def show_single(num, den):
    r = _rs.ratio_trend(num.upper(), den.upper())
    print()
    if r.get("error"):
        print(_c(Fore.YELLOW, f"  {num}/{den}: {r['error']}"))
        return
    tcol = Fore.GREEN if r["trend"] == "RISING" else Fore.RED
    print(_c(Fore.CYAN, f"  {num.upper()}/{den.upper()} ratio analysis"))
    print(f"  Ratio:   {r['ratio']:.4f}")
    print(f"  Trend:   {_c(tcol, r['trend'])}  → {_c(Fore.GREEN, r['leader'])} leading")
    print(f"  1m: {_pct(r['chg_1m_pct'])}   3m: {_pct(r['chg_3m_pct'])}   ({r['strength']})")


def main():
    p = argparse.ArgumentParser(description="CAVA Relative Strength")
    p.add_argument("pair", nargs="*", help="custom pair: NUM DEN")
    p.add_argument("--rank", action="store_true", help="portfolio RS ranking only")
    args = p.parse_args()

    print(_c(Fore.CYAN, "═" * 70))
    print(_c(Fore.CYAN, f"  CAVA RELATIVE STRENGTH — {datetime.today().strftime('%Y-%m-%d')}"))
    print(_c(Fore.CYAN, "═" * 70))

    if len(args.pair) == 2:
        show_single(args.pair[0], args.pair[1])
    elif args.rank:
        show_rank()
    else:
        show_pairs()
        show_rank()
    print(_c(Fore.CYAN, "\n" + "═" * 70))


if __name__ == "__main__":
    main()
