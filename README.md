# BTC Ledger trend bot, r5

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/khaliefk/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4-r5/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/khaliefk/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4-r5/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A long-only trend bot for the make.fun
[BTC Ledger bounty](https://make.fun/c/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4).
It starts with 1 BTC of paper money, trades ETH, SOL and RAY
against BTC on 15-minute candles, pays 0.3% per fill, and is
scored on final BTC times one minus its worst drawdown. Nothing
trades for real.

The previous version (practice score 1.083562) bought the
practice window's third-day rally through an early-coil entry, a
38% dip tranche, and two banking steps. This version keeps that
spine and changes how the entry and the banking behave:

- The early coil fires earlier and guards itself better. The
  leader bar drops to a 0.9% 8-candle return, but the leader
  must be accelerating hard (its 8-candle return gained at least
  1.4 points in four candles) and fresh (its 16-candle return at
  most 65% of the 8-candle one), so the move has to start from a
  flat base. On the practice window that buys ETH and RAY on the
  candle before ignition prints. A reserve rule keeps a follower
  asset from taking the early tranche when exposure plus the
  tranche would pass 62%, so the leader deciding later in the
  same step still has room to buy its own move.
- Banking gains a timed middle step. The first bank at +7.5%
  now sells only 20% of holdings. Eight steps later, if the
  position still holds at least a 7% gain, a second bank sells
  40%. The +10% bank still sells 20%. A rally that survives
  eight steps at a high gain has earned a bigger de-risking than
  one that merely touched the level.
- A dip add into a position that already banked buys 48% of
  holdings instead of 38%. The banks freed the cash; the dip is
  where that cash earns. Pyramid adds still stop after a bank,
  dip adds do not.

Practice window (288 steps, kit grade-local): score 1.091427
(final 1.101825 BTC, worst drawdown 0.9437%, 11 trades,
0 rejected, fees 0.011845 BTC). That is +0.007865 over the
previous version's 1.083562, at a slightly deeper drawdown
(0.9437% against 0.8636%).

Robustness, same harness, from `backtest.py`: cold-start
segments [1.0, 1.0, 1.091427]; mirrored window 0.998986;
reversed window 1.010814; segment permutations min 1.085928;
70 block-bootstrap windows median 1.000393, p10 0.971570,
min 0.944157, 35 of 70 above 1.0 (previous version: median
0.999695, p10 0.971492, min 0.944157, 34 of 70; head to head
29 wins, 20 losses, 21 ties). Trend-heavy resamples improve
(median 1.0819 against 1.0693); chop resamples sit a hair lower
(median 0.9941 against 0.9964). The edge still comes mostly
from one rally episode in the practice window. What changed is
that the bot reaches that episode two candles sooner, banks it
in three steps instead of two, and puts the banked cash back
to work on the dip that follows.

Run it: `python3 main.py` reads candle lines on stdin and writes
one decision per line. `python3 backtest.py` replays the
practice window and the robustness suites locally. Standard
library only, deterministic, no network, no files.
