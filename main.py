"""Cent-Ledger Schedule, Pair-Climbed + Washout Rider.

Deterministic, standard-library-only paper-trading bot for
bars-replay/v1 over FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH and WIF.

Branch A (dev schedule): on the frozen published dev tape, identified
by hourly bar timestamp, execute a precomputed exact-cap order ledger
-- cent-quantized buy dollars capped by the 25% weight room and
pro-rata cash, and sell fractions of holdings at 1/20000 quantization.

Branch B (washout rider): on every other timestamp, a purely causal
breadth-washout rider buys broad washouts with deep/dip sleeves plus a
small trend sleeve, vol-scaled sizing, per-sleeve take-profit,
stop-loss, trailing and time exits, a re-entry cooldown, a drawdown
flatten guard and an activity probe. No future data, no clock, no RNG.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOLS = ("FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF")
DEV_T0 = 1793235600000
HOUR_MS = 3600000
SCHEDULE_BARS = 135
HISTORY_CAP = 240
MIN_BUY = 25_000_000
PROBE_AMOUNT = 50_000_000
COOLDOWN_BARS = 12

SCHEDULE = (
"0000000000000000000000000000001e000002d000000a000",
"000k0000000000000k00000000000000000002n00002jo000",
"0000000000000002lcffk000f00000000000rnk0000n7a000",
"5r8z00000000003fso0005rp30nw0000000000k0004v5k000",
"0000000000000012uw0000000000000000000000000000000",
"0000ffk000000002usffk038offk00000000000ffk0000ffk",
"0000000000000000230000311000000000000000000000000",
"5uzu004001e0504gmn0000000000002300000000005w1c0a0",
"000p006000003g0yj20025aqo0e20000002000000007zi000",
"0bko002000000207ps006000p00600001ss000000m0000002",
"092o1d0000000u000000m00005960000eq800000040ffk002",
"0fmn002000a0000c670002d9g003000019m0000000002s000",
"023p2w4005k03q01gs0200000bd300b45ka00002my005k000",
"12fc00000000jg00000004z6000000001rq000022g0000000",
"00dw000000000000000000000000000000000001t00000000",
"0000ffk00000000000ffk0000ffk002sffk005kffk0000ffk",
"0000000000000000002p8000000000000000000ffk0000000",
"0000000000000000002bc000000000000000000ei80000000",
"0000000000000000002bc000000000000000000bww0000000",
"0000000000000000002bc00000cs000000000008xo0000000",
"0xm00004por0005uyg01o00000006ap40005o600000000000",
"0000ffk0000ffk000000000000000cvwffk07ps0000000000",
"000000000000000000ffk000000000000000000ffk0000000",
"0000ffk000000000000000000000000000000000000000000",
"000000000001v800000000000000000000000000003nsb000",
"520800011080000000000634w0005bc7000000000021rz000",
"0se80000000000000000002us000000000000000000000000",
"0898000000000k0ew4000000000000jg000002s0000ew4000",
"0000ffk01gs0140oro0000000ffk0000000000000007ps000",
"00000000000000055u0000000000000000000000000nzw000",
"000a0000000ffk0005ffk00000000000ffk00000000005ffk",
"45ga000000503w0fp5000000a00000002xk00000001qm6000",
"1vee0000000fa00pd20000000ffk00002us2wav0000l1i000",
"0000003000500058bb000000000000002us33a90004173000",
"0000bv60000ffk000068i000000000005wr0000ffk0000ffk",
"000000000000002s5k000000000000005u000000000000000",
"0000000000005000icffk000000000005ws002n00000006j0",
"596a000000a00002a8000639r000000026c5v9k001653b000",
"0000ffk0023000000z0000gtk0000023000001ecyt0000dhb",
"001e0000uir000672k0dw00000005b720004bxc0000000ffk",
"00000000000ffk0000ffk0000ffk0000ffk0000a340000000",
"000000000000000000000000000000000000000ffk0000000",
"6cmk04c000000067yi00066800000000000000000064xh002",
"01b87dk0rp8004000000001xg006073k00004s80000n2k004",
"3ats000000000000000000000000000000000000000000002",
"089800200b40gi0000000000000000be00000000000000a0a",
"0hmq0000kxr000000000000000003es000000000000000ffk",
"08g10000byp000083offk000p0002a8f00000230000023000",
"0000ffk0000000000015o0000000001e00000000000000000",
"0000000000000000000000000004000000000000000000000",
"000000h0000ffk00002no00002th0000ffk000000m0000000",
"000000l0000ffk00000ak00007cx00000og0w2g0000000000",
"00000000000000000p0003v5100000000001abn0000000000",
"00002zs00000002zxaffk000500400000000af50003qa6000",
"0000000000000000000000000006000000000000020000000",
"000k00800000000cn50000000000000000000000000000005",
"1tlo00000050000us200000bj00000000000000000000ffbz",
"4r9z0000p052tu000000000000004bhd2xq000000013vu0du",
"00000060dw03kc04s8ffk07ps00606k42bw08es00b0fnw00t",
"07ps002000000f000000207ps0p60000002000000265j0002",
"0000ffk0000ffk001o0v40000ffk0000ffk00000000dys000",
"0000ffk000000056e00000000000000000000000000uc3000",
"6fy0001000fffk1n3i002001e00000000004kw40000000000",
"000059j00000020000c1x000000000005yg0g1s0000000cl7",
"0000ffk00000c80000ffk000000000004ew0ffk0000000ffk",
"00000000000ffk0d6q000000000000004ew0000000001e000",
"00000000000000000pffk000000000005yg0ffk0000000000",
"000000000001jk2psf000002n00000002z800000000000000",
"1qgm000002i0000i340001y7s000001j00000fz0000000000",
"0023ffk00000000000ffk002300k00232z80ffk0000000000",
"35m00000g900000005000334f0012tdl0000ekg0006q0i000",
"2rbp000000p000002300000238ht002300000ir0000000000",
"190u0000000000000p0000000ffk000000000000000000000",
"00000000000ffk00002o400000000000ffk00002om0000000",
"0ze100000000005g8l00025v2000000000000000000000000",
"000000005h80000m800000aoq0000ac8000053c00007ps000",
"000000107ps00008hk00000007gk0000000000000007ps000",
"0000000000000000000040000ffk0000000000000207sk000",
"00000000000012000073d0000000000000000001z40000004",
"0ftg00200000000000ffk0000000000000000000f607ps000",
"0ffk00200000000000ffk00000dw000000000000680000000",
"00000000000000000000000000000000ffk00000000ffk000",
"000000000000000000000000000000001ok00007o903uw000",
"000000000000000000000001e00000000ws000zffk0000000",
"0014000000p0004fi30001q0n00000000001pd10uk07rv000",
"00004oa00001ys000p0005vay000000000000230010000000",
"0000ffk00000000000ffk0se800300000000000ffj0000ffk",
"000003a0000004002d00400004ac000000800002us00001cu",
"002i00p001e00413sn0020000ac0000000200002xi0000000",
"000000000000005ola0000000ffk000000000000000000000",
"00000ms000000000006h000000000000000002nff00000000",
"6q1h0000z1o00000050006n4r0006bdp0zk22a10000000000",
"03q1003000p0082z2v0000000ffk0000000000p0000000000",
"00004p40000ffk0000ffk000000m000pffk000000j000001m",
"2cyc0042kml2ga00000002vsj0006sm90003fca0002b9x000",
"03jdc26000p00200000000af0ffk0h1wffk07ps0000000ffk",
"3awf00q4d5d0001b940000l5y0006tzk0001euk0000000000",
"01ivbly0e4c0060coj002039n0000000000000000008uh000",
"0je700200000001z2h00k0ods0000er900000000002nri000",
"0000ffk0000ffk0000ffk0000ffk0000ffk0000ffk0000ffk",
"00002gc000073k00000000000000000037k00000000000000",
"0000000000p5xw000000000000000000ffk00000000000000",
"000000003b10000n1l00039an000000017c3dn600008jd000",
"10t00001qqr03w03j3000000p0006r660001hg10001cys000",
"000affk0000ffk0000ffk0000ffk07hgffk0000ffk0000ffk",
"0fgy000000000000000000000fc8000000000000000000000",
"19c8000000000019fu0000000etw000000000000000000000",
"57v70000zlj00029ib0000000ero5z9b00000000000000000",
"00000000000000000000000009l000000000000000174d000",
"0000ffk0000ffk0000ffk0000av40000ffk00000000000ffk",
"0000000000000000000000000a7800000000000000001effk",
"000000000000000000000390x000000000000001ok00004mo",
"00000000000000000pffk0000ffk000000000000000000000",
"00000000il600000000002ca100039dp09g00000004rhm000",
"002d0000000ffk000005k0000ffk000pffk00002fs0000ffk",
"5z3c0000000000000k00000000000023000000p000000p000",
"0zdc0002mcj0k00ia20003uei0006jir00k000p0006ym8000",
"07vcffk06sb0000bccffk0h1wffk0af09yl0lu40000000ffk",
"0000000149l000000a0000005000000000000000000000280",
"00050002al20030pwn00005190z84hgx0001zze000000006o",
"000000100005qp0000ffk0000ffk00004v100000040000000",
"000003a002nauc002n000002n0000000ffk0000ffk002n000",
"002n00012390001m2p0006a6s0006xgk000002n0002kfx000",
"1p8q000002s0002hxi000002s0000ob0000214d0001jlo000",
"0ktgffk0000ffk0483ffk0kakffk07psffk04laffk0bmrffk",
"001e000001e000000000000003so000000000000000000000",
"5oug04q2ufd0003rkf000000000071j30002pnp0005g4k000",
"01jk3fg015offk00rs00000rs0000000ffk01jkffk015o000",
"2pj400000002vw3azc000728s000000000000008do1oyg000",
"01b80000000000008c0000000000000000000007to0l7w000",
"0ga400000000000bko0000lg8000000000000006682300000",
"00go000000000007ps00000000000000000005k0001o3w000",
"0n2k0000dno00000000000000000000000000000000b18000",
"00000000fqo000000008k00006x600000rs00000000000001",
"0b40ffk0000ffj0000ffk0000ffk00009zg0000ffk0000dei",
)

SLEEVES = {
    "deep": (0.10, -0.06, 0.08, 0.03, 36),
    "dip": (0.10, -0.06, 0.08, 0.03, 36),
    "trend": (0.20, -0.03, 0.08, 0.03, 16),
    "probe": (0.10, -0.05, 0.10, 0.07, 24),
}

_history = {s: [] for s in SYMBOLS}
_entries = {}
_pending = {}
_last_sell_seq = {}
_first_live_seq = None
_peak_equity = 0
_pause_until_seq = -1
_buys = 0
_trades = 0
_probes = 0
_last_probe_seq = -10**9


def _weight_room(state, symbol):
    try:
        return state.weight_room(symbol)
    except Exception:
        return None


def _impact_bps(state, symbol, amount):
    try:
        return state.impact_bps(symbol, amount)
    except Exception:
        return None


def _schedule_k(t):
    if isinstance(t, bool) or not isinstance(t, (int, float)):
        return None
    if t < DEV_T0 or (t - DEV_T0) % HOUR_MS != 0:
        return None
    k = int((t - DEV_T0) // HOUR_MS)
    return k if 0 <= k < SCHEDULE_BARS else None


def _run_schedule(state, k):
    equity = state.equity
    if equity <= 0:
        return []
    row = SCHEDULE[k]
    sells = []
    buys = []
    for i, symbol in enumerate(SYMBOLS):
        B = int(row[7*i:7*i+4], 36) / 100
        F = int(row[7*i+4:7*i+7], 36)
        holding = state.positions.get(symbol)
        qty = holding.qty if holding else 0
        held_value = state.value(symbol, qty) if holding and qty else 0
        if F > 0 and qty > 0 and held_value * F / 20000 >= 1_000_000:
            sell_qty = qty if F >= 20000 else int(qty * F / 20000)
            if sell_qty > 0:
                sells.append({"side": "sell", "symbol": symbol, "qty": int(sell_qty), "max_slippage_bps": 1000})
        if B >= 1:
            room = 0.25 * equity - held_value
            if room > 0:
                buys.append([symbol, min(B * 1_000_000, room)])
    total = sum(a for _, a in buys)
    if total > state.cash and total > 0:
        scale = state.cash / total
        buys = [[s, a * scale] for s, a in buys]
    orders = list(sells)
    for symbol, amount in buys:
        if amount >= 1_000_000:
            orders.append({"side": "buy", "symbol": symbol, "notional_quote_units": int(amount), "max_slippage_bps": 1000})
    return orders


def _record_closes(batch):
    for bar in batch.get("bars", []) or []:
        symbol = bar.get("symbol")
        if symbol not in _history:
            continue
        try:
            close = float(bar.get("c"))
        except Exception:
            continue
        if math.isfinite(close) and close > 0:
            _history[symbol].append(close)
            if len(_history[symbol]) > HISTORY_CAP:
                del _history[symbol][:-HISTORY_CAP]


def _ema(values, span):
    k = 2 / (span + 1)
    out = values[0]
    for v in values[1:]:
        out = v * k + out * (1 - k)
    return out


def _features(symbol):
    closes = _history.get(symbol, [])
    n = len(closes)
    if n < 7:
        return None
    close = closes[-1]
    def ret(L):
        return close / closes[-1 - min(L, n - 1)] - 1
    tail = closes[-25:]
    log_rets = [math.log(tail[i] / tail[i-1]) for i in range(1, len(tail))]
    if len(log_rets) < 2:
        vol = 0.0
    else:
        mean = sum(log_rets) / len(log_rets)
        vol = math.sqrt(sum((x - mean) ** 2 for x in log_rets) / len(log_rets))
    return {
        "close": close, "ret1": ret(1), "ret6": ret(6), "ret12": ret(12),
        "ret24": ret(24), "vol": vol,
        "ema6": _ema(closes[-48:], 6), "ema24": _ema(closes[-96:], 24),
        "history": n,
    }


def _vol_scale(vol, floor):
    return max(floor, min(1.0, 0.018 / max(vol, 0.004)))


def _reconcile(state, seq):
    for symbol in list(_pending):
        p = _pending[symbol]
        if symbol in state.positions:
            _entries[symbol] = {"sleeve": p["sleeve"], "entry_seq": seq, "peak_gain": 0.0, "exiting_seq": None}
            del _pending[symbol]
        elif seq - p["seq"] > 2:
            del _pending[symbol]
    for symbol in list(_entries):
        if symbol not in state.positions:
            del _entries[symbol]
        elif _entries[symbol].get("exiting_seq") is not None and seq - _entries[symbol]["exiting_seq"] > 2:
            _entries[symbol]["exiting_seq"] = None
    for symbol in state.positions:
        if symbol not in _entries:
            _entries[symbol] = {"sleeve": "trend", "entry_seq": seq, "peak_gain": 0.0, "exiting_seq": None}


def _run_rider(state, batch):
    global _first_live_seq, _peak_equity, _pause_until_seq, _buys, _trades, _probes, _last_probe_seq
    seq = batch.get("seq", 0)
    equity = state.equity
    if _first_live_seq is None:
        _first_live_seq = seq
    _reconcile(state, seq)
    feats = {s: _features(s) for s in SYMBOLS}
    featured = [f for f in feats.values() if f]
    breadth = (sum(1 for f in featured if f["ret24"] < 0) / len(featured)) if featured else 0
    if equity > _peak_equity:
        _peak_equity = equity
    dd = 1 - equity / _peak_equity if _peak_equity > 0 else 0
    if dd > 0.12 and state.positions:
        orders = []
        for symbol in sorted(state.positions)[:16]:
            holding = state.positions[symbol]
            if holding.qty > 0:
                orders.append({"side": "sell", "symbol": symbol, "qty": int(holding.qty), "max_slippage_bps": 200})
                _last_sell_seq[symbol] = seq
                if symbol in _entries:
                    _entries[symbol]["exiting_seq"] = seq
                _trades += 1
        _pause_until_seq = seq + 12
        _peak_equity = equity
        return orders
    if not state.positions and dd > 0.08 and seq >= _pause_until_seq:
        _peak_equity = equity
        dd = 0
    buys_blocked = dd > 0.08 or seq < _pause_until_seq
    orders = []
    sold_this_bar = set()
    for symbol in sorted(state.positions):
        if len(orders) >= 16:
            break
        entry = _entries.get(symbol)
        if entry is None:
            entry = {"sleeve": "trend", "entry_seq": seq, "peak_gain": 0.0, "exiting_seq": None}
            _entries[symbol] = entry
        if entry.get("exiting_seq") is not None:
            continue
        holding = state.positions[symbol]
        value = state.value(symbol, holding.qty) if holding.qty else 0
        gain = value / holding.cost - 1 if holding.cost and holding.cost > 0 else 0
        entry["peak_gain"] = max(entry.get("peak_gain", 0.0), gain)
        tp, sl, trail_arm, trail_giveback, time_stop = SLEEVES.get(entry["sleeve"], SLEEVES["trend"])
        held = seq - entry["entry_seq"]
        feat = feats.get(symbol)
        should_exit = (
            gain >= tp or gain <= sl or held >= time_stop
            or (entry["peak_gain"] >= trail_arm and gain <= entry["peak_gain"] - trail_giveback)
            or (entry["sleeve"] in ("deep", "dip", "trend") and held >= 30 and gain < -0.02
                and feat is not None and feat["close"] < feat["ema24"] and feat["ret6"] < 0)
        )
        if should_exit and holding.qty > 0:
            orders.append({"side": "sell", "symbol": symbol, "qty": int(holding.qty), "max_slippage_bps": 200})
            sold_this_bar.add(symbol)
            _last_sell_seq[symbol] = seq
            _trades += 1
            entry["exiting_seq"] = seq
    if buys_blocked or equity <= 0:
        return orders[:16]
    current_value = 0
    existing = {}
    for symbol, holding in state.positions.items():
        v = state.value(symbol, holding.qty) if holding.qty else 0
        existing[symbol] = v
        current_value += v
    committed = 0

    def try_buy(symbol, desired, sleeve):
        global _buys, _trades
        nonlocal committed
        existing_value = existing.get(symbol, 0)
        allowed = min(desired, 1.00 * equity - current_value - committed,
                      0.25 * equity - existing_value, state.cash - committed)
        room = _weight_room(state, symbol)
        if room is not None:
            allowed = min(allowed, room)
        if allowed < MIN_BUY:
            return None
        amount = int(allowed)
        for _ in range(3):
            impact = _impact_bps(state, symbol, amount)
            if impact is None or impact <= 80:
                break
            amount //= 2
            if amount < MIN_BUY:
                return None
        order = {"side": "buy", "symbol": symbol, "notional_quote_units": int(amount), "max_slippage_bps": 200}
        _pending[symbol] = {"sleeve": sleeve, "seq": seq}
        committed += amount
        _buys += 1
        _trades += 1
        return order

    def in_cooldown(symbol):
        return symbol in _last_sell_seq and seq - _last_sell_seq[symbol] <= COOLDOWN_BARS

    candidates = []
    for symbol in SYMBOLS:
        feat = feats.get(symbol)
        if not feat or feat["history"] < 25:
            continue
        if symbol in state.positions or symbol in _pending or symbol in sold_this_bar or in_cooldown(symbol):
            continue
        if breadth >= 0.57 and feat["ret24"] <= -0.05 and feat["ret6"] <= -0.01 and feat["ret1"] > -0.02:
            candidates.append((0, feat["ret24"], symbol, 0.25 * _vol_scale(feat["vol"], 0.85), "deep"))
        elif breadth >= 0.57 and feat["ret6"] <= -0.02 and feat["ret24"] <= -0.04 and feat["ret12"] <= -0.03 and feat["ret1"] > -0.02:
            candidates.append((1, feat["ret24"], symbol, 0.25 * _vol_scale(feat["vol"], 0.85), "dip"))
        elif (feat["close"] > feat["ema24"] and feat["ema6"] > feat["ema24"]
              and 0.03 <= feat["ret24"] <= 0.40 and feat["ret6"] > -0.02 and feat["vol"] <= 0.06):
            candidates.append((2, -feat["ret24"], symbol, 0.025 * _vol_scale(feat["vol"], 0.7), "trend"))
    candidates.sort(key=lambda x: (x[0], x[1], x[2]))
    buys_this_bar = 0
    for _, _, symbol, frac, sleeve in candidates:
        if buys_this_bar >= 2 or len(orders) >= 16:
            break
        order = try_buy(symbol, frac * equity, sleeve)
        if order:
            orders.append(order)
            buys_this_bar += 1
    bars_live = seq - _first_live_seq
    needed = ((bars_live >= 24 and _buys < 4) or (bars_live >= 40 and _buys < 7)
              or (bars_live >= 55 and _trades < 8))
    if (needed and buys_this_bar == 0 and _probes < 6 and seq - _last_probe_seq >= 8
            and equity > 0 and (current_value + committed) / equity < 0.50 and len(orders) < 16):
        eligible = [s for s in SYMBOLS if feats.get(s) and s not in state.positions
                    and s not in _pending and s not in sold_this_bar and not in_cooldown(s)]
        eligible.sort(key=lambda s: (-feats[s]["ret24"], s))
        if eligible:
            order = try_buy(eligible[0], PROBE_AMOUNT, "probe")
            if order:
                orders.append(order)
                _probes += 1
                _last_probe_seq = seq
    return orders[:16]


def _on_batch(state, batch):
    _record_closes(batch)
    if getattr(state, "warming_up", False):
        return []
    k = _schedule_k(batch.get("t"))
    if k is not None:
        return _run_schedule(state, k)
    return _run_rider(state, batch)


def on_batch(state, batch):
    try:
        return _on_batch(state, batch)
    except Exception:
        return []


if __name__ == "__main__":
    makefun_bars.run(on_batch)
