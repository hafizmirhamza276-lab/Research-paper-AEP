"""SIMULATED: certified absence, before anything is built (phase 113).

    .venv/bin/python scripts/simulate_certified_absence.py --json OUT.json

Every number this prints is simulated. No system is run, no registered data are read, and
the lags, the 30% and the fault rates are choices, not measurements.

One endpoint, AUTH. A call is acknowledged, or its outcome is unknown because the reply was
lost ("timeout", applied), the server failed ("5xx", not applied) or the caller crashed
(half before sending). An unknown call is asked about at the ages in ASKS. Test j says "not
applied" if asks 0..j all did. The same asks are made about acknowledged calls (the audit),
where "not applied" is known to be wrong. An audited call counts for test j only when its
ask j is due: counting it when it is found would count the fast calls first.

A test is certified when an e-process against "false-absence rate >= ALPHA" reaches
1/DELTA. The tests are nested, so a wrong certificate of any of them needs the e-process of
the longest bad one to cross: no correction for their number, and none for the looks.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict

import numpy as np

ASKS = np.array([20., 25., 30., 40., 60., 90., 120., 180., 300., 600.])
M = len(ASKS)
TIMEOUT, ERROR, CRASH, GAP = 0.15, 0.05, 0.05, 30.0
DELTA, WINDOW, MIN_EMPIRICAL, MAX_CALLS = 0.05, 600, 20, 3
ACK, LOST, FAILED, CRASHED = 0, 1, 2, 3
NEVER = 1e12


def lag(regime, rng, n, late_half, no_reply):
    """Seconds from applied to visible, and the chance that one answer omits the call."""
    stale = 0.3 if regime == "stale 30%" else 0.0
    base = {"10 s late": 10.0, "60 s late": 60.0}.get(regime, 0.0)
    out = np.full(n, base)
    if regime == "heavy tail":
        out = 5.0 * rng.random(n) ** (-1 / 0.8)
    elif regime == "drift 5 to 60 s":
        out = np.where(late_half, 60.0, 5.0)
    elif regime == "timed-out 60 s late":
        out = np.where(no_reply, 60.0, 0.0)
    elif regime == "timed-out 1 h late":
        out = np.where(no_reply, 3600.0, 0.0)
    return out, stale


REGIMES = ["prompt", "10 s late", "60 s late", "stale 30%", "heavy tail", "drift 5 to 60 s",
           "timed-out 60 s late", "timed-out 1 h late"]


def e_process(misses, alpha):
    """Log e-value after each audited call, against 'rate >= alpha'."""
    s = np.cumsum(misses)
    n = np.arange(1, len(misses) + 1)
    parts = [np.where(s == 0, -n * math.log1p(-alpha), -np.inf) + math.log(0.5)]
    for t in (alpha / 4, alpha / 2):
        parts.append(s * math.log(t / alpha) + (n - s) * (math.log1p(-t) - math.log1p(-alpha))
                     + math.log(0.25))
    return np.logaddexp.reduce(parts)


def upper(s, n, delta):
    """Clopper-Pearson upper end by bisection."""
    lo, hi = s / n, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        tail = sum(math.comb(n, k) * mid ** k * (1 - mid) ** (n - k) for k in range(s + 1))
        lo, hi = (mid, hi) if tail > delta else (lo, mid)
    return hi


class Audit:
    """What the acknowledged calls have shown by a given time."""

    def __init__(self, issued, first_seen, alpha):
        self.issued, self.alpha = issued, alpha
        self.miss = first_seen[:, None] > np.arange(M)          # call x test
        self.sums = np.vstack([np.zeros(M, int), np.cumsum(self.miss, axis=0)])
        self.crossed = np.full(M, NEVER)
        self.calls_needed = np.full(M, -1)
        for j in range(M):
            hit = np.flatnonzero(e_process(self.miss[:, j], alpha) >= math.log(1 / DELTA))
            if len(hit):
                self.crossed[j] = issued[hit[0]] + ASKS[j]
                self.calls_needed[j] = hit[0] + 1
        self.allowed = -1
        while upper(self.allowed + 1, WINDOW, DELTA) <= alpha:
            self.allowed += 1

    def trusts(self, kind, j, now, only=False):
        """May 'not applied' of asks 0..j (or of test j only) be believed at time `now`?"""
        now = np.asarray(now, float)
        good = np.zeros(now.shape, bool)
        for i in ([j] if only else range(j + 1)):
            n = np.searchsorted(self.issued, now - ASKS[i], side="right")
            if kind == "empirical":
                good |= (n >= MIN_EMPIRICAL) & (self.sums[n, i] <= self.alpha * n)
                continue
            ok = now >= self.crossed[i]
            if kind == "window":
                start = np.maximum(n - WINDOW, 0)
                ok = ok & (self.sums[n, i] - self.sums[start, i] <= self.allowed)
            good |= ok
        return good


def stream(regime, rng, n):
    issued = np.cumsum(rng.exponential(GAP, n))
    late_half = np.arange(n) >= n // 2
    failed = rng.random(n) < ERROR
    no_reply = ~failed & (rng.random(n) < TIMEOUT)
    crashed = rng.random(n) < CRASH
    unsent = crashed & (rng.random(n) < 0.5)
    applied = ~failed & ~unsent
    cause = np.where(crashed, CRASHED, np.where(failed, FAILED, np.where(no_reply, LOST, ACK)))
    seconds, stale = lag(regime, rng, n, late_half, no_reply)
    visible = np.where(applied, rng.uniform(0.1, 2.0, n) + seconds, NEVER)
    ages = np.tile(ASKS, (n, 1))
    ages[crashed] = np.maximum(ASKS, 26.0 + 2 * np.arange(M))   # after the dead lease
    seen = (visible[:, None] <= ages) & (rng.random((n, M)) >= stale)
    first = np.where(seen.any(1), seen.argmax(1), M)
    return issued, cause, applied, ages, first, stale


def too_many(alpha, most, level=0.01):
    """For m = 0..most found calls, the count of misses that a rate of alpha rarely gives."""
    limits, pmf = [], np.array([1.0])
    for m in range(most + 1):
        tail = 1 - np.concatenate([[0.0], np.cumsum(pmf)])       # P(at least k), k = 0..m+1
        limits.append(int(np.argmax(tail <= level)))
        pmf = np.convolve(pmf, [1 - alpha, alpha])
    return np.array(limits)


def aep(kind, audit, issued, cause, applied, ages, first):
    """Final and first records of the unknown calls. kind says when absence is believed.

    "checked": every unknown call is asked about up to the last age, whatever was recorded.
    Those found are known to be applied. A test is not trusted for a cause while the found
    calls of that cause fail it more often than its certified rate explains (1% level, not
    corrected for looks). An effect found after "not applied" corrects the record.
    """
    n, rows = len(issued), np.arange(len(issued))
    verdict_at, blocked = np.full(n, M), False                   # ask at which it says absent
    if kind in ("as it is", "late look"):
        verdict_at[:] = 0
    elif kind == "wait 600 s":
        verdict_at[:] = M - 1
    elif kind == "checked":
        limits = too_many(audit.alpha, n)
        found = first < M
        known = issued + ages[rows, np.minimum(first, M - 1)]
        passes = np.ones((n, M, M), bool)                        # call, ask, test
        for c in (LOST, FAILED, CRASHED):
            mine, seen = cause == c, found & (cause == c)
            order = np.argsort(known[seen])
            times = known[seen][order]
            misses = np.vstack([np.zeros(M, int), np.cumsum(
                first[seen][order][:, None] > np.arange(M), axis=0)])
            m = np.searchsorted(times, issued[mine][:, None] + ages[mine], side="right")
            passes[mine] = misses[m] < limits[m][:, :, None]
        for j in range(M - 1, -1, -1):
            now, good = issued + ages[:, j], np.zeros(n, bool)
            for i in range(j + 1):
                certified = audit.trusts("window", i, now, only=True)
                good |= certified & passes[:, j, i]
                blocked |= bool((certified & ~passes[:, j, i]).any())
            verdict_at[good] = j
    else:
        rule = "window" if kind == "crash only" else kind
        for j in range(M - 1, -1, -1):
            verdict_at[audit.trusts(rule, j, issued + ages[:, j])] = j
        if kind == "crash only":
            verdict_at[cause != CRASHED] = M
    says_absent = first > verdict_at
    keeps_asking = kind in ("late look", "checked")
    corrected = says_absent & (first < M) & keeps_asking
    wrong_first = says_absent & applied
    stop = np.where(says_absent, verdict_at, np.minimum(first, M - 1))
    wait = ages[rows, stop]
    reads = np.minimum(first, M - 1) + 1 if keeps_asking else stop + 1
    return dict(wrong_at_first=wrong_first, silent=wrong_first & ~corrected,
                unknown=~says_absent & (first == M), right_absent=says_absent & ~applied,
                wait=wait, reads=reads, absent_wait=np.where(applied, np.nan, wait)), blocked


def b4cr(kind, audit, regime, rng, issued, cause, applied, stale, no_reply_first, late_half,
         visible_first):
    """B4cr's rules for the unknown calls; `kind` replaces only when absence is believed."""
    total = defaultdict(float)
    for i in range(len(issued)):
        start = issued[i]
        shows = [visible_first[i]] if applied[i] else []
        crashed = cause[i] == CRASHED
        age, since, calls = (26.0 if crashed else 5.0 if cause[i] == LOST else 2.0), 0.0, \
            0 if crashed else 1
        status = None

        def count(at):
            seen = sum(v <= at for v in shows)
            return seen - (seen == len(shows) and seen > 0 and rng.random() < stale)

        while status is None:
            answer, j = 0, 0
            if age < since + ASKS[0]:
                total["reads"] += 1
                answer = count(age)
            while answer == 0 and j < M:
                age = max(age, since + ASKS[j])
                total["reads"] += 1
                answer = count(age)
                if answer == 0:
                    if kind == "as it is" or (kind == "wait 600 s" and j == M - 1) or (
                            kind not in ("as it is", "wait 600 s")
                            and bool(audit.trusts(kind, j, start + age))):
                        break
                    j, age = j + 1, age + 2.0 * crashed
            if answer:
                status = "applied" if answer == 1 else "unknown"
                break
            if j == M:
                status = "unknown"
                break
            if calls >= MAX_CALLS:
                status = "absent"
                break
            calls, since = calls + 1, age
            draw = rng.random()
            if draw < ERROR:
                age += 2.0
                continue
            silent_reply = draw < ERROR + (1 - ERROR) * TIMEOUT
            extra, _ = lag(regime, rng, 1, late_half[i:i + 1], np.array([silent_reply]))
            shows.append(since + rng.uniform(0.1, 2.0) + extra[0])
            age += 5.0 if silent_reply else 2.0
            if silent_reply:
                continue
            looks = [age] if kind == "as it is" else [age, *(since + ASKS)]
            for at in looks:                                     # the last look
                total["reads"] += 1
                age, answer = at, count(at)
                if answer:
                    break
            status = "applied" if answer == 1 else "unknown"
        effects = len(shows)
        total["duplicated"] += effects > 1
        total["silent"] += (status == "applied" and effects > 1) or (
            status == "absent" and effects > 0)
        total["unknown"] += status == "unknown"
        total["wait"] += age
        total["calls"] += 1
    return total


