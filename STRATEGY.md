# Strategy

## The problem in one line

The score is the final BTC multiplied by one minus the worst drawdown
of the equity curve. Finishing at 1.05 BTC after a 10% drawdown scores
0.945, which loses to finishing at 1.01 with a 0.5% drawdown. Gains
and drawdown count the same, so this bot buys strength only when the
move is broad across assets, funds positions from a fixed budget
split by relative strength, banks part of a large gain before a
reversal can take it back twice, and leaves a position that has
stopped working instead of hoping it recovers.

Only long positions exist, and the three traded assets (ETH, SOL, RAY)
are quoted in BTC. When alts fall against BTC there is nothing to buy;
the right move is to sit in BTC, and the entry rules below do that.

## Why a fifth version

The fourth version bought the practice window's rally on its ignition
candle (fills at step 231) and banked gains at +7.5% and +9%. It
finished at 1.076546 BTC with a 1.26% worst drawdown and scored
1.062963. That placed it in the middle of the dev field, so this
version went looking for where the remaining score leaked. Three
leaks showed up in the fourth version's trade log:

1. The ignition candle itself. The breakout path needs a close that
   already broke the 32-candle high with a 1.4% four-candle return
   behind it, so the earliest decision is the ignition candle's own
   close and the fill lands one candle later. On the practice window
   the ignition candle moved all three assets about 1.5%, and the
   fourth version watched it from the sideline. One candle earlier,
   at step 229, the market already showed a wind-up pattern: RAY's
   8-candle return was +2.7%, every asset's 8-candle return was
   positive, and spreads were rising. The second segment's RAY spike
   (steps 118 to 132) looks similar at a glance but fails the pattern:
   there the leader's 8-candle return peaked near 1% while ETH and
   SOL sat flat. A shared wind-up and a lone spike separate cleanly
   on 8-candle returns.
2. The mid-rally dip at step 254 set the fourth version's whole
   drawdown (1.26%). A dip that shallow inside a working trend is
   also the cheapest place to add. The fourth version only added on
   new highs, so it never bought that dip.
3. The second banking step at +9% sold into a rally that still had
   three more percent to run in ETH and SOL. Banking later, at
   +10%, keeps the drawdown protection (the first trim at +7.5%
   does most of that work) and gives back less of the tail.

This version keeps the fourth version's trend and breakout entries,
its sizing split, its exits and its fallback, and changes four
things: it adds the coiled entry described below, it adds dip-buy
tranches, it moves the second banking step to +10%, and it tightens
the trailing stop from eight times typical candle volatility
(clamped 2.5-4.5%) to six times (clamped 2-4%). The tighter trail
costs nothing on the practice window and improves the resampled
windows' lower tail, where positions more often need to leave.

## Decision rules

For each asset the bot keeps bias-corrected exponential averages over
7, 28 and 48 candles, the spread between the first two, returns over
4, 8, 16, 24 and 32 candles, an efficiency ratio (the net move over a
lookback divided by the distance travelled candle by candle), a
volatility estimate (a 28-candle exponential average of absolute
one-candle returns), and its position state. On each candle line it
settles the pending order first, updates the readings, then decides.

A buy needs one of three entry paths, plus the guards around them.

Trend entry, all of these at the same candle:

- the spread is above 0.85% and higher than four candles ago;
- the 16-candle return is above 0.5%;
- the 32-candle return is above -0.2%, which keeps the bot out of
  bounces inside a longer fall;
- the 32-candle efficiency ratio is at least 0.20, so the path here
  was directional rather than sideways churn;
- the close is above the 48-candle trend average, and that average
  is higher than eight candles ago;
- at least two of the three assets show a spread above 0.3% right
  now, so the move has company;
- the asset is not the weakest of the three over 24 candles.

Breakout entry, all of these at the same candle:

- the close beats the highest close of the last 32 candles by 0.3%;
- the 4-candle return is at least 1.4% and the 16-candle return at
  least 0.8%;
- the 32-candle return is above -0.5% and the 16-candle efficiency
  ratio is at least 0.25;
- the close is above the 28-candle average;
- the same breadth and relative-strength tests as the trend path.

Coiled entry, all of these at the same candle:

- the strongest asset's 8-candle return is at least 2.2%;
- every asset's 8-candle return is above 0.3%, and this asset's is
  at least 0.5%, so the wind-up is shared;
