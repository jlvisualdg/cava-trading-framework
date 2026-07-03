#!/usr/bin/env python3
"""
CAVA Snapshot — Weekly portfolio logger + dashboard generator.
Cadence: Friday at market close (aligns with weekly MACD close + options expiry).

Run:  python snapshot.py              → snapshot + rebuild dashboard
      python snapshot.py --html-only  → rebuild dashboard only
      python snapshot.py --force      → overwrite this week's snapshot

CSV files (performance/):
  holdings_history.csv  — per-holding weekly state (CAVA signal + P&L)
  portfolio_summary.csv — portfolio-level weekly summary + market regime

Dashboard:
  dashboard.html — self-contained, open in any browser
"""
import argparse
import csv
import io
import json
import os
import sys
from datetime import datetime

if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import importlib.util

ROOT = os.path.dirname(__file__)
PERF = os.path.join(ROOT, "performance")
os.makedirs(PERF, exist_ok=True)

HOLDINGS_CSV = os.path.join(PERF, "holdings_history.csv")
SUMMARY_CSV  = os.path.join(PERF, "portfolio_summary.csv")
DASHBOARD    = os.path.join(PERF, "dashboard.html")
PORTFOLIO_F  = os.path.join(ROOT, "_config", "portfolio.json")
TRADE_LOG_F  = os.path.join(ROOT, "_config", "trade_log.json")

# CAVA-aligned columns — captures full framework state per holding per week
HOLDINGS_HEADERS = [
    "snapshot_date", "week_key", "ticker",
    "shares", "cost_per_share", "cost_basis",
    "price", "value", "pnl_dollars", "pnl_pct",
    # CAVA signal state
    "signal", "adx", "regime",
    "macro_regime", "divergence",
    "gamma_regime", "call_wall", "put_wall",
    "ma_state", "vix_level",
]

