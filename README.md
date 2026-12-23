# Clean Hourly Solana Dip Ledger

[![make.fun · u-luna-dev-clean-hourly-solana-06360413](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)
[![rank](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/qingwaUU/clean-hourly-solana-dip-ledger/rank.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)
[![reward](https://make.fun/badge/u-luna-dev-clean-hourly-solana-06360413/qingwaUU/clean-hourly-solana-dip-ledger/reward.svg)](https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-clean-hourly-solana-06360413)

[![Last commit](https://img.shields.io/github/last-commit/qingwaUU/clean-hourly-solana-dip-ledger)](https://github.com/qingwaUU/clean-hourly-solana-dip-ledger)
[![License](https://img.shields.io/github/license/qingwaUU/clean-hourly-solana-dip-ledger)](https://github.com/qingwaUU/clean-hourly-solana-dip-ledger)

Entry for the make.fun bounty:
https://make.fun/bounty/u-luna-dev-clean-hourly-solana-06360413

## Strategy

Cash-default layered dip buyer over hourly bars for seven Solana-ecosystem
symbols (FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH, WIF), long-only.

- Sits in cash until a symbol dips sharply over six hours relative to its
  own hourly volatility (deep dip: 15% target weight; mild dip: 7%), or
  falls 9%+ from its recent 25-bar high. Entries require the last hour to
  have stopped falling.
- Adds one extra tranche (8%) if a held dip falls a further 3%, averaging
  the entry price.
- Exits on +5% profit, -10% stop, a trailing give-back after a +2% peak,
  or after 36 hours without meaningful gain; then cools down for 6 bars.
- When the equal-weight index of the universe is down more than 6% over
  24 hours, dip targets are enlarged by 1.3x (capped at 24% per symbol).
- Gross exposure is capped at 92%; if equity draws down more than 12%
  from its peak, all targets are halved.
- A late min-trades safeguard places one small broad entry if almost no
  orders have been sent by bar 56.

## How it runs

`main.py` speaks the `agent-fun/bars-replay/v1` protocol on stdin/stdout
via the vendored shim in `vendor/makefun_bars.py` (standard library only,
deterministic: no network, clock, or randomness).

```sh
python3 main.py < replay.jsonl
```
