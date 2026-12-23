# Phase 97: record-loss cell registered and built, nothing collected (2026-12-22)

Prompt: `prompts/phase-97-record-loss-registration-2026-12-22.md`. Branch:
`phase-97-record-loss-registration`, on top of `ae957f1`. Nothing is staged or
committed. **No data was collected** and no paper file changed.

## 1. Result

| Item | State |
|---|---|
| New registration | Written: `reports/phase-report-97-record-loss-prediction-2026-12-22.md` |
| Phase 54 | Retired in the new registration. Its file is unchanged |
| Order-check change | Proposed as a patch, tested in a throwaway clone, **not applied** |
| Injector, harness, analysis | Built, with 89 tests |
| Rehearsal | Real Redis, provider and protocol code with a **simulated** device: works |
| Real device | **Not run.** It needs root. Your smoke command is the first real test |

**Smoke command, about 1 to 2 minutes, after committing (Section 6):**

```
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py smoke
```

Run it from the repository root. It ends with `RESULT: PASS` or `RESULT: FAIL`, then
`cleanup: complete`. It runs one exposed execution per arm and four controls. It
does not print the outcomes, only whether the instrument worked.

## 2. The registration

The question, arms, metrics, prediction, 30 runs of 10 executions per arm, fault
type and seed are those of phase 54. The registration lists 20 changes, each with
its reason. The ones that matter most:

* **Every execution gets its own disk, Redis and fault.** This gives 300 exposed
  executions per arm; phase 54's design would have given about 30.
* **The filesystem is unmounted and remounted before Redis restarts.**
* **Arming is proved by a refused write,** before the intent is written and again
  before the kill.
* **An AEP loss is always a result.** Phase 54 would have called "AEP loses, B3 does
  not" an instrument fault. One loss in 300 now refutes the claim, and the paper must
  say so in the abstract and the main text.
* **Failed deliveries are made up openly.** They stay in the data and are reported
  by arm. More than 30 in one arm stops the collection.

**Two points to weigh before you commit:**

1. **The result is largely expected.** Phase 96 already showed that the record is
   lost and that `WAITAOF` fails. The registration says so, and says that rehearsal
   outcomes were seen.
2. **B3's loss rate will probably be about 95%.** An execution counts only if the
   record was destroyed, so B3 loses nearly every effect that it applies. The
   registration forbids presenting this as a real-world rate.

## 3. Retiring phase 54 in the order check

**Proposal:** `reports/phase-97-order-check-proposal.patch`. It changes
`scripts/check_prereg_order.py`, its tests and `reports/prereg-blobs.json`.

Today, removing phase 54 from the table makes the check fail, because its recorded
hash would belong to no cell. The patch adds a list of retired registrations. An
entry adds conditions and removes none:

| Condition | Why |
|---|---|
| The retired file still exists and matches its recorded hash | It cannot be edited or deleted unnoticed |
| Nothing was **ever** committed under its results directory, in the whole history | "Never collected" is checked, not trusted |
| No cell still uses it | It cannot be retired and in use |
| Its replacement is registered | A registration cannot just disappear |
| It is printed on every run, with the reason | The retirement stays visible |

Dropping a registration without retiring it still fails. Seven new tests cover
these cases.

**With the patch and all files committed (tested in the clone),** the check reports
only the known phase 63 failure. Phase 54 passes every condition.

The patch contains the hash of the new registration, `d4551f04`. **If you edit the
registration, put the new hash in both fields of its entry in `prereg-blobs.json`:**

```
git hash-object reports/phase-report-97-record-loss-prediction-2026-12-22.md
```

## 4. What was built

| File | Role | Runs as |
|---|---|---|
| `scripts/record_loss_device.py` (213 lines) | Builds, fails, remounts and removes the test device | **root** |
| `scripts/control_record_loss.py` | Phase 96's script, unchanged. Issues every privileged command | **root** |
| `experiments/record_loss.py` | The cell: protocol, Redis, provider, evidence | you |
| `scripts/analyse_record_loss.py` | The registered analysis | you |
| `tests/test_record_loss.py` | 89 tests, no root or Docker | you |
| `tests/record_loss_simulation.py` | Rehearsal with a simulated device | you |

