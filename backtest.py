"""Local scoring replica for the BTC Ledger practice window.

Reads the kit dataset (USD candles recorded from Solana pools),
quotes each asset in BTC the way RULES.txt describes (asset USD
open/close over BTC USD open/close for the same 15 minutes), and
replays a bot over stdin/stdout under the harness ledger:
percent-of-holdings orders, fills at the next candle's open, a
0.3% fee floored on every fill, open positions sold at the last
close when the window ends, and a score of final BTC times one
minus the worst drawdown of the equity curve. All arithmetic is
exact integer work in pBTC units, floored once at the end.

Usage: python3 backtest.py [kit-dir]
Without an argument the kit is looked up next to this repo
(<base>-kit/<base>-kit, then <base>-kit). Output covers the full
window, the kit momentum baseline, cold-start segments, and
mirrored, reversed, segment-permuted and block-bootstrap
windows, so a change can be judged on more than the one path the
practice window happens to take.
"""

import gzip
import itertools
import json
import os
import random
import statistics
import subprocess
import sys

SYMBOLS = ("ETH", "SOL", "RAY")
PBTC = 10 ** 12
CANDLE_MS = 900_000
HERE = os.path.dirname(os.path.abspath(__file__))


def locate_kit():
    if len(sys.argv) > 1:
        return sys.argv[1]
    parent = os.path.dirname(HERE)
    name = os.path.basename(HERE)
    base = name[:-3] if name.endswith("-r5") else name
    for cand in (os.path.join(parent, base + "-kit", base + "-kit"),
                 os.path.join(parent, base + "-kit")):
        if os.path.exists(os.path.join(cand, "dataset", "manifest.json")):
            return cand
    raise SystemExit("kit dir not found; pass it as an argument")


def read_usd(kit, name):
    path = os.path.join(kit, "dataset", "candles", name + ".ndjson.gz")
    rows = {}
    with gzip.open(path, "rt") as handle:
        for line in handle:
            row = json.loads(line)
            rows[row["t"]] = (int(row["o"]), int(row["h"]),
                              int(row["l"]), int(row["c"]))
    return rows


