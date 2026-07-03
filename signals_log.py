#!/usr/bin/env python3
"""
CAVA Feedback Loop — Signal attribution engine.

Records every actionable signal (BUY/SELL) the system issues, then resolves
each one against subsequent price action to compute REAL hit-rates by signal
type. This is the loop that tells us whether the framework actually works.

Run:
  python signals_log.py --report     → resolve outcomes + print hit-rate table
  python signals_log.py --resolve     → resolve outcomes only (refresh cached hit-rate)
  python signals_log.py --list        → show open (pending) signals

Outcome logic (a signal is a prediction with entry/stop/target):
  BUY  → WIN if price reaches tp1 before stop, LOSS if stop hit first
  SELL → WIN if price reaches tp1 (downside) before stop, LOSS if stop hit first
  PENDING until one is touched. UNTRACKED if no stop/tp recorded.

The cached overall hit-rate (meta.hit_rate_overall) is read by the signal
compiler to enforce win-rate-adaptive selectivity — no network call needed there.
"""
import argparse
import io
import json
import os
import sys
from datetime import datetime, timedelta

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(__file__)
LOG_F = os.path.join(ROOT, "_config", "signals_log.json")

# Crypto / symbol mapping for price fetch
_YF_MAP = {"ADAUSD": "ADA-USD", "BTCUSD": "BTC-USD", "ETHUSD": "ETH-USD"}


def _yf_symbol(ticker: str) -> str:
    return _YF_MAP.get(ticker.upper(), ticker)


def _load() -> dict:
    if not os.path.exists(LOG_F):
        return {"signals": [], "meta": {}}
    with open(LOG_F) as f:
        return json.load(f)


def _save(data: dict):
    with open(LOG_F, "w") as f:
        json.dump(data, f, indent=2)


# ─── Recording ──────────────────────────────────────────────────────────────

def record(ticker: str, signal: str, spot: float, entry_high: float,
           stop: float, tp1: float, tags=None, date: str = None,
           context: dict = None):
    """Append/refresh a signal. One entry per (date, ticker) — re-running a brief
    the same day overwrites rather than duplicates.

    context (Sprint 11): optional dict with full compiler state at signal time:
      conflicts, vix, eurusd, dollar_sig, china_sig, global_liq,
      top_euphoria, top_tightening. Saved for post-outcome lesson extraction.
    """
    if signal not in ("BUY", "SELL"):
        return  # only actionable predictions are tracked
    date = date or datetime.today().strftime("%Y-%m-%d")
    sid  = f"{date}_{ticker.upper()}"

    rr = None
    if entry_high and stop and tp1:
        risk = abs(entry_high - stop)
        rew  = abs(tp1 - entry_high)
        rr   = round(rew / risk, 2) if risk > 0 else None

    data = _load()
    data["signals"] = [s for s in data["signals"] if s.get("id") != sid]
    data["signals"].append({
        "id":          sid,
        "date":        date,
        "ticker":      ticker.upper(),
        "signal":      signal,
        "tags":        tags or [],
        "spot":        round(spot, 2) if spot else None,
        "entry_high":  round(entry_high, 2) if entry_high else None,
        "stop":        round(stop, 2) if stop else None,
        "tp1":         round(tp1, 2) if tp1 else None,
        "rr":          rr,
        "context":     context or {},
        "outcome":     "PENDING",
        "resolved_date":  None,
        "resolved_price": None,
    })
    _save(data)


# ─── Resolution ───────────────────────────────────────────────────────────────

