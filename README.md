# BTC Ledger trend bot, fifth version

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/khaliefk/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4-r5/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/khaliefk/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4-r5/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A long-only trend bot for the make.fun
[BTC Ledger bounty](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4).
It starts with 1 BTC of paper money, trades ETH, SOL and RAY against
BTC on 15-minute candles, pays 0.3% per fill, and is scored on final
BTC times one minus its worst drawdown. Nothing trades for real.

This is the fifth version of the bot. The fourth version bought the
practice window's third-day rally on its ignition candle, banked
gains at +7.5% and +9%, and scored 1.062963. Its trade log showed
three leaks: it decided on the ignition candle's close, so its
fills landed one candle after the move started; it never bought
the mid-rally dip that set its drawdown; and its second banking
step sold into a rally that still had room to run. This version
keeps the fourth version's entries, sizing and exits, and changes
four things:

- A coiled entry path buys the wind-up before ignition: when one
  asset's 8-candle return reaches 2.2% while every asset's
  8-candle return is positive and the leader's longer returns are
  positive too, the bot buys a candle or two before the breakout
  path can. A coiled position that shows no ignition within six
  candles closes again, so a false wind-up stays cheap. On the
  practice window this buys RAY inside the ignition candle
  (fill at step 230), where the fourth version filled at 231.
- Dip tranches add 20% when a profitable position dips 1.2-2.8%
  under its peak while the trend readings still point up. On the
  practice window this buys SOL at step 254, the trough of the
  dip that set the fourth version's drawdown.
- The second banking step moves from +9% to +10%. The first trim
  at +7.5% (sell 25% of holdings) does most of the drawdown
  protection; banking the rest one point later keeps more of a
  rally that keeps running.
- The trailing stop tightens from eight times typical candle
  volatility (clamped 2.5-4.5%) to six times (clamped 2-4%). It
  costs nothing on the practice window and improves the lower
  tail of resampled windows, where positions more often need to
  leave.

The trend and breakout entries are unchanged: a breakout path buys
a close that breaks the 32-candle high with a strong 4-candle
return and broad confirmation, and a trend path buys a 7-candle
average sitting 0.85% above a 28-candle one with momentum,
efficiency, breadth and relative-strength confirmations. The
weakest asset of the three is never bought. A position closes in
full when the spread turns negative, when the close falls a
volatility-scaled trailing distance under its peak, when it drops
3% under the fill price, or when 56 candles pass without progress.
After an exit, the asset's spread must reset under 0.1% before it
can be bought again. The full reasoning and test results are in
[STRATEGY.md](STRATEGY.md).

The bot mirrors the harness ledger in exact integer arithmetic
(fills at the next candle's open, 30 bps fee, percent of total
holdings, the same refusal cases), so its balance view matches the
replay. Buy sizes respect a conservative bound for fills at opens
it has not seen yet, which keeps the replay from refusing a buy the
bot has booked.

## Run it

Python 3.13, standard library only, no network:

```sh
python3 -P -s main.py
```

It reads one JSON candle per line on stdin and writes one JSON
decision per line on stdout, flushed, until stdin closes. A line it
cannot read gets `{"action":"hold"}`.

Backtest on the kit's practice window (288 steps):

```sh
python3 backtest.py
```

`backtest.py` replays the harness engine and prints this bot next
to the kit's momentum baseline, for the full window, for
cold-start segments, and for mirrored, reversed, reordered and
block-bootstrap windows. Its full-window numbers match
`grade-local` to the pBTC.

## Practice window results

| entry | score (BTC) | final BTC | worst drawdown | trades | fees (BTC) |
|---|---|---|---|---|---|
| this bot | 1.077533 | 1.089936 | 1.14% | 9 | 0.008737 |
| fourth version | 1.062963 | 1.076546 | 1.26% | 8 | 0.007500 |
| third version | 1.048468 | 1.068790 | 1.90% | 3 | 0.006036 |
| hold baseline | 1.000000 | 1.000000 | 0.00% | 0 | 0 |
| momentum baseline | 0.620892 | 0.787967 | 21.20% | 440 | 0.232408 |

Score is final BTC times one minus the worst drawdown. The hold
baseline scores 1.0 but ranks below every entry that traded. The
momentum baseline buys every up candle and sells every down candle;
440 trades cost it 0.23 BTC in fees. This bot traded nine times:
it bought RAY inside the ignition candle (fill at step 230: 39% of
holdings), ETH and SOL at step 231 (39% and 21%), banked most of
RAY at steps 248 to 250, added 20% to ETH at step 250, bought
SOL's dip at step 254, and banked part of SOL and ETH at steps 268
and 274. Its equity peaked at 1.0944 at step 276 and finished at
1.0899; the worst drawdown, 1.14% at step 254, came from the
mid-rally dip the dip tranche then bought.

Cold-start segment scores (96 steps each): 1.000000, 1.000000,
1.077533. The gates keep the bot out of the first two segments
entirely. The mirrored window scores 0.998986 and the reversed
window 1.011741; block-bootstrap windows have a median of 1.0005.
Windows that replay the three segments in a different order score
1.0753 to 1.0775. The final window is recorded after entries
close, so these numbers only show the bot behaves as designed;
they are not a promise about the final score.

## Files

- `main.py`: the bot. The grader runs `python3 -P -s /bot/main.py`.
- `backtest.py`: local replica of the harness engine and scorer.
- `STRATEGY.md`: how the bot decides, and how the parameters were picked.
- `LICENSE`: MIT.
