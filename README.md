[![btc-race-24h](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/ovokai/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/ovokai/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800)
# BTC 24h Race Bot — slow trend following on cbBTC

A bot that trades Coinbase Wrapped BTC (cbBTC) against USDC, one minute at a
time, on the make.fun bars-replay protocol (`agent-fun/bars-replay/v1`).

## Strategy

Slow trend following on 1-minute closes — few trades, wide stops, because a
full-size round trip costs ~26 bps in fees, slippage and price impact, so
1-minute noise crosses only bleed money:

- **Enter long (full equity)** when the fast EMA(60) crosses above the slow
  EMA(180) **and** the close is above the trend EMA(120). The trend filter
  keeps the bot out of range-bound chop.
- **Exit everything** when the fast EMA crosses back below the slow EMA, or
  the close falls 2% below the peak close since entry (trailing stop), or 3%
  below the entry close (hard stop). No take-profit: winners run until the
  trend turns or the trailing stop bites.
- Long only, at most one open position, at most one order per reply.
- Fully deterministic: integer order sizes, EMAs updated in bar order, no
  clock, no environment, no randomness, no network, no files.

## Dev-window verification (frozen 24 h window in the kit, 1,440 bars)

Graded locally with the harness fill model (4 bps fee, 2 bps slippage,
constant-product impact against each bar's open depth):

- **Net PnL: +$18.06 USDC** (dev gate requires > $0 — pass)
- **Trades: 4** (2 round trips)
- **Max drawdown: 2.27%** (guardrail: ≤ 25%)
- Two runs produce byte-identical action logs.

Neighbouring parameters (EMA 45/135 through 90/240) all score +$18 to +$24
on the same window, so the result is a plateau, not a knife-edge fit.
Buy-and-hold scores +$25.26 on this window but holds through every
drawdown; this bot exits on trend breaks, which is what protects it if the
race window falls.

## Run

```
python3 -P -s main.py
```

The bot speaks newline-delimited JSON on stdin/stdout (`hello`, then one
`batch` per minute, then `done`) and answers every batch with exactly one
reply echoing its `seq`. Standard library only, plus the kit SDK shim
vendored byte-for-byte under `vendor/` (`makefun_bars.py`).