`.gitignore` gets one new rule, so that the cell's ledgers are tracked.

**The root part.** You start one command. It starts the harness as your user and then
answers six fixed words from it: `build`, `arm`, `sham`, `probe`, `cycle`, `remove`.
They take no arguments, so the harness cannot name a disk, a path or a command. The
root part refuses to run if the control script differs by one byte from the version
that passed. All of phase 96's checks, cleanup and leftover handling apply.

The privileged commands are those in the table of the phase 96 report. Root also
makes the private work directory passable (mode 0711) and gives its empty Redis
directory to your user, so that the harness can read Redis's files without root.

SHA-256 of `scripts/record_loss_device.py`:
`0c39541edf9d05e278c5c71046b5d761521d89e514718e97d71ae9c511491e46`

**Tests that fail when they should:**

| You asked for | Covered by |
|---|---|
| The fault does not land | The switch does nothing, does not last, or a write still reaches the disk. The protocol also stops before writing the intent if the switch is not proved |
| The record survives | The intent or the canary is found on the disk or in Redis |
| The arms differ in more than the barrier | The real protocol objects of both arms are compared. Changed settings, seed, provider, workload, timing, version or parts are each found. The analysis repeats this on the collected data and refuses to report |

Also tested: missing evidence counts as failure, a ledger on the failing disk is
refused, the delivery check sees neither arm nor outcome, and smoke data cannot be
analyzed as data.

## 5. Rehearsal

| Case | Result |
|---|---|
| Normal, 13 executions per arm and 8 controls | All delivered |
| The switch does nothing | Failed delivery, stopped |
| The record survives | Failed delivery, stopped |
| Both processes together, as in the smoke run | Passed, nothing left behind |

**This says nothing about `dm-flakey`, ext4 or root.** In the simulation Redis also
keeps accepting writes, which it stops doing on a failing disk.

The first rehearsal found a mistake in my check: it searched the disk for the
intent's identifier, but the protocol stores that identifier earlier, with the
encrypted request. It now searches for the intent's own status text. The
registration says that this earlier entry can survive.

**Full test suite: 3,582 passed, 37 skipped, 4 failed.** The same 4 fail on a clean
copy of `ae957f1`: three need the optional `temporalio` package and one needs run
data that is not tracked.

## 6. Time, and what to check before committing

**Estimated collection time: about 70 minutes.** The rehearsal took 6.2 to 7.0 s per
execution. The real disk steps add about 0.3 s, from the phase 96 log. The smoke run
will show the real time per execution.

**Before committing, check:**

1. **Section 9 of the registration:** what the paper will say for each result. After
   the commit it is fixed.
2. **Section 6 of the registration:** the stop limit of 30, the open make-up runs, and
   the rule that an interrupted collection is not resumed.
3. **`scripts/record_loss_device.py`:** the only new code that runs as root.
4. **The patch.** If you accept it, run
   `git apply reports/phase-97-order-check-proposal.patch`. The collection refuses to
   start without it.
5. **Do not use `git add -A`.** It would add the phase 63 file.

**Then, in this order:**

1. Commit the registration, code and applied patch.
2. Run `.venv/bin/python scripts/check_prereg_order.py`. Expect only the phase 63
   failure. Before the commit it also complains about the new registration.
3. Run the smoke command. If it fails, send me the log it names; no data is lost.
4. Collect. Save other work first: phase 96 noted that a kernel fault caused by the
   injected errors would restart WSL. Keep the machine awake.

```
sudo /usr/bin/python3 -I -B scripts/record_loss_device.py collect
```

The collection refuses to start if the registration, code or patch is uncommitted, or
if the results directory exists.

## 7. Left as it is

Phase 54's fault code in `experiments/harness/` is still there and still has the
defects that phase 95 listed. The new cell does not use it. Removing it is a separate
decision.
