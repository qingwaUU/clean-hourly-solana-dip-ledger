"""Cash-default layered dip buyer for hourly Solana-ecosystem bars.

Long-only, deterministic, stdlib only. Sits in cash until a symbol dips
sharply versus its recent closes (scaled by its own hourly volatility) or
falls far from its recent high, then buys a sized tranche, optionally adds
once on a further drop, and exits on profit, stop, trailing give-back, or
staleness. A broad-market drop enlarges dip targets modestly; a gross cap
and an equity drawdown guard keep total exposure bounded.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars  # noqa: E402

SYMBOLS = ["FARTCOIN", "JITOSOL", "POPCAT", "RAY", "SOL", "WETH", "WIF"]
UNIT = 1_000_000  # quote units per USDC (6 decimals)
MAX_ORDERS = 14   # stay under the 16 orders/bar field cap with headroom

history = {s: [] for s in SYMBOLS}      # close prices (floats, normalised)
first_close = {}                        # symbol -> first close seen
index_history = []                      # equal-weight index level per bar
positions = {}                          # symbol -> dip ledger entry
cooldown_until = {s: -1 for s in SYMBOLS}
peak_equity = 0
orders_sent = 0
safeguarded = False


def hourly_vol(closes):
    """Population stdev of the last up-to-24 log returns, floored."""
    rets = []
    for i in range(max(1, len(closes) - 24), len(closes)):
        if closes[i - 1] > 0 and closes[i] > 0:
            rets.append(math.log(closes[i] / closes[i - 1]))
    if len(rets) <= 4:
        return 0.01
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / len(rets)
    return max(0.002, math.sqrt(var))


def record_closes(state, batch):
    """Append closes for symbols present in this batch; update the index."""
    present = set()
    for bar in batch.get("bars", []):
        sym = bar.get("symbol")
        if sym not in history:
            continue
        close = float(int(bar["c"]))
        if close <= 0:
            continue
        history[sym].append(close)
        if sym not in first_close:
            first_close[sym] = close
        present.add(sym)
    ratios = [history[s][-1] / first_close[s] for s in SYMBOLS
              if s in first_close and history[s]]
    if ratios:
        index_history.append(sum(ratios) / len(ratios))
    return present


def size_multiplier():
    """1.3 when the equal-weight index is down >6% over 24 bars, else 1.0."""
    if len(index_history) >= 25 and index_history[-25] > 0:
        if index_history[-1] / index_history[-25] - 1.0 < -0.06:
            return 1.3
    return 1.0


def compute_targets(state, present):
    """Target weight per symbol from dip entries and held-position rules."""
    global safeguarded
    seq = state.seq
    mult = size_multiplier()
    targets = {}
    for sym in SYMBOLS:
        closes = history[sym]
        if not closes:
            continue
        close = closes[-1]
        if sym in positions:
            pos = positions[sym]
            if sym in present:
                pos["peak"] = max(pos["peak"], close)
            gain = close / pos["entry"] - 1.0
            age = seq - pos["entry_seq"]
            trailing = (pos["peak"] / pos["entry"] - 1.0 >= 0.02
                        and close / pos["peak"] - 1.0 <= -0.015)
            if (gain >= 0.05 or gain <= -0.10 or trailing
                    or (age >= 36 and gain < 0.005)):
                del positions[sym]
                cooldown_until[sym] = seq + 6
                targets[sym] = 0.0
                continue
            if pos["tranches"] == 1 and gain <= -0.03:
                old_w = pos["w"]
                pos["entry"] = (pos["entry"] * old_w + close * 0.08) / (old_w + 0.08)
                pos["w"] = old_w + 0.08
                pos["tranches"] = 2
            targets[sym] = min(0.24, pos["w"] * mult)
            continue
        # Entry checks need a fresh bar, expired cooldown, calm last hour.
        if sym not in present or seq < cooldown_until[sym]:
            continue
        if len(closes) >= 2 and closes[-1] / closes[-2] - 1.0 <= -0.002:
            continue
        if len(closes) < 7:
            continue
        vol = hourly_vol(closes)
        dip6 = close / closes[-7] - 1.0
        from_high = close / max(closes[-25:]) - 1.0
        deep = (dip6 <= -max(0.05, 2.4 * vol * math.sqrt(6))
                or from_high <= -0.09)
        mild = dip6 <= -max(0.03, 1.6 * vol * math.sqrt(6))
        if deep:
            weight = 0.15
        elif mild:
            weight = 0.07
        else:
            continue
        positions[sym] = {"entry": close, "entry_seq": seq, "tranches": 1,
                          "peak": close, "w": weight}
        targets[sym] = min(0.24, weight * mult)
    # Min-trades safeguard: one small broad entry late if barely traded.
    if seq >= 56 and orders_sent < 8 and not safeguarded:
        safeguarded = True
        for sym in SYMBOLS:
            if targets.get(sym, 0.0) < 0.025 and history[sym]:
                targets[sym] = 0.025
    # Gross cap, then equity drawdown guard.
    gross = sum(t for t in targets.values() if t > 0)
    if gross > 0.92:
        scale = 0.92 / gross
        targets = {s: t * scale for s, t in targets.items()}
    if peak_equity > 0 and state.equity / peak_equity - 1.0 < -0.12:
        targets = {s: t * 0.5 for s, t in targets.items()}
    return targets


def build_orders(state, targets):
    """Translate target weights into buy/sell orders against live state."""
    equity = state.equity
    if equity <= 0:
        return []
    cash_left = int(state.cash * 0.999)
    orders = []
    for sym in sorted(SYMBOLS):
        if len(orders) >= MAX_ORDERS:
            break
        target = targets.get(sym)
        held = state.positions.get(sym)
        cur_value = state.value(sym, held.qty) if held else 0
        if target is None:
            continue
        want = target * equity
        diff = want - cur_value
        if abs(diff) < max(40 * UNIT, 0.03 * equity):
            if not (target == 0 and cur_value > 0):
                continue
        if diff < 0 and held and held.qty > 0 and cur_value > 0:
            if target == 0:
                qty = held.qty
            else:
                qty = int(held.qty * min(1.0, -diff / cur_value))
            if qty <= 0:
                continue
            if state.value(sym, qty) < 30 * UNIT:
                continue
            orders.append({"side": "sell", "symbol": sym, "qty": qty,
                           "max_slippage_bps": 800})
        elif diff > 0:
            notional = int(min(diff, cash_left, state.weight_room(sym)))
            if notional < 30 * UNIT:
                continue
            cash_left -= notional
            orders.append({"side": "buy", "symbol": sym,
                           "notional_quote_units": notional,
                           "max_slippage_bps": 800})
    return orders[:MAX_ORDERS]


def on_batch(state, batch):
    global peak_equity, orders_sent
    present = record_closes(state, batch)
    if state.equity > peak_equity:
        peak_equity = state.equity
    if state.warming_up:
        return []
    targets = compute_targets(state, present)
    orders = build_orders(state, targets)
    orders_sent += len(orders)
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
