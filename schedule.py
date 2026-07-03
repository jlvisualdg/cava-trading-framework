#!/usr/bin/env python3
"""
CAVA Schedule — Auto-trigger and schedule intelligence layer.
Based on José Luis Cava's framework teachings:
  "Situate sentiment WITH the trend. Follow liquidity."

Run:  python schedule.py           → check all conditions, fire triggered modules
      python schedule.py --report  → show what's due / triggered (no execution)
      python schedule.py --force   → force-run all scheduled modules regardless

Trigger logic:
  DAILY   → portfolio.py (main brief)
  THURSDAY→ AAII fetch, COT fetch (weekly sentiment data published)
  FRIDAY  → snapshot.py (weekly performance log, after 4pm)
  ON VIX SPIKE (>20)   → fear.py --all (immediate reversal scan)
  ON HOLDING DROP (>5%)→ fear.py TICKER (barrida watch)
  ON BTC DROP (>5%)    → fear.py BTC-USD
  ON CORRECTION (>8%)  → dhandho.py --buylist (value entry scan)
  SPACEX WINDOW        → XOVR monitor (June 12 – Aug 2026)
  GOOGL LIMIT WATCH    → reminder if approaching stop or expiry

Non-core modules (run on schedule, NOT daily):
  Module 4 extras: AAII (Thursday), TGA (daily), yield spread (daily)
  Dhandho buylist: monthly or on >8% market correction
  Fear scanner: on VIX spike or holding -5% intraday
  Elliott Wave: already in daily brief
  Volume Profile: already in daily brief (cached 24h)
"""
import argparse
import importlib.util
import io
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from colorama import Fore, Style, init as colorama_init
colorama_init(autoreset=True)

ROOT        = os.path.dirname(__file__)
PORTFOLIO_F = os.path.join(ROOT, "_config", "portfolio.json")
SCHEDULE_LOG= os.path.join(ROOT, "_config", "schedule_log.json")


def _c(color, text):
    return f"{color}{text}{Style.RESET_ALL}"


def load_portfolio() -> dict:
    with open(PORTFOLIO_F) as f:
        return json.load(f)


def load_log() -> dict:
    if os.path.exists(SCHEDULE_LOG):
        with open(SCHEDULE_LOG) as f:
            return json.load(f)
    return {"last_snapshot": None, "last_aaii": None, "last_dhandho_buylist": None}


def save_log(log: dict):
    log["updated"] = datetime.today().strftime("%Y-%m-%d %H:%M")
    with open(SCHEDULE_LOG, "w") as f:
        json.dump(log, f, indent=2)


def _run(cmd: list[str], label: str, dry_run: bool = False):
    print(_c(Fore.CYAN, f"\n  ▶ Running: {label}"))
    if dry_run:
        print(_c(Fore.WHITE, f"    (dry run) would execute: {' '.join(cmd)}"))
        return
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    result = subprocess.run(cmd, cwd=ROOT, env=env)
    if result.returncode != 0:
        print(_c(Fore.RED, f"  ✗ {label} failed (exit {result.returncode})"))
    else:
        print(_c(Fore.GREEN, f"  ✓ {label} complete"))


# ── Condition checks ──────────────────────────────────────────────────────────

def check_vix_spike() -> tuple[bool, float]:
    """Returns (is_spiking, vix_level)."""
    try:
        import yfinance as yf
        df    = yf.download("^VIX", period="2d", interval="1d",
                             progress=False, auto_adjust=True)
        close = df["Close"].squeeze()
        level = float(close.iloc[-1])
        prev  = float(close.iloc[-2])
        return level >= 20.0 and level > prev * 1.05, level
    except Exception:
        return False, 0.0


def check_market_correction() -> tuple[bool, float]:
    """Returns (in_correction, pct_from_high)."""
    try:
        import yfinance as yf
        df      = yf.download("SPY", period="1y", interval="1d",
                               progress=False, auto_adjust=True)
        close   = df["Close"].squeeze()
        current = float(close.iloc[-1])
        high_52w= float(close.rolling(252).max().iloc[-1])
        pct_off = round((current - high_52w) / high_52w * 100, 1)
        return pct_off <= -8.0, pct_off
    except Exception:
        return False, 0.0


