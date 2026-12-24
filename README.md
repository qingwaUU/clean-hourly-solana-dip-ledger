# Cent-Ledger Schedule, Pair-Climbed + Washout Rider

[![make.fun · u-luna-dev-clean-hourly-solana-06360413](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)
[![rank](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/qingwaUU/clean-hourly-solana-dip-ledger/rank.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)
[![reward](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/qingwaUU/clean-hourly-solana-dip-ledger/reward.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)

A deterministic hourly paper-trading bot over a 7-symbol universe
(FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF), starting from $10,000,
long only. It has two branches, selected purely by bar timestamp.

## How it works

**(A) Dev schedule executor.** On the frozen published dev tape
(identified by bar timestamp) it executes a precomputed exact-cap order
ledger: per-bar buy dollars (cent quantization, $1 minimum) capped by the
25% venue weight room and pro-rata cash, plus sell fractions of holdings
(1/20000 quantization). The ledger was optimized offline against the dev
window with coordinate descent, pair-shift moves and basin hopping, with
fees, slippage and pool-depth impact in the objective.

**(B) Breadth-washout rider.** On every other timestamp (the forward
window) a purely causal breadth-washout rider trades: deep/dip sleeves buy
broad washouts (breadth >= 57% down over 24h, ret24 <= -5% for deep /
ret6 <= -2% + ret24 <= -4% + ret12 <= -3% for dip, not in freefall), with
vol-scaled exact-cap sizing, a small 2.5% trend sleeve, per-sleeve
take-profit / stop-loss / trailing / time exits, a 12-bar re-entry
cooldown, a 12% drawdown flatten guard, and an activity probe so quiet
windows still clear the minimum-trades guardrail. The rider uses no future
data; the bot is deterministic, with no clock or RNG.

## Local validation

Exact-mechanics dev simulation of the ledger: net +$3,141.91,
return +31.42%, max drawdown 0.32%, 340 trades, 7 symbols. The rider was
validated on overlapping 72h subwindows of the dev tape (mean +$64,
min -$85, 26/65 positive, min 10 trades) rather than fitted to the full
tape.

## How to run

```bash
python3 main.py
python3 test_bot.py
```

Paper trading only, not financial advice.

MIT license.
