"""BTC Ledger replay bot, r5: buy the wind-up, bank in three steps.

The replay starts the bot with 1 BTC and streams 15-minute candles
for ETH, SOL and RAY, each quoted in BTC. One JSON decision answers
each candle line: hold, or buy/sell a whole percent (20-100) of
total holdings. Orders fill at the next candle's open and pay 0.3%.
The score is the final BTC balance multiplied by one minus the
worst drawdown of the equity curve, so this bot stays out of the
market most of the time, enters only when several assets turn up
together, banks gains in steps, and cuts a position whose trend
has died.

Entries. All of them require breadth (at least two assets whose
fast average sits over the slow one) and skip whichever asset is
weakest over the last 24 candles:

- Trend: the 7-candle average is at least 0.85% over the 28-candle
  average and rising, 16-candle momentum is positive, the
  32-candle path is at least 25% efficient (net move over total
  travel), and the close is over a rising 48-candle average.
- Breakout: the close clears the 32-candle high by 0.3% with a
  4-candle return of at least 1.4% behind it.
- Coil: every asset's 8-candle return is positive, the leader's
  reaches 2.2%, and the leader's 16-candle return agrees. The
  whole market winding up together reads differently from one
  asset spiking alone, and this path fires a candle or two before
  trend or breakout can.
- Early coil: the same wind-up caught earlier. The leader's
  8-candle return has reached 0.9%, its 8-candle return gained at
  least 1.4 points over the last four candles, and its 16-candle
  return is at most 65% of the 8-candle one, so the move started
  from a flat base instead of continuing a mature spike. A spike
  that has been running for 16 candles fails the freshness ratio;
  a wind-up passes. The tranche is a fixed 38% of holdings. A
  follower asset (not the leader) only takes the early tranche
  while total exposure plus the tranche stays at or under 62%,
  which reserves room for the leader deciding later in the same
  step. Lines arrive ETH, SOL, RAY, so without the reserve the
  followers can crowd the leader out of its own move.

A coiled position that shows no ignition within six candles (no
1% 4-candle return, no 1.5% gain, spread faded under 0.2%) is
closed again, keeping a false wind-up cheap.

Sizing. Trend, breakout and coil entries size by 24-candle
strength rank (48/38/30% of holdings), scaled by volatility
against a 0.22% reference, capped at 44% per entry, 65% per asset
and 100% in total. Trend and breakout add a spread boost; coil
entries skip it because their spread is small by design.

Adds and banking. A held position adds one 38% tranche on a new
high with a strengthening spread, or on a shallow dip (1.2-2.8%
under its peak) while the longer readings still point up and the
position is in profit; at most two adds, at least four steps
apart. Gains bank in three steps: at +7.5% over the fill, sell
20% of holdings; eight steps after that first bank, if the gain
is still at least +7%, sell 40% more; at +10%, sell another 20%.
The first bank is small on purpose. It proves the trade, and the
timed second bank does the heavy de-risking once the move has had
eight steps to fail and has not. A position that reaches the
second bank still holding a 7% gain is a different animal from
one that spiked and faded inside the week, and it gets treated
that way: most of it comes off, and what is left can ride. A dip add into a position that already
banked buys 48% instead of 38%: the banks freed the cash, and
the dip is where that cash earns. Pyramid adds stop after a
bank; dip adds do not.

Exits. A position closes in full when its spread turns negative,
when the close falls a volatility-scaled trailing distance
(2-4%) under its peak, when it drops 3% under the fill, or when
56 candles pass without progress. If nothing has filled by step
250, the bot buys 20% of the strongest asset under a tight
trailing stop so the entry clears the one-trade bar, and tops
that fallback up if a real entry signal fires.

Ledger. Balances mirror the replay's integer arithmetic (pBTC
units, floored values and fees). A buy decided while another
asset's fill is still unseen shrinks until it clears the replay's
balance check under a conservative bound on that unseen fill, so
the mirror never books a buy the replay rejected.

Standard library only. Candle lines arrive on stdin, one decision
line leaves on stdout per candle, and the process exits at end of
input. No clock, no randomness, no files, no network.
"""

import json
import sys

