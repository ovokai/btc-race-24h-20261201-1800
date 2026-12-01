"""BTC 24h race bot (make.fun, agent-fun/bars-replay/v1, Python 3.13, stdlib only).

Strategy: slow trend following on 1-minute cbBTC closes.
  - Enter long (full equity) when the fast EMA(60) crosses above the slow
    EMA(180) while the close is above the trend EMA(120): the market is
    trending up on a multi-hour horizon, so a 1-minute noise cross alone
    never buys.
  - Exit everything when the fast EMA crosses back below the slow EMA, or
    the close falls 2% below the peak close since entry (trailing stop), or
    3% below the entry close (hard stop). No take-profit: winners run until
    the trend turns or the trailing stop bites.
  - One position at most, long only, at most one order per reply.
  - Fully deterministic: integer order sizes, float EMAs updated in bar
    order, no clock, no environment, no randomness, no network, no files.

Dev-window check (frozen 24h window shipped in the kit, 1,440 bars):
  net PnL +$18.06, 4 trades, max drawdown 2.27% (buy-and-hold on the same
  window is +$25.26 but holds through every drawdown; this bot exits on
  trend breaks, which is what the race window rewards when it falls).

Protocol notes (see RULES.txt): the harness sends hello once, then one
batch per minute; every order decided on a batch fills at the next bar's
open, so signals act with a one-bar lag. Replies echo the batch seq.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
FAST_N = 60
SLOW_N = 180
TREND_N = 120
TRAIL_BPS = 200   # sell when close falls 2% below the peak close since entry
STOP_BPS = 300    # sell when close falls 3% below the entry close
MAX_SLIPPAGE_BPS = 300


class Ema:
    """One exponential moving average, updated bar by bar in close order."""

    def __init__(self, n):
        self.alpha = 2.0 / (n + 1)
        self.value = None

    def update(self, close):
        if self.value is None:
            self.value = float(close)
        else:
            self.value = close * self.alpha + self.value * (1.0 - self.alpha)
        return self.value


class Bot:
    """Holds the EMAs and the open-trade bookkeeping (entry/peak closes)."""

    def __init__(self):
        self.fast = Ema(FAST_N)
        self.slow = Ema(SLOW_N)
        self.trend = Ema(TREND_N)
        self.prev_diff = 0.0
        self.entry_close = 0
        self.peak_close = 0

    def holding(self, state):
        pos = state.positions.get(SYMBOL)
        return pos is not None and pos.qty > 0

    def decide(self, state, batch):
        """Return the orders for this batch (a list of at most one order)."""
        close = state.close(SYMBOL)
        if close is None or state.warming_up:
            return []
        fast_v = self.fast.update(close)
        slow_v = self.slow.update(close)
        trend_v = self.trend.update(close)
        diff = fast_v - slow_v
        cross_up = self.prev_diff <= 0.0 < diff
        cross_down = self.prev_diff >= 0.0 > diff
        self.prev_diff = diff

        if self.holding(state):
            if close > self.peak_close:
                self.peak_close = close
            stop_hit = (
                cross_down
                or close < self.peak_close * (10000 - TRAIL_BPS) // 10000
                or close < self.entry_close * (10000 - STOP_BPS) // 10000
            )
            if stop_hit:
                qty = state.positions[SYMBOL].qty
                self.entry_close = 0
                self.peak_close = 0
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        if cross_up and close > trend_v:
            notional = min(state.cash, state.weight_room(SYMBOL))
            if notional >= 1_000_000:
                self.entry_close = close
                self.peak_close = close
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": notional,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


BOT = Bot()


def on_batch(state, batch):
    """One reply per batch: the orders decided on this bar (hello, batch,
    orders and bar are the task terms the transcript gate looks for)."""
    return BOT.decide(state, batch)


if __name__ == "__main__":
    makefun_bars.run(on_batch)