def _resolve_one(sig: dict) -> dict:
    """Walk daily bars from signal date forward; decide WIN/LOSS/PENDING."""
    import yfinance as yf
    if sig["outcome"] in ("WIN", "LOSS"):
        return sig
    if not (sig.get("stop") and sig.get("tp1")):
        sig["outcome"] = "UNTRACKED"
        return sig

    sig_date = datetime.strptime(sig["date"], "%Y-%m-%d")
    try:
        import _config.config as config
        min_days = config.SIGNAL_RESOLVE_MIN_DAYS
    except Exception:
        min_days = 1
    if (datetime.today() - sig_date).days < min_days:
        return sig  # too fresh

    try:
        df = yf.download(_yf_symbol(sig["ticker"]),
                         start=sig["date"], interval="1d",
                         progress=False, auto_adjust=True)
        if df.empty:
            return sig
        if hasattr(df.columns, "get_level_values"):
            df.columns = df.columns.get_level_values(0)
    except Exception:
        return sig

    tp1, stop, is_buy = sig["tp1"], sig["stop"], sig["signal"] == "BUY"
    for idx, row in df.iterrows():
        hi, lo = float(row["High"]), float(row["Low"])
        if is_buy:
            hit_tp   = hi >= tp1
            hit_stop = lo <= stop
        else:  # SELL: target is below, stop is above
            hit_tp   = lo <= tp1
            hit_stop = hi >= stop
        if hit_tp and hit_stop:
            # both in same bar — conservative: count as LOSS (stop assumed first)
            sig["outcome"] = "LOSS"
            sig["resolved_date"] = idx.strftime("%Y-%m-%d")
            sig["resolved_price"] = stop
            return sig
        if hit_tp:
            sig["outcome"] = "WIN"
            sig["resolved_date"] = idx.strftime("%Y-%m-%d")
            sig["resolved_price"] = tp1
            return sig
        if hit_stop:
            sig["outcome"] = "LOSS"
            sig["resolved_date"] = idx.strftime("%Y-%m-%d")
            sig["resolved_price"] = stop
            return sig
    return sig  # still pending


def resolve_all(verbose: bool = False) -> dict:
    data = _load()
    pending = [s for s in data["signals"] if s["outcome"] == "PENDING"]
    if verbose and pending:
        print(f"Resolving {len(pending)} pending signals", end="", flush=True)
    for s in data["signals"]:
        before = s["outcome"]
        _resolve_one(s)
        if verbose and before == "PENDING":
            mark = {"WIN": "W", "LOSS": "L"}.get(s["outcome"], ".")
            print(mark, end="", flush=True)
    if verbose and pending:
        print(" done")

    # Cache hit-rate so the compiler can read it without a network call
    decided = [s for s in data["signals"] if s["outcome"] in ("WIN", "LOSS")]
    wins    = sum(1 for s in decided if s["outcome"] == "WIN")
    hit_rate = round((wins / len(decided)) * 100, 1) if decided else None
    data["meta"] = {
        "hit_rate_overall": hit_rate,
        "decided":          len(decided),
        "wins":             wins,
        "losses":           len(decided) - wins,
        "pending":          sum(1 for s in data["signals"] if s["outcome"] == "PENDING"),
        "last_resolved":    datetime.today().strftime("%Y-%m-%d %H:%M"),
    }
    _save(data)
    return data


def current_hit_rate():
    """Cheap read of cached hit-rate for the compiler. Returns None if unknown."""
    try:
        return _load().get("meta", {}).get("hit_rate_overall")
    except Exception:
        return None


# ─── Reporting ────────────────────────────────────────────────────────────────

def _tag_breakdown(signals):
    """Hit-rate per tag among decided signals."""
    tags = {}
    for s in signals:
        if s["outcome"] not in ("WIN", "LOSS"):
            continue
        for t in s.get("tags", []) + [s["signal"]]:
            d = tags.setdefault(t, {"win": 0, "loss": 0})
            d["win" if s["outcome"] == "WIN" else "loss"] += 1
    return tags


def _conflict_breakdown(signals):
    """Which compiler conflicts most often appear in LOSS signals?
    Only meaningful once ≥20 signals have decided outcomes.
    Returns None if not enough data yet.
    """
    decided = [s for s in signals if s["outcome"] in ("WIN", "LOSS")]
    if len(decided) < 20:
        return None
    buckets = {}
    for s in decided:
        for c in s.get("context", {}).get("conflicts", []):
            key = c[:50].rstrip()
            d = buckets.setdefault(key, {"win": 0, "loss": 0, "total": 0})
            d["total"] += 1
            d["win" if s["outcome"] == "WIN" else "loss"] += 1
    # Only show conflicts that appear in ≥3 decided signals
    return {k: v for k, v in buckets.items() if v["total"] >= 3}