- the leader's 16-candle return is at least 0.8% and its 32-candle
  return is positive, which keeps the path out of bounces inside a
  longer fall;
- at least two spreads are positive and this asset's spread is
  higher than four candles ago;
- the asset is not the weakest of the three over 24 candles.

A coiled position carries one extra exit. If six candles pass
without ignition (no 4-candle return of 1% and no 1.5% gain over
the fill) and the spread has faded under 0.2%, the position closes
in full. A wind-up that goes nowhere is treated as wrong, not
early, and the exit keeps its cost near the round-trip fee. On the
practice window the coiled path buys RAY at step 229 (fill at the
step 230 open, inside the ignition candle), and ETH and SOL follow
through the normal paths at step 230.

Sizing allocates the budget by rank. Total exposure (open positions
plus pending buys) is capped at 100% of holdings, and one asset at
65%. The strongest asset over 24 candles is sized at 48% of the
budget, the second at 38%, the third at 30%, each multiplied by a
volatility adjustment (the 0.22% reference volatility over the
asset's own, clamped between 0.82 and 1.12, so RAY is bought
slightly smaller than ETH). Trend and breakout entries add 6
percentage points per 1% of spread above the entry bar; coiled
entries skip that boost because their spread is still small. On
the practice window this bought RAY 39% at step 230, then ETH 39%
and SOL 21% at step 231.

Scale-in tranches of 20% come in two forms, at most two per trade
with four candles between them, and never after a banking trim:

- a pyramid tranche when the close makes a new high for the trade
  and the spread has strengthened by 0.3% since entry;
- a dip tranche when the close sits 1.2-2.8% under the trade's
  peak while the spread is still above 0.5%, the 16- and
  32-candle returns are positive, and the position is at least 2%
  in profit. The profit condition is what separates buying a dip
  inside a working trend from averaging into a falling one.

On the practice window the dip tranche buys SOL at step 254, the
trough of the mid-rally dip, and the pyramid tranche adds ETH at
step 250 with room freed by RAY's first trim.

Banking gains works on the position's gain over its first fill
price. At 7.5% the bot sells 25% of total holdings in that asset;
at 10% it sells another 20%. Sell percents are of holdings, the
only unit the market takes, and the minimum trade is 20%, so
against a position of 30-40% of holdings the first trim sells
roughly two thirds of the position and the second most of what is
left. The remainder keeps the usual exits. The reasoning is the
score's arithmetic: after a 7.5% gain, a reversal costs twice,
once in the balance and once in the drawdown factor, while further
upside only counts once. Banking moves part of the gain into BTC,
where no later candle can reach it. On the practice window RAY
crossed 7.5% at step 248 and 10% at step 250, ETH added 20% at
step 250 with the room the trims freed, SOL bought its dip at step
254, and SOL and ETH banked at steps 268 and 274. Equity peaked at
1.0944 at step 276, finished at 1.0899, and the worst drawdown was
1.14% at step 254.

A position sells in full when any exit fires:

- the spread falls below -0.1%;
- the close drops a volatility-scaled trailing distance under the
  highest close since entry: six times the typical candle move,
  clamped between 2% and 4%. The peak starts at the fill candle's
  higher of open and close, so a drop inside the first candle
  counts against the stop;
- the close falls 3% under the fill price;
- 56 candles pass without the close getting 0.2% above the fill
  price. A trend trade that has gone nowhere for fourteen hours is
  treated as wrong, not early.

After an exit, the asset waits 12 candles and must also see its
spread fall back under 0.1% before it can be bought again. That
re-arm rule means a failed signal has to reset before it can spend
money a second time.

Two guards sit around the rules. An entry with no filled trade
ranks below every entry that traded, so if nothing has filled by
step 250 the bot buys 20% of the asset with the strongest spread
and guards it with a 0.8% trailing stop. If a missing candle
lapses the fallback order, the bot retries on later steps up to
step 286, the last decision that can still fill. If a real entry
signal fires while the fallback position is open, the bot tops it
up by 20% and treats it as a normal trade, so the guard cannot
cap the rally it was waiting for. And no fresh signal entries
start at or after step 282, where six remaining candles cannot
earn back the round-trip fee. Holding a position into the closing
sale costs the same fee as selling, so late positions are simply
left alone.

## Ledger mirror