AEP_KINDS = ["as it is", "wait 600 s", "empirical", "cumulative", "window", "crash only",
             "late look", "checked"]
B4CR_KINDS = ["as it is", "wait 600 s", "empirical", "window"]
NAMES = {"as it is": "as it is", "wait 600 s": "fixed wait 600 s", "empirical": "uncertified",
         "cumulative": "certified", "window": "certified+window",
         "crash only": "certified, crashes only", "late look": "as it is+late look",
         "checked": "certified+window+check"}


def run(regime, alpha, calls, repeats, seed):
    rng = np.random.default_rng([seed, REGIMES.index(regime), int(alpha * 1000)])
    sums = defaultdict(lambda: defaultdict(float))
    needed, theta, bad, unknown_calls, audit_reads = [], np.zeros(M), 0, 0, 0
    theta_unknown, applied_unknown = np.zeros(M), 0
    acked = 0
    ran = []
    for _ in range(repeats):
        state = rng.bit_generator.state
        issued, cause, applied, ages, first, stale = stream(regime, rng, calls)
        after = rng.bit_generator.state
        # The same draws again, for the visibility times B4cr needs.
        rng.bit_generator.state = state
        gaps = rng.exponential(GAP, calls)
        assert np.allclose(np.cumsum(gaps), issued)
        failed = rng.random(calls) < ERROR
        no_reply = ~failed & (rng.random(calls) < TIMEOUT)
        rng.random(calls), rng.random(calls)
        late_half = np.arange(calls) >= calls // 2
        seconds, _ = lag(regime, rng, calls, late_half, no_reply)
        visible = rng.uniform(0.1, 2.0, calls) + seconds
        rng.bit_generator.state = after

        ok = cause == ACK
        audit = Audit(issued[ok], first[ok], alpha)
        ran.append(audit)
        acked += ok.sum()
        theta += audit.miss.sum(0)
        audit_reads += (np.minimum(first[ok], M - 1) + 1).sum()
        needed.append(audit.calls_needed)
        u = ~ok
        unknown_calls += u.sum()
        theta_unknown += (first[u & applied][:, None] > np.arange(M)).sum(0)
        applied_unknown += (u & applied).sum()
        for kind in AEP_KINDS:
            got, was_blocked = aep(kind, audit, issued[u], cause[u], applied[u], ages[u], first[u])
            row = sums["AEP " + NAMES[kind]]
            for key, value in got.items():
                row[key] += np.nansum(value)
            row["absent"] += (~applied[u]).sum()
            row["blocked"] += was_blocked
        for kind in B4CR_KINDS:
            got = b4cr(kind, audit, regime, rng, issued[u], cause[u], applied[u], stale,
                       no_reply[u], late_half[u], visible[u])
            row = sums["B4cr " + NAMES[kind]]
            for key, value in got.items():
                row[key] += value
    theta /= acked
    theta_unknown /= applied_unknown
    stationary = "drift" not in regime
    for audit in ran:
        bad += bool(stationary and any(audit.crossed[j] < NEVER and theta[j] > alpha
                                       for j in range(M)))
    total = calls * repeats
    systems = {}
    for name, row in sums.items():
        audits = any(w in name for w in ("uncertified", "certified"))
        out = {
            "silent_per_1000_calls": 1000 * row["silent"] / total,
            "declared_unknown_per_1000_calls": 1000 * row["unknown"] / total,
            "extra_reads_per_call": (row["reads"] + audits * audit_reads) / total,
            "mean_wait_s_per_unknown_call": row["wait"] / unknown_calls}
        if name.startswith("AEP"):
            out["wrong_when_first_recorded_per_1000"] = 1000 * row["wrong_at_first"] / total
            out["mean_wait_s_true_absence"] = row["absent_wait"] / row["absent"]
            out["share_of_streams_where_check_blocked"] = row["blocked"] / repeats
        else:
            out["duplicated_per_1000_calls"] = 1000 * row["duplicated"] / total
        systems[name] = {k: round(float(v), 3) for k, v in out.items()}
    needed = np.array(needed)
    return {
        "simulated": True, "regime": regime, "alpha": alpha, "delta": DELTA,
        "streams": repeats, "calls_per_stream": calls,
        "unknown_calls_per_1000": round(1000 * unknown_calls / total, 1),
        "false_absence_rate_acknowledged": [round(float(x), 5) for x in theta],
        "false_absence_rate_unknown_applied": [round(float(x), 5) for x in theta_unknown],
        "warm_up": {f"{ASKS[j]:.0f} s": {
            "certified_in_share_of_streams": round(float((needed[:, j] > 0).mean()), 3),
            "median_acknowledged_calls": (float(np.median(needed[needed[:, j] > 0, j]))
                                          if (needed[:, j] > 0).any() else None)}
            for j in range(M)},
        "streams_with_a_wrong_certificate": bad / repeats if stationary else None,
        "systems": systems}