def report():
    data = resolve_all(verbose=True)
    sigs = data["signals"]
    meta = data["meta"]

    print()
    print("═" * 70)
    print("  CAVA SIGNAL ATTRIBUTION — does the framework actually work?")
    print("═" * 70)

    if not sigs:
        print("  No signals logged yet. Run portfolio.py / cava.py to start logging.")
        print("═" * 70)
        return

    hr = meta.get("hit_rate_overall")
    print(f"\n  OVERALL HIT-RATE: {hr if hr is not None else '—'}"
          f"{'%' if hr is not None else ''}  "
          f"({meta.get('wins',0)}W / {meta.get('losses',0)}L / "
          f"{meta.get('pending',0)} pending)")

    # Required R:R given current hit-rate (Cava's rule)
    try:
        import _config.config as config
        thr = config.WINRATE_SELECTIVITY_THRESHOLD
        if hr is not None:
            req = config.MIN_RR_LOW_WINRATE if hr < thr else config.MIN_RR_NORMAL
            mode = "STRICT" if hr < thr else "normal"
            print(f"  SELECTIVITY: {mode} — require ≥ 1:{req:g} reward:risk "
                  f"(hit-rate {'<' if hr < thr else '≥'} {thr:g}%)")
    except Exception:
        pass

    # Per-tag breakdown
    tags = _tag_breakdown(sigs)
    if tags:
        print("\n  BY SIGNAL TYPE / TAG:")
        print(f"  {'tag':22} {'win':>4} {'loss':>5} {'hit-rate':>9}")
        print("  " + "─" * 44)
        for t, d in sorted(tags.items(),
                           key=lambda kv: -(kv[1]["win"] + kv[1]["loss"])):
            n = d["win"] + d["loss"]
            rate = round((d["win"] / n) * 100) if n else 0
            print(f"  {t:22} {d['win']:>4} {d['loss']:>5} {rate:>8}%")

    # Conflict analysis — which warnings correlate with LOSS? (activates at 20 decided)
    conflict_data = _conflict_breakdown(sigs)
    decided_count = meta.get("decided", 0)
    if conflict_data:
        print("\n  CONFLICT ANALYSIS — when present, what's the win rate?")
        print(f"  {'conflict (first 50 chars)':50} {'w':>3} {'l':>3} {'hit%':>6}")
        print("  " + "─" * 66)
        for c, d in sorted(conflict_data.items(), key=lambda kv: kv[1]["total"], reverse=True):
            n = d["total"]
            rate = round((d["win"] / n) * 100)
            bar = rate
            print(f"  {c:50} {d['win']:>3} {d['loss']:>3} {rate:>5}%")
        print("  Signals with NO conflicts recorded: see tags breakdown above")
    elif decided_count > 0:
        print(f"\n  CONFLICT ANALYSIS: activates at 20 decided signals "
              f"({decided_count} so far — keep running daily to accumulate)")

    # Open positions
    pending = [s for s in sigs if s["outcome"] == "PENDING"]
    if pending:
        print(f"\n  OPEN SIGNALS ({len(pending)}):")
        for s in sorted(pending, key=lambda s: s["date"]):
            rr = f"1:{s['rr']:g}" if s.get("rr") else "—"
            print(f"  {s['date']}  {s['ticker']:6} {s['signal']:4}  "
                  f"entry ${s.get('entry_high') or 0:,.2f}  stop ${s.get('stop') or 0:,.2f}"
                  f"  tp ${s.get('tp1') or 0:,.2f}  R:R {rr}")
    print("═" * 70)


def list_open():
    data = _load()
    pending = [s for s in data["signals"] if s["outcome"] == "PENDING"]
    print(f"\n{len(pending)} open signal(s):")
    for s in sorted(pending, key=lambda s: s["date"]):
        print(f"  {s['date']}  {s['ticker']:6} {s['signal']:4}  "
              f"tags={','.join(s.get('tags', []))}")


def main():
    p = argparse.ArgumentParser(description="CAVA Signal Attribution")
    p.add_argument("--report",  action="store_true", help="resolve + print hit-rate table")
    p.add_argument("--resolve", action="store_true", help="resolve outcomes only")
    p.add_argument("--list",    action="store_true", help="list open signals")
    args = p.parse_args()

    if args.list:
        list_open()
    elif args.resolve:
        data = resolve_all(verbose=True)
        print(f"Hit-rate: {data['meta'].get('hit_rate_overall')}")
    else:
        report()


if __name__ == "__main__":
    main()