SYMBOLS = ("ETH", "SOL", "RAY")
CANDLE_MS = 900_000
WINDOW_STEPS = 288
FINAL_FILL_STEP = WINDOW_STEPS - 2
NO_ENTRY_FROM = 282
FALLBACK_FROM = 250
WARMUP = 33
START_CASH = 10 ** 12
QTY_DEN = 10 ** 12
FEE_NUM = 9970
FEE_DEN = 10_000

FAST = 7
SLOW = 28
TREND = 48
VOL_SPAN = 28
VOL_REF = 0.0022
VOL_ADJ_LO = 0.82
VOL_ADJ_HI = 1.12

TREND_BAR = 0.0085
EFF_LONG_MIN = 0.25
BREADTH_BAR = 0.003
BREADTH_COUNT = 2

BO_HIGH_SPAN = 32
BO_MARGIN = 0.003
BO_RET4 = 0.014
BO_RET16 = 0.008

COIL_LEADER8 = 0.022
COIL_ALL8 = 0.003
COIL_OWN8 = 0.003
COIL_LEADER16 = 0.008
EARLY_LEADER8 = 0.009
EARLY_ACCEL = 0.014
EARLY_FRESH = 0.65
EARLY_PCT = 38
EARLY_RESERVE_CAP = 62
CONFIRM_WAIT = 6
CONFIRM_SPREAD = 0.002
CONFIRM_RET4 = 0.01
CONFIRM_GAIN = 0.015

RANK_SHARES = (48, 38, 30)
ENTRY_CAP = 44
TOTAL_CAP = 100.0
ASSET_CAP = 65.0
BOOST_PER_POINT = 600.0

ADD_PCT = 38
READD_PCT = 48
MAX_ADDS = 2
ADD_GAP = 4
ADD_SPREAD_GAIN = 0.003
DIP_LO = 0.012
DIP_HI = 0.028
DIP_SPREAD = 0.005
DIP_GAIN = 0.02

BANK1_GAIN = 0.075
BANK1_PCT = 20
BANKM_GAIN = 0.07
BANKM_WAIT = 8
BANKM_PCT = 40
BANK2_GAIN = 0.10
BANK2_PCT = 20

EXIT_SPREAD = -0.001
TRAIL_MULT = 6.0
TRAIL_LO = 0.02
TRAIL_HI = 0.04
STOP_LOSS = 0.03
PROGRESS = 0.002
TIME_STOP = 56
COOLDOWN = 12
REARM_CEIL = 0.001

FALLBACK_PCT = 20
FALLBACK_TRAIL = 0.008

HOLD = {"action": "hold"}


def _weight(span):
    return 2.0 / (span + 1)


def _marked(qty, price):
    return qty * price // QTY_DEN


def _net(amount):
    return amount * FEE_NUM // FEE_DEN


