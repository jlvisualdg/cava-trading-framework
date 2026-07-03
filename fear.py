#!/usr/bin/env python3
"""
CAVA Fear + Flush Scanner — on-demand reversal detector.
Based on José Luis Cava's barrida (flush/sweep) methodology.

Run:
  python fear.py                    scan all portfolio holdings
  python fear.py MSTR BTC-USD CRWD  specific tickers
  python fear.py --all              full portfolio + watchlist tickers

Fires when:
  1. Sentiment at elevated fear (VIX high or rising fast)
  2. Price flushed below a High Volume Node (barrida)
  3. Price has recovered or is at the HVN level now
  → This combination = Cava's highest-conviction reversal setup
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

ROOT        = os.path.dirname(__file__)
PORTFOLIO_F = os.path.join(ROOT, "_config", "portfolio.json")


def _load(rel):
    path = os.path.join(ROOT, rel)
    spec = importlib.util.spec_from_file_location(rel, path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _c(color, text):
    return f"{color}{text}{Style.RESET_ALL}"


def scan(tickers: list[str]) -> list[dict]:
    vp_mod   = _load("stages/09_volume_profile/module.py")
    sent_mod = _load("stages/04_sentiment_pulse/module.py")
    macro_mod= _load("stages/01_macro_semaphore/module.py")
    smart_mod= _load("stages/11_smart_levels/module.py")

    # Fetch shared market state once
    print("  Fetching market state...", end=" ", flush=True)
    sentiment = sent_mod.run("SPY")
    vix       = sentiment["vix_level"]
    vix_dir   = sentiment["vix_direction"]
    print("done")

    results = []
    for ticker in tickers:
        print(f"  {ticker:10}", end=" ", flush=True)
        try:
            vp    = vp_mod.run(ticker)
            macro = macro_mod.run(ticker)
            flush = vp.get("flush", {}) if vp else {}
            fst   = flush.get("status", "CLEAN")
            poc   = vp.get("poc")
            spot  = vp.get("spot")
            targets = vp.get("targets", [])
            vstop   = vp.get("structural_stop")

            # ── Conviction scoring ──────────────────────────────────────────
            conviction = 0
            notes      = []

            # Fear score
            if vix > 25:
                conviction += 2
                notes.append(f"VIX {vix} — FEAR")
            elif vix > 20 and vix_dir == "rising":
                conviction += 1
                notes.append(f"VIX {vix} rising")

            # Flush score
            if fst == "POST_FLUSH":
                conviction += 3
                notes.append(f"✅ Barrida confirmed — swept ${flush['hvn']} ({flush['days_ago']}d ago)")
            elif fst == "AT_HVN":
                conviction += 2
                notes.append(f"⚠ At HVN ${flush['hvn']} — flush may be setting up")
            elif fst == "FLUSH_ACTIVE":
                conviction += 1
                notes.append(f"🔴 Flush active — below HVN ${flush['hvn']} (not confirmed yet)")
            elif fst == "BELOW_HVN":
                conviction += 1
                notes.append(f"↓ Below HVN ${flush['hvn']}")

            # Macro bonus: BULL macro + flush = maximum conviction
            if macro["regime"].value == "BULL" and fst == "POST_FLUSH":
                conviction += 1
                notes.append("Macro BULL confirms reversal")

            # Barrida v2 — named sweep level (Sprint 10)
            nl = smart_mod.named_levels(ticker)
            nl_status = nl.get("status") if not nl.get("error") else None
            if nl_status == "POST_SWEEP":
                conviction += 1
                kind = (nl.get("nearest_kind") or "level").replace("_", " ")
                notes.append(f"Swept {kind} ${nl.get('nearest_level')} & recovered "
                             f"(upleg origin ${nl.get('upleg_origin')})")
            elif nl_status == "APPROACHING_SWEEP":
                kind = (nl.get("nearest_kind") or "level").replace("_", " ")
                notes.append(f"⚠ Approaching {kind} ${nl.get('nearest_level')} "
                             f"({nl.get('dist_pct')}% above) — sweep may come first")

            results.append({
                "ticker":     ticker,
                "spot":       spot,
                "poc":        poc,
                "vp_stop":    vstop,
                "targets":    targets,
                "flush":      flush,
                "flush_status": fst,
                "conviction": conviction,
                "notes":      notes,
                "vix":        vix,
                "vix_dir":    vix_dir,
                "macro":      macro["regime"].value,
            })
            print(f"flush={fst}  conviction={conviction}")
        except Exception as e:
            print(f"ERROR: {str(e)[:50]}")
            results.append({"ticker": ticker, "conviction": 0,
                            "notes": [str(e)], "flush_status": "ERROR"})

    return sorted(results, key=lambda r: r["conviction"], reverse=True)


def print_fear_brief(results: list[dict]):
    W = 70
    print()
    print(_c(Fore.RED, "═" * W))
    print(_c(Fore.RED, f"  CAVA FEAR + FLUSH SCANNER — {datetime.today().strftime('%Y-%m-%d')}"))
    print(_c(Fore.RED, "  Cava Barrida Methodology — Volume flush + sentiment extreme"))
    print(_c(Fore.RED, "═" * W))

    reversal  = [r for r in results if r["flush_status"] == "POST_FLUSH"]
    at_hvn    = [r for r in results if r["flush_status"] in ("AT_HVN", "FLUSH_ACTIVE")]
    below_hvn = [r for r in results if r["flush_status"] == "BELOW_HVN"]
    clean     = [r for r in results if r["flush_status"] in ("CLEAN", "NO_HVN", "ERROR")]

    def _row(r, color):
        spot    = f"${r['spot']:,.2f}"    if r.get("spot")   else "—"
        poc     = f"POC ${r['poc']:,.2f}" if r.get("poc")    else ""
        vstop   = f"Stop ${r['vp_stop']:,.2f}" if r.get("vp_stop") else ""
        tgts    = " → ".join([f"${t:,.0f}" for t in r.get("targets", [])[:3]])
        tgt_str = f"→ {tgts}" if tgts else ""
        conv    = "⭐" * min(r["conviction"], 5)
        print(f"  {_c(color, r['ticker']):8}  {spot:>9}  {poc:15}  {vstop:16}  {tgt_str}")
        for note in r["notes"]:
            print(f"           {_c(color, note)}")
        if conv:
            print(f"           Conviction: {conv}")

    if reversal:
        print(_c(Fore.GREEN, f"\n  ✅ REVERSAL SETUP — Barrida confirmed ({len(reversal)})"))
        print(_c(Fore.WHITE, "  Highest conviction — flush happened, price recovered HVN"))
        print(_c(Fore.WHITE, "  " + "─" * (W - 2)))
        for r in reversal:
            _row(r, Fore.GREEN)

    if at_hvn:
        print(_c(Fore.YELLOW, f"\n  ⚠ AT OR SWEEPING HVN ({len(at_hvn)})"))
        print(_c(Fore.WHITE, "  Monitor — flush may be forming now"))
        print(_c(Fore.WHITE, "  " + "─" * (W - 2)))
        for r in at_hvn:
            _row(r, Fore.YELLOW)

    if below_hvn:
        print(_c(Fore.WHITE, f"\n  ↓ BELOW HVN — flush ongoing, not yet confirmed ({len(below_hvn)})"))
        print(_c(Fore.WHITE, "  " + "─" * (W - 2)))
        for r in below_hvn:
            _row(r, Fore.WHITE)

    if clean:
        tickers_str = ", ".join(r["ticker"] for r in clean)
        print(_c(Fore.WHITE, f"\n  ✓ Clean (no setup): {tickers_str}"))

    # Market-level context
    if results:
        vix     = results[0].get("vix", "—")
        vix_dir = results[0].get("vix_dir", "—")
        vix_col = Fore.RED if float(vix) > 25 else (Fore.YELLOW if float(vix) > 20 else Fore.WHITE)
        print()
        print(_c(Fore.RED, "─" * W))
        print(_c(vix_col, f"  Market: VIX {vix} ({vix_dir}) | "
                           f"Best setup: {results[0]['ticker']} "
                           f"[conviction {results[0]['conviction']}]"))
    print(_c(Fore.RED, "═" * W))
    print()


def main():
    p = argparse.ArgumentParser(description="CAVA Fear + Flush Scanner")
    p.add_argument("tickers", nargs="*", help="Specific tickers to scan")
    p.add_argument("--all",   action="store_true",
                   help="Scan full portfolio including watchlist")
    args = p.parse_args()

    tickers = [t.upper() for t in args.tickers]

    if not tickers or args.all:
        with open(PORTFOLIO_F) as f:
            portfolio = json.load(f)
        tickers = [h["ticker"] for h in portfolio["holdings"]
                   if not h["ticker"].endswith("-USD")]  # skip crypto

    print(f"\nFear + Flush scan — {len(tickers)} tickers", flush=True)
    results = scan(tickers)
    print_fear_brief(results)


if __name__ == "__main__":
    main()