def check_holding_drops() -> list[tuple[str, float]]:
    """Returns list of (ticker, drop_pct) for holdings down > 5% today."""
    portfolio = load_portfolio()
    dropped   = []
    try:
        import yfinance as yf
        for h in portfolio["holdings"]:
            if not h.get("shares") or h["ticker"].endswith("-USD"):
                continue
            ticker = h["ticker"]
            df     = yf.download(ticker, period="2d", interval="1d",
                                  progress=False, auto_adjust=True)
            if df.empty or len(df) < 2:
                continue
            close  = df["Close"].squeeze()
            pct    = (float(close.iloc[-1]) - float(close.iloc[-2])) / float(close.iloc[-2]) * 100
            if pct <= -5.0:
                dropped.append((ticker, round(pct, 1)))
    except Exception:
        pass
    return dropped


def check_btc_drop() -> tuple[bool, float]:
    """Returns (dropped_5pct, drop_pct)."""
    try:
        import yfinance as yf
        df    = yf.download("BTC-USD", period="2d", interval="1d",
                             progress=False, auto_adjust=True)
        close = df["Close"].squeeze()
        pct   = (float(close.iloc[-1]) - float(close.iloc[-2])) / float(close.iloc[-2]) * 100
        return pct <= -5.0, round(pct, 1)
    except Exception:
        return False, 0.0


def check_googl_limit() -> dict | None:
    """Alert if GOOGL is approaching stop or limit expiry."""
    portfolio = load_portfolio()
    for h in portfolio["holdings"]:
        if h["ticker"] == "GOOGL" and h.get("notes") and "SELL LIMIT" in h.get("notes", ""):
            try:
                import yfinance as yf
                price = float(yf.Ticker("GOOGL").fast_info["lastPrice"])
                stop  = 366.0  # hardcoded from position note
                exp   = "2026-08-30"
                days_left = (datetime.strptime(exp, "%Y-%m-%d") - datetime.today()).days
                near_stop = price <= stop * 1.02
                near_exp  = days_left <= 14
                return {
                    "price":     round(price, 2),
                    "stop":      stop,
                    "near_stop": near_stop,
                    "days_left": days_left,
                    "near_exp":  near_exp,
                }
            except Exception:
                return None
    return None


def check_spacex_window() -> str | None:
    """Returns active SpaceX event name if in the risk window."""
    try:
        seas_path = os.path.join(ROOT, "_config", "seasonality.json")
        with open(seas_path) as f:
            seas = json.load(f)
        today = datetime.today().strftime("%Y-%m-%d")
        for event in seas.get("events", []):
            if event["start"] <= today <= event["end"]:
                return event["name"]
    except Exception:
        pass
    return None


# ── Schedule definitions ──────────────────────────────────────────────────────

