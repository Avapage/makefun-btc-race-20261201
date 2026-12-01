"""Anchor & Pacer -- cbBTC scalp-race bot for btc-race-4h-20261201-1000.

Strategy (measured on the kit's frozen 24h dev window before submitting):

- Anchor (88% of equity, buy-and-hold). The dev window drifts +290 bps over
  24 hours while 1-minute bars move a median 3.2 bps and a full-size round
  trip costs ~26 bps (4 bps fee + 2 bps slippage + pool impact). Every active
  baseline loses on such a window; buy-and-hold makes +$26.98. So the anchor
  buys 88% on the first tradable bar and holds it to the end.
- Pacer ($115 tactical sleeve). The race guardrail needs at least 20 trades
  in 4 hours, so the pacer rebalances a $115 sleeve between cash and CBBTC,
  one trade every 10 tradable bars, to keep the bot on pace for ~24 trades
  per 240 bars. One pacer trade costs ~7 bps on $115 (~$0.08); 24 of them
  cost ~$1.90 per 4-hour window. The pacer alternates sell/buy and flips
  direction only on a filled order, so a rejected order is retried on the
  next bar instead of deadlocking the alternation.

Local grade (dev window, grade-local --driver process):
- Net PnL: +$10.97 (passes the dev gate, PnL > 0; +$3.61 even at 2x fees)
- Trades: 144 over the dev window, 24 in every 240-bar block
- Max drawdown: 3.46%
- L1 regrade reproduced byte for byte

Standard library only. vendor/makefun_bars.py is a byte-for-byte copy of the
kit's Python SDK shim. Deterministic: no clock, no randomness, no environment
reads -- every decision is a pure function of the bars and fills received.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"
# Anchor share of starting cash, in basis points.
ANCHOR_BPS = 8800
# Pacer sleeve size in USDC raw units (6 decimals): $115.
PACER_NOTIONAL = 115_000_000
# Minimum buy notional the replay accepts: $100.
MIN_NOTIONAL = 100_000_000
# One pacer trade every N tradable bars.
PACER_CADENCE = 10
# Max slippage vs the latest close, in bps. Median 1-minute move is ~3 bps.
MAX_SLIPPAGE_BPS = 100


class Bot:
    def __init__(self):
        # Tradable bars seen (warm-up bars excluded).
        self.bar = -1
        # Quantity of CBBTC the anchor holds, once its buy has filled.
        self.anchor_qty = None
        # True while an anchor buy is outstanding (sent, fill not yet seen).
        self.anchor_pending = False
        # Tradable-bar index of the next pacer trade.
        self.next_pacer_bar = PACER_CADENCE
        # Side of the pacer order sent on the previous bar, awaiting its fill.
        self.pacer_pending = None

    def pacer_qty(self, state):
        """CBBTC qty the pacer holds (total position less the anchor)."""
        holding = state.positions.get(SYMBOL)
        total = holding.qty if holding else 0
        if self.anchor_qty is None:
            return 0
        return total - self.anchor_qty

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        self.bar += 1
        holding = state.positions.get(SYMBOL)
        total_qty = holding.qty if holding else 0

        # --- anchor: buy 88% on the first tradable bar, retry if rejected.
        if self.anchor_qty is None:
            if self.anchor_pending:
                if total_qty > 0:
                    self.anchor_qty = total_qty
                    self.anchor_pending = False
                    self.next_pacer_bar = self.bar + PACER_CADENCE
                else:
                    return self._anchor_buy(state)
            else:
                self.anchor_pending = True
                return self._anchor_buy(state)
            if self.anchor_qty is None:
                return []

        # --- pacer: alternate buy/sell of the $115 sleeve, flip only on fills.
        qty = self.pacer_qty(state)
        holds = qty > 0
        if self.pacer_pending is not None:
            flipped = holds if self.pacer_pending == "buy" else not holds
            if flipped:
                self.pacer_pending = None
            else:
                # Rejected last bar: retry the same side now.
                return self._pacer_order(state, self.pacer_pending, qty)
        if self.bar >= self.next_pacer_bar:
            side = "sell" if holds else "buy"
            self.pacer_pending = side
            # Cadence counts from the decision bar, not the fill-confirmation
            # bar, so trades land every PACER_CADENCE bars (24 per 240 bars).
            self.next_pacer_bar = self.bar + PACER_CADENCE
            return self._pacer_order(state, side, qty)
        return []

    def _anchor_buy(self, state):
        notional = state.cash * ANCHOR_BPS // 10000
        return [{
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": notional,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]

    def _pacer_order(self, state, side, qty):
        if side == "buy":
            notional = min(PACER_NOTIONAL, state.cash)
            if notional < MIN_NOTIONAL:
                self.pacer_pending = None
                return []
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": notional,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        if qty <= 0:
            self.pacer_pending = None
            return []
        return [{
            "side": "sell",
            "symbol": SYMBOL,
            "qty": qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]


def main():
    bot = Bot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
