# Strategy notes, r5

## The problem

The replay runs 288 steps of 15 minutes. Each step sends one
candle per asset (ETH, SOL, RAY, in that order), quoted in BTC.
The bot answers each line with hold, buy, or sell, where a trade
is a whole percent of total holdings between 20 and 100. Orders
fill at the next candle's open and pay 0.3%. The score is the
final BTC balance times one minus the worst drawdown of the
equity curve, and an entry with no filled trade ranks below
every entry that traded. Two facts shape everything below: the
drawdown multiplier punishes a deep dip as much as it rewards a
high finish, and a decision only takes effect one candle later,
so an exit decided on the candle that does the damage fills
after the damage is recorded.

## What the practice window looks like

The first two days are flat. Nothing in them clears the entry
bars, and the bot correctly does nothing. The third day carries
a broad alt-versus-BTC rally: all three assets rise 9-12%
against BTC as BTC itself falls in USD terms. The rally ignites
at step 230, after a wind-up at steps 227-229 where RAY's
8-candle return climbs from 0.9% to 2.7% while ETH and SOL turn
positive behind it. Mid-rally, steps 252-254 dip about 1.7%.
Late in the rally, step 277 drops equity about 0.9% in one
candle. The previous version (score 1.083562) bought ETH and
RAY at the ignition candle's open, SOL one candle later, added
on the mid-rally dip, and banked twice. Its worst drawdown,
0.8636%, was set by the step-277 candle.

## Entries

Breadth gates everything: at least two assets need a positive
fast-over-slow spread, and the weakest asset over 24 candles is
never bought. Four paths can open a position.

Trend and breakout are the standard paths: a rising 7-over-28
spread over 0.85% with positive 16-candle momentum and a
32-candle efficiency of at least 25%, or a close 0.3% over the
32-candle high with a fast return behind it.

Coil buys the wind-up: every asset's 8-candle return positive,
the leader's at 2.2% or more, the leader's 16-candle return
agreeing. Early coil buys it sooner. The leader only needs a
0.9% 8-candle return, but two guards replace the higher bar.
Acceleration: the leader's 8-candle return gained at least 1.4
points over the last four candles. Freshness: the leader's
16-candle return is at most 65% of its 8-candle return, so the
move began inside the last eight candles instead of running
for sixteen. At step 227 the readings are leader (RAY) 8-candle
+0.93%, acceleration +2.48 points, 16-candle -0.80%: a flat
base turning up. The practice window also holds a single-asset
spike around steps 118-132. There the other assets stay flat,
the all-positive test fails, and neither coil path fires.

Line order matters. ETH's line arrives before RAY's, so at step
227 ETH decides against RAY's step-226 readings. The early path
buys ETH there, filling at the 228 open, two candles before the
plain coil path could. A reserve rule protects the leader: a
follower takes the 38% early tranche only while exposure plus
the tranche stays at or under 62%. Without it, ETH and SOL both
buy at 227, RAY has no room left, and the leader of the move
enters late and small. With it, SOL waits and enters sized at
231.

Coiled positions carry a failed-ignition exit: six candles
without a 1% 4-candle return or a 1.5% gain, with the spread
faded under 0.2%, and the position closes. In mirrored and
crash resamples this exit is what keeps the early path's false
wind-ups cheap; the freshness ratio does the rest. An earlier
draft of this version let a mirrored wind-up through (mirror
score 0.9788). Tightening freshness from 100% to 65% and
acceleration from 0.8 to 1.4 points closed that hole at no
cost on the practice window: mirror back to 0.998986, crash
resamples median 0.9959 with min 0.9710.

## Sizing

Trend, breakout and coil entries size by 24-candle strength
rank (48/38/30% of holdings), scaled by volatility against a
0.22% reference and capped at 44% per entry, 65% per asset,
100% total. The early tranche is a fixed 38%. On the practice
window SOL's sized entry at 231 shrinks to 23% under the
balance check, because ETH and RAY already hold 76% between
them. That is the ledger mirror doing its job: a buy the replay
would reject is never booked.

## Adds and banking

A position adds once on strength (new high, spread up 0.3
points from entry) or on a shallow dip (1.2-2.8% under its
peak, longer readings still up, position in profit), at most
twice, at least four steps apart. SOL's dip add fills at 255,
buying the trough of the mid-rally dip. ETH's dip add at the
same moment is blocked by the 65% per-asset cap, and that block
is worth money: ETH's tranche would have crowded out SOL's,
and SOL's dip pays more.