def get_schedule_status() -> list[dict]:
    """
    Returns a list of all scheduled/triggered modules with status and action.
    Each item: {name, cadence, status, due, action, cmd}
    """
    log      = load_log()
    today    = datetime.today()
    weekday  = today.weekday()  # 0=Mon, 3=Thu, 4=Fri
    time_h   = today.hour
    items    = []

    # ── Always-daily ────────────────────────────────────────────────────────
    items.append({
        "name":    "Daily portfolio brief",
        "cadence": "Every morning",
        "status":  "✅ run manually",
        "due":     True,
        "note":    "python portfolio.py --risk 2.0",
        "cmd":     None,  # user runs manually
        "auto":    False,
    })

    # ── Thursday: AAII sentiment (weekly) ───────────────────────────────────
    aaii_due = weekday == 3  # Thursday
    items.append({
        "name":    "AAII Sentiment fetch",
        "cadence": "Every Thursday",
        "status":  "📅 DUE TODAY" if aaii_due else f"next Thursday",
        "due":     aaii_due,
        "note":    "Auto-fetched inside portfolio.py — forces AAII cache refresh",
        "cmd":     [sys.executable, "portfolio.py", "--risk", "2.0", "--no-cache"]
                   if aaii_due else None,
        "auto":    True,
    })

    # ── Friday after 4pm: weekly snapshot ───────────────────────────────────
    snapshot_due = weekday == 4 and time_h >= 16
    items.append({
        "name":    "Weekly snapshot",
        "cadence": "Every Friday after 4pm",
        "status":  "📅 DUE NOW" if snapshot_due else "next Friday 4pm",
        "due":     snapshot_due,
        "note":    "python snapshot.py — weekly equity curve + CAVA state",
        "cmd":     [sys.executable, "snapshot.py"] if snapshot_due else None,
        "auto":    True,
    })

    # ── Daily: resolve signal outcomes (feedback loop, Sprint 7) ─────────────
    items.append({
        "name":    "Signal attribution refresh",
        "cadence": "Every day",
        "status":  "📅 DUE",
        "due":     True,
        "note":    "python signals_log.py --resolve — refresh hit-rate for selectivity gate",
        "cmd":     [sys.executable, "signals_log.py", "--resolve"],
        "auto":    True,
    })

    # ── VIX spike trigger ────────────────────────────────────────────────────
    vix_spike, vix_level = check_vix_spike()
    items.append({
        "name":    "Fear + Flush scan (VIX spike)",
        "cadence": "When VIX ≥ 20 and rising",
        "status":  f"🔴 TRIGGERED (VIX {vix_level:.1f})" if vix_spike else f"VIX {vix_level:.1f} — clear",
        "due":     vix_spike,
        "note":    "Runs fear.py across full portfolio — Cava barrida detection",
        "cmd":     [sys.executable, "fear.py", "--all"] if vix_spike else None,
        "auto":    True,
    })

    # ── Individual holding drop trigger ─────────────────────────────────────
    drops = check_holding_drops()
    if drops:
        tickers_str = " ".join([t for t, _ in drops])
        drop_desc   = ", ".join([f"{t} {p:.1f}%" for t, p in drops])
        items.append({
            "name":    "Fear scan — holding drop",
            "cadence": "When any holding drops > 5% intraday",
            "status":  f"🔴 TRIGGERED: {drop_desc}",
            "due":     True,
            "note":    f"Checking for barrida setup on falling holdings",
            "cmd":     [sys.executable, "fear.py"] + [t for t, _ in drops],
            "auto":    True,
        })
    else:
        items.append({
            "name":    "Fear scan — holding drop",
            "cadence": "When any holding drops > 5% intraday",
            "status":  "✓ No holdings down > 5%",
            "due":     False, "cmd": None, "auto": True,
        })

    # ── BTC drop trigger ─────────────────────────────────────────────────────
    btc_drop, btc_pct = check_btc_drop()
    items.append({
        "name":    "Fear scan — BTC drop",
        "cadence": "When BTC drops > 5% in a day",
        "status":  f"🔴 TRIGGERED (BTC {btc_pct:.1f}%)" if btc_drop else f"BTC {btc_pct:.1f}% — clear",
        "due":     btc_drop,
        "note":    "Check for barrida setup on Bitcoin",
        "cmd":     [sys.executable, "fear.py", "BTC-USD"] if btc_drop else None,
        "auto":    True,
    })

    # ── Market correction trigger ─────────────────────────────────────────────
    correction, corr_pct = check_market_correction()
    items.append({
        "name":    "Dhandho buylist scan",
        "cadence": "When SPY > 8% below 52-week high",
        "status":  f"🔴 TRIGGERED (SPY {corr_pct:.1f}% from high)" if correction
                   else f"SPY {corr_pct:.1f}% from high — no correction",
        "due":     correction,
        "note":    "Quality stocks approach Dhandho entry prices during corrections",
        "cmd":     [sys.executable, "-c",
                   "import subprocess; subprocess.run(['python','dhandho/dhandho.py','--buylist'],"
                   "cwd='H:/Vibes/Investing')"] if correction else None,
        "auto":    True,
    })

    # ── Monthly Dhandho review ────────────────────────────────────────────────
    last_dhandho = log.get("last_dhandho_buylist")
    dhandho_due  = (not last_dhandho or
                    (today - datetime.strptime(last_dhandho, "%Y-%m-%d")).days >= 30)
    items.append({
        "name":    "Dhandho buylist (monthly review)",
        "cadence": "Monthly or on correction trigger",
        "status":  "📅 DUE" if dhandho_due else f"last ran {last_dhandho}",
        "due":     dhandho_due,
        "note":    "Run from H:\\Vibes\\Investing: python dhandho/dhandho.py --buylist",
        "cmd":     None,  # user runs manually from dhandho dir
        "auto":    False,
    })

    # ── SpaceX event window ───────────────────────────────────────────────────
    spacex_event = check_spacex_window()
    if spacex_event:
        items.append({
            "name":    "SpaceX IPO Risk Monitor",
            "cadence": "Active during SpaceX event window",
            "status":  f"⚠ ACTIVE: {spacex_event}",
            "due":     True,
            "note":    "Check XOVR + semiconductor ETF positioning daily. Cava forecasts deep Aug correction.",
            "cmd":     [sys.executable, "cava.py", "--ticker", "XOVR",
                        "--account", "2078", "--risk", "2.0", "--no-cache"],
            "auto":    True,
        })

    # ── GOOGL position monitor ────────────────────────────────────────────────
    googl = check_googl_limit()
    if googl:
        if googl["near_stop"] or googl["near_exp"]:
            warn = []
            if googl["near_stop"]: warn.append(f"price ${googl['price']} near stop ${googl['stop']}")
            if googl["near_exp"]:  warn.append(f"limit expires in {googl['days_left']}d")
            items.append({
                "name":    "GOOGL sell limit alert",
                "cadence": "Daily until position closed",
                "status":  f"⚠ ALERT: {' | '.join(warn)}",
                "due":     True,
                "note":    "Review GOOGL position. Sell limit 0.19857sh @ $400 | Stop $366",
                "cmd":     [sys.executable, "cava.py", "--ticker", "GOOGL",
                            "--account", "2078", "--risk", "2.0", "--no-cache"],
                "auto":    False,
            })

    return items


