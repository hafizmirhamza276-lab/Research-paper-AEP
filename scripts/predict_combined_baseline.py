"""Expected counts under a late or stale read-back, from the decision rules alone.

    .venv/bin/python scripts/predict_combined_baseline.py

No system is run and no data is read. Each execution is a few lines of arithmetic: the
provider's 15% timeouts and 5% errors, a lease of 25 s, AEP-full's one question after 20 s
on AUTH, and B4cr's rules. The registration of phase 112 takes its predictions from here,
so agreement with the collection shows that the systems follow their rules and no more.
"""

from __future__ import annotations

import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from experiments.statistics import wilson_interval  # noqa: E402

TIMEOUT, ERROR, REPEATS = 0.15, 0.05, 2000
WAIT, KEEP_ASKING, MAX_ASKS, MAX_CALLS = 20.0, 120.0, 8, 3
CONDITIONS = {"delay10": (10.0, 0.0), "delay60": (60.0, 0.0), "stale30": (0.0, 0.3)}
#: Per class: executions crashed after a call whose outcome is not on record, and not crashed.
SHAPE = ((True, 60), (False, 30))


class Provider:
    def __init__(self, rng, delay, stale):
        self.rng, self.delay, self.stale, self.applied = rng, delay, stale, []

    def call(self, at):
        draw = self.rng.random()
        if draw < ERROR:
            return "error"
        self.applied.append(at)
        return "timeout" if draw < ERROR + (1 - ERROR) * TIMEOUT else "ok"

    def visible(self, at):
        shown = [a for a in self.applied if a <= at - self.delay]
        return len(shown[:-1] if self.applied and self.rng.random() < self.stale else shown)


def backoff(rng, asked):
    return rng.uniform(0, min(300.0, 5.0 * 2 ** (asked - 1)))


def aep(rng, provider, crashed, auth):
    if provider.call(0) == "ok" and not crashed:
        return "completed"
    at = 26.0 if crashed else 21.0
    if auth:
        if provider.visible(at):
            return "completed"
        return "silent" if provider.applied else "known not applied"
    for asked in range(1, MAX_ASKS + 1):
        if provider.visible(at):
            return "completed"
        at += backoff(rng, asked) + 1
        if at > WAIT + KEEP_ASKING:
            break
    return "ambiguous"


def b4cr(rng, provider, crashed, auth, last_look=True):
    def applied():
        return "completed" if len(provider.applied) == 1 else "silent"

    heard = provider.call(0)
    if heard == "ok" and not crashed:
        return "completed"
    since, at = 0.0, 26.0 if crashed else 5.0 if heard == "timeout" else 2.0
    calls, asked = 0 if crashed else 1, 0
    while True:
        settled, shown = at >= since + WAIT, provider.visible(at)
        if shown:
            return applied() if shown == 1 else "ambiguous"
        if not settled:
            at = since + WAIT
            continue
        if not auth:
            asked += 1
            wait = backoff(rng, asked)
            if asked >= MAX_ASKS or at + wait > since + WAIT + KEEP_ASKING:
                return "ambiguous"
            at += wait
            continue
        if calls >= MAX_CALLS:
            return "silent" if provider.applied else "known not applied"
        since, calls = at, calls + 1
        heard = provider.call(at)
        at += 5.0 if heard == "timeout" else 2.0
        if heard == "ok":
            return "ambiguous" if last_look and provider.visible(at) != 1 else applied()


def cell(rng, rule, delay, stale, **more) -> Counter:
    found: Counter = Counter()
    for auth in (True, False):
        for crashed, executions in SHAPE:
            for _ in range(executions):
                provider = Provider(rng, delay, stale)
                found[rule(rng, provider, crashed, auth, **more)] += 1
                found["applied more than once"] += len(provider.applied) > 1
    return found


def reading(first: int, second: int, n: int = 180) -> str:
    if not first or not second:
        return ("NEITHER_FAILS" if first == second else
                "ONLY_AEP_FAILS" if first else "ONLY_COMBINED_FAILS")
    (low, high), (other_low, other_high) = wilson_interval(first, n), wilson_interval(second, n)
    return ("AEP_FAILS_MORE" if low > other_high else
            "COMBINED_FAILS_MORE" if other_low > high else "BOTH_FAIL")


def main() -> int:
    rng = random.Random(1)
    for name, (delay, stale) in CONDITIONS.items():
        totals = {"AEP-full": Counter(), "B4cr": Counter(), "B4cr, no last look": Counter()}
        silent: dict[str, list[int]] = {system: [] for system in totals}
        readings: Counter = Counter()
        for _ in range(REPEATS):
            cells = (cell(rng, aep, delay, stale), cell(rng, b4cr, delay, stale),
                     cell(rng, b4cr, delay, stale, last_look=False))
            for (system, total), one in zip(totals.items(), cells):
                total.update(one)
                silent[system].append(one["silent"])
            readings[reading(cells[0]["silent"], cells[1]["silent"])] += 1
        print(f"\n{name}: " + ", ".join(
            f"{r} {k / REPEATS:.0%}" for r, k in readings.most_common()))
        for system, total in totals.items():
            ordered = sorted(silent[system])
            print(f"  {system:<20} of 180: " + ", ".join(
                f"{what} {k / REPEATS:.1f}" for what, k in sorted(total.items()) if k)
                + f"; silent, 95% range {ordered[REPEATS // 40]} to {ordered[-REPEATS // 40]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
