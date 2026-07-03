# CAVA-MODULE-5 — Signal Compiler + Position Sizer
# Contract: stages/05_signal_compiler/CONTEXT.md
# Decision: stages/05_signal_compiler/references/decision_tree.md
# Risk:     _config/risk_rules.md
from enum import Enum
import json
import sys, os, importlib.util
from datetime import datetime

def _load(rel_to_root):
    root = os.path.join(os.path.dirname(__file__), "..", "..")
    path = os.path.join(root, rel_to_root)
    spec = importlib.util.spec_from_file_location(rel_to_root, path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

MacroRegime = _load("stages/01_macro_semaphore/module.py").MacroRegime


class Signal(Enum):
    BUY      = "BUY"
    SELL     = "SELL"
    NO_TRADE = "NO_TRADE"


def _cached_hit_rate():
    """Read the cached overall hit-rate written by signals_log.py (no network)."""
    try:
        root = os.path.join(os.path.dirname(__file__), "..", "..")
        with open(os.path.join(root, "_config", "signals_log.json")) as f:
            return json.load(f).get("meta", {}).get("hit_rate_overall")
    except Exception:
        return None


def _selectivity_thresholds():
    try:
        root = os.path.join(os.path.dirname(__file__), "..", "..")
        spec = importlib.util.spec_from_file_location(
            "config", os.path.join(root, "_config", "config.py"))
        cfg = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cfg)
        return (cfg.WINRATE_SELECTIVITY_THRESHOLD,
                cfg.MIN_RR_LOW_WINRATE, cfg.MIN_RR_NORMAL)
    except Exception:
        return (40.0, 3.0, 1.5)