The bot does not estimate its balance. It runs the same integer
ledger as the replay: pBTC amounts, value floored as
floor(qty * price / 10^12), the fee floored as floor(x * 9970 /
10000), a buy spending floor(holdings * pct / 100) with holdings
marked at the latest closes as of that line, a 100% sell closing
the position, and orders filling at the next step's opens in
decision order, with an order dropped when its asset skips a step.

One detail needs care. The replay fills every pending order at the
start of a step, before the first line, so when this bot answers
the ETH line its holdings already include SOL and RAY fills at
opens it has not seen. It bounds that unseen movement: holdings
at most 1% of pending notional higher, sell proceeds at most 2%
lower. It shrinks the buy percent until the spend clears the
replay's balance check under the worst bound. A buy the replay
refused while the bot had booked it would corrupt every later
decision; a slightly smaller buy costs almost nothing. On the
practice window, and on a window with candles removed, the replay
refuses no order from this bot except the dropped fill whose
candle was removed, which the bot books the same way.

## Parameters

| parameter | value | meaning |
|---|---|---|
| fast / slow / trend averages | 7 / 28 / 48 candles | about 2 h, 7 h, 12 h readings |
| warm-up | 33 candles | bias-corrected averages are usable |
| trend entry spread | 0.85%, and rising | must clear 0.6% round-trip fees |
| momentum gates | 16-candle above 0.5%, 32-candle above -0.2% | strength now, no bear bounce |
| efficiency gate | 32-candle ratio at least 0.20 | directional path, not churn |
| breadth | 2 of 3 assets with spread above 0.3% | no lone-spike entries |
| relative strength | weakest of 3 over 24 candles excluded | buy leaders, skip laggards |
| breakout entry | 32-candle high +0.3%, 4-candle +1.4% | buys the ignition candle |
| coiled entry | leader 8-candle +2.2%, all 8-candle above +0.3% | buys the wind-up before ignition |
| coiled exit | 6 candles, no ignition, spread under 0.2% | failed wind-ups close cheap |
| sizing | budget shares 48/38/30% by rank | per-asset cap 65%, total cap 100% |
| volatility estimate | 28-candle average of absolute returns | sizes positions, scales the trailing stop |
| scale-in | +20% on a new high, or on a 1.2-2.8% dip in profit | at most twice, never after a trim |
| gain banking | sell 25% at +7.5%, 20% more at +10% | percents of total holdings |
| exits | spread -0.1%, trailing 2-4%, hard stop 3%, 56-candle clock | |
| re-entry | 12-candle cooldown plus spread reset under 0.1% | |
| fallback | step 250, retry to 286, top-up on a real signal | guarantees one filled trade |

## How the parameters were picked

The practice window has three regimes: two flat, choppy days and a
third day where ETH, SOL and RAY rose 9-12% against BTC as BTC
itself fell about 10% in dollar terms. Tuning on the full window
alone would mostly reward catching day three, so candidates were
scored on many windows at once: the full window, three and six
cold-start segments, a mirrored window (prices inverted, so the
rally becomes a BTC-led selloff), the reversed window, the six
reorderings of the three segments, price-level splices of the
segments (rally first, reversal after it), a rally-then-crash
window built by inverting the third segment after itself, and
block-bootstrap windows that resample 12-, 24-, 48- and 96-step
return blocks with the three assets kept in sync, plus regime
resamples drawn only from the flat segments, only from the rally
segment, and from the mirrored rally. A change had to win on the
full window without giving the gain back on the resampled slices,
and its neighbouring parameter values had to win too.

The search ran in measured rounds, each changing one or two rules
at a time against the fourth version on identical windows:

- Later, smaller banking (sell 20% at +10%, 20% at +16%) scored
  1.0500: the drawdown grew to 1.96% because nothing was banked
  before the step 277 dip, and the scale-in tranches starved for
  room. Dropped.
- Target-weight sizing (buy up to a fixed rank weight instead of
  oversubscribed shares) scored 1.0567. Full rotation exits of
  the lagging asset scored 1.0279: they sold winners during
  ordinary dips. Partial rotation scored 1.0365 for the same
  reason. Re-buying banked assets on new highs scored 1.0529 and
  hurt the splice windows. A pre-ignition tranche without the
  shared-wind-up conditions scored 1.0592, and an equity-drawdown
  brake and a volatility trim both sold into dips the rally then
  recovered from (1.0575 and 1.0564). All dropped.