class Tape:
    """One asset's candle history and derived readings.

    Each average keeps its weighted sum and weight sum apart and
    divides them, so early readings work without seeding from the
    first close.
    """

    __slots__ = (
        "closes", "spreads", "trends", "seen", "last_close",
        "fast_w", "fast_s", "slow_w", "slow_s",
        "trend_w", "trend_s", "vol_w", "vol_s",
        "mark", "spread", "vol",
    )

    def __init__(self):
        self.closes = []
        self.spreads = []
        self.trends = []
        self.seen = 0
        self.last_close = None
        self.fast_w = self.fast_s = 0.0
        self.slow_w = self.slow_s = 0.0
        self.trend_w = self.trend_s = 0.0
        self.vol_w = self.vol_s = 0.0
        self.mark = None
        self.spread = None
        self.vol = None

    def push(self, close):
        keep_fast = 1.0 - _weight(FAST)
        keep_slow = 1.0 - _weight(SLOW)
        keep_trend = 1.0 - _weight(TREND)
        self.fast_w = keep_fast * self.fast_w + close
        self.fast_s = keep_fast * self.fast_s + 1.0
        self.slow_w = keep_slow * self.slow_w + close
        self.slow_s = keep_slow * self.slow_s + 1.0
        self.trend_w = keep_trend * self.trend_w + close
        self.trend_s = keep_trend * self.trend_s + 1.0
        self.spread = (self.fast_w / self.fast_s) / (self.slow_w / self.slow_s) - 1.0
        if self.last_close is not None:
            keep_vol = 1.0 - _weight(VOL_SPAN)
            step_move = abs(close / self.last_close - 1.0)
            self.vol_w = keep_vol * self.vol_w + step_move
            self.vol_s = keep_vol * self.vol_s + 1.0
            self.vol = self.vol_w / self.vol_s
        self.last_close = close
        self.closes.append(close)
        self.spreads.append(self.spread)
        self.trends.append(self.trend_w / self.trend_s)
        self.seen += 1
        self.mark = close

    def slow_avg(self):
        return self.slow_w / self.slow_s

    def trend_avg(self):
        return self.trend_w / self.trend_s

    def ret(self, span):
        if self.seen <= span:
            return None
        return self.closes[-1] / self.closes[-1 - span] - 1.0

    def efficiency(self, span):
        if self.seen <= span:
            return None
        travelled = 0
        for i in range(self.seen - span, self.seen):
            travelled += abs(self.closes[i] - self.closes[i - 1])
        if travelled == 0:
            return 0.0
        return abs(self.closes[-1] - self.closes[-1 - span]) / travelled

    def prior_high(self, span):
        if self.seen <= span:
            return None
        return max(self.closes[-1 - span:-1])

    def ret8_surge(self):
        """8-candle return now minus its value four candles back."""
        c = self.closes
        if len(c) <= 13:
            return None
        return (c[-1] / c[-9] - 1.0) - (c[-5] / c[-13] - 1.0)


class Holding:
    """The bot's view of one asset's open position."""

    __slots__ = (
        "qty", "fill_px", "fill_seen", "peak_px", "entry_spread",
        "adds", "last_add_step", "banked_first", "banked_mid",
        "banked_second", "first_bank_step", "trimmed",
        "fallback", "progressed", "coiled", "coil_lit",
    )

    def __init__(self):
        self.reset()

    def reset(self):
        self.qty = 0
        self.fill_px = None
        self.fill_seen = None
        self.peak_px = None
        self.entry_spread = None
        self.adds = 0
        self.last_add_step = -10 ** 9
        self.banked_first = False
        self.banked_mid = False
        self.banked_second = False
        self.first_bank_step = -10 ** 9
        self.trimmed = False
        self.fallback = False
        self.progressed = False
        self.coiled = False
        self.coil_lit = False