# Market-level summary — correlate portfolio performance with CAVA macro state
SUMMARY_HEADERS = [
    "snapshot_date", "week_key",
    "total_value", "total_invested", "total_pnl", "total_pnl_pct",
    "cash", "num_holdings", "num_buy", "num_sell", "num_caution",
    "top_performer", "worst_performer",
    # Market regime at snapshot time
    "spy_macro", "spy_gamma", "vix_level",
    "win_rate_pct",
]


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _load(rel):
    path = os.path.join(ROOT, rel)
    spec = importlib.util.spec_from_file_location(rel, path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _week_key(date_str: str) -> str:
    """ISO week key: 2026-W22"""
    d = datetime.strptime(date_str, "%Y-%m-%d")
    iso = d.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def _read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_csv(path, headers, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=headers, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def _friday_reminder():
    day = datetime.today().weekday()  # 0=Mon … 4=Fri
    if day != 4:
        days_left = (4 - day) % 7
        print(f"  Note: Best run on Fridays after market close "
              f"({days_left} day{'s' if days_left != 1 else ''} away). "
              f"Running now anyway.")


# ─── Snapshot ─────────────────────────────────────────────────────────────────

def take_snapshot(force: bool = False) -> bool:
    today    = datetime.today().strftime("%Y-%m-%d")
    this_wk  = _week_key(today)

    _friday_reminder()
    print(f"\nLoading CAVA modules...", end=" ", flush=True)

    m1 = _load("stages/01_macro_semaphore/module.py")
    m2 = _load("stages/02_regime_classifier/module.py")
    m3 = _load("stages/03_gex_calculator/module.py")
    m4 = _load("stages/04_sentiment_pulse/module.py")
    m5 = _load("stages/05_signal_compiler/module.py")
    print("done")

    with open(PORTFOLIO_F) as f:
        portfolio = json.load(f)

    holdings = portfolio["holdings"]
    cash     = portfolio.get("cash", 0)

    # Market-level sentiment (shared, fetched once)
    sentiment = m4.run("SPY")
    vix_now   = sentiment.get("vix_level", "")

    # SPY macro state for summary
    print("Fetching SPY macro state...", end=" ", flush=True)
    try:
        spy_macro  = m1.run("SPY")
        spy_gex    = m3.run("SPY")
        spy_macro_val  = spy_macro["regime"].value
        spy_gamma_val  = spy_gex.get("gamma_regime", "")
    except Exception:
        spy_macro_val = spy_gamma_val = ""
    print("done")

    # Check if this week already has a snapshot
    existing_h = _read_csv(HOLDINGS_CSV)
    existing_s = _read_csv(SUMMARY_CSV)
    weeks_done = {r.get("week_key", _week_key(r["snapshot_date"]))
                  for r in existing_s}

    if this_wk in weeks_done and not force:
        print(f"Snapshot for {this_wk} already exists. Use --force to overwrite.")
        return False

    # Remove this week's rows (for --force)
    existing_h = [r for r in existing_h
                  if r.get("week_key", _week_key(r["snapshot_date"])) != this_wk]
    existing_s = [r for r in existing_s
                  if r.get("week_key", _week_key(r["snapshot_date"])) != this_wk]

    print(f"Scanning {len(holdings)} holdings [{this_wk}]", end="", flush=True)

    import yfinance as yf

    # Crypto / symbol mapping so non-equity holdings still get priced + counted
    YF_MAP = {"ADAUSD": "ADA-USD", "BTCUSD": "BTC-USD", "ETHUSD": "ETH-USD"}

    def _price(tk):
        sym = YF_MAP.get(tk.upper(), tk)
        try:
            return float(yf.Ticker(sym).fast_info["lastPrice"])
        except Exception:
            try:
                d = yf.download(sym, period="5d", interval="1d",
                                progress=False, auto_adjust=True)
                if hasattr(d.columns, "get_level_values"):
                    d.columns = d.columns.get_level_values(0)
                return float(d["Close"].dropna().iloc[-1])
            except Exception:
                return None

    new_h_rows   = []
    total_val    = total_inv = 0.0
    n_buy = n_sell = n_caution = 0
    skipped = []
    pnl_map = {}

    for h in holdings:
        ticker = h["ticker"]
        # Full CAVA scan is best-effort; price + P&L must NOT depend on it
        macro = regime = gex = result = None
        price = None
        try:
            macro  = m1.run(ticker)
            regime = m2.run(ticker)
            gex    = m3.run(ticker)
            result = m5.run(macro, regime, gex, sentiment,
                            risk_pct=1.0,
                            account_size=portfolio.get("account_total", 2500))
            price  = gex.get("spot")
        except Exception:
            pass

        if not price:
            price = _price(ticker)   # fallback covers crypto + scan failures

        if price is None:
            # Genuinely unpriceable — record but flag, and DON'T silently drop totals
            skipped.append(ticker)
            print("x", end="", flush=True)
            continue

        # P&L
        shares    = h.get("shares")
        cps       = h.get("cost_per_share") or h.get("cost_basis")
        cb        = round(shares * cps, 2)  if shares and cps  else None
        val       = round(shares * price, 2) if shares         else None
        pnl_d     = round(val - cb, 2)      if val and cb      else None
        pnl_p     = round((pnl_d / cb) * 100, 1) if pnl_d and cb else None

        if result is not None:
            sig = result["signal"].value if hasattr(result["signal"], "value") \
                  else str(result["signal"])
        else:
            sig = "N/A"   # priced but no signal (e.g. crypto / scan error)
        if sig == "BUY":    n_buy     += 1
        elif sig == "SELL": n_sell    += 1
        elif sig != "N/A":  n_caution += 1

        if val and cb:
            total_val += val
            total_inv += cb
            pnl_map[ticker] = pnl_p or 0

        div_info = macro.get("divergence", {}) if macro else {}
        dma_info = regime.get("displaced_ma", {}) if regime else {}

        new_h_rows.append({
            "snapshot_date": today,
            "week_key":      this_wk,
            "ticker":        ticker,
            "shares":        shares or "",
            "cost_per_share":cps or "",
            "cost_basis":    cb or "",
            "price":         round(price, 2),
            "value":         val or "",
            "pnl_dollars":   pnl_d or "",
            "pnl_pct":       pnl_p or "",
            "signal":        sig,
            "adx":           regime["adx"] if regime else "",
            "regime":        regime["regime"].value if regime else "",
            "macro_regime":  macro["regime"].value if macro else "",
            "divergence":    div_info.get("divergence", "NONE"),
            "gamma_regime":  gex.get("gamma_regime", "") if gex else "",
            "call_wall":     gex.get("call_wall", "") if gex else "",
            "put_wall":      gex.get("put_wall", "") if gex else "",
            "ma_state":      dma_info.get("ma_state", ""),
            "vix_level":     vix_now,
        })
        print(".", end="", flush=True)

    print(" done")
    if skipped:
        print(f"  ⚠ Unpriceable (excluded from totals): {', '.join(skipped)}")

    total_pnl     = round(total_val - total_inv, 2) if total_inv else 0
    total_pnl_pct = round((total_pnl / total_inv) * 100, 1) if total_inv else 0
    top   = max(pnl_map, key=pnl_map.get) if pnl_map else ""
    worst = min(pnl_map, key=pnl_map.get) if pnl_map else ""

    win_rate = ""
    try:
        with open(TRADE_LOG_F) as f:
            log = json.load(f)
        trades = log.get("trades", [])
        if trades:
            wins     = sum(1 for t in trades if t["result"] == "WIN")
            win_rate = round((wins / len(trades)) * 100, 1)
    except Exception:
        pass

    summary_row = {
        "snapshot_date": today,
        "week_key":      this_wk,
        "total_value":   round(total_val, 2),
        "total_invested":round(total_inv, 2),
        "total_pnl":     total_pnl,
        "total_pnl_pct": total_pnl_pct,
        "cash":          cash,
        "num_holdings":  len(new_h_rows),
        "num_buy":       n_buy,
        "num_sell":      n_sell,
        "num_caution":   n_caution,
        "top_performer": top,
        "worst_performer":worst,
        "spy_macro":     spy_macro_val,
        "spy_gamma":     spy_gamma_val,
        "vix_level":     vix_now,
        "win_rate_pct":  win_rate,
    }

    _write_csv(HOLDINGS_CSV, HOLDINGS_HEADERS, existing_h + new_h_rows)
    _write_csv(SUMMARY_CSV,  SUMMARY_HEADERS,  existing_s + [summary_row])

    print(f"\nSnapshot saved [{this_wk}]: {len(new_h_rows)} holdings | "
          f"${total_val:,.2f} | {total_pnl_pct:+.1f}% | "
          f"SPY: {spy_macro_val} / {spy_gamma_val} / VIX {vix_now}")
    return True


# ─── Dashboard ────────────────────────────────────────────────────────────────

def _signal_data():
    """Read signals_log.json → meta, hit-rate by tag, open signals."""
    path = os.path.join(ROOT, "_config", "signals_log.json")
    if not os.path.exists(path):
        return {"meta": {}, "tags": {}, "open": []}
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:
        return {"meta": {}, "tags": {}, "open": []}
    sigs = data.get("signals", [])
    tags = {}
    for s in sigs:
        if s.get("outcome") not in ("WIN", "LOSS"):
            continue
        for t in s.get("tags", []) + [s.get("signal", "")]:
            if not t:
                continue
            d = tags.setdefault(t, {"win": 0, "loss": 0})
            d["win" if s["outcome"] == "WIN" else "loss"] += 1
    open_sigs = [s for s in sigs if s.get("outcome") == "PENDING"]
    return {"meta": data.get("meta", {}), "tags": tags, "open": open_sigs}


def generate_dashboard():
    s_rows = _read_csv(SUMMARY_CSV)
    h_rows = _read_csv(HOLDINGS_CSV)

    if not s_rows:
        print("No snapshot data. Run: python snapshot.py")
        return

    # ── Equity curve ────────────────────────────────────────────────────────
    labels    = [r["snapshot_date"] for r in s_rows]
    values    = [float(r["total_value"])    or 0 for r in s_rows]
    invested  = [float(r["total_invested"]) or 0 for r in s_rows]

    ls        = s_rows[-1]
    total_val = float(ls.get("total_value") or 0)
    total_ret = float(ls.get("total_pnl_pct") or 0)
    total_pnl = float(ls.get("total_pnl") or 0)
    cash_now  = float(ls.get("cash") or 0)
    top_p     = ls.get("top_performer", "—")
    worst_p   = ls.get("worst_performer", "—")
    spy_m     = ls.get("spy_macro", "—")
    spy_g     = ls.get("spy_gamma", "—")
    vix_now   = ls.get("vix_level", "—")
    n_snaps   = len(s_rows)

    # ── Holdings P&L (latest week) ──────────────────────────────────────────
    h_tickers, h_pnl = [], []
    if h_rows:
        latest_date = max(r["snapshot_date"] for r in h_rows)
        latest = [r for r in h_rows
                  if r["snapshot_date"] == latest_date and r.get("pnl_pct")]
        latest.sort(key=lambda r: float(r["pnl_pct"]), reverse=True)
        h_tickers = [r["ticker"] for r in latest]
        h_pnl     = [float(r["pnl_pct"]) for r in latest]

    # ── Signal validation (the feedback loop) ───────────────────────────────
    sd       = _signal_data()
    meta     = sd["meta"]
    hit_rate = meta.get("hit_rate_overall")
    tag_labels, tag_rates = [], []
    for t, d in sorted(sd["tags"].items(), key=lambda kv: -(kv[1]["win"] + kv[1]["loss"])):
        n = d["win"] + d["loss"]
        tag_labels.append(f"{t} ({n})")
        tag_rates.append(round(d["win"] / n * 100) if n else 0)

    # Verdict on the system (drives whether to adjust)
    THR = 40
    if hit_rate is None:
        verdict = (f"Accumulating — {meta.get('pending', len(sd['open']))} signals pending. "
                   f"Resolve with: python signals_log.py --report")
        verdict_col = "#94a3b8"
    elif hit_rate >= 50:
        verdict = f"Hit-rate {hit_rate}% — system healthy. Selectivity normal (≥1:1.5)."
        verdict_col = "#22c55e"
    elif hit_rate >= THR:
        verdict = f"Hit-rate {hit_rate}% — acceptable. Watch for drift."
        verdict_col = "#eab308"
    else:
        verdict = f"Hit-rate {hit_rate}% — LOW. Gate STRICT: only ≥1:3 R:R setups pass."
        verdict_col = "#ef4444"

    # Open-signals table rows
    open_rows = ""
    for s in sorted(sd["open"], key=lambda x: x["date"]):
        sc  = "#22c55e" if s["signal"] == "BUY" else "#ef4444"
        rr  = f"1:{s['rr']:g}" if s.get("rr") else "—"
        tp  = f"${s['tp1']:,.2f}" if s.get("tp1") else "—"
        eh  = f"${s['entry_high']:,.2f}" if s.get("entry_high") else "—"
        stp = f"${s['stop']:,.2f}" if s.get("stop") else "—"
        tagstr = ", ".join(s.get("tags", []))
        open_rows += (f"<tr><td>{s['date']}</td><td><b>{s['ticker']}</b></td>"
                      f"<td style='color:{sc};font-weight:700'>{s['signal']}</td>"
                      f"<td>{eh}</td><td>{stp}</td><td>{tp}</td><td>{rr}</td>"
                      f"<td style='color:#94a3b8'>{tagstr}</td></tr>")
    if not open_rows:
        open_rows = "<tr><td colspan='8' style='color:#94a3b8'>No open signals.</td></tr>"

    _render_simple(labels, values, invested, total_val, total_ret, total_pnl,
                   cash_now, top_p, worst_p, spy_m, spy_g, vix_now, n_snaps,
                   h_tickers, h_pnl, hit_rate, meta, tag_labels, tag_rates,
                   verdict, verdict_col, open_rows, len(sd["open"]))


def _render_simple(labels, values, invested, total_val, total_ret, total_pnl,
                   cash_now, top_p, worst_p, spy_m, spy_g, vix_now, n_snaps,
                   h_tickers, h_pnl, hit_rate, meta, tag_labels, tag_rates,
                   verdict, verdict_col, open_rows, n_open):
    import json as _j
    macro_col = ("#22c55e" if spy_m == "BULL" else
                 "#ef4444" if spy_m == "BEAR" else "#eab308")
    ret_col = "#22c55e" if total_ret >= 0 else "#ef4444"
    pnl_col = "#22c55e" if total_pnl >= 0 else "#ef4444"
    hr_disp = f"{hit_rate}%" if hit_rate is not None else "—"
    wins    = meta.get("wins", 0)
    losses  = meta.get("losses", 0)
    has_tags = "true" if tag_labels else "false"
    tag_cols = _j.dumps(["#22c55e" if r >= 50 else "#ef4444" for r in tag_rates])
    h_cols   = _j.dumps(["#22c55e" if p >= 0 else "#ef4444" for p in h_pnl])

    T = """<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>CAVA Weekly Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#0f172a;color:#e2e8f0;font-family:'Segoe UI',system-ui,sans-serif;font-size:14px;padding:24px}
h1{color:#06b6d4;font-size:22px;margin-bottom:2px}
h2{color:#e2e8f0;font-size:15px;margin:22px 0 10px;border-left:3px solid #06b6d4;padding-left:10px}
.sub{color:#94a3b8;font-size:12px;margin-bottom:18px}
.badge{display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;font-weight:700;margin-left:8px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px;margin-bottom:8px}
.card{background:#1e293b;border-radius:10px;padding:14px}
.label{color:#94a3b8;font-size:11px;text-transform:uppercase;letter-spacing:.05em;margin-bottom:6px}
.val{font-size:20px;font-weight:700}
.verdict{background:#1e293b;border-radius:10px;padding:14px;margin:10px 0 4px;font-size:14px;font-weight:600;border-left:4px solid __VCOL__}
.box{background:#1e293b;border-radius:10px;padding:18px;margin-bottom:14px}
canvas{max-height:240px}
table{width:100%;border-collapse:collapse;font-size:13px}
th{color:#94a3b8;text-align:left;font-weight:600;font-size:11px;text-transform:uppercase;padding:6px 8px;border-bottom:1px solid #334155}
td{padding:6px 8px;border-bottom:1px solid #1e293b}
.foot{color:#94a3b8;font-size:11px;margin-top:20px;text-align:center}
@media(max-width:700px){.two{grid-template-columns:1fr!important}}
</style></head><body>
<h1>CAVA Weekly Dashboard
<span class="badge" style="background:__MCOL__22;color:__MCOL__">SPY __SPYM__ · __SPYG__ · VIX __VIX__</span></h1>
<div class="sub">Updated __UPDATED__ · __NSNAPS__ weekly snapshot(s) · validate decisions & adjust the system</div>

<div class="grid">
<div class="card"><div class="label">Portfolio Value</div><div class="val" style="color:#06b6d4">$__VAL__</div></div>
<div class="card"><div class="label">Total Return</div><div class="val" style="color:__RCOL__">__RET__%</div></div>
<div class="card"><div class="label">Unrealized P&L</div><div class="val" style="color:__PCOL__">$__PNL__</div></div>
<div class="card"><div class="label">Cash</div><div class="val" style="color:#06b6d4">$__CASH__</div></div>
<div class="card"><div class="label">Signal Hit-Rate</div><div class="val" style="color:#eab308">__HR__</div></div>
<div class="card"><div class="label">Open Signals</div><div class="val" style="color:#06b6d4">__NOPEN__</div></div>
<div class="card"><div class="label">Best Holding</div><div class="val" style="color:#22c55e">__TOP__</div></div>
<div class="card"><div class="label">Worst Holding</div><div class="val" style="color:#ef4444">__WORST__</div></div>
</div>

<div class="verdict" style="color:__VCOL__">SYSTEM: __VERDICT__</div>

<h2>Weekly Performance</h2>
<div class="box"><canvas id="equity"></canvas></div>

<div class="grid two" style="grid-template-columns:1fr 1fr;gap:14px">
<div><h2>Is the System Working? (hit-rate by signal type)</h2>
<div class="box" id="sigbox"><canvas id="sigchart"></canvas></div></div>
<div><h2>Holdings P&amp;L %</h2>
<div class="box"><canvas id="holdings"></canvas></div></div>
</div>

<h2>Open Signals — decisions in flight (__NOPEN__)</h2>
<div class="box"><table>
<tr><th>Date</th><th>Ticker</th><th>Signal</th><th>Entry</th><th>Stop</th><th>Target</th><th>R:R</th><th>Tags</th></tr>
__OPENROWS__
</table></div>

<div class="foot">CAVA · José Luis Cava Framework · win = target hit before stop · resolve weekly with signals_log.py --report</div>

<script>
Chart.defaults.color='#94a3b8';Chart.defaults.borderColor='rgba(148,163,184,0.1)';
const GRID='rgba(148,163,184,0.1)';
const bO={responsive:true,maintainAspectRatio:true,plugins:{legend:{labels:{color:'#94a3b8',boxWidth:12}}},
scales:{x:{ticks:{color:'#94a3b8'},grid:{color:GRID}},y:{ticks:{color:'#94a3b8'},grid:{color:GRID}}}};

new Chart(document.getElementById('equity'),{type:'line',data:{labels:__LABELS__,datasets:[
{label:'Value',data:__VALUES__,borderColor:'#06b6d4',backgroundColor:'rgba(6,182,212,0.08)',tension:0.3,fill:true,pointRadius:4},
{label:'Invested',data:__INVESTED__,borderColor:'#eab308',backgroundColor:'transparent',tension:0.3,borderDash:[5,4],pointRadius:2}
]},options:bO});

if(__HASTAGS__){
new Chart(document.getElementById('sigchart'),{type:'bar',data:{labels:__TAGLABELS__,
datasets:[{label:'Win-rate %',data:__TAGRATES__,backgroundColor:__TAGCOLS__}]},
options:{...bO,indexAxis:'y',plugins:{legend:{display:false},tooltip:{callbacks:{label:c=>c.parsed.x+'% win'}}},
scales:{x:{min:0,max:100,ticks:{color:'#94a3b8'},grid:{color:GRID}},y:{ticks:{color:'#94a3b8'},grid:{color:GRID}}}}});
}else{
document.getElementById('sigbox').innerHTML='<div style="color:#94a3b8;padding:30px;text-align:center">No resolved signals yet — outcomes appear here once trades hit target or stop.<br>Run <b>python signals_log.py --report</b> after a few days.</div>';
}

new Chart(document.getElementById('holdings'),{type:'bar',data:{labels:__HTICKERS__,
datasets:[{label:'P&L %',data:__HPNL__,backgroundColor:__HCOLS__}]},
options:{...bO,indexAxis:'y',plugins:{legend:{display:false}}}});
</script></body></html>"""

    repl = {
        "__VCOL__": verdict_col, "__MCOL__": macro_col,
        "__SPYM__": str(spy_m), "__SPYG__": str(spy_g), "__VIX__": str(vix_now),
        "__UPDATED__": datetime.today().strftime('%Y-%m-%d %H:%M'),
        "__NSNAPS__": str(n_snaps),
        "__VAL__": f"{total_val:,.0f}", "__RCOL__": ret_col, "__RET__": f"{total_ret:+.1f}",
        "__PCOL__": pnl_col, "__PNL__": f"{total_pnl:,.0f}", "__CASH__": f"{cash_now:,.0f}",
        "__HR__": hr_disp, "__NOPEN__": str(n_open),
        "__TOP__": str(top_p), "__WORST__": str(worst_p),
        "__VERDICT__": verdict, "__OPENROWS__": open_rows,
        "__LABELS__": _j.dumps(labels), "__VALUES__": _j.dumps(values),
        "__INVESTED__": _j.dumps(invested),
        "__HASTAGS__": has_tags, "__TAGLABELS__": _j.dumps(tag_labels),
        "__TAGRATES__": _j.dumps(tag_rates), "__TAGCOLS__": tag_cols,
        "__HTICKERS__": _j.dumps(h_tickers), "__HPNL__": _j.dumps(h_pnl), "__HCOLS__": h_cols,
    }
    html = T
    for k, v in repl.items():
        html = html.replace(k, v)

    with open(DASHBOARD, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Dashboard saved → {DASHBOARD}")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    p = argparse.ArgumentParser(description="CAVA Weekly Snapshot + Dashboard")
    p.add_argument("--html-only", action="store_true",
                   help="Rebuild dashboard from existing CSVs only")
    p.add_argument("--force",     action="store_true",
                   help="Overwrite this week's snapshot")
    args = p.parse_args()

    if args.html_only:
        generate_dashboard()
        return

    took = take_snapshot(force=args.force)
    generate_dashboard()
    if took:
        print(f"\nOpen: {DASHBOARD}")


if __name__ == "__main__":
    main()
