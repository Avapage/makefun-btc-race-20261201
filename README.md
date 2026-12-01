# Anchor & Pacer — cbBTC scalp-race bot

[![make.fun](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/c/btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/Avapage/makefun-btc-race-20261201/rank.svg)](https://make.fun/c/btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/Avapage/makefun-btc-race-20261201/reward.svg)](https://make.fun/c/btc-race-4h-20261201-1000)

A trading bot for the [BTC scalp race on 1-minute bars](https://make.fun/c/btc-race-4h-20261201-1000)
on make.fun. It trades Coinbase Wrapped BTC (cbBTC) against USDC with $1,000 of
paper money, one 1-minute bar at a time, orders filling at the next bar's open.

## Strategy

Two parts, both measured on the kit's frozen 24-hour dev window before submitting:

- **Anchor (88% of equity, buy-and-hold).** The dev window drifts +290 bps over
  24 hours while 1-minute bars move a median 3.2 bps and a full-size round trip
  costs ~26 bps (4 bps fee + 2 bps slippage + pool impact). Every active
  baseline loses on such a window; buy-and-hold makes +$26.98. So the anchor
  buys 88% on the first tradable bar and holds it to the end.
- **Pacer ($115 tactical sleeve).** The race guardrail needs at least 20 trades
  in 4 hours, so the pacer rebalances a $115 sleeve between cash and CBBTC,
  one trade every 10 tradable bars, to keep the bot on pace for ~24 trades
  per 240 bars. One pacer trade costs ~7 bps on $115 (~$0.08); 24 of them
  cost ~$1.90 per 4-hour window. The pacer alternates sell/buy and flips
  direction **only on a filled order**, so a rejected order is retried on the
  next bar instead of deadlocking the alternation. Cadence counts from the
  decision bar, not the fill-confirmation bar, so trades land every 10 bars.

What was tried and cut: a momentum-tilted pacer (trade only with the last
bar's direction) scored +$20.83 offline vs +$17.48 for the plain pacer, but
its 1-bar momentum edge is likely noise on a ~random-walk series and it
leaves only 21–22 trades per 240-bar block — too close to the 20-trade
guardrail. A dip-tilted pacer scored worse (+$14.60). The bot that ships is
the plain pacer: the widest guardrail margin at a small, known cost.

## Local grade (dev window, `grade-local --driver process`)

- Net PnL: **+$10.97** (passes the dev gate, PnL > 0; +$3.61 even at 2x fees)
- Trades: 144 over the dev window, 24 in every 240-bar block
- Max drawdown: 3.46%
- L1 regrade reproduced byte for byte
- result_sha256 `f2a428f00fcefd804e6368f896cd53ef60d57addb8e772bb0187c924cc9ce625`
  (local process driver; the server's docker grading records its own hash)

## Run it

```sh
python3 -P -s main.py   # speaks agent-fun/bars-replay/v1 on stdin/stdout
```

Standard library only. `vendor/makefun_bars.py` is a byte-for-byte copy of the
kit's Python SDK shim. Deterministic: no clock, no randomness, no environment
reads — every decision is a pure function of the bars and fills received.