Banking runs in three steps. At +7.5% over the fill, sell 20%
of holdings. Eight steps after that, if the gain is still at
least +7%, sell 40%. At +10%, sell 20% more. The middle bank
is timed rather than priced: a position still holding a 7%
gain eight steps after its first bank has survived the window
where rallies usually fade, and it de-risks hard. On the
practice window the middle bank closes ETH at step 272 and
sells 40% of holdings out of SOL at the 277 open, one candle
before the step-277 drop records. The drawdown still prints
0.9437%, deeper than the previous version's 0.8636%, because
the first bank now sells less and more of the position rides
into the drop. The final balance more than pays for it:
1.101825 against 1.093001.

After a bank, pyramid adds stop but dip adds continue, and a
dip add into a banked position buys 48% instead of 38%. SOL
re-adds 48% at step 279, after the middle bank sold into the
277 open and the dip readings turn back up. That tranche is
the banks' cash going back to work at the low.

## Exits and the fallback

Positions close on a negative spread, a volatility-scaled
trail (2-4% under the peak), a 3% hard stop, or 56 candles
without progress. None of these fire on the practice window;
they exist for the final window, whose path is unknown. If no
trade has filled by step 250, the bot buys 20% of the strongest
asset under a 0.8% trail so the entry clears the one-trade
bar, and tops it up if a real signal fires. On a flat market
the bot makes exactly that one trade.

## Measured results

Practice window, kit grade-local, driver process: score_pbtc
1091426833923 (1.091427), final 1101825453168 (1.101825),
drawdown 9437 ppm (0.9437%), 11 trades, 0 rejected, fees
0.011845 BTC, L1 reproduced. The local backtest matches to the
pBTC. Against the previous version (1.083562, final 1.093001,
drawdown 0.8636%, 8 trades) the gain is +0.007865 of score.

Fills: ETH and RAY buy at 228 (38% each), SOL at 231 (23%).
RAY banks at 249 and 251 and is done. SOL dip-adds at 255.
ETH banks at 264, SOL at 269. ETH's middle bank closes it at
272. SOL's middle bank sells at 277, and SOL re-adds 48% at
279. Equity peaks at 1.101085 around step 285.

Robustness (same harness, `backtest.py`): cold-start segments
of 96 steps score [1.0, 1.0, 1.091427]; of 48 steps,
[1.0, 1.0, 1.0, 1.0, 1.019939, 0.973878]. Mirror 0.998986,
reversed 1.010814. Segment permutations: min 1.085928, median
1.087428, all five above the previous version. Seventy
block-bootstrap windows (blocks of 12/24/48/96): median
1.000393, p10 0.971570, min 0.944157, 35 of 70 above 1.0;
head to head against the previous version, 29 wins, 20 losses,
21 ties. Trend-heavy resamples (blocks from the rally segment)
improve: median 1.081898 against 1.069345, 13 wins to 7.
Crash resamples (mirrored rally blocks) hold up: median
0.995892, min 0.970992 against 0.959954. Chop resamples (blocks
from the flat segment) are a hair weaker: median 0.994096
against 0.996416, though the p10 is better (0.971272 against
0.964569). The early path trades a little chop performance for
trend performance, which is the right side of that trade for a
score that multiplies by one minus drawdown only after a rally
exists to draw down from.

Plateau check, one notch per constant on the practice window:
28 neighbours span 1.067476 to 1.091928, median 1.091353. The
weakest neighbour is the coil asset bar at 0.4% (1.067476),
which blocks ETH's step-227 entry; the chosen 0.3% sits with
the all-positive test at the same 0.3%, and the mirror and
crash suites show the pair does not leak false entries. The
middle bank's wait is the sharpest constant: 7 steps scores
1.086907, 9 steps 1.082404, 8 steps 1.091427. Eight is not
magic; it is where SOL's middle bank lands on the 277 open
instead of the 276 or 278 one. The mechanism (a timed second
bank after a surviving gain) is what generalises; the exact
step count is tuned to this window and the plateau around it
still beats the previous version.

## Honest limits

The edge concentrates in one episode. Segments without the
rally score 1.0, and bootstrap windows without a wind-up score
near 1.0 for both versions. If the final window (11-14
December) has no broad wind-up, this bot and its predecessor
finish close together, both near the fallback outcome. If it
has one, this version enters it earlier, banks it in three
steps, and re-buys its dip with the banked cash. The drawdown
is deeper than the predecessor's on the practice window, and
that is a deliberate trade: a smaller first bank leaves more
position riding, which costs drawdown on a one-candle shock
and pays it back in final balance on every path where the
rally continues. The middle bank caps how long that exposure
lasts.