def run(macro: dict, regime: dict, gex: dict, sentiment: dict,
        risk_pct: float, account_size: float) -> dict:
    """Combine stages 1–4 → BUY/SELL/NO_TRADE + entry/stop/size."""
    conflicts = []
    spot      = gex.get("spot")
    put_wall  = gex.get("put_wall")
    call_wall = gex.get("call_wall")
    zero_g    = gex.get("zero_gamma")

    # Gate: macro veto
    if macro["regime"] == MacroRegime.BEAR:
        conflicts.append("Macro BEAR — blocking long signals")
        return _build(Signal.NO_TRADE, None, None, None, None, None, risk_pct, account_size, conflicts)

    # RANGING regime: use Bollinger Bands instead of MA/momentum votes
    bb = regime.get("bollinger")
    if bb and regime["regime"] == "RANGING":
        bb_sig = bb["bb_signal"]
        if bb_sig == "BUY":
            signal    = Signal.BUY
            entry_low = entry_high = round(spot, 2) if spot else None
            stop      = round(bb["lower"] * 0.995, 2) if spot else None
            tp1       = round(bb["middle"], 2)
            tp2       = round(bb["upper"], 2)
            return _build(signal, entry_low, entry_high, stop, tp1, tp2,
                          risk_pct, account_size, [])
        elif bb_sig == "SELL":
            signal     = Signal.SELL
            entry_low  = entry_high = round(spot, 2) if spot else None
            stop       = round(bb["upper"] * 1.005, 2) if spot else None
            tp1        = round(bb["middle"], 2)
            tp2        = round(bb["lower"], 2)
            return _build(signal, entry_low, entry_high, stop, tp1, tp2,
                          risk_pct, account_size, [])
        else:
            return _build(Signal.NO_TRADE, None, None, None, None, None,
                          risk_pct, account_size, ["RANGING: price mid-band, no BB signal"])

    # Sprint 2 — Divergence check: bearish divergence reduces confidence
    div = macro.get("divergence", {})
    div_type = div.get("divergence", "NONE")
    if div_type == "DOUBLE_BEARISH":
        conflicts.append("Double bearish divergence — exhaustion warning, reduced size")
    elif div_type == "BEARISH":
        conflicts.append("Bearish divergence — momentum weakening")

    # Sprint 2 — Displaced MA state vote
    dma = regime.get("displaced_ma", {})
    ma_state = dma.get("ma_state", "")

    # Votes
    bull, bear = 0, 0
    if macro["regime"] == MacroRegime.BULL:
        bull += 1
    if regime["bias"] == "bullish":
        bull += 1
    else:
        bear += 1
    # DMA pullback zone = confirmed entry, bonus vote
    if ma_state == "PULLBACK_ZONE":
        bull += 1
    elif ma_state == "BELOW_MAS":
        bear += 1
    elif ma_state == "WAIT_FOR_PULLBACK":
        conflicts.append("Wait for pullback — price extended above MA zone")
    if not gex.get("error"):
        if gex["gamma_regime"] == "GAMMA_POS":
            bull += 1
        else:
            bear += 1
            conflicts.append("Gamma negative — elevated volatility risk")
    if sentiment["vix_direction"] == "falling":
        bull += 1
    if sentiment["pc_signal"] == "CONTRARIAN_BULL":
        bull += 1
    elif sentiment["pc_signal"] == "CONTRARIAN_BEAR":
        bear += 1
        conflicts.append("Contrarian bear — excessive call buying")

    # Sprint 3 — COT signal vote
    cot = sentiment.get("cot", {})
    cot_sig = cot.get("cot_signal", "N/A")
    if cot_sig == "CONTRARIAN_BULL":
        bull += 1
    elif cot_sig == "CONTRARIAN_BEAR":
        bear += 1
        conflicts.append("COT: commercials net short — smart money bearish")

    # Sprint 3 — Seasonality + Sprint 6 Event Calendar
    try:
        root = os.path.join(os.path.dirname(__file__), "..", "..")
        with open(os.path.join(root, "_config", "seasonality.json")) as f:
            seas = json.load(f)
        month     = str(datetime.today().month)
        bias      = seas["monthly_bias"].get(month, 0.0)
        threshold = seas.get("bias_threshold", 0.2)

        # Check event-specific overrides (e.g. SpaceX IPO risk window)
        today_str = datetime.today().strftime("%Y-%m-%d")
        for event in seas.get("events", []):
            if event["start"] <= today_str <= event["end"]:
                event_bias = event.get("bias", 0.0)
                bias = event_bias  # event overrides monthly
                if event_bias <= -0.3:
                    conflicts.append(f"Event risk: {event['name']} — {event.get('note','')[:60]}")
                break

        if bias >= threshold:
            bull += 1
        elif bias <= -threshold:
            bear += 1
            if not any("Event risk" in c for c in conflicts):
                conflicts.append(f"Seasonal headwind (bias: {bias:+.1f})")
    except Exception:
        pass

    # Sprint 6 — AAII + TGA + Yield Spread votes
    # TGA draining = liquidity injection = bullish vote
    tga = sentiment.get("tga", {})
    if tga.get("signal") == "BULLISH":
        bull += 1

    # Yield spread: cuts priced in = bullish
    spread = sentiment.get("yield_spread", {})
    if spread.get("signal") == "CUTS_PRICED":
        bull += 1
    elif spread.get("signal") == "HIKES_PRICED":
        bear += 1

    # Sprint 8 — Currency votes (new info beyond TGA/spread already counted above)
    currency = sentiment.get("currency", {})
    if currency.get("dollar_signal") == "DOLLAR_STRONG":
        bear += 1
        conflicts.append("Dollar strengthening (EUR/USD below trigger) — risk-asset headwind")
    if currency.get("china_signal") == "CHINA_TIGHTENING":
        bear += 1
        conflicts.append("China tightening (yuan rising) — global liquidity drag")

    # Sprint 8 — 3-conditions top check (euphoria + tightening; trap is per-ticker)
    top_chk = sentiment.get("top_check", {})
    if top_chk.get("macro_ready"):
        conflicts.append("TOP WATCH: euphoria + tightening both present — confirm barrida before adding")

    # Sprint 6 — Cava Confirmed tier detection
    # Condition: MACD BULL + crowd bearish (sentiment paradox)
    # "The ideal combination is uptrend + people are bearish" — Cava
    paradox = sentiment.get("paradox_active", False)
    cava_confirmed = (macro["regime"] == MacroRegime.BULL and paradox)

    # Signal threshold (see decision_tree.md)
    if bull >= 3 and bear == 0:
        signal = Signal.BUY
    elif bear >= 3:
        signal = Signal.SELL
    elif bull >= 2 and bear <= 1:
        signal = Signal.BUY
    else:
        signal = Signal.NO_TRADE
        conflicts.append(f"Mixed signals (bull={bull}, bear={bear})")
        return _build(Signal.NO_TRADE, None, None, None, None, None,
                      risk_pct, account_size, conflicts)

    # Entry / stop
    entry_low = entry_high = stop = None
    gamma_neg = not gex.get("error") and gex.get("gamma_regime") == "GAMMA_NEG"

    if signal == Signal.BUY and spot:
        entry_high = round(spot - spot * 0.0025, 2)
        entry_low  = round(spot - spot * 0.010,  2)
        # Sprint 5: prefer structural stop from volume profile over options-derived put wall
        vp_stop    = (regime.get("vp_structural_stop") or
                      gex.get("vp_structural_stop"))
        if vp_stop and vp_stop >= spot * 0.88:
            raw_stop = vp_stop * 0.995   # just below the HVN floor
        elif put_wall and put_wall >= spot * 0.92:
            raw_stop = put_wall * 0.992
        else:
            raw_stop = spot * 0.97
        stop = round(max(raw_stop, spot * 0.97), 2)
        # GAMMA_NEG: widen stop 1.5× — dealers amplify moves, normal stops get hunted
        if gamma_neg:
            stop = round(entry_high - (entry_high - stop) * 1.5, 2)
            conflicts.append("Stop widened 1.5× for GAMMA_NEG volatility")

    elif signal == Signal.SELL and spot and call_wall:
        entry_low  = round(spot, 2)
        entry_high = round(spot * 1.005, 2)
        stop       = round(call_wall * 1.008, 2)
        if gamma_neg:
            stop = round(entry_low + (stop - entry_low) * 1.5, 2)
            conflicts.append("Stop widened 1.5× for GAMMA_NEG volatility")

    # Take-profit targets — Sprint 5: use sequential HVN targets from volume profile
    tp1 = tp2 = None
    vp_targets = regime.get("vp_targets") or []   # T1 T2 T3 from volume profile
    if signal == Signal.BUY and entry_high and stop:
        risk_per_lot = entry_high - stop
        if vp_targets:
            tp1 = round(vp_targets[0], 2)                              # T1 = first HVN above
            tp2 = round(vp_targets[1], 2) if len(vp_targets) > 1 else round(entry_high + risk_per_lot * 1.5, 2)
        else:
            tp1 = round(call_wall, 2) if call_wall else None           # fallback: Call Wall
            tp2 = round(entry_high + risk_per_lot * 1.5, 2)           # fallback: 1.5R
    elif signal == Signal.SELL and entry_low and stop and stop > entry_low:
        # SELL target is to the downside — Put Wall, else 1.5R below entry (Sprint 7+)
        risk_per_lot = stop - entry_low
        if put_wall and put_wall < entry_low:
            tp1 = round(put_wall, 2)
        else:
            tp1 = round(entry_low - risk_per_lot * 1.5, 2)
        tp2 = round(entry_low - risk_per_lot * 2.5, 2)

    # Sprint 7 — Win-rate-adaptive selectivity gate (Cava's R:R rule)
    # "Your required reward:risk depends on your hit-rate." Low hit-rate → demand
    # a bigger payoff or stand aside. This is what turns a noisy ADD list into
    # the 1-2 setups actually worth taking.
    rr = None
    if signal == Signal.BUY and entry_high and stop and tp1 and entry_high > stop:
        risk = entry_high - stop
        rr   = round((tp1 - entry_high) / risk, 2) if risk > 0 else None
        hit_rate = _cached_hit_rate()
        thr, rr_strict, rr_normal = _selectivity_thresholds()
        required = rr_strict if (hit_rate is not None and hit_rate < thr) else rr_normal
        if rr is not None and rr < required:
            conflicts.append(
                f"Selectivity gate: R:R 1:{rr:g} < required 1:{required:g}"
                + (f" (hit-rate {hit_rate:g}%)" if hit_rate is not None else ""))
            res = _build(Signal.NO_TRADE, None, None, None, None, None,
                         risk_pct, account_size, conflicts)
            res["cava_confirmed"] = cava_confirmed
            res["rr"] = rr
            return res

    # Size reduction: double divergence = 50%, normal divergence = 75%
    size_mult = 1.0
    if div_type == "DOUBLE_BEARISH":
        size_mult = 0.5
    elif div_type == "BEARISH":
        size_mult = 0.75

    result = _build(signal, entry_low, entry_high, stop, tp1, tp2,
                    risk_pct, account_size, conflicts, size_mult)
    result["cava_confirmed"] = cava_confirmed  # Sprint 6 — Cava's master signal
    result["rr"] = rr                           # Sprint 7 — reward:risk of this setup
    return result


def _build(signal, el, eh, stop, tp1, tp2, risk_pct, account_size, conflicts,
           size_multiplier: float = 1.0):
    risk_dollars = account_size * (risk_pct / 100) * size_multiplier
    lots = None
    if eh and stop and eh > stop:
        rpl  = eh - stop
        lots = round(risk_dollars / rpl, 2) if rpl > 0 else None
    return {"signal": signal, "entry_low": el, "entry_high": eh, "stop": stop,
            "take_profit_1": tp1, "take_profit_2": tp2,
            "risk_dollars": round(risk_dollars, 2), "lots": lots,
            "conflicts": conflicts, "size_multiplier": size_multiplier}
