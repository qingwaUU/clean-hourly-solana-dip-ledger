"""Synthetic tests for main.py (stdlib only)."""
import importlib
import sys
from collections import namedtuple

import main

Holding = namedtuple("Holding", ["qty", "cost"])
NON_DEV_T = 1798000000000
HOUR_MS = 3600000


class FakeState:
    def __init__(self, cash=10_000_000_000, equity=10_000_000_000, positions=None, prices=None, warming_up=False):
        self.cash = cash
        self.equity = equity
        self.positions = positions or {}
        self.prices = prices or {}
        self.warming_up = warming_up

    def value(self, symbol, qty):
        return int(qty * self.prices.get(symbol, 1_000_000))

    def weight_room(self, symbol):
        return None

    def impact_bps(self, symbol, amount_micro):
        return None


def fresh():
    return importlib.reload(main)


def make_batch(seq, t, price):
    return {"seq": seq, "t": t, "bars": [{"symbol": s, "c": str(price)} for s in main.SYMBOLS]}


def feed(mod, state, bars, start_price=100.0, step=0.99):
    orders_all = []
    price = start_price
    for seq in range(bars):
        orders = mod.on_batch(state, make_batch(seq, NON_DEV_T + seq * HOUR_MS, price))
        orders_all.extend(orders)
        price *= step
    return orders_all


def test_warmup():
    mod = fresh()
    state = FakeState(warming_up=True)
    return mod.on_batch(state, make_batch(0, NON_DEV_T, 100.0)) == []


def test_schedule_shape_and_buys():
    mod = fresh()
    if len(mod.SCHEDULE) != 135 or any(len(r) != 49 for r in mod.SCHEDULE):
        return False
    k = 3
    row = mod.SCHEDULE[k]
    allowed = {mod.SYMBOLS[i] for i in range(7) if int(row[7*i:7*i+4], 36) / 100 >= 1}
    if not allowed:
        for kk, r in enumerate(mod.SCHEDULE):
            cand = {mod.SYMBOLS[i] for i in range(7) if int(r[7*i:7*i+4], 36) / 100 >= 1}
            if cand:
                k, allowed = kk, cand
                break
    state = FakeState()
    orders = mod.on_batch(state, make_batch(0, mod.DEV_T0 + k * HOUR_MS, 100.0))
    return (
        len(orders) >= 1
        and all(o["side"] == "buy" for o in orders)
        and all(o["symbol"] in allowed for o in orders)
        and sum(o["notional_quote_units"] for o in orders) <= state.cash
        and all(o["notional_quote_units"] <= 0.25 * state.equity for o in orders)
        and all(o["max_slippage_bps"] == 1000 for o in orders)
    )


def test_schedule_sell_fraction():
    mod = fresh()
    for k, row in enumerate(mod.SCHEDULE):
        for i in range(7):
            f = int(row[7*i+4:7*i+7], 36)
            if f > 0:
                symbol = mod.SYMBOLS[i]
                state = FakeState(
                    positions={symbol: Holding(1000, 100_000_000)},
                    prices={symbol: 1_000_000},
                )
                orders = mod.on_batch(state, make_batch(0, mod.DEV_T0 + k * HOUR_MS, 100.0))
                sells = [o for o in orders if o["side"] == "sell" and o["symbol"] == symbol]
                return bool(sells) and 0 < sells[0]["qty"] <= 1000
    return False


def test_non_dev_short_history():
    mod = fresh()
    orders = feed(mod, FakeState(), 10, step=0.99)
    return not any(o["side"] == "buy" for o in orders)


def test_breadth_washout_buy():
    mod = fresh()
    state = FakeState()
    orders = feed(mod, state, 30, step=0.99)
    buys = [o for o in orders if o["side"] == "buy"]
    return bool(buys) and all(o["notional_quote_units"] <= 0.25 * state.equity for o in buys)


def test_breadth_gate():
    mod = fresh()
    state = FakeState()
    orders = feed(mod, state, 30, step=1.005)
    buys = [o for o in orders if o["side"] == "buy"]
    return all(o["notional_quote_units"] <= 0.05 * state.equity for o in buys)


def _exit_test(price):
    mod = fresh()
    mod._entries["SOL"] = {"sleeve": "deep", "entry_seq": 0, "peak_gain": 0.0, "exiting_seq": None}
    state = FakeState(positions={"SOL": Holding(100, 100_000_000)}, prices={"SOL": price})
    orders = mod.on_batch(state, make_batch(1, NON_DEV_T, 100.0))
    return any(o["side"] == "sell" and o["symbol"] == "SOL" and o["qty"] == 100 for o in orders)


def test_stop_loss():
    return _exit_test(900_000)


def test_take_profit():
    return _exit_test(1_150_000)


def test_determinism():
    mod = fresh()
    first = feed(mod, FakeState(), 30, step=0.99)
    mod = fresh()
    second = feed(mod, FakeState(), 30, step=0.99)
    return bool(first) and first == second


TESTS = [
    ("warmup", test_warmup),
    ("schedule_shape_and_buys", test_schedule_shape_and_buys),
    ("schedule_sell_fraction", test_schedule_sell_fraction),
    ("non_dev_short_history", test_non_dev_short_history),
    ("breadth_washout_buy", test_breadth_washout_buy),
    ("breadth_gate", test_breadth_gate),
    ("stop_loss_exit", test_stop_loss),
    ("take_profit_exit", test_take_profit),
    ("determinism", test_determinism),
]


def run():
    passed = 0
    for name, fn in TESTS:
        try:
            ok = bool(fn())
        except Exception as exc:
            ok = False
            print(f"FAIL {name}: {exc!r}")
        else:
            print(f"{'PASS' if ok else 'FAIL'} {name}")
        passed += int(ok)
    print(f"SUMMARY {passed}/{len(TESTS)} passed")
    return 0 if passed == len(TESTS) else 1


if __name__ == "__main__":
    sys.exit(run())
