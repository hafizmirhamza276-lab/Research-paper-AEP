# Phase 111: engine pilot

**Status: run by the author on 2026-12-30. Results in section 6, decision in section 9.**
Sections 1 to 5, 7 and 8 are as written before the run.
Exploratory pilot, not registered. Nothing from it goes into the paper.

Question: after a workflow engine loses its own unflushed records, does it repeat a
non-idempotent external call that already took effect, *where a plain process crash
would not*?

## 1. Related work: not done before, as far as I found, but close

I found no measurement of repeated external effects in a durable-execution or
agent-workflow engine under storage record loss or power loss. The stop rule was not met.
The process-crash half **has** been done, on these same engines.

Pages opened:

| source | what it measured | storage or power loss |
|---|---|---|
| [crash-resume-bench](https://github.com/siddharthgaur1/crash-resume-bench) | Repeated charges after SIGKILL: LangGraph 1.3.6, Pydantic AI on DBOS 3.9.0, Burr | "Power loss is not tested." |
| [Rewind](https://github.com/Pavanitha09/rewind) | Repeated refunds after process crashes: LangGraph, Temporal, DBOS | README and benchmark notes describe process kills and freezes only |
| [Resume Means Resume](https://arxiv.org/abs/2608.03836) | Resume semantics after SIGKILL: five frameworks, and DBOS 2.27.0 | Assigns power loss and fsync reordering to other literature |
| [Jepsen: Orkes Conductor 5.3.2](https://jepsen.io/analyses/orkes-conductor-5.3.2) | A workflow engine under kills, pauses, partitions. Lost workflows when Redis nodes were killed or partitioned | "We did not test Postgres data loss, but it seems reasonable to assume similar effects." |
| [Idempotency Is Not Recovery](https://arxiv.org/abs/2611.23353) | Repeated effects in the authors' own agent runtime, ten fault classes | Says its tests are "not equivalent to arbitrary power-loss" experiments |
| [Promptly Crashed](https://arxiv.org/abs/2612.18011) | Power loss, for files that coding agents write | Yes, but no workflow engine and no external effect |

The last one is the closest in idea. Its pattern T1 is an agent that acts on a write that
is visible but not yet durable; after a power failure the action stays and its trigger is
gone. That is our mechanism, applied to files shared between agents.

Limits of the search: arXiv, Hacker News, GitHub, Crossref and the Jepsen index
answered. DuckDuckGo refused, Semantic Scholar refused, OpenAlex answered only in part.
"I found none" is not "there is none".

## 2. What the engines promise, and on what

Versions: DBOS 3.9.0, LangGraph 1.3.6 with langgraph-checkpoint-sqlite 3.2.0, Python
3.12.16, SQLite 3.55.0, PostgreSQL 17.12 (image pinned by digest). The full list is in
`experiments/engine_pilot/requirements.txt`.

**DBOS.** The documentation says a step runs at least once, and also: "once a step has
completed, it will never be re-executed"
([workflows](https://docs.dbos.dev/python/tutorials/workflow-tutorial)). Steps should be
idempotent ([architecture](https://docs.dbos.dev/architecture)). I searched its full
documentation text for `fsync` and `synchronous_commit` and found neither.

* With no database URL, DBOS uses SQLite (`_dbos_config.py`). It sets no journal mode and
  no `synchronous`, so SQLite's own defaults apply: rollback journal, `FULL`.
* SQLite documents what that means
  ([pragma](https://www.sqlite.org/pragma.html#pragma_synchronous)): without `EXTRA`, "a
  single transaction that commits right before a power loss might get rolled back".
* **DBOS itself says at start-up that this SQLite database "is for development and
  testing".** A duplicate there would be real, but not a production claim.

**LangGraph.** `durability` defaults to `"async"`; `"sync"` and `"exit"` exist
([checkpointers](https://docs.langchain.com/oss/python/langgraph/checkpointers)). Nodes
are at-least-once and side effects must be made idempotent
([fault tolerance](https://docs.langchain.com/oss/python/langgraph/fault-tolerance)). Its
SQLite saver sets WAL mode and leaves `synchronous` at `FULL`, which flushes every commit.

## 3. Setup

A workflow has two steps. `charge` sends one POST to the existing mock API, with no
idempotency key. `notify` does nothing. The mock's ledger is outside the failing device
and is the only source for the number of effects.

| name | configuration |
|---|---|
| dbos-default | no URL: SQLite, rollback journal, `FULL` |
| dbos-weaker | PostgreSQL, `synchronous_commit=off` |
| dbos-strongest | PostgreSQL as shipped: `synchronous_commit=on`, `fsync=on` |
| langgraph-default | SQLite, WAL, `FULL`, durability not given (`async`) |
| langgraph-weaker | the same with `synchronous=NORMAL` |
| langgraph-strongest | `synchronous=EXTRA`, `durability="sync"` |

PostgreSQL's shipped setting is already the strongest one for a single server, so it is
listed once. Each execution checks the settings through the engine's own connection.

**Where the fault falls**

* `in_step`: the effect was applied and the step has not returned. Every engine documents
  that it repeats the step here. **A duplicate here is not a finding.**
* `after_commit`: the next step is running, and a second connection sees the completion
  record. The question is about this point only.

**Faults**

* `crash`: SIGKILL to the application; the database is stopped cleanly. **Control (a).**
* `loss`: the device refuses every write from that moment, with no flush first. Then the
  application and the database are killed and the filesystem is mounted again.
* `certain_loss`: writes are refused before `charge` returns, so its record cannot become
  durable, and the engine goes on. **Control (b).**
* `server_crash`, for `dbos-weaker` only: SIGKILL to PostgreSQL as well, no device fault.
  PostgreSQL documents that this alone can lose asynchronous commits. Without this cell,
  that loss could be mistaken for an effect of power loss.

That makes 19 cells of 20 executions: 380. Each round runs every cell once, in an order
fixed by seed 20261230. Every execution gets a new filesystem and database.

An execution counts as delivered only if the device, a flushed file and an unflushed file
behaved as they should. That rule never looks at the engine's record or at the number of
effects after recovery. Undelivered executions are counted and not replaced.

**DBOS recovers by itself at start-up. LangGraph does not:** the application must call
`invoke(None, config)`, its documented way. The worker does so.

## 4. What was checked without root

* A self-test ran all 19 cells once with both real engines, and all were delivered. It uses a
  directory instead of a device, and imitates a loss by restoring an older copy. That
  ignores fsync, so **its counts are not results**. It shows that the harness notices a
  lost record and a repeated effect.
* It exposed one fault in the harness, now fixed: `docker kill` took 383 ms, longer than
  PostgreSQL's 200 ms delay before late writes. The signal is now sent directly.
* The root script refuses to start without root, and its read-only preflight passes.
* The 35 new tests pass. The existing record-loss tests also pass.
* **Not checked: anything that needs the device.** `smoke` is the first real test of that.

## 5. Commands for the author

Read `scripts/engine_pilot_device.py` first. It holds every root step. It loads
`record_loss_device.py` and `control_record_loss.py`, unchanged and pinned by SHA-256. It
touches only:

* a 256 MiB file in a new `/var/tmp/aep-p111-*` directory, one loop device over it, the
  device `aep-p111-flakey`, and one mount in that directory
* the container `aep-p111-postgres`
* the kernel module `dm_flakey`, unloaded afterwards if the script loaded it
* a log in `.scratch/phase-111`

The environment and the image are already on this machine. To make them again:

```bash
cd /home/demo_account/aep
uv venv --python 3.12 .scratch/phase-111/venv
uv pip install --python .scratch/phase-111/venv/bin/python -r experiments/engine_pilot/requirements.txt
docker pull postgres@sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325
```

Then, in this order:

```bash
# 1. Every cell once. Go on only if it prints "Controls: both passed" and "cleanup: complete".
sudo /usr/bin/python3 -I -B scripts/engine_pilot_device.py smoke

# 2. The pilot, 20 per cell.
sudo /usr/bin/python3 -I -B scripts/engine_pilot_device.py pilot

# 3. The table again, without root, from the directory that step 2 printed.
.venv/bin/python -m experiments.engine_pilot.table .scratch/phase-111/pilot-<time>
```

The pilot is 20 times the smoke run. The self-test took 1 min 48 s for one round without
the device steps, so expect clearly more than 36 minutes. Keep the computer awake: the
harness stops if it was suspended. `.scratch` is not in git; copy the session directory if
you want to keep it.

## 6. Results

Session `pilot-20261230T102615Z`: 380 executions, all delivered, in about 38 minutes. The script
removed everything it had made ("cleanup: complete").

| configuration | point | fault | run | delivered | record lost | effect applied twice or more | workflow unknown after restart |
|---|---|---|---|---|---|---|---|
| dbos-default | after_commit | crash | 20 | 20 | 0 | 0 | 0 |
| dbos-default | after_commit | loss | 20 | 20 | 20 | 20 | 0 |
| dbos-weaker | after_commit | crash | 20 | 20 | 0 | 0 | 0 |
| dbos-weaker | after_commit | loss | 20 | 20 | 20 | 20 | 0 |
| dbos-strongest | after_commit | crash | 20 | 20 | 0 | 0 | 0 |
| dbos-strongest | after_commit | loss | 20 | 20 | 0 | 0 | 0 |
| langgraph-default | after_commit | crash | 20 | 20 | 0 | 0 | 0 |
| langgraph-default | after_commit | loss | 20 | 20 | 0 | 0 | 0 |
| langgraph-weaker | after_commit | crash | 20 | 20 | 0 | 0 | 0 |
| langgraph-weaker | after_commit | loss | 20 | 20 | 20 | 20 | 0 |
| langgraph-strongest | after_commit | crash | 20 | 20 | 0 | 0 | 0 |
| langgraph-strongest | after_commit | loss | 20 | 20 | 0 | 0 | 0 |
| dbos-weaker | after_commit | server_crash | 20 | 20 | 20 | 20 | 0 |
| dbos-default | in_step | crash | 20 | 20 | none was written | 20 | 0 |
| dbos-default | in_step | loss | 20 | 20 | none was written | 20 | 0 |
| langgraph-default | in_step | crash | 20 | 20 | none was written | 20 | 0 |
| langgraph-default | in_step | loss | 20 | 20 | none was written | 20 | 0 |
| dbos-weaker | after_commit | certain_loss | 20 | 20 | 20 | 20 | 0 |
| langgraph-weaker | after_commit | certain_loss | 20 | 20 | 20 | 20 | 0 |

Controls: both passed.
Time from the point to a refused write: 10.5 to 60.6 ms.

**The answer to the pilot's question is yes, in three of the six configurations.** At
`after_commit`, `dbos-default`, `dbos-weaker` and `langgraph-weaker` repeated the effect in 20 of
20 executions under `loss` and in 0 of 20 under `crash`. `dbos-strongest`, `langgraph-default` and
`langgraph-strongest` repeated it in 0 of 20 under both.

* For `dbos-weaker` power loss is not needed: `server_crash` gave the same 20 of 20.
* The `in_step` duplicates are documented at-least-once behaviour, not a finding.
* No effect was applied more than twice, and no workflow was forgotten.

**Checked against the raw records, not only the printed table:**

* Effects were counted again from the mock's ledger: 580 applied calls for 380 executions, 180
  with one and 200 with two. All 380 agree with the harness, and the ledger's separate event log
  has the same 580 call ids.
* The 260 SQLite databases saved before recovery were opened again. The completion record is
  present or missing exactly as reported.
* The root log shows 200 switches to refused writes, the number of `loss` and `certain_loss`
  executions.
* **Not checked independently:** the 120 PostgreSQL executions have no saved database. Their
  "record lost" rests on the harness's own query. Their effect counts are from the ledger.

The cause in `dbos-default` fits SQLite's documented rollback of the last commit (section 2). It
was inferred, not observed: the harness did not record whether a journal file was left.

The records that reproduce this table are in `reports/phase-111-engine-pilot-data/`. Its README
says why they are not under `reports/raw/`.

## 7. How to read the table

The finding, if there is one, is the difference between `loss` and `crash` at
`after_commit` in the same configuration.

| what the table shows | what it means |
|---|---|
| duplicates at `in_step` | documented at-least-once behaviour; nothing new |
| duplicates in a weaker cell under `loss`, none under `crash` | loss does add something, but SQLite or PostgreSQL documents the lost commit. New is only that the engine turns it into a repeated effect |
| `dbos-weaker`: `server_crash` similar to `loss` | power loss is not needed; a database crash is enough |
| duplicates in `dbos-default` under `loss`, none under `crash` | the strongest possible outcome: a default setting breaks "never re-executed". SQLite documents the cause, and DBOS calls this database a development one |
| duplicates in a strongest cell, or in `langgraph-default`, under `loss` | not expected from the documentation. Suspect the instrument first |

## 8. Threats to validity

* Refused writes are not a power cut. The software can see the errors. It is killed
  soon after, and the table gives the time to the switch.
* The device is a file on a virtual disk under WSL2, with ext4 only. No drive cache is
  tested.
* The timing is the worst case on purpose: the fault comes as soon as the next step has
  started. **Counts say that it can happen, not how often it would.** PostgreSQL and ext4
  write late records by themselves after a short time, and a slow next step closes the window.
* The filesystem is settled one second into `charge`. Without that, a loss could remove
  the whole workflow, and nothing would be repeated because nothing would be recovered.
* LangGraph's `async` window before the checkpoint is written is not tested here.
  crash-resume-bench measured it with a plain crash.
* One two-step workflow, one process, one version of each engine. LangGraph's
  PostgreSQL saver was not tested.
* `dbos-default` differs from the other DBOS cells in the database, not only in a setting.
* 20 executions with 0 duplicates do not show that there are none.

## 9. GO / NO-GO

**GO by the rule, and a narrow one.** Both controls passed, and `dbos-default`, a default
configuration, repeated the effect at `after_commit` in 20 of 20 executions under `loss` and in 0
of 20 under `crash`.

It is narrow because `dbos-default` is the only cell that gives it. DBOS calls that database "for
development and testing", and SQLite documents the lost commit. With the database DBOS recommends
for production, as shipped, the count was 0 of 20. The other two configurations that failed are
weaker settings, which the rule does not count.

**This GO is not a recommendation to run a full study.** The last paragraph below, written before
the run, asks for a production default that fails. Phase 111b looked for one:
`reports/phase-report-111b-engine-survey-2026-12-30.md`.

The rule, written before any counts were seen:

* **GO** only if both controls pass *and* a default or strongest configuration repeats
  the effect at `after_commit` under `loss` and not under `crash`.
* **NO-GO** if only the weaker settings do. The databases document that loss, and the
  process-crash work already makes the point about idempotency keys.
* **NO-GO** if nothing differs from `crash`.
* **Neither** if a control fails: repair the instrument first.

**My expectation from the documentation alone, before the run, was NO-GO or a narrow GO.** The only cell
that seems able to give a GO is `dbos-default`, and its weight is limited by DBOS's own
"development and testing" notice. A full study would then need a production default that
fails, and the documentation of these two engines does not point to one.
