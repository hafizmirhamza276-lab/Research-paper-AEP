# Phase 111b: which engines can lose a completed step, and is it worth a full study?

**Recommendation: stop. Do not run a full study.** Exploratory, not registered. Nothing here goes
into the paper.

1. **The theory is known.** Published work and PostgreSQL's own manual already describe this
   failure (section 3).
2. **The PostgreSQL-backed setups hold.** Temporal, Airflow and DBOS on PostgreSQL inherit a flush
   at every commit. The pilot lost nothing in that configuration (0 of 20).
3. **Where a production setup can lose a completed step, power loss is rarely the point.** Either a
   plain process crash is enough, or every replica must fail at once, or the documentation already
   states the loss.

The pilot's rule gave GO, on one configuration that its vendor calls a development one. The same
section, written before the run, says that a full study would need a production default that fails.
I found no engine that meets that cleanly.

**Two findings may deserve a report to the maintainers** (section 2). I read both in source code
and did not run either.

## 1. The survey

Read on 2026-12-30: official documentation, and source at the release named. "Lost" means that the
engine acknowledged a step as complete and the record is gone after a power loss. A disk that
ignores flushes is not considered.

| engine | production store | lost on power loss? | is a process crash enough? |
|---|---|---|---|
| Temporal 1.33.0 | PostgreSQL or MySQL | No, by the database's default | No |
| Temporal 1.33.0 | Cassandra | **Yes**, if all replicas that answered fail within about 10 s | No |
| Restate 1.8.2, one node | its own log | No, flushed before the acknowledgement | No |
| Restate 1.8.2, cluster | its own log, flush turned off as recommended | **Yes**, if all copies fail together | No |
| Hatchet 0.123.4 | PostgreSQL, with RabbitMQ as the default queue | **Yes**, from source | Probably, if RabbitMQ crashes |
| Hatchet 0.123.4 | PostgreSQL also as the queue | No, by the database's default | No |
| Inngest 1.60.0, self-hosted | Redis inside the server process | **Yes** | **Yes** |
| Inngest 1.60.0, self-hosted | external Redis, as in its example | **Yes** | **Yes** |
| Prefect 3.9.9 | PostgreSQL for the server; result files for skipping work | **Yes**, for local result files | No |
| Airflow 3.4.1 | PostgreSQL or MySQL | No, by the database's default | No |
| Celery 5.7.0 | RabbitMQ is the default broker | Not confirmed | Not confirmed |
| Celery 5.7.0 | Redis broker, Redis defaults | **Yes** (inferred) | **Yes** (inferred) |
| BullMQ 6.9.9 | Redis with the recommended append-only file | **Yes**, about the last second | No |
| BullMQ 6.9.9 | Redis with Redis's own defaults | **Yes** | **Yes** |

### What each engine promises, and the evidence