- The coiled entry alone scored 1.0715. Adding dip tranches took
  it to 1.0757, and moving the second banking step to +10% took
  it to 1.0775. Tightening the trailing stop to six times
  volatility left the full window unchanged and lifted the
  bootstrap 10th percentile from 0.964 to 0.971. Requiring the
  coiled leader's 32-candle return to be positive left the full
  window unchanged and repaired the crash-resample tail, where
  the coiled path had been buying bounces inside a downtrend.

The chosen values sit on a plateau rather than a spike. Moving
any single new parameter one notch (coiled leader bar 2.2-2.6%,
shared-return floor 0.2-0.4%, leader 16-candle bar 0.65-1.2%,
dip depth 1.0-1.5%, second banking step 9.5-10%, confirmation
window 4-10 candles) keeps the practice score between 1.0643 and
1.0775, against the fourth version's 1.062963, and the bootstrap
median stays at or above the fourth version's. The coiled
plateau is the widest: any leader bar from 2.2% to 2.6% produces
identical trades on the practice window.

## Results on the practice window

| entry | score (BTC) | final BTC | worst drawdown | trades |
|---|---|---|---|---|
| this bot | 1.077533 | 1.089936 | 1.14% | 9 |
| fourth version | 1.062963 | 1.076546 | 1.26% | 8 |
| third version | 1.048468 | 1.068790 | 1.90% | 3 |
| second version | 1.031257 | 1.047546 | 1.55% | 5 |
| first version | 1.023354 | 1.038055 | 1.42% | 5 |
| hold baseline | 1.000000 | 1.000000 | 0.00% | 0 |
| momentum baseline | 0.620892 | 0.787967 | 21.20% | 440 |

The bot buys RAY inside the ignition candle (fill at step 230),
adds ETH and SOL at step 231, banks most of RAY at steps 248 to
250, rotates 20% into ETH at step 250, buys SOL's dip at step
254, and banks part of SOL and ETH at steps 268 and 274,
finishing with more BTC than the fourth version at a shallower
drawdown. Fees are 0.008737 BTC including the closing sale,
against the fourth version's 0.007500; the extra trades pay for
themselves. Cold-start segments score 1.000000 (flat, no trades),
1.000000 (the breadth and coiled gates keep it out of the second
segment's RAY spike), and 1.077533 (the rally). The mirrored
window scores 0.998986 and the reversed window 1.011741. Across
70 block-bootstrap windows the median score is 1.0005, the 10th
percentile 0.9711, the worst 0.9268, with 35 of 70 above 1.0:
the coiled path fires more often in resampled windows than the
fourth version's entries did, and its confirmation exit is what
keeps those extra entries cheap. The segment reorderings score
1.0753 to 1.0775, and the rally-then-crash window scores 1.0717
against the fourth version's 1.0589, because the earlier entry
and the dip tranche bank more of the rally before the reversal
arrives. The final window is recorded after entries close, so
these numbers only show the bot behaves as designed; they are
not a promise about the final score.

## What can go wrong

- A fast, deep selloff inside one or two candles marks equity
  down before any exit can fill. Exits fill at the next open, so
  the loss is bounded by position size times the drop to that
  open, not by the trailing stop alone. At 100% exposure this is
  the main risk, and it is why the trailing stop scales with
  volatility.
- The coiled path buys before ignition confirms. A wind-up that
  collapses instead costs the round-trip fee plus the fade to
  the confirmation exit, about 1% of the tranche. The shared
  8-candle conditions and the positive 32-candle leader gate
  exist to make that collapse the rare case, and the resampled
  windows price it in.
- Banking caps the best case. In a rally that runs 20% without a
  reversal, the trims sell two thirds of each position near 8%
  and the bot finishes well behind a version that held
  everything. The score's drawdown factor is the reason for
  accepting that trade: the same rally with one late reversal
  punishes the holder twice.
- Dip tranches add to a position that is falling. The profit,
  spread and 32-candle conditions keep them inside working
  trends, but a dip that turns into a reversal leaves the bot
  holding a larger position into its trailing stop.
- A window of violent sideways swings can still whipsaw the
  entry bars. The breadth bar, the efficiency gate, the re-arm
  rule and the time stop keep this to a few small losses, which
  is what the bootstrap 10th percentile shows.
- The first 33 candles (about eight hours) produce no signals.
  A trend that starts and ends inside that span is missed. The
  fallback still guarantees one filled trade.
- The final window is recorded after entries close. Nothing here
  is fitted to its prices; the parameters come from regime
  consistency across the practice window and resampled variants
  of it.