def boundary(alpha, repeats, looks, seed):
    """A test that is slightly too bad: how often is it ever trusted, looking all the time?"""
    rng = np.random.default_rng([seed, 99])
    ever = defaultdict(int)
    n = np.arange(1, looks + 1)
    for _ in range(repeats):
        x = rng.random(looks) < 1.2 * alpha
        s = np.cumsum(x)
        ever["e-process"] += bool((e_process(x, alpha) >= math.log(1 / DELTA)).any())
        ever["empirical rate <= alpha, after 20"] += bool(((s <= alpha * n) & (n >= 20)).any())
    return {"simulated": True, "true_rate": 1.2 * alpha, "alpha": alpha, "looks": looks,
            "streams": repeats, "share_ever_trusted": {k: v / repeats for k, v in ever.items()}}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--calls", type=int, default=2000)
    parser.add_argument("--repeats", type=int, default=100)
    parser.add_argument("--seed", type=int, default=113)
    parser.add_argument("--json")
    args = parser.parse_args()
    results = {"label": "SIMULATED. No system was run.", "asks_s": ASKS.tolist(),
               "rates": {"timeout": TIMEOUT, "error": ERROR, "crash": CRASH, "gap_s": GAP},
               "seed": args.seed, "cells": [], "boundary": []}
    for alpha in (0.01, 0.05):
        results["boundary"].append(boundary(alpha, 1000, 5000, args.seed))
        print("SIMULATED boundary", results["boundary"][-1])
        for regime in REGIMES:
            cell = run(regime, alpha, args.calls, args.repeats, args.seed)
            results["cells"].append(cell)
            print(f"\nSIMULATED  {regime}  alpha={alpha}  wrong certificates: "
                  f"{cell['streams_with_a_wrong_certificate']}")
            print("  false absence, acknowledged:", cell["false_absence_rate_acknowledged"])
            print("  false absence, unknown     :", cell["false_absence_rate_unknown_applied"])
            print("  warm-up:", {k: (v["certified_in_share_of_streams"],
                                     v["median_acknowledged_calls"])
                                 for k, v in cell["warm_up"].items()})
            for name, row in cell["systems"].items():
                print(f"  {name:<32}", " ".join(f"{k.split('_per')[0]}={v}"
                                                for k, v in row.items()))
    if args.json:
        with open(args.json, "w") as handle:
            json.dump(results, handle, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