**Temporal**
* Promise: "completed Activities will not re-execute as part of a Workflow Replay", but an Activity
  "may be executed multiple times", so make it idempotent
  ([activity definition](https://docs.temporal.io/activity-definition)).
* SQLite is "only for development and testing"
  ([persistence](https://docs.temporal.io/temporal-service/persistence)).
* Cassandra ships with `commitlog_sync: periodic` and 10,000 ms, where writes "may be acked
  immediately"
  ([cassandra.yaml](https://raw.githubusercontent.com/apache/cassandra/cassandra-5.0/conf/cassandra.yaml)).
  Temporal's default consistency is `LOCAL_QUORUM` (`gocql/consistency.go`).
* I found no Temporal advice on this setting in the pages I opened.

**Restate**
* Promise: once the step's record is replicated, it "won't be re-executed"
  ([architecture](https://docs.restate.dev/references/architecture)). Its agent guide goes further:
  "Side effects are executed exactly once"
  ([durable agents](https://docs.restate.dev/ai/patterns/durable-agents)).
* By default every log server flushes before it acknowledges, and replication is 1 (source). With
  two or more copies the documentation recommends turning the flush off, and says exactly what can
  then be lost ([clusters](https://docs.restate.dev/server/clusters)).

**Hatchet**
* Promise: a workflow "can be retried without re-executing succeeded parts"
  ([DAGs](https://docs.hatchet.run/v1/directed-acyclic-graphs)), "without re-running any of the
  previous steps or duplicating any work"
  ([durable execution](https://docs.hatchet.run/v1/durable-execution)).
* `SERVER_MSGQUEUE_KIND` defaults to `rabbitmq`
  ([options](https://docs.hatchet.run/self-hosting/configuration-options)).
* The rest is in section 2.

**Inngest**
* Promise: a step "doesn't run again once it succeeds"
  ([how functions are executed](https://www.inngest.com/docs/learn/how-functions-are-executed)). A
  step should still be idempotent, because it can succeed before its result is saved.
* By default, the queue and the run state are in an in-memory Redis
  ([self-hosting](https://www.inngest.com/docs/self-hosting)). The command's help text still says
  "[Beta]". Inngest's hosted service was not examined.
* The example with an external Redis uses the plain `redis:7-alpine` image with no persistence
  options, so Redis's defaults apply: snapshots only.

**Prefect**
* Promise: with a transaction key, "your code is executed only once"
  ([transactions](https://docs.prefect.io/v3/advanced/transactions)).
* That record is a result file, by default under `~/.prefect/storage`. The code that writes it has
  no fsync (`filesystems.py`). Result files are off by default, but a transaction key turns the
  record on.
* The server's default SQLite is set to WAL with `synchronous = NORMAL`
  (`database/configurations.py`), the setting that lost 20 of 20 in the pilot's
  `langgraph-weaker`. Prefect calls PostgreSQL "best for production use"
  ([server](https://docs.prefect.io/v3/concepts/server)).

**Airflow**
* No promise of non-repetition found. Tasks "should produce the same outcome on every re-run"
  ([best practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)).
* Its default SQLite is "for testing purposes only"
  ([production deployment](https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/production-deployment.html)).
* A task that loses its heartbeat is marked failed, or retried if it has retries left
  ([tasks](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/tasks.html)). The
  default number of retries is 0 (`config.yml`), so by default it would not repeat.

**Celery**
* Promise: by default the message is acknowledged before the task runs, "so that a task invocation
  that already started is never executed again"
  ([tasks](https://docs.celeryq.dev/en/stable/userguide/tasks.html)).
* With Redis, its documentation says that survival "depends entirely on how the server's
  persistence is configured"
  ([Redis](https://docs.celeryq.dev/en/stable/getting-started/backends-and-brokers/redis.html)). It
  speaks of losing queued tasks. That a lost acknowledgement brings a started task back is my
  inference.

**BullMQ**
* Promise: at least once only. A job "can be processed again", so make it idempotent
  ([introduction](https://docs.bullmq.io/)).
* It recommends the append-only file, and says one second per write "is enough for most
  applications" ([production](https://docs.bullmq.io/guide/going-to-production)).

**The stores**
* PostgreSQL waits for the flush by default
  ([asynchronous commit](https://www.postgresql.org/docs/current/wal-async-commit.html)).
* MySQL 8.4 source sets `innodb_flush_log_at_trx_commit` to 1 by default. Its manual refused my
  request, so what 1 means is from memory.
* Redis 7.4 ships with `appendonly no` and, once that is on, `appendfsync everysec`
  ([redis.conf](https://raw.githubusercontent.com/redis/redis/7.4/redis.conf)). With snapshots
  only, a `kill -9` loses the latest writes; with `everysec`, "you may lose 1 second of data"
  ([persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)).

### Not confirmed

* **Nothing in this survey was run.** Every "yes" is a reading of documentation or source.
* **The process-crash column.** Only the Redis snapshot, PostgreSQL and Restate entries follow from
  statements I read. The others are inferred from where the record sits when the process dies.
* That Temporal and Airflow answer the worker only after the database has committed. I did not trace
  it.
* Celery on RabbitMQ. I found no statement on whether a consumer's acknowledgement survives a
  broker crash.
* What each engine does *after* the loss. A lost record can mean a repeated step, a failed run or a
  forgotten run. Only DBOS and LangGraph were observed.
* Managed databases and hosted versions of these engines.

## 2. Two findings that are not about power loss

**Inngest: the documented snapshots seem to be switched off.** The documentation says that queue and
state snapshots are "periodically saved to the SQLite database, including prior to shutdown". The
code for this exists, but it runs only if an option is set, and in 1.60.0 nothing sets it. In
releases 1.0.0 to 1.8.0 that I checked, the start command did set it, to 60 seconds. In the eight
later releases I checked, from 1.10.0 (July 2025) to 1.60.0, nothing does. If this reading is right,
any restart of a default self-hosted server loses all unfinished runs. They would be forgotten, not
repeated.

**Hatchet: a completed step is acknowledged before anything is known to be stored.** The server
answers the worker after publishing the completion to the queue (`handleTaskCompleted`). With
RabbitMQ, the source says of that publish: "confirms are off, so a nil error means the frames were
written, not that the broker accepted them" (`rabbitmq.go`). RabbitMQ says that without confirms a
node can lose even persistent messages
([confirms](https://www.rabbitmq.com/docs/confirms)). I did not trace what Hatchet does next. Its
default number of retries is 0, so a repeat is not certain.

Both can be tested without root and without a failing device: start the server, finish one step, kill
the process, restart.

## 3. Is there anything new in the theory? No

| source | what it already says |
|---|---|
| Strom and Yemini 1985 | Named as the origin of the output commit problem by the survey below. **I read only its abstract**; the full text was not accessible |
| [Elnozahy et al. 2002](https://www.cs.utexas.edu/~lorenzo/papers/SurveyFinal.pdf), section 2.3 | Before sending output, a system "must ensure that the state from which the message is sent will be recovered despite any future failure". Its example is a cash machine |
| [Lowell et al. 2000](https://www.usenix.org/legacy/events/osdi00/full_papers/lowell/lowell.pdf) | States this as the Save-work theorem. It allows repeated output on purpose, because "guaranteeing no duplication is very hard" |
| [Nightingale et al. 2006](https://web.eecs.umich.edu/~pmchen/papers/nightingale06.pdf) | Durability should be defined by "the output seen by the outside world". Holds back output until the writes it depends on are on disk, and cites output commit |
| [Netherite, 2022](https://www.vldb.org/pvldb/vol15/p1591-burckhardt.pdf), 3.3.3 and 6.1 | **The closest.** A workflow engine that starts the next step before the last one is persisted "can lead to a reexecution of external effects belonging to more than one transition" |
| [libDSE, 2024](https://arxiv.org/abs/2412.13314) (abstract) | Durable execution that skips synchronous persistence and repairs the state after a failure |
| [PostgreSQL manual](https://www.postgresql.org/docs/current/wal-async-commit.html) | Asynchronous commit "should not be used if the client will take external actions relying on the assumption that the transaction will be remembered" |

**The pilot did not violate output commit in the strict sense.** The state before the charge was on
disk when the charge was sent, which is all the rule asks. What broke is a different promise: the
engine treated the step as finished before the record of it was durable. Netherite's sentence covers
that case.

A strict violation needs a second external call that depends on the lost result of the first, for
example a receipt that quotes a charge number which no longer exists after recovery. The pilot's
second step makes no call, so this was not tested. The rule already predicts it.

**What would be new is only empirical:**

* Counts of repeated external effects in real engines under record loss. I still know of no earlier
  measurement, within the search limits stated in the phase 111 report.
* A table that sets each engine's promise beside its store's default. Useful to practitioners, but a
  survey and not a result.

Recent work I opened does not change this. *Promptly Crashed* studies power loss, but for files that
agents write. *Resume Means Resume* and *Idempotency Is Not Recovery* leave power loss out.
[Evidence-Guided Recovery](https://arxiv.org/abs/2610.41453) treats uncertain tool outcomes, and its
abstract does not mention storage loss.

## 4. Recommendation

**Stop.** A full study would confirm documented database behaviour through one more layer. A reviewer
could answer it with the PostgreSQL sentence above. The strongest cases in the survey need no power
loss, and repeated effects after a process crash have already been measured by others.

**What would change my mind:** an engine whose recommended production setup loses an acknowledged step
on a single machine's power loss, survives a process crash, and promises without qualification that
the step will not repeat. The nearest are:

| candidate | why it falls short |
|---|---|
| Prefect, transaction key with local files | Strong promise and no fsync, but local files on one machine are hardly a production setup |
| BullMQ, append-only file | Recommended for production, but it promises only "at least once" and states the one-second window |
| Restate cluster, flush off | Strong promise, but needs all copies to fail together, and says so |
| Temporal on Cassandra | The same, and the setting belongs to Cassandra |

**If you decide to continue anyway,** I would take these three, in this order:

1. **BullMQ on Redis with the append-only file.** The only recommended production setup here where
   one machine's power loss matters and a process crash does not. The existing Redis rig fits it.
2. **Prefect with a transaction key.** The clearest promise against an unflushed file.
3. **Restate on one node, as the control that should hold.** It flushes before it acknowledges.

I would leave out Temporal, Airflow and DBOS on PostgreSQL: `dbos-strongest` already stands for that
store. I would also leave out Inngest and Hatchet, where a process kill is the right test.

**Decided by the author, 2026-12-30**

* The engine study stops here.
* The two findings in section 2 are not tested. They remain readings of source code, unconfirmed.
* The pilot is left out of the anonymous supplement: `scripts/build_anonymous_supplement.py` excludes
  its code, tests, device script, data, reports and prompt, and
  `tests/test_anonymous_supplement_sieve.py` checks it.