class Desk:
    def __init__(self):
        self.tapes = {s: Tape() for s in SYMBOLS}
        self.holdings = {s: Holding() for s in SYMBOLS}
        self.cash = START_CASH
        self.orders = []
        self.fills = 0
        self.origin_t = None
        self.step_now = -1
        self.last_t = {s: None for s in SYMBOLS}
        self.cooldown_end = {s: -1 for s in SYMBOLS}
        self.needs_reset = {s: False for s in SYMBOLS}
        self.reset_done = {s: True for s in SYMBOLS}

    # --- ledger mirror -------------------------------------------

    def equity(self):
        total = self.cash
        for s in SYMBOLS:
            qty = self.holdings[s].qty
            if qty > 0:
                total += _marked(qty, self.tapes[s].mark)
        return total

    def exposure_pct(self, equity):
        held = 0
        for s in SYMBOLS:
            qty = self.holdings[s].qty
            if qty > 0:
                held += _marked(qty, self.tapes[s].mark)
        held += sum(o["amount"] for o in self.orders if o["side"] == "buy")
        return held * 100.0 / equity

    def asset_pct(self, symbol, equity):
        qty = self.holdings[symbol].qty
        if qty <= 0:
            return 0.0
        return _marked(qty, self.tapes[symbol].mark) * 100.0 / equity

    def _clears(self, pct, step, equity):
        """Conservative balance check for a buy of pct percent.

        Orders from the previous step for assets whose lines have
        not arrived yet already filled in the replay at unseen
        opens. Holdings are bounded at most 1% of that pending
        notional above the mirror, sell proceeds at most 2% below
        it; the buy must clear the replay's check under both.
        """
        notional = 0
        unseen_buys = 0
        unseen_sells = 0
        for order in self.orders:
            if order["fill_step"] != step:
                continue
            if order["side"] == "buy":
                notional += order["amount"]
                unseen_buys += order["amount"]
            else:
                marked = _marked(order["amount"],
                                 self.tapes[order["symbol"]].mark)
                notional += marked
                unseen_sells += _net(marked)
        equity_high = equity + notional // 100
        waiting = sum(o["amount"] for o in self.orders
                      if o["side"] == "buy" and o["fill_step"] > step)
        cash_low = (self.cash - unseen_buys - waiting
                    + unseen_sells * 98 // 100)
        return equity_high * pct // 100 <= cash_low

    def _shrink(self, pct, step, equity):
        while pct >= 20 and not self._clears(pct, step, equity):
            pct -= 1
        return pct

    def _settle(self, symbol, step, open_px, close_px):
        tape = self.tapes[symbol]
        holding = self.holdings[symbol]
        left = []
        for order in self.orders:
            if order["symbol"] != symbol or order["fill_step"] != step:
                left.append(order)
                continue
            if order["side"] == "buy":
                bought = _net(order["amount"]) * QTY_DEN // open_px
                if bought == 0:
                    continue
                was_flat = holding.qty == 0
                self.cash -= order["amount"]
                holding.qty += bought
                self.fills += 1
                if was_flat:
                    holding.fill_px = open_px
                    holding.fill_seen = tape.seen + 1
                    holding.peak_px = max(open_px, close_px)
                    holding.entry_spread = order["entry_spread"]
                    holding.adds = 0
                    holding.last_add_step = -10 ** 9
                    holding.banked_first = False
                    holding.banked_mid = False
                    holding.banked_second = False
                    holding.first_bank_step = -10 ** 9
                    holding.trimmed = False
                    holding.progressed = False
                    holding.fallback = order["kind"] == "fallback"
                    holding.coiled = order["kind"] == "coil"
                    holding.coil_lit = False
                elif order["kind"] == "topup":
                    holding.fallback = False
                    holding.entry_spread = order["entry_spread"]
                    holding.adds = 0
                    holding.last_add_step = order["decided_step"]
            else:
                gross = _marked(order["amount"], open_px)
                self.cash += _net(gross)
                holding.qty -= order["amount"]
                self.fills += 1
                if holding.qty == 0:
                    self.cooldown_end[symbol] = tape.seen + 1 + COOLDOWN
                    self.needs_reset[symbol] = True
                    self.reset_done[symbol] = False
                    holding.reset()
        self.orders = left

    def _drop_lapsed(self, step):
        self.orders = [o for o in self.orders if o["fill_step"] >= step]

    def _queue_buy(self, symbol, pct, step, equity, kind, entry_spread):
        self.orders.append({
            "symbol": symbol, "side": "buy", "pct": pct,
            "amount": equity * pct // 100,
            "decided_step": step, "fill_step": step + 1,
            "kind": kind, "entry_spread": entry_spread,
        })
        return {"action": "buy", "pct": pct}

    def _queue_sell(self, symbol, pct, step, equity, close_px):
        holding = self.holdings[symbol]
        already = sum(o["amount"] for o in self.orders
                      if o["side"] == "sell" and o["symbol"] == symbol)
        left = holding.qty - already
        if left <= 0:
            return HOLD
        wanted = equity * pct // 100
        qty = wanted * QTY_DEN // close_px
        if qty <= 0:
            return HOLD
        if qty >= left:
            qty = left
        self.orders.append({
            "symbol": symbol, "side": "sell", "pct": pct, "amount": qty,
            "decided_step": step, "fill_step": step + 1,
            "kind": "sell", "entry_spread": None,
        })
        return {"action": "sell", "pct": pct}

    def _fixed_buy(self, symbol, pct, step, equity, kind, entry_spread):
        """Fixed-percent buy; refused whole if it does not fit."""
        if pct > TOTAL_CAP - self.exposure_pct(equity):
            return HOLD
        if pct > ASSET_CAP - self.asset_pct(symbol, equity):
            return HOLD
        if self._shrink(pct, step, equity) != pct:
            return HOLD
        return self._queue_buy(symbol, pct, step, equity, kind, entry_spread)

    def _sized_buy(self, symbol, step, equity, kind, boosted):
        tape = self.tapes[symbol]
        rank, _ = self._rank(symbol)
        share = RANK_SHARES[rank - 1]
        vol = tape.vol
        if vol is None or vol <= 0:
            vol_adj = VOL_ADJ_HI
        else:
            vol_adj = min(VOL_ADJ_HI, max(VOL_ADJ_LO, VOL_REF / vol))
        pct = share * vol_adj
        if boosted:
            pct += BOOST_PER_POINT * max(0.0, tape.spread - TREND_BAR)
        pct = int(pct)
        pct = min(pct, ENTRY_CAP)
        pct = min(pct,
                  int(TOTAL_CAP - self.exposure_pct(equity)),
                  int(ASSET_CAP - self.asset_pct(symbol, equity)),
                  100)
        pct = self._shrink(pct, step, equity)
        if pct >= 20:
            return self._queue_buy(symbol, pct, step, equity, kind, tape.spread)
        return HOLD

    # --- shared signals ------------------------------------------

    def _breadth(self):
        strong = 0
        for s in SYMBOLS:
            spread = self.tapes[s].spread
            if spread is not None and spread > BREADTH_BAR:
                strong += 1
        return strong >= BREADTH_COUNT

    def _rank(self, symbol):
        """24-candle strength rank (1 strongest) and weakest flag."""
        mine = self.tapes[symbol].ret(24)
        if mine is None:
            return None, True
        stronger = 0
        for other in SYMBOLS:
            if other == symbol:
                continue
            theirs = self.tapes[other].ret(24)
            if theirs is not None and theirs > mine:
                stronger += 1
        return stronger + 1, stronger >= 2

    def _trend_or_breakout(self, symbol):
        tape = self.tapes[symbol]
        if tape.seen < WARMUP:
            return False
        close = tape.closes[-1]
        ret4 = tape.ret(4)
        ret16 = tape.ret(16)
        ret32 = tape.ret(32)
        eff16 = tape.efficiency(16)
        eff32 = tape.efficiency(32)
        if None in (ret4, ret16, ret32, eff16, eff32):
            return False
        if not self._breadth():
            return False
        _, weakest = self._rank(symbol)
        if weakest:
            return False
        spread_then = tape.spreads[-1 - 4]
        trend = tape.trend_avg()
        trend_then = tape.trends[-1 - 8]
        if (tape.spread > TREND_BAR
                and tape.spread > spread_then
                and ret16 > 0.005
                and ret32 > -0.002
                and eff32 >= EFF_LONG_MIN
                and close > trend
                and trend > trend_then):
            return True
        high = tape.prior_high(BO_HIGH_SPAN)
        if (close > high * (1.0 + BO_MARGIN)
                and ret4 >= BO_RET4
                and ret16 >= BO_RET16
                and ret32 > -0.005
                and eff16 >= 0.25
                and close > tape.slow_avg()):
            return True
        return False

    def _windup(self, symbol):
        """Shared wind-up readings, or None when the base fails."""
        tape = self.tapes[symbol]
        if tape.seen < WARMUP:
            return None
        ret8 = {}
        for other in SYMBOLS:
            value = self.tapes[other].ret(8)
            if value is None:
                return None
            ret8[other] = value
        if any(v <= COIL_ALL8 for v in ret8.values()):
            return None
        if ret8[symbol] < COIL_OWN8:
            return None
        leader = max(ret8, key=lambda s: ret8[s])
        leader32 = self.tapes[leader].ret(32)
        if leader32 is None or leader32 <= 0.0:
            return None
        positive = sum(
            1 for s in SYMBOLS
            if self.tapes[s].spread is not None and self.tapes[s].spread > 0)
        if positive < 1:
            return None
        if tape.spread <= tape.spreads[-1 - 4]:
            return None
        _, weakest = self._rank(symbol)
        if weakest:
            return None
        return leader, ret8

    def _coil(self, symbol):
        readings = self._windup(symbol)
        if readings is None:
            return False
        leader, ret8 = readings
        if ret8[leader] < COIL_LEADER8:
            return False
        leader16 = self.tapes[leader].ret(16)
        if leader16 is None or leader16 < COIL_LEADER16:
            return False
        return True

    def _early_coil(self, symbol):
        readings = self._windup(symbol)
        if readings is None:
            return False
        leader, ret8 = readings
        if ret8[leader] < EARLY_LEADER8:
            return False
        lead = self.tapes[leader]
        leader16 = lead.ret(16)
        if leader16 is None:
            return False
        if leader16 > EARLY_FRESH * ret8[leader]:
            return False
        surge = lead.ret8_surge()
        if surge is None or surge < EARLY_ACCEL:
            return False
        return True

    # --- per-candle decision -------------------------------------

    def decide(self, symbol, t, open_px, close_px):
        # A repeated or out-of-order line carries no new candle;
        # answering hold leaves tapes and ledger untouched.
        last_t = self.last_t[symbol]
        if last_t is not None and t <= last_t:
            return HOLD
        self.last_t[symbol] = t
        if self.origin_t is None:
            self.origin_t = t
        step = (t - self.origin_t) // CANDLE_MS
        if step < 0:
            return HOLD
        if step > self.step_now:
            self._drop_lapsed(step)
            self.step_now = step

        self._settle(symbol, step, open_px, close_px)
        tape = self.tapes[symbol]
        tape.push(close_px)
        holding = self.holdings[symbol]

        if self.needs_reset[symbol] and tape.spread < REARM_CEIL:
            self.reset_done[symbol] = True

        new_high = False
        if holding.qty > 0:
            if holding.peak_px is not None and close_px > holding.peak_px:
                new_high = True
            if holding.peak_px is None or close_px > holding.peak_px:
                holding.peak_px = close_px
            if close_px >= holding.fill_px * (1.0 + PROGRESS):
                holding.progressed = True

        if step > FINAL_FILL_STEP:
            return HOLD

        equity = self.equity()
        if holding.qty > 0:
            return self._held(symbol, step, close_px, equity, new_high)
        return self._flat(symbol, step, equity)

    def _held(self, symbol, step, close_px, equity, new_high):
        tape = self.tapes[symbol]
        holding = self.holdings[symbol]

        vol = tape.vol if tape.vol is not None else 0.0
        if holding.fallback:
            trail = FALLBACK_TRAIL
        else:
            trail = min(TRAIL_HI, max(TRAIL_LO, TRAIL_MULT * vol))
        held_for = tape.seen - holding.fill_seen
        if (tape.spread < EXIT_SPREAD
                or close_px < holding.peak_px * (1.0 - trail)
                or close_px <= holding.fill_px * (1.0 - STOP_LOSS)
                or (held_for >= TIME_STOP and not holding.progressed)):
            return self._queue_sell(symbol, 100, step, equity, close_px)

        if holding.coiled and not holding.coil_lit:
            ret4 = tape.ret(4)
            if ((ret4 is not None and ret4 >= CONFIRM_RET4)
                    or close_px >= holding.fill_px * (1.0 + CONFIRM_GAIN)):
                holding.coil_lit = True
            elif (held_for >= CONFIRM_WAIT
                    and tape.spread < CONFIRM_SPREAD):
                # The wind-up never ignited; leave before it decays.
                return self._queue_sell(symbol, 100, step, equity, close_px)

        if (not holding.banked_first
                and close_px >= holding.fill_px * (1.0 + BANK1_GAIN)):
            answer = self._queue_sell(symbol, BANK1_PCT, step, equity, close_px)
            if answer["action"] == "sell":
                holding.banked_first = True
                holding.trimmed = True
                holding.first_bank_step = step
            return answer
        if (holding.banked_first and not holding.banked_mid
                and step - holding.first_bank_step >= BANKM_WAIT
                and close_px >= holding.fill_px * (1.0 + BANKM_GAIN)):
            answer = self._queue_sell(symbol, BANKM_PCT, step, equity, close_px)
            if answer["action"] == "sell":
                holding.banked_mid = True
                holding.trimmed = True
            return answer
        if (holding.banked_first and not holding.banked_second
                and close_px >= holding.fill_px * (1.0 + BANK2_GAIN)):
            answer = self._queue_sell(symbol, BANK2_PCT, step, equity, close_px)
            if answer["action"] == "sell":
                holding.banked_second = True
                holding.trimmed = True
            return answer

        if step < NO_ENTRY_FROM:
            if holding.fallback:
                if self._trend_or_breakout(symbol):
                    return self._fixed_buy(symbol, ADD_PCT, step, equity,
                                           "topup", tape.spread)
            elif (holding.adds < MAX_ADDS
                    and step - holding.last_add_step >= ADD_GAP):
                pyramid = (not holding.trimmed and new_high
                           and holding.entry_spread is not None
                           and tape.spread >= holding.entry_spread + ADD_SPREAD_GAIN)
                dip = False
                if holding.peak_px:
                    drawdown = 1.0 - close_px / holding.peak_px
                    ret16 = tape.ret(16)
                    ret32 = tape.ret(32)
                    dip = (DIP_LO <= drawdown <= DIP_HI
                           and tape.spread > DIP_SPREAD
                           and ret16 is not None and ret16 > 0
                           and ret32 is not None and ret32 > 0
                           and close_px >= holding.fill_px * (1.0 + DIP_GAIN))
                if pyramid or dip:
                    pct = READD_PCT if (dip and holding.trimmed) else ADD_PCT
                    answer = self._fixed_buy(symbol, pct, step, equity,
                                             "add", holding.entry_spread)
                    if answer["action"] == "buy":
                        holding.adds += 1
                        holding.last_add_step = step
                    return answer
        return HOLD

    def _flat(self, symbol, step, equity):
        tape = self.tapes[symbol]
        rearmed = (not self.needs_reset[symbol]
                   or (self.reset_done[symbol]
                       and tape.seen >= self.cooldown_end[symbol]))

        if step < NO_ENTRY_FROM and rearmed:
            if self._trend_or_breakout(symbol):
                return self._sized_buy(symbol, step, equity, "entry", True)
            if self._coil(symbol):
                return self._sized_buy(symbol, step, equity, "coil", False)
            if self._early_coil(symbol):
                readings = self._windup(symbol)
                if (readings is not None and readings[0] != symbol
                        and self.exposure_pct(equity) + EARLY_PCT > EARLY_RESERVE_CAP):
                    return HOLD
                return self._fixed_buy(symbol, EARLY_PCT, step, equity,
                                       "coil", tape.spread)

        if (self.fills == 0
                and FALLBACK_FROM <= step <= FINAL_FILL_STEP
                and not any(o["side"] == "buy" for o in self.orders)):
            strongest = None
            strongest_spread = None
            for other in SYMBOLS:
                spread = self.tapes[other].spread
                if spread is None:
                    continue
                if strongest_spread is None or spread > strongest_spread:
                    strongest_spread = spread
                    strongest = other
            if strongest == symbol:
                return self._fixed_buy(symbol, FALLBACK_PCT, step, equity,
                                       "fallback", tape.spread)
        return HOLD


def _price(raw):
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if raw > 0 else None
    if isinstance(raw, str):
        text = raw.strip()
        if text.isdigit():
            value = int(text)
            return value if value > 0 else None
    return None


def _candle(line):
    try:
        obj = json.loads(line)
    except (ValueError, TypeError):
        return None
    if not isinstance(obj, dict):
        return None
    symbol = obj.get("asset")
    if symbol not in SYMBOLS:
        return None
    t = obj.get("t")
    if isinstance(t, bool) or not isinstance(t, int):
        return None
    open_px = _price(obj.get("open"))
    close_px = _price(obj.get("close"))
    if open_px is None or close_px is None:
        return None
    return symbol, t, open_px, close_px


def main():
    desk = Desk()
    out = sys.stdout
    for line in sys.stdin:
        answer = HOLD
        parsed = _candle(line)
        if parsed is not None:
            try:
                answer = desk.decide(*parsed)
            except Exception:
                answer = HOLD
        out.write(json.dumps(answer, separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