# ── Display and execute ────────────────────────────────────────────────────────

def print_schedule(items: list[dict]):
    W = 70
    print()
    print(_c(Fore.CYAN, "═" * W))
    print(_c(Fore.CYAN, f"  CAVA SCHEDULE CHECK — {datetime.today().strftime('%Y-%m-%d %H:%M')}"))
    print(_c(Fore.CYAN, "═" * W))

    triggered = [i for i in items if i["due"]]
    clear     = [i for i in items if not i["due"]]

    if triggered:
        print(_c(Fore.RED, f"\n  TRIGGERED / DUE ({len(triggered)})"))
        print(_c(Fore.WHITE, "  " + "─" * (W - 2)))
        for item in triggered:
            auto = "AUTO" if item.get("auto") else "MANUAL"
            print(f"  {_c(Fore.RED, '▶'):4} {item['name']:<38} [{auto}]")
            print(_c(Fore.YELLOW, f"       {item['status']}"))
            if item.get("note"):
                print(_c(Fore.WHITE, f"       {item['note']}"))

    print(_c(Fore.WHITE, f"\n  SCHEDULED — NOT DUE"))
    print(_c(Fore.WHITE, "  " + "─" * (W - 2)))
    for item in clear:
        print(f"  {_c(Fore.WHITE, '○'):4} {item['name']:<38} {item['status']}")

    print()
    print(_c(Fore.CYAN, "═" * W))
    print()


def run_triggered(items: list[dict], dry_run: bool = False):
    auto_triggered = [i for i in items if i["due"] and i.get("auto") and i.get("cmd")]
    if not auto_triggered:
        print(_c(Fore.GREEN, "  No auto-triggered modules to run."))
        return

    log = load_log()
    for item in auto_triggered:
        _run(item["cmd"], item["name"], dry_run=dry_run)
        # Update log
        if "snapshot" in item["name"].lower():
            log["last_snapshot"] = datetime.today().strftime("%Y-%m-%d")
        if "dhandho" in item["name"].lower():
            log["last_dhandho_buylist"] = datetime.today().strftime("%Y-%m-%d")
        if "aaii" in item["name"].lower():
            log["last_aaii"] = datetime.today().strftime("%Y-%m-%d")

    if not dry_run:
        save_log(log)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="CAVA Schedule Checker + Auto-Trigger")
    p.add_argument("--report",  action="store_true",
                   help="Show schedule status without running anything")
    p.add_argument("--force",   action="store_true",
                   help="Force-run all auto modules regardless of conditions")
    args = p.parse_args()

    print(f"\nChecking conditions...", end=" ", flush=True)
    items = get_schedule_status()
    print("done")

    print_schedule(items)

    if args.report:
        return

    if args.force:
        for item in items:
            if item.get("auto") and item.get("cmd"):
                item["due"] = True

    run_triggered(items, dry_run=False)


if __name__ == "__main__":
    main()
