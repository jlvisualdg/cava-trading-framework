#!/usr/bin/env python3
"""
CAVA — Daily Trading Brief (slim runner)
Context:  CONTEXT.md (Layer 1)
Stages:   stages/01–05/CONTEXT.md (Layer 2)
Config:   _config/config.py · _config/risk_rules.md (Layer 3)
Run:      python cava.py [--ticker SPY] [--risk 1.0] [--account 10000] [--no-cache]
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

TRADE_LOG = os.path.join(os.path.dirname(__file__), "_config", "trade_log.json")


def load_trade_log() -> dict:
    with open(TRADE_LOG) as f:
        return json.load(f)


def save_trade_log(log: dict):
    with open(TRADE_LOG, "w") as f:
        json.dump(log, f, indent=2)


def log_trade(result: str, ticker: str = ""):
    """Record WIN or LOSS, update consecutive loss count and drawdown mode."""
    log = load_trade_log()
    log["trades"].append({"date": datetime.today().strftime("%Y-%m-%d"),
                          "ticker": ticker.upper(), "result": result.upper()})
    # Recount consecutive losses from the end
    consec = 0
    for t in reversed(log["trades"]):
        if t["result"] == "LOSS":
            consec += 1
        else:
            break
    log["consecutive_losses"] = consec
    log["drawdown_mode"] = consec >= 3
    save_trade_log(log)
    mode = "⚠ DRAWDOWN MODE ON — size halved" if log["drawdown_mode"] else "normal"
    print(f"Logged {result.upper()} for {ticker or 'trade'}. "
          f"Consecutive losses: {consec} | Mode: {mode}")


def get_risk_multiplier() -> tuple[float, bool]:
    """Returns (multiplier, drawdown_mode). Halves risk if 3+ consecutive losses."""
    try:
        log = load_trade_log()
        if log.get("drawdown_mode"):
            return 0.5, True
    except Exception:
        pass
    return 1.0, False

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
_m6 = _load("stages/06_breakout_validator/module.py")
_m7 = _load("stages/07_elliott_wave/module.py")
_m9 = _load("stages/09_volume_profile/module.py")
_m10 = _load("stages/10_relative_strength/module.py")
_m11 = _load("stages/11_smart_levels/module.py")

macro_run      = _m1.run;  MacroRegime = _m1.MacroRegime
regime_run     = _m2.run;  TrendRegime = _m2.TrendRegime
gex_run        = _m3.run
sentiment_run  = _m4.run
signal_run     = _m5.run;  Signal      = _m5.Signal
breakout_run   = _m6.run
ew_run         = _m7.run
vp_run         = _m9.run
rs_trend       = _m10.ratio_trend
smart_run      = _m11.run

colorama_init(autoreset=True)


def _c(color, text):
    return f"{color}{text}{Style.RESET_ALL}"


def print_brief(ticker, macro, regime, gex, sentiment, result):
    W = 57
    print()
    print(_c(Fore.CYAN, f"{'═'*19} CAVA DAILY BRIEF {'═'*19}"))
    print(_c(Fore.WHITE, f"Date: {datetime.today().strftime('%Y-%m-%d')} | Ticker: {ticker}"))
    print(_c(Fore.CYAN, "═" * W))

    # Macro + divergence
    mc  = Fore.GREEN if macro["regime"] == MacroRegime.BULL else (
          Fore.RED if macro["regime"] == MacroRegime.BEAR else Fore.YELLOW)
    div = macro.get("divergence", {}).get("divergence", "NONE")
    div_str = ""
    if div == "DOUBLE_BEARISH":
        div_str = _c(Fore.RED, "  ⚠ DOUBLE BEARISH DIV")
    elif div == "BEARISH":
        div_str = _c(Fore.YELLOW, "  ⚠ bearish div")
    elif div == "BULLISH":
        div_str = _c(Fore.GREEN, "  ✦ bullish div")
    print(_c(mc, f"[MACRO]    Weekly MACD: {macro['regime'].value} "
                 f"({'✓' if macro['regime'] == MacroRegime.BULL else '✗'})"
                 f"  (hist {macro['hist_direction']}: {macro['histogram']:+.4f})") + div_str)

    # Regime + displaced MA state
    rc  = Fore.GREEN if regime["regime"] == TrendRegime.TRENDING else (
          Fore.YELLOW if regime["regime"] == TrendRegime.RANGING else Fore.WHITE)
    dma = regime.get("displaced_ma", {})
    ma_str = ""
    if dma:
        state_icons = {"PULLBACK_ZONE":    "🎯 pullback zone",
                       "WAIT_FOR_PULLBACK": "⏳ wait — extended",
                       "ABOVE_MAS":         "↑ above MAs",
                       "BELOW_MAS":         "↓ below MAs"}
        ma_str = f"  [{state_icons.get(dma.get('ma_state',''), dma.get('ma_state',''))}]"
    print(_c(rc, f"[REGIME]   ADX: {regime['adx']} → {regime['regime'].value} "
                 f"| DI+ {regime['di_plus']} / DI- {regime['di_minus']} "
                 f"{'▲' if regime['bias'] == 'bullish' else '▼'}") + ma_str)

    # Elliott Wave
    ew = result.get("elliott_wave", {})
    if ew and ew.get("wave_position", "UNCLEAR") != "UNCLEAR":
        throw = ew.get("throw_over", False)
        conf  = ew.get("confidence", "LOW")
        wpos  = ew.get("wave_position", "")
        ew_col = Fore.RED if throw else (
                 Fore.YELLOW if wpos in ("W5_PEAK",) else
                 Fore.GREEN  if wpos in ("W5_START", "W3") else Fore.WHITE)
        throw_str = "  🚨 THROW-OVER" if throw else ""
        print(_c(ew_col, f"[EW]       {wpos} [{conf}] — {ew.get('note','')}") + throw_str)

    # GEX
    if gex.get("error"):
        print(_c(Fore.YELLOW, f"[GEX]      {gex['error']}"))
    else:
        gc = Fore.GREEN if gex["gamma_regime"] == "GAMMA_POS" else Fore.RED
        print(_c(gc, f"[GEX]      Zero Gamma: {gex['zero_gamma']:,.0f} | "
                     f"Spot: {gex['spot']:,.2f} → {gex['gamma_regime']} "
                     f"{'✓' if gex['gamma_regime'] == 'GAMMA_POS' else '✗'}"))
        print(_c(gc, f"           Call Wall: {gex['call_wall']:,.0f} | "
                     f"Put Wall: {gex['put_wall']:,.0f} | "
                     f"Net GEX: {gex['total_gex_bn']:+.2f}B"))
        if gex.get("note"):
            print(_c(Fore.WHITE, f"           ℹ {gex['note']}"))

    # Volume Profile
    vp = result.get("volume_profile", {})
    if vp and not vp.get("error"):
        poc     = vp.get("poc")
        tgts    = vp.get("targets", [])
        vstop   = vp.get("structural_stop")
        flush   = vp.get("flush", {})
        fstatus = flush.get("status", "")
        flush_icons = {
            "POST_FLUSH":   _c(Fore.GREEN,  f"✅ POST-FLUSH (swept {flush.get('hvn')} {flush.get('days_ago')}d ago)"),
            "FLUSH_ACTIVE": _c(Fore.RED,    f"🔴 FLUSH ACTIVE — below HVN {flush.get('hvn')}"),
            "AT_HVN":       _c(Fore.YELLOW, f"⚠ AT HVN {flush.get('hvn')} — sweep possible"),
            "BELOW_HVN":    _c(Fore.RED,    f"↓ below HVN {flush.get('hvn')}"),
            "CLEAN":        _c(Fore.WHITE,  "clean"),
        }
        tgt_str = " → ".join([f"${t:,.0f}" for t in tgts]) if tgts else "—"
        vstop_str = f"${vstop:,.2f}" if vstop else "—"
        flush_str = flush_icons.get(fstatus, "")
        print(_c(Fore.WHITE, f"[VOL PROF] POC: ${poc:,.2f} | Stop: {vstop_str} | "
                              f"Targets: {tgt_str}"))
        if flush_str:
            print(f"           {flush_str}")

    # Sentiment
    vc  = Fore.RED if sentiment["vix_flag"] == "FEAR" else (
          Fore.YELLOW if sentiment["vix_flag"] == "GREED" else Fore.WHITE)
    pc  = f"{sentiment['pc_ratio']}" if sentiment["pc_ratio"] else "N/A"
    cot = sentiment.get("cot", {})
    cot_str = ""
    if cot.get("cot_signal") not in (None, "N/A", "UNAVAILABLE", "PARSE_ERROR"):
        cot_col = Fore.GREEN if cot["cot_signal"] == "CONTRARIAN_BULL" else (
                  Fore.RED   if cot["cot_signal"] == "CONTRARIAN_BEAR"  else Fore.WHITE)
        cot_str = f"  |  COT: {_c(cot_col, cot['cot_signal'])}"
    print(_c(vc, f"[SENTIMENT] VIX: {sentiment['vix_level']} ({sentiment['vix_direction']}) "
                 f"[{sentiment['vix_flag']}] | P/C: {pc} [{sentiment['pc_signal']}]") + cot_str)

    # AAII (Sprint 6)
    aaii = sentiment.get("aaii", {})
    if aaii.get("bull_pct") is not None:
        paradox   = aaii.get("paradox", False)
        a_col     = Fore.GREEN if paradox else Fore.WHITE
        trend_str = f"bears {aaii['bear_trend']}"
        paradox_str = _c(Fore.GREEN, "  ⭐ SENTIMENT PARADOX") if paradox else ""
        print(_c(a_col, f"[AAII]      Bull: {aaii['bull_pct']}%  Bear: {aaii['bear_pct']}%"
                        f"  ({trend_str}  4w avg: {aaii.get('bear_4w_avg','—')}%)") + paradox_str)

    # TGA + Yield Spread (Sprint 6)
    tga    = sentiment.get("tga", {})
    spread = sentiment.get("yield_spread", {})
    macro_str = []
    if tga.get("balance_bn") is not None:
        tga_col = Fore.GREEN if tga["signal"] == "BULLISH" else Fore.WHITE
        macro_str.append(_c(tga_col,
            f"TGA: ${tga['balance_bn']:.0f}B ({tga['weekly_change_bn']:+.0f}B wk) [{tga['signal']}]"))
    if spread.get("spread") is not None:
        sp_col = Fore.GREEN if spread["signal"] == "CUTS_PRICED" else (
                 Fore.RED   if spread["signal"] == "HIKES_PRICED" else Fore.WHITE)
        cuts   = f"  ~{spread['cuts_priced']:.0f} cuts priced" if spread.get("cuts_priced", 0) > 0 else ""
        macro_str.append(_c(sp_col,
            f"2Y-FF: {spread['spread']:+.2f}% [{spread['signal']}]{cuts}"))
    # Fed balance + global liquidity state (Sprint 8)
    fed     = sentiment.get("fed_balance", {})
    glob_liq= sentiment.get("global_liquidity", {})
    if fed.get("balance_tn") is not None:
        fed_col = Fore.GREEN if fed["signal"] == "EXPANDING" else Fore.RED
        macro_str.append(_c(fed_col,
            f"Fed: ${fed['balance_tn']:.2f}T ({fed['weekly_change_bn']:+.0f}B wk) [{fed['signal']}]"))
    if macro_str:
        print(f"[LIQUIDITY] " + "  |  ".join(macro_str))
    if glob_liq.get("state"):
        gl_col = (Fore.GREEN if glob_liq["state"] == "EXPANDING" else
                  Fore.RED   if glob_liq["state"] == "CONTRACTING" else Fore.WHITE)
        drivers = f"  ({', '.join(glob_liq['drivers'])})" if glob_liq.get("drivers") else ""
        print(_c(gl_col, f"[GLOBAL LIQ] {glob_liq['state']} (score {glob_liq['score']:+d}){drivers}"))

    # Currency: dollar + yuan (Sprint 8)
    cur = sentiment.get("currency", {})
    if cur.get("eurusd") is not None:
        d_col = Fore.RED if cur["dollar_signal"] == "DOLLAR_STRONG" else Fore.GREEN
        c_col = Fore.RED if cur["china_signal"] == "CHINA_TIGHTENING" else Fore.WHITE
        print(_c(d_col, f"[CURRENCY]  EUR/USD {cur['eurusd']:.4f} "
                        f"(trig {cur['eurusd_trigger']}) [{cur['dollar_signal']}]") +
              _c(c_col, f"  |  Yuan/USD {cur.get('cny_usd','—')} "
                        f"({cur.get('cny_3mo_chg_pct',0):+.1f}% 3mo) [{cur['china_signal']}]"))

    # 3-conditions top check (Sprint 8)
    top_chk = sentiment.get("top_check", {})
    if top_chk:
        e = "✓" if top_chk.get("euphoria") else "✗"
        t = "✓" if top_chk.get("tightening") else "✗"
        tc_col = Fore.RED if top_chk.get("macro_ready") else Fore.WHITE
        warn = "  🚨 TOP SETUP — confirm barrida" if top_chk.get("macro_ready") else ""
        print(_c(tc_col, f"[TOP CHECK] euphoria {e} · tightening {t} · trap=per-ticker "
                         f"({top_chk.get('macro_count',0)}/2 macro){warn}"))

    # Barrida v2 — named sweep levels (Sprint 10)
    sl = result.get("named_levels", {})
    if sl and not sl.get("error") and sl.get("nearest_level"):
        st = sl["status"]
        sl_col = (Fore.GREEN  if st == "POST_SWEEP" else
                  Fore.YELLOW if st == "APPROACHING_SWEEP" else Fore.WHITE)
        icon = {"POST_SWEEP": "✅ swept + recovered",
                "APPROACHING_SWEEP": "⚠ approaching sweep",
                "CLEAN": "clean"}.get(st, st)
        kind = (sl.get("nearest_kind") or "").replace("_", " ")
        origin = f"  | upleg origin ${sl['upleg_origin']:,.2f}" if sl.get("upleg_origin") else ""
        print(_c(sl_col, f"[SWEEP]     {icon} — nearest {kind} ${sl['nearest_level']:,.2f} "
                         f"({sl['dist_pct']:+.1f}%){origin}"))

    # Smart money — unusual options (Sprint 10)
    sm = result.get("smart_money", {})
    if sm.get("available"):
        b_col = (Fore.GREEN if sm["bias"] == "CALL_HEAVY" else
                 Fore.RED   if sm["bias"] == "PUT_HEAVY"  else Fore.WHITE)
        tops = sm.get("top_strikes", [])
        top_str = ""
        if tops:
            t = tops[0]
            top_str = f"  | big {t['side']} ${t['strike']:,.0f} OI {t['oi']:,}"
        print(_c(b_col, f"[SMART $]   skew {sm.get('skew','—')} [{sm['bias']}]{top_str}"))

    # Relative strength vs benchmark (Sprint 9)
    rs = result.get("rel_strength", {})
    if rs and not rs.get("error") and rs.get("den"):
        rcol = Fore.GREEN if rs["trend"] == "RISING" else Fore.RED
        lead = "outperforming" if rs["leader"] == rs["num"] else "lagging"
        print(_c(rcol, f"[REL STR]   vs {rs['den']}: {rs['trend']} → {lead}  "
                       f"(1m {rs.get('chg_1m_pct','—')}% · 3m {rs.get('chg_3m_pct','—')}%)"))

    # Polymarket (Sprint 6)
    poly = sentiment.get("polymarket", {})
    if poly.get("markets"):
        top = poly["markets"][0]
        print(_c(Fore.WHITE,
            f"[POLYMARKET] {top['question'][:55]}  → {top['yes_pct']}%"))

    # Seasonality + Event Risk (Sprint 6)
    import json as _json
    try:
        seas_path = os.path.join(os.path.dirname(__file__), "_config", "seasonality.json")
        seas      = _json.load(open(seas_path))
        month     = str(datetime.today().month)
        bias      = seas["monthly_bias"].get(month, 0.0)
        today_str = datetime.today().strftime("%Y-%m-%d")
        active_event = next(
            (e for e in seas.get("events", []) if e["start"] <= today_str <= e["end"]), None)
        if active_event:
            bias      = active_event.get("bias", bias)
            ev_col    = Fore.RED if bias <= -0.3 else Fore.GREEN
            print(_c(ev_col,
                f"[EVENT]     {active_event['name']} | bias: {bias:+.1f} | "
                f"{active_event.get('note','')[:55]}"))
        else:
            threshold  = seas.get("bias_threshold", 0.2)
            seas_col   = Fore.GREEN if bias >= threshold else (
                         Fore.RED   if bias <= -threshold else Fore.WHITE)
            bias_label = "tailwind" if bias >= threshold else ("headwind" if bias <= -threshold else "neutral")
            print(_c(seas_col, f"[SEASONAL]  Month bias: {bias:+.1f} → {bias_label.upper()}"))
    except Exception:
        pass

    print(_c(Fore.CYAN, "═" * W))

    # Signal
    sig  = result["signal"]
    sc   = Fore.GREEN if sig == Signal.BUY else (Fore.RED if sig == Signal.SELL else Fore.YELLOW)
    icon = "✅" if sig == Signal.BUY else ("🔴" if sig == Signal.SELL else "⏸")
    cava_confirmed = result.get("cava_confirmed", False)
    confirmed_str  = _c(Fore.GREEN, "  ⭐⭐ CAVA CONFIRMED — trend up, crowd wrong") if cava_confirmed else ""
    print(_c(sc, f"SIGNAL: {icon} {sig.value}") + confirmed_str)
    if result["entry_low"]:
        print(_c(sc, f"ENTRY:  {result['entry_low']:,.2f} – {result['entry_high']:,.2f}"))
    if result["stop"]:
        print(_c(Fore.RED, f"STOP:   {result['stop']:,.2f}"))
    if result["lots"]:
        rpl = result["entry_high"] - result["stop"]
        print(_c(Fore.WHITE, f"SIZE:   ${result['risk_dollars']:,.0f} risk / "
                              f"~${rpl:.2f} per lot = {result['lots']} lots"))
    if result.get("take_profit_1"):
        print(_c(Fore.GREEN, f"TP1:    {result['take_profit_1']:,.2f}  "
                              f"(50% — Call Wall)"))
    if result.get("take_profit_2"):
        print(_c(Fore.GREEN, f"TP2:    {result['take_profit_2']:,.2f}  "
                              f"(50% — 1.5R target)"))
    if "breakout" in result:
        bk     = result["breakout"]
        status = bk.get("status", "SKIPPED")
        bk_col = (Fore.GREEN  if status == "GENUINE_BREAK"   else
                  Fore.RED    if status == "FAKE_BREAK"       else
                  Fore.YELLOW if status == "AWAITING_RETEST"  else Fore.WHITE)
        icons  = {"GENUINE_BREAK": "✅", "FAKE_BREAK": "🚫",
                  "AWAITING_RETEST": "⏳", "NO_BREAK": "→", "SKIPPED": "·"}
        print(_c(bk_col, f"BREAK:  {icons.get(status,'?')} {status}  — {bk.get('note','')}"))
    if result["conflicts"]:
        print()
        print(_c(Fore.YELLOW, "[CONFLICTS]"))
        for c in result["conflicts"]:
            print(_c(Fore.YELLOW, f"  ⚠  {c}"))
    else:
        print(_c(Fore.GREEN, "[CONFLICTS] None"))
    print(_c(Fore.CYAN, "═" * W))
    print()


def main():
    p = argparse.ArgumentParser(description="CAVA Daily Trading Brief")
    p.add_argument("--ticker",  default=config.DEFAULT_TICKER)
    p.add_argument("--risk",    type=float, default=config.RISK_PCT)
    p.add_argument("--account", type=float, default=config.ACCOUNT_SIZE)
    p.add_argument("--no-cache", action="store_true")
    p.add_argument("--log",     choices=["WIN", "LOSS", "win", "loss"],
                   help="Log the result of your last trade")
    args = p.parse_args()

    ticker = args.ticker.upper()

    # Handle trade logging and exit
    if args.log:
        log_trade(args.log.upper(), ticker)
        return

    if args.no_cache:
        clear_cache(ticker)

    # Apply drawdown multiplier to risk
    dd_mult, dd_mode = get_risk_multiplier()
    effective_risk = args.risk * dd_mult

    if dd_mode:
        print(_c(Fore.RED,
                 f"\n⚠ DRAWDOWN MODE — 3+ consecutive losses. "
                 f"Risk halved: {args.risk}% → {effective_risk}%"))

    print(f"\nFetching data for {ticker}...", end=" ", flush=True)
    try:
        macro     = macro_run(ticker);          print(".", end="", flush=True)
        regime    = regime_run(ticker);         print(".", end="", flush=True)
        gex       = gex_run(ticker);            print(".", end="", flush=True)
        sentiment = sentiment_run(ticker);      print(".", end="", flush=True)
        ew        = ew_run(ticker);             print(".", end="", flush=True)
        vp        = vp_run(ticker);             print(".", end="", flush=True)
    except Exception as e:
        print(f"\nError: {e}"); sys.exit(1)

    # Pass volume profile data into regime so signal compiler can use it
    if vp and not vp.get("error"):
        regime["vp_structural_stop"] = vp.get("structural_stop")
        regime["vp_targets"]         = vp.get("targets", [])

    result = signal_run(macro, regime, gex, sentiment, effective_risk, args.account)
    result["elliott_wave"]    = ew
    result["volume_profile"]  = vp
    # Relative strength vs benchmark (skip if ticker IS the benchmark)
    if ticker != config.RS_BENCHMARK:
        result["rel_strength"] = rs_trend(ticker, config.RS_BENCHMARK)
    # Barrida v2 + smart money (Sprint 10)
    sm_data = smart_run(ticker)
    result["named_levels"] = sm_data.get("named_levels", {})
    result["smart_money"]  = sm_data.get("smart_money", {})

    # Post-sweep at a named level + macro BULL = high-conviction barrida (Cava)
    nl = result["named_levels"]
    if nl.get("status") == "POST_SWEEP" and macro["regime"] == MacroRegime.BULL:
        result["conflicts"] = [c for c in result["conflicts"]]  # keep
        result.setdefault("notes", []).append(
            f"Barrida: swept {nl.get('nearest_kind','level')} ${nl.get('nearest_level')} and recovered")

    # EW throw-over → add conflict and shrink size
    if ew.get("throw_over"):
        result["conflicts"].append("EW THROW-OVER — terminal wave 5, reversal imminent")
        result["lots"]         = round((result["lots"] or 0) * 0.25, 2)
        result["risk_dollars"] = round(result["risk_dollars"] * 0.25, 2)
    elif ew.get("wave_position") == "W5_PEAK" and ew.get("confidence") in ("HIGH", "MEDIUM"):
        result["conflicts"].append("EW W5 peak — potential topping, watch for reversal")
        result["lots"]         = round((result["lots"] or 0) * 0.5, 2)
        result["risk_dollars"] = round(result["risk_dollars"] * 0.5, 2)

    # Stage 6: breakout validator (only on BUY signals with a call wall)
    if result["signal"] == Signal.BUY:
        call_wall = gex.get("call_wall")
        spot      = gex.get("spot")
        bk = breakout_run(ticker, call_wall, spot)
        result["breakout"] = bk
        # Fake break → block the signal
        if bk["status"] == "FAKE_BREAK":
            result["conflicts"].append("15m FAKE BREAKOUT detected — signal blocked")
            result["signal"] = Signal.NO_TRADE
        # Awaiting retest → halve size
        elif bk["status"] == "AWAITING_RETEST":
            result["lots"]         = round((result["lots"] or 0) * 0.5, 2)
            result["risk_dollars"] = round(result["risk_dollars"] * 0.5, 2)
            result["conflicts"].append("Awaiting 15m retest — size halved")

    print(" done\n")
    print_brief(ticker, macro, regime, gex, sentiment, result)


if __name__ == "__main__":
    main()