def build_steps(kit):
    with open(os.path.join(kit, "dataset", "manifest.json")) as handle:
        manifest = json.load(handle)
    start = manifest["window"]["start_ms"]
    count = manifest["window"]["steps"]
    btc = read_usd(kit, "BTC")
    quoted = {s: read_usd(kit, s) for s in SYMBOLS}
    steps = []
    for k in range(count):
        t = start + (k + 1) * CANDLE_MS
        step = []
        btc_row = btc.get(t)
        if btc_row is not None:
            bo, bh, bl, bc = btc_row
            for symbol in SYMBOLS:
                row = quoted[symbol].get(t)
                if row is None:
                    continue
                ao, ah, al, ac = row
                open_px = ao * PBTC // bo
                close_px = ac * PBTC // bc
                step.append({
                    "asset": symbol, "t": t, "o": open_px,
                    "h": max(open_px, close_px, ah * PBTC // bl),
                    "l": min(open_px, close_px, al * PBTC // bh),
                    "c": close_px,
                })
        steps.append(step)
    return steps


def marked(qty, price):
    return qty * price // PBTC


def net_of_fee(amount):
    return amount * 9970 // 10000


def read_decision(text):
    try:
        obj = json.loads(text)
    except (ValueError, TypeError):
        return None
    if not isinstance(obj, dict):
        return None
    action = obj.get("action")
    if action == "hold" and set(obj) == {"action"}:
        return ("hold",)
    if action in ("buy", "sell") and set(obj) == {"action", "pct"}:
        pct = obj["pct"]
        if isinstance(pct, bool) or not isinstance(pct, (int, float)):
            return None
        if float(pct) != int(pct) or not (20 <= int(pct) <= 100):
            return None
        return (action, int(pct))
    return None


class Ledger:
    """The harness ledger and scorer, in exact integers."""

    def __init__(self, steps):
        self.steps = steps
        self.cash = PBTC
        self.qty = {s: 0 for s in SYMBOLS}
        self.latest = {}
        self.curve = [PBTC]
        self.trades = 0
        self.rejected = 0
        self.fees = 0
        self.pending = []
        self.log = []

    def equity(self):
        total = self.cash
        for symbol, qty in self.qty.items():
            if qty > 0:
                total += marked(qty, self.latest[symbol])
        return total

    def fill_pending(self, k, step):
        opens = {cd["asset"]: cd["o"] for cd in step}
        for symbol, side, amount in self.pending:
            if symbol not in opens:
                self.rejected += 1
                continue
            open_px = opens[symbol]
            if side == "buy":
                bought = net_of_fee(amount) * PBTC // open_px
                if bought == 0:
                    self.rejected += 1
                    continue
                self.cash -= amount
                self.qty[symbol] += bought
                self.fees += amount - net_of_fee(amount)
                self.log.append((k, symbol, "buy", amount))
            else:
                gross = marked(amount, open_px)
                self.cash += net_of_fee(gross)
                self.qty[symbol] -= amount
                self.fees += gross - net_of_fee(gross)
                self.log.append((k, symbol, "sell", amount))
            self.trades += 1
        self.pending = []

    def apply(self, cd, decision, is_last):
        if decision is None:
            self.rejected += 1
            return
        if decision[0] == "hold":
            return
        if is_last:
            self.rejected += 1
            return
        want = self.equity() * decision[1] // 100
        if decision[0] == "buy":
            waiting = sum(p[2] for p in self.pending if p[1] == "buy")
            if want > self.cash - waiting:
                self.rejected += 1
                return
            self.pending.append((cd["asset"], "buy", want))
            return
        selling = sum(p[2] for p in self.pending
                      if p[1] == "sell" and p[0] == cd["asset"])
        left = self.qty[cd["asset"]] - selling
        if left <= 0:
            self.rejected += 1
            return
        qty = want * PBTC // cd["c"]
        if qty == 0:
            self.rejected += 1
            return
        self.pending.append((cd["asset"], "sell", left if qty >= left else qty))

    def run(self, decide):
        last = len(self.steps) - 1
        for k, step in enumerate(self.steps):
            self.fill_pending(k, step)
            for cd in step:
                self.latest[cd["asset"]] = cd["c"]
                self.apply(cd, decide(k, cd), k == last)
            self.curve.append(self.equity())
        self.rejected += len(self.pending)
        self.pending = []
        for symbol in SYMBOLS:
            qty = self.qty[symbol]
            if qty == 0:
                continue
            gross = marked(qty, self.latest[symbol])
            self.cash += net_of_fee(gross)
            self.fees += gross - net_of_fee(gross)
            self.qty[symbol] = 0
        self.curve.append(self.cash)
        return self

    def score(self):
        peak = self.curve[0]
        num, den = 1, 1
        for equity in self.curve:
            if equity > peak:
                peak = equity
            if equity * den < num * peak:
                num, den = equity, peak
        final = self.curve[-1]
        return {
            "score_pbtc": final * num // den,
            "final_pbtc": final,
            "drawdown_ppm": (den - num) * 10 ** 6 // den,
            "trades": self.trades,
            "rejected": self.rejected,
            "fees_pbtc": self.fees,
        }


def candle_line(cd):
    return json.dumps({
        "asset": cd["asset"], "t": cd["t"],
        "open": str(cd["o"]), "high": str(cd["h"]),
        "low": str(cd["l"]), "close": str(cd["c"]), "volume": "0",
    }, separators=(",", ":"))


def replay_program(steps, argv):
    """Run a bot program over the steps, one line at a time."""
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, text=True)
    answers = {}
    try:
        for k, step in enumerate(steps):
            for cd in step:
                proc.stdin.write(candle_line(cd) + "\n")
                proc.stdin.flush()
                answers[(k, cd["asset"])] = read_decision(
                    proc.stdout.readline().strip())
    finally:
        proc.stdin.close()
        proc.wait(timeout=30)
    ledger = Ledger(steps)
    ledger.run(lambda k, cd: answers.get((k, cd["asset"])))
    return ledger


def rechain(steps, index_list):
    """Chain the returns of the picked steps into a fresh window."""
    series = {s: [] for s in SYMBOLS}
    for step in steps:
        by_symbol = {cd["asset"]: cd for cd in step}
        for symbol in SYMBOLS:
            series[symbol].append((by_symbol[symbol]["o"], by_symbol[symbol]["c"]))
    t0 = steps[0][0]["t"]
    out = []
    prev_close = {}
    for k, j in enumerate(index_list):
        step = []
        for symbol in SYMBOLS:
            o_j, c_j = series[symbol][j]
            if k == 0:
                o_new, c_new = float(o_j), float(c_j)
            else:
                pc = series[symbol][j - 1][1] if j > 0 else series[symbol][0][0]
                o_new = prev_close[symbol] * o_j / pc
                c_new = prev_close[symbol] * c_j / pc
            o_i, c_i = max(1, round(o_new)), max(1, round(c_new))
            prev_close[symbol] = float(c_i)
            step.append({"asset": symbol, "t": t0 + k * CANDLE_MS,
                         "o": o_i, "h": max(o_i, c_i),
                         "l": min(o_i, c_i), "c": c_i})
        out.append(step)
    return out


def mirror(steps):
    base = {}
    out = []
    for step in steps:
        mirrored = []
        for cd in step:
            symbol = cd["asset"]
            base.setdefault(symbol, cd["o"])
            anchor = base[symbol]
            mirrored.append({
                "asset": symbol, "t": cd["t"],
                "o": anchor * anchor // cd["o"],
                "h": anchor * anchor // cd["l"],
                "l": anchor * anchor // cd["h"],
                "c": anchor * anchor // cd["c"],
            })
        out.append(mirrored)
    return out


def show(sc):
    return (f"score={sc['score_pbtc'] / PBTC:.6f} final={sc['final_pbtc'] / PBTC:.6f} "
            f"dd={sc['drawdown_ppm'] / 10000:.4f}% trades={sc['trades']} "
            f"rejected={sc['rejected']} fees={sc['fees_pbtc'] / PBTC:.6f}")


def bootstrap_windows(steps):
    windows = []
    for block, seeds in ((12, 20), (24, 20), (48, 15), (96, 15)):
        for seed in range(seeds):
            rng = random.Random(7000 * block + seed)
            index = []
            while len(index) < len(steps):
                start = rng.randrange(0, len(steps) - block + 1)
                index += list(range(start, start + block))
            windows.append(rechain(steps, index[:len(steps)]))
    return windows


def main():
    kit = locate_kit()
    steps = build_steps(kit)
    bot = [sys.executable, "-P", "-s", os.path.join(HERE, "main.py")]
    print(f"kit: {kit}")
    print(f"steps: {len(steps)}")

    ledger = replay_program(steps, bot)
    sc = ledger.score()
    print(f"this bot FULL: {show(sc)}")
    print(f"  score_pbtc={sc['score_pbtc']} final_pbtc={sc['final_pbtc']}")
    for entry in ledger.log:
        print(f"  fill step {entry[0]} {entry[1]} {entry[2]} amount={entry[3]}")

    momentum = os.path.join(kit, "baselines", "momentum-python", "main.py")
    if os.path.exists(momentum):
        ledger = replay_program(steps, [sys.executable, "-P", "-s", momentum])
        print(f"momentum baseline FULL: {show(ledger.score())}")

    for nseg in (3, 6):
        size = len(steps) // nseg
        scores = []
        for i in range(nseg):
            ledger = replay_program(steps[i * size:(i + 1) * size], bot)
            scores.append(ledger.score()["score_pbtc"] / PBTC)
        print(f"segments x{nseg}: {[round(s, 6) for s in scores]}")

    ledger = replay_program(mirror(steps), bot)
    print(f"mirror: {show(ledger.score())}")
    ledger = replay_program(rechain(steps, list(range(len(steps) - 1, -1, -1))), bot)
    print(f"reversed: {show(ledger.score())}")

    perm_scores = []
    for perm in itertools.permutations(range(3)):
        if perm == (0, 1, 2):
            continue
        index = []
        for seg in perm:
            index += list(range(seg * 96, (seg + 1) * 96))
        ledger = replay_program(rechain(steps, index), bot)
        perm_scores.append(ledger.score()["score_pbtc"] / PBTC)
    print(f"segment permutations: min={min(perm_scores):.6f} "
          f"median={statistics.median(perm_scores):.6f} max={max(perm_scores):.6f}")

    boot = []
    for window in bootstrap_windows(steps):
        ledger = replay_program(window, bot)
        boot.append(ledger.score()["score_pbtc"] / PBTC)
    boot_sorted = sorted(boot)
    print(f"bootstrap70: median={statistics.median(boot):.6f} "
          f"p10={boot_sorted[7]:.6f} min={boot_sorted[0]:.6f} "
          f"above1={sum(1 for s in boot if s > 1.0)}/70")


if __name__ == "__main__":
    main()
