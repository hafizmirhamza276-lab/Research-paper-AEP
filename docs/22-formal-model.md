# AEP System Model, Failure Model, and Protocol Properties

**Document:** `docs/22-formal-model.md`
**Phase:** written in Phase 1A of `PAPER_ROADMAP.md` (§1); revised in Phase 1B
(`PAPER_ROADMAP.md:55-71`) after the four correctness fixes landed; citation
paths re-pointed in Phase 2A when the package was renamed.
**Status:** Descriptive model of the code as committed. Not a specification of
intended future behaviour.
**Sources read to produce this document:** `docs/01-hld.md`,
`docs/02-tech-design.md`, `docs/06-phase2-design.md`, and every module in
`aep_core/core/`.

---

## 0. How to read this document

Three rules govern every statement below.

1. **Every claim about system behaviour cites the enforcing artifact as
   `file:line`.** A claim without a citation is a definition, an assumption, or
   an explicitly labelled non-claim.
2. **Where the code does not enforce a property, this document says so.** The
   repository's own audit history (`docs/07-phase2-gap-audit.md:17-42`)
   records that earlier internal reports asserted properties the code did not
   have. §5 is the list of things that are *designed* in
   `docs/06-phase2-design.md` but *not enforced* in `aep_core/core/`.
3. **"Enforced" means a code path rejects the violation**, not that a
   convention exists. Where a property holds only because one particular
   caller sequences operations correctly, this document labels it *path
   discipline*, not *invariant*.

Line numbers refer to the repository state in which this revision was written.
Every `file:line` citation in this document is machine-checked in CI by
`scripts/validate_citations.py`, which fails the build if a cited path stops
existing or a cited line falls outside the file. Range validity is all that
check proves; semantic correctness rests on the per-anchor evidence recorded
in the phase reports.

### 0.05 Phase 2A: package rename

Phase 2A renamed the top-level package `src` → `aep_core`
(`PAPER_ROADMAP.md:82`). Every citation below that previously read
`src/core/...` now reads `aep_core/core/...`. **Line numbers are unchanged:**
the rename moved files and rewrote import statements only, with no edit to
any statement inside a function. Historical reports
(`reports/phase-report-1A-2026-08-05.md`,
`reports/phase-report-1b-2026-08-05.md`, `docs/07`–`docs/21`) still cite the
old paths and are deliberately left alone — they are records of a tree that
existed, not live references.

### 0.1 What Phase 1B changed

| Phase 1A finding | Status now |
|---|---|
| Response classes were a test-only construct (§1.5) | **Closed.** The contract is `aep_core/core/connector_contract.py`; `tests/mock_connector.py:24-27` imports it. |
| Recovery had no fault isolation (§5.3, assumption A2) | **Closed.** `aep_core/core/intent_recovery.py:198-267`, `:269-325`. |
| The barrier-before-dispatch ordering was path discipline (§3.2 R2-7) | **Partly closed.** It is now a checked precondition; the irreducible part is declared as R2-7 below. |
| Dispatch was possible only in a test-only composition (§1.7) | **Changed in kind.** An explicit `DispatchMode` now exists; `EVALUATION` requires production-grade durability and vault. |
| R1-3 (AOF rewind un-fences a lease) was a reasoned hypothesis | **Confirmed by probe**, no local fix; still a declared residual. |
| R3-5 (escalated records expire) was a reasoned hypothesis | **Confirmed by probe**; retention floor fixed; finite retention remains a declared residual. |

---

## 1. System model

### 1.1 Principals

| Principal | Realisation in code | Notes |
|---|---|---|
| **Runner** (worker) | `WriteAheadRunner` — `aep_core/core/intent_workflow.py:147` | Performs at most one external mutation per invocation of `execute` (`aep_core/core/intent_workflow.py:435`). |
| **Recovery service** (resolver) | `IntentRecoveryService` — `aep_core/core/intent_recovery.py:97` | Read-only with respect to the external system; writes only Redis state. |
| **Connector** | `ExternalMutationConnector` — `aep_core/core/intent_workflow.py:62`; reconciliation side `ReconciliationConnector` — `aep_core/core/connector_contract.py:115` | The only component that touches the external API. |
| **Store** | Single Redis instance, via `IntentLedgerStore` (`aep_core/core/intents.py:795`) and `RedisStorageAdapter` (`aep_core/core/storage.py:393`) | |
| **Operator** | *Not implemented as a component.* | The only operator surface is `transition_intent` (`aep_core/core/intents.py:967`) with an `actor` string. See §5.3. |

There is still **no process supervisor, daemon entrypoint, or CLI in the
repository**: `src/` contains no `if __name__ == "__main__"` block and
`pyproject.toml` declares no console scripts. `IntentRecoveryService.run_forever`
(`aep_core/core/intent_recovery.py:269`) is a library coroutine that some external
deployment must schedule. This still conditions P2 and P3 (assumption A1).

### 1.2 The store: one Redis 7.2 instance with AOF

- **Topology:** a single self-hosted Redis instance. No replica, no Sentinel,
  no Cluster (`docs/01-hld.md:48`, restated for Phase 2 in
  `docs/06-phase2-design.md:5`).
- **Persistence:** append-only file with `appendfsync everysec`
  (`redis/phase2.conf:11-12`), RDB snapshots disabled (`redis/phase2.conf:9`).
  The pinned image is `redis:7.2.5-alpine` by digest (`compose.phase2.yml:5`),
  published only on loopback (`compose.phase2.yml:9`).
- **Access control:** `protected-mode no` and `bind 0.0.0.0`
  (`redis/phase2.conf:3-4`); the only confinement is the loopback port
  mapping. No Redis ACL restricts which clients may write `aep:state:*`.

**Keyspace.**

| Key | Written by | Citation |
|---|---|---|
| `aep:state:{execution_id}` | the two state Lua scripts only | `aep_core/core/intents.py:690`, `aep_core/core/storage.py:266` |
| `aep:lock:{execution_id}` | `SET NX EX` / token-checked Lua `DEL`/`PEXPIRE` | `aep_core/core/locks.py:149-152`, `:35-52`, `:54-70` |
| `aep:dispatch-auth:{execution_id}:{intent_id}` | the dispatch-authorization Lua only | `aep_core/core/intents.py:762`, key builder `:1176` |
| `aep:vault:{locator}` | the evaluation vault (EVALUATION mode only) | `aep_core/core/request_vault.py:372` |
| `aep:poison:{execution_id}:{epoch_ms}` | best-effort quarantine writer | `aep_core/core/storage.py:784-822` |

**Authoritative object.** `aep:state:{execution_id}` holds one JSON document
validated as `Phase2ExecutionState` (`aep_core/core/intents.py:395`), extending
`AEPExecutionState` (`aep_core/core/storage.py:82`) with a typed
`intent_ledger: dict[str, IntentRecord]`. Serialisation is deterministic
(`aep_core/core/state_codec.py:118-138`); decoding rejects duplicate JSON member
names (`aep_core/core/state_codec.py:67-75`). A Lua re-implementation of the same
strict UTF-8 + duplicate-member check is prefixed to every authoritative script
(`aep_core/core/state_codec.py:151-421`, `:425-428`).

**Version.** `version: int` is the fencing counter, bounded to 2^53−1 because
Redis Lua numbers are IEEE-754 doubles (`aep_core/core/storage.py:74-76`). It is
deliberately distinct from the lock ownership token, a random
`secrets.token_urlsafe(32)` (`aep_core/core/locks.py:150`, documented `:126-129`).

**State-key lifetime.** Every authoritative write sets an expiry
(`aep_core/core/intents.py:690`; `aep_core/core/storage.py:266`). The Lua rejects a TTL
below 31 days whenever the resulting ledger contains an `ABOUT_TO_FIRE`,
`FIRED_UNCONFIRMED`, **or `PERMANENTLY_AMBIGUOUS`** record
(`aep_core/core/intents.py:681-688`, floor constant `:50`). The ledger is
bounded-retention, not permanent; see R3-5.

### 1.3 Network model

- TCP to Redis; `decode_responses=True` with a shared pool
  (`docs/02-tech-design.md:1150`; convention only).
- Redis executes a Lua script without interleaving, so a script is a single
  serialisation point (`docs/06-phase2-design.md:194-197`).
- **Connection pinning** is required for CAS-then-durability, because
  `WAITAOF` reports fsync progress for writes on the same connection
  (`docs/06-phase2-design.md:222-236`). Provided by
  `IntentLedgerStore.pinned_connection` (`aep_core/core/intents.py:818`), used at
  `aep_core/core/intent_workflow.py:508`, `:597`, `:705` and
  `aep_core/core/intent_recovery.py:415`, `:633`.
- Transport faults become typed, non-silent failures:
  `LockAcquisitionError` (`aep_core/core/locks.py:153-157`),
  `StorageOperationError` (`aep_core/core/storage.py:515-516`),
  `IntentStateError` (`aep_core/core/intents.py:1117-1120`),
  `WriteAheadWorkflowError` (`aep_core/core/intent_workflow.py:407-410`).
  No transport fault is interpreted as evidence about the external system.

### 1.4 Clock model

**No synchrony assumption beyond lease TTLs.**

| Time source | Used for | Citation |
|---|---|---|
| Redis server `TIME` | `prepared_at`, `reconcile_after`, `next_check_at`, audit times, recovery eligibility | `aep_core/core/intents.py:824`; recovery at `aep_core/core/intent_recovery.py:208`, `:401` |
| Redis key expiry / `PTTL` | lease liveness, pre-dispatch TTL floor, dispatch-authorization lifetime | `aep_core/core/locks.py:152`; `aep_core/core/intents.py:707`, `:762` |
| Process-local `monotonic` | heartbeat interval, deadline watchdog, dispatch-capability expiry, recovery pass SLO | `aep_core/core/locks.py:350-357`, `:406-420`; `aep_core/core/request_binding.py:1191`; `aep_core/core/intent_recovery.py:292` |
| Process-local `time.time()` | nothing that affects an authoritative decision | passed as `ARGV[7]` to the intent CAS but never referenced by that script |

- All ordering decisions between principals are taken against the Redis server
  clock. No cross-worker clock comparison occurs.
- `T_client <= T_lock − Buffer_Margin`, `Buffer_Margin >= 15s`
  (`docs/01-hld.md:84`) is enforced at configuration time in
  `ConnectorPolicy.__post_init__` (`aep_core/core/intent_workflow.py:105-112`) and in
  `DistributedLockManager.lease` (`aep_core/core/locks.py:292-321`). It is a timing
  budget, not a synchrony guarantee: `docs/06-phase2-design.md:249-252` states
  that a gap remains between a successful preflight and transmission.

### 1.5 The external legacy API

Non-idempotent and non-cooperative: it need not accept an idempotency key, and
its response may be absent, late, or self-contradictory.

**(a) Caller-visible evidence at mutation time.** The runner accepts only
policy-declared values: `ConnectorPolicy.definitive_success_evidence` /
`definitive_failure_evidence`, required non-empty and disjoint
(`aep_core/core/intent_workflow.py:92-98`, `:127-132`). Any other value, and any
exception, is coerced to ambiguity (`aep_core/core/intent_workflow.py:677-702`).
Ambiguity is the default, not a special case.

**(b) Reconciliation response classes — now production code.**

| Class | Permitted conclusions | Design | Code |
|---|---|---|---|
| `AUTHORITATIVE_READBACK` | `APPLIED`, `NOT_APPLIED`, `UNKNOWN`, `CONFLICT` | `docs/06-phase2-design.md:351` | `aep_core/core/connector_contract.py:39-51`, table `:84-111` |
| `POSITIVE_ONLY_READBACK` | `APPLIED`, `UNKNOWN`, `CONFLICT` — absence never proves failure | `docs/06-phase2-design.md:352` | same |
| `NO_READBACK` | no automated query | `docs/06-phase2-design.md:353` | same |
| `NEGATIVE_ONLY_READBACK` (Phase 56, opt-in) | `NOT_APPLIED` (from an unchanged aggregate only), `UNKNOWN`, `CONFLICT` — never `APPLIED` | `docs/38-negative-only-readback.md` §1, §5.3 | same; see (e) |

Phase 1A recorded that these lived only in `tests/mock_connector.py`. They are
now defined in `aep_core/core/connector_contract.py` and the test harness imports
them (`tests/mock_connector.py:24-27`). Three consequences:

- The capability is resolved by `declared_capability`
  (`aep_core/core/connector_contract.py:132-154`), which **fails closed** on a
  missing, `None`, or unrecognised declaration rather than defaulting.
- Classification is total and explicit per class in `classify_readback`
  (`aep_core/core/connector_contract.py:185-268`). `POSITIVE_ONLY_READBACK` +
  `NOT_APPLIED` is a *named* contract violation
  (`aep_core/core/connector_contract.py:246-250`), not a fall-through.
- Recovery consumes the typed contract, not string literals
  (`aep_core/core/intent_recovery.py:438`, `:458`, `:473`, `:614`); a regression test
  asserts no capability/result string literal remains in that module
  (`tests/test_connector_contract.py:318-330`).

**(c) Read-back result alphabet.** `ReadbackResult`
(`aep_core/core/connector_contract.py:53-60`). Unparseable or absent evidence
degrades to `UNKNOWN` (`aep_core/core/connector_contract.py:156-174`) so it consumes
reconciliation budget instead of asserting a conclusion.

**(d) The read-back request carries no dispatch authority.** Recovery passes a
`ReconciliationContext` (`aep_core/core/request_binding.py:1065-1095`) built at
`aep_core/core/intent_recovery.py:585-598`: identifiers, a redacted target, and the
fingerprint — no request material, no capability object.

**(e) The fourth class, `NEGATIVE_ONLY_READBACK` (Phase 56, opt-in).** Design
of record: `docs/38-negative-only-readback.md`. The endpoint cannot look a
request up, but exposes a monotone aggregate (a sequence number, a high-water
mark, a cumulative counter). The runner reads it before dispatch; recovery
reads it again after the settlement lag. An unchanged aggregate proves the
mutation was not applied. An advanced one proves nothing, so the class never
asserts `APPLIED`.

| Step | Where | Rule |
|---|---|---|
| Declaration | `aep_core/core/connector_contract.py:50`, table row `:104-110` | `NOT_APPLIED`, `UNKNOWN`, `CONFLICT`; never `APPLIED` |
| `APPLIED` from this class | `aep_core/core/connector_contract.py:215` | a named contract violation → `PERMANENTLY_AMBIGUOUS`, as `POSITIVE_ONLY` + `NOT_APPLIED` is |
| `a0`, before the intent | `aep_core/core/intent_workflow.py:499-505`, read at `:352-398` | under the lease, after the request is prepared, before the intent CAS and so before the barrier ack. A failed read, a missing key, an inexact value or an undeclared `d` raises before any intent exists: no dispatch |
| New crash boundary | `aep_core/core/intent_workflow.py:505` | `AFTER_AGGREGATE_READ_BEFORE_INTENT_CAS`: `a0` in memory only, no intent, no effect |
| Written with the intent | `aep_core/core/intents.py:224-260`, field `:297-299` | `{baseline_schema_version, aggregate_key, a0, d}`; `a0` and `d` exact decimal strings; omitted when absent |
| Lua refusal | `aep_core/core/intents.py:528-546`, `:557-558` | the same CAS that records the intent refuses a malformed baseline, and refuses a negative-only intent with no baseline (`-14`, `:1168`). No `tonumber` anywhere: cjson numbers are doubles, and 2^53 equals 2^53 + 1 as a double |
| Immutable | `aep_core/core/intents.py:625` | listed with the other immutable intent fields |
| `a1`, at recovery | `aep_core/core/intent_recovery.py:473-512` | no baseline → `PERMANENTLY_AMBIGUOUS`, no query (`:485`); `a1` read only once Redis `TIME` ≥ `reconcile_after`, re-checked on a fresh clock (`:495`) |
| Decision | `aep_core/core/connector_contract.py:314-372` | exact `int` arithmetic. Key mismatch → ambiguous (`:350`); `a1 < a0` → `CONFLICT` → ambiguous (`:356`); `a1 - a0 < d` → `FAILED_CONFIRMED` (`:362`); otherwise ambiguous with no budget spent; unusable read → `UNKNOWN` → retry |

**Assumptions S0–S5** (`docs/38-negative-only-readback.md` §2). REFUTED is
sound only under all six, and every one is a declaration about the endpoint
that this repository cannot verify. It is the same kind of trust as R2-5.

- **S0 identity.** The `a0` and `a1` reads reach the same aggregate. Enforced
  as far as the protocol can: the key is recorded with `a0` and must match at
  recovery.
- **S1 monotone.** No writer ever lowers the aggregate. A detected violation is
  recorded as `CONFLICT` and escalated; an undetected one is not.
- **S2 step.** One successful application raises the aggregate by at least `d`.
- **S3 baseline before dispatch.** Enforced: the code orders it before the
  barrier, and Lua refuses the intent without it.
- **S4 settled.** No dispatch of this intent can still land after
  `reconcile_after`. This reuses the existing settlement lag.
- **S5 fresh read.** `a1` is not stale. This is the dangerous one: a stale
  `a1 = a0` refutes an applied mutation, and a retry then duplicates it.

### 1.6 Dispatch authority

A mutation call requires a `VerifiedDispatch`
(`aep_core/core/request_binding.py:1109-1131`), which cannot be constructed
(`:1115-1116`), subclassed (`:1118-1119`), or copied (`:1121-1125`); is minted
only by the wrapper over `RequestBindingService.verify`
(`aep_core/core/request_binding.py:1489-1503`); and is single-use
(`:1195-1251`). Before minting it, the runner re-reads the *authoritative
persisted* state and requires the stored canonical binding to equal the
prepared one (`aep_core/core/intent_workflow.py:616-640`).

**Phase 1B adds a second, Redis-visible gate** (§3.2 B).

### 1.7 Composition modes

`DispatchMode` (`aep_core/core/intent_workflow.py:47-60`) is checked by
`validate_startup` (`aep_core/core/intent_workflow.py:234-317`). An unspecified mode
is `PRODUCTION`; a caller that passed `allow_test_dispatch` without naming a
mode is placed in `TEST` by that act (`aep_core/core/intent_workflow.py:170-174`).
No composition silently degrades.

| Mode | Vault | Barrier | Connector |
|---|---|---|---|
| `TEST` | must be `test_only` (`:270-273`) | test barrier allowed only with `allow_test_barrier` (`:279-286`) | must be `test_only` (`:274-277`) |
| `EVALUATION` | must **not** be `test_only` (`:292-295`) | must **not** be a test barrier (`:296-299`); real `validate_startup` runs (`:317`, `:220-232`) | must declare `evaluation_endpoint` (`:310-315`) and must not be `test_only` (`:300-303`) |
| `PRODUCTION` | as EVALUATION, and must not be the evaluation vault (`:305-309`) | as EVALUATION | must **not** be an evaluation endpoint (`:301-304`) |

`PRODUCTION` and `EVALUATION` share one block of requirements, so *"differs
only in the connector endpoint"* is a property of the code, not of prose.

The evaluation vault is `EvaluationRedisRequestVault`
(`aep_core/core/request_vault.py:321`): AES-GCM, create-once
(`:372-411`), authenticated metadata as AAD, exact-length verification, no
update path (`:451`), durable in Redis. It declares `test_only = False`,
`evaluation_only = True` (`:341-342`). Two properties are weaker than the
production vault/KMS design in `docs/15-production-vault-kms-design.md` and are
declared, not hidden: it shares the Redis trust domain, and its keys are
operator-supplied rather than KMS-wrapped
(`aep_core/core/request_vault.py:325-339`).

**`PRODUCTION` still cannot be satisfied by this repository**: there is no
production vault and no production connector. `validate_startup` fails closed
for it. An evaluation therefore runs in `EVALUATION` mode and must say so.

---

## 2. Failure model

Crash-and-delay, not Byzantine. Redis is trusted to execute scripts atomically
and honour expiry; the external provider is trusted only to the extent that its
declared evidence is truthful (§5.1).

### F1 — Worker crash at any instruction boundary

22 named crash points (`tests/mock_connector.py:59`), reached through
`_checkpoint` hooks that are inert when no injector is configured
(`aep_core/core/intent_workflow.py:212-218`, `aep_core/core/intent_recovery.py:142-148`).

**Honest limitation, unchanged by Phase 1B.** Crashes are modelled *in
process*: `CrashStyle` (`tests/mock_connector.py:124`) and
`SimulatedProcessCrash`, a `BaseException` subclass chosen so the pytest
process survives (`tests/mock_connector.py:159`). **No OS-level `SIGKILL` of a
separate worker process occurs anywhere in this repository.** The
`PAPER_ROADMAP.md:105` requirement for separate-process `SIGKILL` injection is
Phase 2B work.

### F2 — Network partition between a worker and Redis

Not simulated (no proxy, no `tc netem`, no toxiproxy; `PAPER_ROADMAP.md:130`
schedules it). Its modelled effect is that any Redis command may raise, and
every raise forbids progress rather than permitting a guess (§1.3). A partition
outlasting the lease is observationally equal to F5.

### F3 — Redis restart with AOF replay

On restart Redis replays the AOF. With `appendfsync everysec`
(`redis/phase2.conf:12`) up to roughly 1–2 s of acknowledged-but-unsynced
writes may be absent (`docs/02-tech-design.md:1214-1216`).

1. **Intent and resolution writes get an explicit fsync barrier.**
   `WAITAOF 1 0 <timeout-ms>` on the pinned connection, success only when at
   least one *local* fsync is reported (`aep_core/core/durability.py:318`, `:332`).
2. **Lock keys and the dispatch-authorization key are not barriered.**
   `aep_core/core/locks.py:119-240` and `aep_core/core/intents.py:762` are ordinary
   writes. This is the basis of R1-3.

A real-crash probe exists at `tests/aof_rewind_probe.py`; it is deliberately
not a pytest test because its outcome depends on where the `everysec` boundary
falls. Its observed behaviour is reported in
`reports/phase-report-1b-2026-08-05.md` §C.

### F4 — Delayed or duplicated external responses

- Delay / no response: `TIMEOUT_NO_RESPONSE`,
  `CONNECTION_DROP_MID_TRANSMISSION` (`tests/mock_connector.py:40`), both
  ambiguous at `aep_core/core/intent_workflow.py:693-702`.
- Self-contradictory response: `CONFLICTING_EVIDENCE`, also ambiguous.
- A late effect cannot be recalled (`docs/06-phase2-design.md:266`); recovery
  waits until `reconcile_after` (`aep_core/core/intents.py:927-932`) before drawing
  any conclusion, and never re-dispatches.
- **Duplicate *responses* are still not modelled.** Duplicate *dispatch* is:
  the mock's derived read-back returns `CONFLICT` when more than one call
  exists for one `intent_id` (`tests/mock_connector.py:589-593`).

### F5 — Worker pause (GC / VM stall) past lease expiry

1. **Pre-dispatch preflight** atomically re-checks lock token
   (`aep_core/core/intents.py:706`), `PTTL >= T_client + Buffer_Margin`
   (`aep_core/core/intents.py:707-708`), version (`:713`), status (`:715`), binding
   (`:716-724`), and — Phase 1B — the dispatch authorization (`:728`).
2. **Cancellation of the protected task** by the heartbeat on ownership loss
   (`aep_core/core/locks.py:394-404`), the deadline watchdog (`:406-420`), and the
   hard total-lease cap (`:364-375`).
3. **CAS rejection of the late write** (§3.1).

Residual, stated in the design itself: `docs/06-phase2-design.md:249-252` — a
scheduling gap remains between a successful preflight and transmission.

### Out of model

Byzantine Redis; a provider whose declared evidence contradicts its own effects
(§5.1); catastrophic loss of the Redis host after fsync acknowledgement
(`docs/06-phase2-design.md:292-294`); adversarial writers with direct socket
access (§4 NC-4); compromise of commitment or vault keys.

---

## 3. Properties

### 3.0 Definitions

- **Committed write** — a state write for which the Lua CAS returned `1`
  (`aep_core/core/intents.py:691`, `aep_core/core/storage.py:267`).
- **Durable write** — a committed write for which `WAITAOF` reported at least
  one local AOF fsync on the *same connection* (`aep_core/core/durability.py:332`).
- **Dispatch** — invocation of `connector.mutate`
  (`aep_core/core/intent_workflow.py:660`).
- **Effect** — a mutation applied by the provider; not observable by AEP except
  through connector evidence or read-back.
- **Resolved** — status is `FIRED_CONFIRMED`, `FAILED_CONFIRMED`, or
  `PERMANENTLY_AMBIGUOUS`; `UNRESOLVED_INTENT_STATUSES` is exactly
  `{ABOUT_TO_FIRE, FIRED_UNCONFIRMED}` (`aep_core/core/intents.py:62-64`).
- **Roadmap vocabulary** (`PAPER_ROADMAP.md:36`): CONFIRMED =
  `FIRED_CONFIRMED`; REFUTED = `FAILED_CONFIRMED`; PERMANENTLY_AMBIGUOUS =
  `PERMANENTLY_AMBIGUOUS` (`aep_core/core/intents.py:54-60`). The same three plus
  `RETRY` appear as `ReconciliationOutcome`
  (`aep_core/core/connector_contract.py:62-74`), mapped to statuses at
  `aep_core/core/intent_recovery.py:44-52`.

---

### 3.1 P1 — Fenced state

> **P1.** No committed state write can be superseded and then resurrected by a
> stale writer. Every write to `aep:state:*` is admitted only if, in one atomic
> Lua invocation, (a) the caller's ownership token equals the live value of
> `aep:lock:{execution_id}`, and (b) the stored version equals the caller's
> `expected_version` and the candidate's version equals `expected_version + 1`.

**Enforcement map.**

| Conjunct | Phase 2 intent path | Phase 1 base path |
|---|---|---|
| Single atomic invocation | body `aep_core/core/intents.py:428-692`, assembled `:694`, registered `:811`, invoked from `commit_transition` `:1065` | `aep_core/core/storage.py:159-268`, assembled `:270`, registered `:421`, invoked `:505-514` |
| (a) live-token check | `aep_core/core/intents.py:441` | `aep_core/core/storage.py:202` |
| (b) exact expected-version CAS | `aep_core/core/intents.py:455-456` | `aep_core/core/storage.py:244` (creation `:255-257`) |
| The write itself | `aep_core/core/intents.py:690` | `aep_core/core/storage.py:266` |
| Typed rejection | `aep_core/core/intents.py:1121-1173` | `aep_core/core/storage.py:518-556` |

Version-only CAS admits a writer that lost its lease but holds the current
version; token-only checking admits a writer rebasing on a stale read. Both are
checked, and check and `SET` cannot interleave
(`docs/06-phase2-design.md:194-197`).

The same script also freezes, inside the atomic region: `execution_id` and
`schema_version` (`aep_core/core/intents.py:458-459`); the Phase 2 marker
(`:465-470`); every envelope field outside the mutable set (`:484-495`); every
other ledger entry (`:609-613`); the intent's immutable field list (`:622-630`);
append-only transitions with a prefix check (`:631-638`); and the requirement
that the final audit entry names exactly the edge applied (`:655-660`). Ledger
entries can never be deleted (`:576-577`, `:607-608`).

The Phase 1 writer cannot touch Phase 2 state: `-4` when the stored record
carries the marker or a non-empty ledger, or when the candidate introduces
either (`aep_core/core/storage.py:250-252`, `:262-265`, mapped `:547-552`).

**Declared residual windows for P1.**

- **R1-1 — Bypass by any other writer.** P1 constrains two Lua scripts. A plain
  `SET`/`DEL` on `aep:state:*` from any client with socket access is
  unconstrained (`redis/phase2.conf:3-4`, `compose.phase2.yml:9`); the
  "no raw SET" rule is a convention (`docs/02-tech-design.md:1156`).
- **R1-2 — Expiry, not deletion, ends the guarantee.** Each write resets the
  key TTL (`aep_core/core/intents.py:690`). After expiry the record is gone and any
  writer may create version 1 again (`aep_core/core/storage.py:255-257`). Phase 1B
  extended the 31-day floor to cover `PERMANENTLY_AMBIGUOUS`
  (`aep_core/core/intents.py:681-688`), so an escalated record can no longer be
  given a short TTL — but the floor is a floor, not permanence (R3-5).
- **R1-3 — AOF rewind can un-fence. CONFIRMED BY PROBE.** P1 is a statement
  about one monotonic Redis timeline. Under F3 a lost write rewinds `version`,
  and because lock keys are not barriered (§F3) a lease whose release was lost
  can reappear. A writer correctly fenced before the restart then satisfies
  **both** conjuncts.
  *Evidence:* `tests/test_residual_probes.py:46-121` performs a deterministic
  simulated rewind — restoring the exact prior bytes of the state and lock keys
  — and shows a previously-fenced write being accepted;
  `tests/test_residual_probes.py:125-145` pins the mechanism (no `WAITAOF` in
  `aep_core/core/locks.py`). **No local fix exists**: the fix is consensus/HA, an
  explicit non-claim (§4 NC-3). The real-crash probe
  (`tests/aof_rewind_probe.py`) did not observe an actual rewind in the runs
  recorded in the Phase 1B report, so the *frequency* is unmeasured; only the
  *consequence* is established.
- **R1-4 — P1 fences state, never effects** (`docs/02-tech-design.md:1287`).
- **R1-5 — The token is a bearer credential.** Nothing proves the caller
  obtained it from `acquire_lock` (`aep_core/core/intents.py:441`).
- **R1-6 — Raw-state classification precedes the token check**
  (`aep_core/core/intents.py:429-439` then `:441`). A caller without a valid token
  can learn whether stored state is corrupt and can cause a best-effort
  `aep:poison:*` write (`aep_core/core/storage.py:671-691`). No state write results.

---

### 3.2 P2 — Detectable ambiguity

> **P2.** If a *durable* `ABOUT_TO_FIRE` intent exists, then under F1–F5 the
> intent is eventually assigned exactly one of `FIRED_CONFIRMED`,
> `FAILED_CONFIRMED`, or `PERMANENTLY_AMBIGUOUS` — never silently re-dispatched
> and never silently dropped — provided assumptions A1–A3 below hold.

**A. The write-ahead ordering.** In `WriteAheadRunner.execute`
(`aep_core/core/intent_workflow.py:435`):

1. lease acquired with jittered retry (`:447`, `:319-334`);
2. existing state required (`:453-457`);
3. request prepared, vaulted and read back before any intent exists
   (`:469-493`);
   3a. `NEGATIVE_ONLY_READBACK` only: the aggregate baseline `a0` is read here,
   still before any intent exists, and a failed read stops the attempt
   (`:499-505`; §1.5 (e));
4. `NONE → ABOUT_TO_FIRE` CAS **and** the barrier on the same pinned
   connection (`:508-563`);
5. the ack is converted into a Redis authorization (`:567-576`);
6. preflight, which re-checks that authorization (`:582-590`);
7. capability minting (`:616-640`);
8. only then `connector.mutate` (`:660`).

If the barrier fails, the runner makes one fenced attempt to record
`FAILED_CONFIRMED` with evidence `LOCAL_NO_DISPATCH` (`:540-562`), falling back
to leaving `ABOUT_TO_FIRE` for recovery. No bytes were sent, so
`FAILED_CONFIRMED` is sound there.

**B. The durability acknowledgement is a checked precondition in the supported
trusted-code path.** This is the Phase 1B change to P2. The chain is:

1. `confirm_durable_ack` (`aep_core/core/durability.py:161-176`) runs the barrier
   and, through the supported API, issues a `DurabilityAck` only when it
   returned `True`.
2. Ordinary callers cannot construct, subclass, or copy `DurabilityAck`
   (`aep_core/core/durability.py:75-102`); its registry detects reuse and binds
   it to a scope
   (`aep_core/core/durability.py:105-155`). The scope is
   `execution_id:intent_id:prepared_state_version`
   (`aep_core/core/durability.py:62-72`), so an ack for one attempt cannot authorise
   another.
3. `IntentLedgerStore.authorize_dispatch`
   (`aep_core/core/intents.py:1181-1262`) **consumes** the ack first (`:1210-1215`),
   then runs `_DISPATCH_AUTHORIZATION_SCRIPT`
   (`aep_core/core/intents.py:738-764`), which re-checks lease, version, status and
   binding digest and writes `aep:dispatch-auth:{exec}:{intent}` (`:762`).
4. The preflight Lua requires that exact value
   (`aep_core/core/intents.py:728`); an absent authorization defaults to a value
   that cannot match (`aep_core/core/intents.py:1286`), so it fails closed with
   `DispatchAuthorizationError` (`aep_core/core/intents.py:137-138`, raised
   `:1323-1326`).

Regression coverage: `tests/test_dispatch_authorization.py` — no authorization
means no dispatch (`:95-114`), a forged value is rejected (`:318-344`), an ack
is single-use (`:62-69`) and scope-bound (`:71-77`), the internal issuer's
same-process reachability is documented, and a barrier that returns `False`
issues nothing (`:79-91`).

**C. Classification at the runner.** Declared success →`FIRED_CONFIRMED`;
declared failure →`FAILED_CONFIRMED`; everything else, including every
exception, →`FIRED_UNCONFIRMED` (`aep_core/core/intent_workflow.py:664-702`). The
resolution is written by the same fenced CAS and barriered on a pinned
connection (`:704-725`).

**D. Classification at recovery.** For an eligible intent
(`aep_core/core/intent_recovery.py:151-157`), under a freshly acquired lease
(`:396-398`) and after re-validating status, version and eligibility
(`:400-411`):

| Observation | Target | Citation |
|---|---|---|
| capability undeclared / unrecognised | `PERMANENTLY_AMBIGUOUS`, **no query** | `aep_core/core/intent_recovery.py:437-456` |
| `NO_READBACK` | `PERMANENTLY_AMBIGUOUS`, no query | `:458-471` |
| `APPLIED` (either querying class) | `FIRED_CONFIRMED` | `aep_core/core/connector_contract.py:208-229` |
| `NOT_APPLIED` + `AUTHORITATIVE_READBACK` | `FAILED_CONFIRMED` | `:232-237` |
| `NOT_APPLIED` + `POSITIVE_ONLY_READBACK` | `PERMANENTLY_AMBIGUOUS` (named violation) | `:244-250` |
| `CONFLICT` | `PERMANENTLY_AMBIGUOUS` | `:253-258` |
| `UNKNOWN`, budget remaining | stay `FIRED_UNCONFIRMED`, backoff | `:260-265`; budget at `aep_core/core/intent_recovery.py:520-554` |
| `UNKNOWN`, budget exhausted | `PERMANENTLY_AMBIGUOUS` | `aep_core/core/intent_recovery.py:528-537` |
| `NEGATIVE_ONLY_READBACK`, no recorded baseline | `PERMANENTLY_AMBIGUOUS`, no query | `aep_core/core/intent_recovery.py:477-491` |
| `NEGATIVE_ONLY_READBACK`, before `reconcile_after` on a fresh clock | no read, no decision | `:495-496` |
| `NEGATIVE_ONLY_READBACK`, aggregate key differs from the recorded one | `PERMANENTLY_AMBIGUOUS` | `aep_core/core/connector_contract.py:350-355` |
| `NEGATIVE_ONLY_READBACK`, `a1 < a0` | `CONFLICT` → `PERMANENTLY_AMBIGUOUS` | `:356-361` |
| `NEGATIVE_ONLY_READBACK`, `a1 - a0 < d` | `FAILED_CONFIRMED` | `:362-367` |
| `NEGATIVE_ONLY_READBACK`, `a1 - a0 ≥ d` | `PERMANENTLY_AMBIGUOUS`, no budget spent | `:368-372` |
| `NEGATIVE_ONLY_READBACK`, read fails or unusable | `UNKNOWN` → retry within the budget | `:346-349` |
| `APPLIED` + `NEGATIVE_ONLY_READBACK` | `PERMANENTLY_AMBIGUOUS` (named violation) | `:208-217` |

A read-back that raises is swallowed to `observation = None`
(`aep_core/core/intent_recovery.py:604-605`), which becomes `UNKNOWN` and therefore
*consumes* budget. `BaseException` is re-raised (`:606-608`).

A stale `ABOUT_TO_FIRE` is first claimed by a durable CAS to
`FIRED_UNCONFIRMED` with reason `orphaned-about-to-fire`
(`aep_core/core/intent_recovery.py:413-432`), which advances the version and
consumes the lease — this is what prevents a late original worker from
persisting its own resolution (`docs/06-phase2-design.md:333-337`).

**E. "Never silently re-dispatched."** Recovery has no reference to
`connector.mutate`; it calls only `read_back`
(`aep_core/core/intent_recovery.py:600-603`). The transition table has no edge back
to `ABOUT_TO_FIRE` — Python set `aep_core/core/intents.py:66-97`, re-checked inside
the atomic script `:505-517`, guard `:100-106`. New attempts are fenced while
the execution is `PAUSED` (`:574`) or any intent is `ABOUT_TO_FIRE`,
`FIRED_UNCONFIRMED`, or `PERMANENTLY_AMBIGUOUS` (`:584-586`), and require the
step's latest attempt to be `FAILED_CONFIRMED` (`:596-598`). Transitions to
`FIRED_UNCONFIRMED` or `PERMANENTLY_AMBIGUOUS` force the execution to `PAUSED`
(`:1038-1043`).

**F. "Never silently dropped."** At most one unresolved intent per `step_id`
and unique `(step_id, attempt)` pairs, checked over the whole candidate ledger
inside the script (`aep_core/core/intents.py:662-688`), mirrored in Python
(`:401-423`). Deletion is impossible (§3.1). Transitions are append-only
(`:631-638`).

**Assumptions.**

- **A1 — the recovery loop runs.** `run_forever`
  (`aep_core/core/intent_recovery.py:269`) is a library coroutine; the repository
  ships no supervisor (§1.1).
- **A2 — the loop survives its own pass. NOW ENFORCED.** Phase 1A recorded that
  a single corrupt execution aborted the whole pass. `scan_once` now isolates
  per-execution discovery failures (`aep_core/core/intent_recovery.py:214-229`),
  gathers with `return_exceptions=True` (`:247`), and records each isolated
  failure as a `RecoveryScanFailure` (`:69-80`, recorded `:159-196`, bounded by
  `MAX_RETAINED_SCAN_FAILURES` `:58`). `run_forever` survives a wholesale pass
  failure with exponential backoff (`:297-315`) and still propagates
  cancellation (`:295-296`). Regression coverage:
  `tests/test_recovery_fault_isolation.py:41-79` (one corrupt key, N healthy
  ones all processed), `:104-131` (unregistered connector isolated),
  `:157-185` (`run_forever` survives), `:188-206` (cancellation still
  propagates).
- **A3 — the lease is eventually obtainable.** `_acquire` returns `None` after
  the configured attempts (`aep_core/core/intent_recovery.py:327-339`); progress
  depends on a later pass.

*(Phase 1A's assumption A4 — "a connector config is registered, else the pass
dies" — is retired: a missing config now raises inside one gathered task and is
isolated by A2.)*

**Declared residual windows for P2.**

- **R2-1 — the pre-acknowledgement window.** Between the CAS reply and the
  `WAITAOF` acknowledgement the intent exists in memory but may not be on disk.
  In the supported trusted-code path, dispatch is gated on the barrier and the
  authorization derived from its guard (§3.2 B), so losing this write implies
  no dispatch occurred; the window costs a lost record of a non-event, not an
  undetected effect.
- **R2-2 — loss after fsync acknowledgement.** Catastrophic host or storage
  loss can destroy an acknowledged intent (`docs/06-phase2-design.md:292-294`).
- **R2-3 — false-positive ambiguity is the price.** A crash after a durable
  `ABOUT_TO_FIRE` but before transmission yields an intent recovery must treat
  as ambiguous even though no effect exists
  (`docs/06-phase2-design.md:280-281`). This inflates the *known-ambiguity*
  rate; it never inflates the undetected-duplicate rate.
- **R2-4 — classification inherits connector truthfulness.** `FIRED_CONFIRMED`
  and `FAILED_CONFIRMED` at the runner come from declared evidence
  (`aep_core/core/intent_workflow.py:677-683`) with no independent verification.
- **R2-5 — the capability declaration is self-asserted.** The contract is now
  typed and validated for *shape* (`aep_core/core/connector_contract.py:132-154`),
  but nothing verifies that a connector claiming `AUTHORITATIVE_READBACK`
  really can prove absence.
- **R2-6 — `PERMANENTLY_AMBIGUOUS` is a state, not a notification** (§5.2).
- **R2-7 — the authorization is not an independent proof that a barrier ran or
  that Redis fsynced.** Redis exposes no way for a Lua script to verify that a
  previous `WAITAOF` succeeded, so a complete proof is impossible. Under the
  trusted-code assumption, the supported path enforces that the authorization
  key is written by exactly one script
  (`aep_core/core/intents.py:738-764`), that script is reachable only through
  `authorize_dispatch`, and `authorize_dispatch` first consumes an opaque,
  non-copyable, single-use, scope-bound in-process `DurabilityAck`
  (`aep_core/core/intents.py:1210-1215`). This is an ordinary control-flow
  guard under trusted-code assumptions, not a cryptographic capability:
  Python underscore naming and closure placement are not a security boundary.
  Three gaps remain and are declared:
  1. a principal with direct Redis access can write the authorization key
     itself (the same trust-domain gap as R1-1);
  2. arbitrary code in this process can call the module-internal acknowledgement
     issuer without running the barrier;
  3. a caller inside this process could compose `RequestBindingService.verify`
     with a connector directly, bypassing the runner entirely — the capability
     object is derived from the persisted binding, not from the fsync ack
     (`aep_core/core/request_binding.py:1489-1503`).
  The authorization key is also **not itself barriered** (`aep_core/core/intents.py:762`
  is an ordinary `SET`), so an AOF rewind can lose it; the effect is
  conservative (a later preflight then refuses to dispatch).
- **R2-8 — single-use is by attempt, not by consumption.** The preflight
  *verifies* the authorization but does not delete it
  (`aep_core/core/intents.py:728`); it expires by TTL (`:762`). Replay is
  nevertheless fenced because the preflight also requires status
  `ABOUT_TO_FIRE` and version `== prepared_state_version` (`:713-715`), both of
  which change once the attempt resolves. The conservative alternative —
  consuming the key inside the preflight — was rejected in Phase 1B because it
  would make the documented read-only preflight
  (`docs/06-phase2-design.md:240-247`) a writer.
- **R2-9 — a stale or non-monotone aggregate refutes silently.** If S1 or S5
  is violated without a visible regression, the result is
  `FAILED_CONFIRMED` for an applied mutation. The protocol detects only
  `a1 < a0`.
- **R2-10 — the declared increment is self-asserted.** If the connector
  declares a larger `d` than one application actually adds, the protocol
  refutes an applied mutation. This is R2-5 applied to `d`.
- **R2-11 — older readers.** The baseline carries its own version
  (`aep.aggregate-baseline/1`); the envelope's `schema_version` is unchanged
  (Phase 56 deviation 1). A reader that predates the field rejects a record
  carrying it, so the class must not be enabled while such a reader can see
  the store.

---

### 3.3 P3 — Fail-closed liveness bound

> **P3.** Automated reconciliation of one intent terminates within a
> configurable attempt budget and a configurable duration budget, after which
> the intent is placed in a terminal automated state and the execution is
> withdrawn from normal scheduling.

**Budgets.** `max_reconciliation_attempts` (default 8) and
`max_reconciliation_duration_seconds` (default 24 h)
(`aep_core/core/intent_workflow.py:86-87`), both required positive (`:114-120`).
Backoff is full-jitter over `min(base·2^(n−1), cap)` with base 5 s and cap
300 s (`:88-89`, `:134-141`), sampled at
`aep_core/core/intent_recovery.py:541-544`.

**Termination test.** `aep_core/core/intent_recovery.py:528-533`; on exhaustion the
target becomes `PERMANENTLY_AMBIGUOUS` with reason
`reconciliation-attempt-or-duration-limit` (`:534-537`). Attempt counting is
monotone and re-checked inside the atomic script: a
`FIRED_UNCONFIRMED → FIRED_UNCONFIRMED` edge must increment `attempt_count` by
exactly one (`aep_core/core/intents.py:650-652`), and the first entry must start at
zero with `next_check_at >= reconcile_after` (`:645-649`). The duration budget
is measured from `reconcile_after`, so a long recovery outage does not extend
it.

**Ejection.** On `PERMANENTLY_AMBIGUOUS`: no longer eligible
(`aep_core/core/intent_recovery.py:151-157`); execution status becomes `PAUSED`
(`aep_core/core/intents.py:1038-1043`); no new intent may be created
(`aep_core/core/intents.py:574`, `:584-586`); operator resolution is possible only
via `PERMANENTLY_AMBIGUOUS → FIRED_CONFIRMED`/`FAILED_CONFIRMED`
(`aep_core/core/intents.py:88-95`; Lua `:514-515`), requiring the lease and exact
version like any other transition.

**Retention floor.** A ledger containing an `ABOUT_TO_FIRE`,
`FIRED_UNCONFIRMED`, or `PERMANENTLY_AMBIGUOUS` record forces a ≥ 31-day state
TTL (`aep_core/core/intents.py:681-688`, constant `:50`). Runner and recovery refuse
to start unless the store TTL covers the maximum reconciliation duration plus a
7-day operator window (`aep_core/core/intent_workflow.py:203-211`;
`aep_core/core/intent_recovery.py:132-140`).

**Declared residual windows for P3.**

- **R3-1 — conditional on the loop running.** A1 still applies. A2 no longer
  does: one bad execution no longer stops the others.
- **R3-2 — the budget is consulted only on the `UNKNOWN` branch.** Every other
  observation resolves immediately, so this is not a gap in practice, but the
  bound is not a global watchdog over the intent's lifetime.
- **R3-3 — lease contention does not consume budget**
  (`aep_core/core/intent_recovery.py:327-339`, `:397-398`).
- **R3-4 — "escalation" is not implemented** (§5.2).
- **R3-5 — escalated records still expire. CONFIRMED BY PROBE.** Phase 1B
  closed the sharper half: the retention floor now covers
  `PERMANENTLY_AMBIGUOUS`, so the escalating write can no longer shorten
  retention to seconds (`aep_core/core/intents.py:681-688`; regression
  `tests/test_residual_probes.py:232-245`). What remains is inherent to
  TTL-based retention: after the floor elapses, Redis deletes the record and
  the escalation evidence is gone without an operator having acted. *Evidence:*
  `tests/test_residual_probes.py:207-228` asserts the TTL is positive and
  bounded.
- **R3-6 — recovery discovery is not memory-bounded.** `scan_once` still
  accumulates every eligible `(execution_id, intent_id)` pair before acting
  (`aep_core/core/intent_recovery.py:208-234`); raised in
  `docs/07-phase2-gap-audit.md:33` and still true. The isolated-failure list is
  bounded (`aep_core/core/intent_recovery.py:58`), the candidate list is not.

---

### 3.4 Summary

| Property | Enforced by | Enforcement kind | Principal residual |
|---|---|---|---|
| P1 Fenced state | `aep_core/core/intents.py:428-692` (`:441`, `:455-456`, `:690`); `aep_core/core/storage.py:159-268` | Atomic, in-Redis | Bypass by any direct writer (R1-1); AOF rewind (R1-3, probe-confirmed) |
| P2 Detectable ambiguity | ordering `aep_core/core/intent_workflow.py:508-660`; ack chain `aep_core/core/durability.py:161-176` → `aep_core/core/intents.py:1181-1262` → `:738-764` → `:728`; recovery `aep_core/core/intent_recovery.py:437-570`; table `aep_core/core/intents.py:505-517` | Atomic for the state machine and for the authorization check; **in-process** for the ack itself | Cannot prove fsync to Lua (R2-7); connector truthfulness (R2-4) |
| P3 Fail-closed bound | `aep_core/core/intent_recovery.py:528-537`; budgets `aep_core/core/intent_workflow.py:86-87` | Per-intent, conditional on progress | No escalation mechanism (R3-4); escalated records expire (R3-5, probe-confirmed) |

---

## 4. Non-claims

| # | Non-claim | Why out of scope |
|---|---|---|
| NC-1 | **Exactly-once external execution.** | Redis and a legacy provider share no transaction coordinator (`docs/06-phase2-design.md:264`). The protocol converts this into declared ambiguity. |
| NC-2 | **Duplicate prevention.** AEP prevents *automatic* duplicates; it cannot prevent an effect the provider applied from a request it already received. | A dispatched request cannot be recalled (`docs/06-phase2-design.md:266`). |
| NC-3 | **HA, consensus, or split-brain immunity.** | Single instance; the lock is a lease (`docs/01-hld.md:24-25`, `aep_core/core/locks.py:9-13`). This is also why R1-3 has no local fix. |
| NC-4 | **A hardened trust domain.** | `protected-mode no`, no ACL (`redis/phase2.conf:3-4`); "no raw SET" is convention (`docs/02-tech-design.md:1156`). Any principal reaching the socket can violate P1 (R1-1) and can forge a dispatch authorization (R2-7). |
| NC-5 | **Durability beyond one local AOF fsync.** | `WAITAOF 1 0` requires one *local* fsync (`aep_core/core/durability.py:318`, `:332`); `WAIT` is explicitly not a substitute (`docs/06-phase2-design.md:228-231`). |
| NC-6 | **Recovery of an effect whose intent was lost with the host.** | `docs/06-phase2-design.md:292-294`. |
| NC-7 | **Authoritative negative inference from eventually consistent APIs.** | `NOT_APPLIED` is honoured only from `AUTHORITATIVE_READBACK` (`aep_core/core/connector_contract.py:232-237`); positive-only absence is a named violation (`:244-250`). Phase 56 adds a second source of `NOT_APPLIED`: `NEGATIVE_ONLY_READBACK` reaches it from an *unchanged* monotone aggregate, and only under S0–S5 (§1.5 (e)). That is not negative inference from an eventually consistent read: S5 excludes exactly that read, and a violated S5 is the declared residual R2-9. |
| NC-8 | **Compensation / rollback of a confirmed effect.** | Not implemented; routed to a separate workflow (`docs/06-phase2-design.md:411-413`). |
| NC-9 | **Operator alerting or incident delivery.** | Not implemented (§5.2). Recovery now records isolated scan failures and can call a `scan_failure_alert` (`aep_core/core/intent_recovery.py:159-196`), but nothing alerts on `PERMANENTLY_AMBIGUOUS`. |
| NC-10 | **Unbounded ledger retention.** | TTL-based (R1-2, R3-5); `docs/06-phase2-design.md:409-410`. |
| NC-11 | **Production readiness.** | `PRODUCTION` mode fails closed: no production vault or connector exists (`aep_core/core/intent_workflow.py:292-309`, `aep_core/core/request_vault.py:1-6`). Measurement runs in `EVALUATION` mode, whose weaker properties are declared in §1.7. |
| NC-12 | **Machine-checked proofs.** | Argued from code paths, not model-checked. `PAPER_ROADMAP.md:141` schedules TLA+/Hypothesis work as Phase 3A. |

---

## 5. Enforcement gaps: designed but not enforced in `aep_core/core/`

*(Phase 1A's §5.1 "capability contract unvalidated" and §5.3 "recovery loop not
fault-isolated" are closed; see §1.5(b) and assumption A2.)*

**5.1 Provider evidence is trusted without corroboration.** A connector
returning `DEFINITIVE_SUCCESS` yields `FIRED_CONFIRMED` and one returning
`DEFINITIVE_FAILURE` yields `FAILED_CONFIRMED`
(`aep_core/core/intent_workflow.py:677-683`) with no read-back cross-check. The
design's requirement for a published per-connector response-classification
table (`docs/06-phase2-design.md:174-176`) is expressed only as the two policy
frozensets (`aep_core/core/intent_workflow.py:92-98`).

**5.2 There is no escalation mechanism.** `docs/06-phase2-design.md:376-379`
requires a critical incident on `PERMANENTLY_AMBIGUOUS` and a warning on the
first `FIRED_UNCONFIRMED`. `aep_core/core/` emits neither. Phase 1B added
`scan_failure_alert` for *isolated scan failures* only
(`aep_core/core/intent_recovery.py:125`, `:186-196`) and `recovery_lag_alert`
for pass-duration SLO (`:124`, `:318-321`). Neither fires on an intent outcome.
"Ejects to operator escalation" in P3 therefore means "reaches a terminal
automated state and pauses the execution", nothing more.

**5.3 The operator is unauthenticated.** `actor` is validated only as a bounded
safe identifier (`aep_core/core/intents.py:182-185`). Any caller holding the lease
and current version can drive `PERMANENTLY_AMBIGUOUS → FAILED_CONFIRMED` and
re-enable new attempts (`aep_core/core/intents.py:596-598`). The design's audited
duplicate-risk override (`docs/06-phase2-design.md:140-143`) is **not
implemented**: the script rejects creation of any intent carrying a
`risk_acceptance_id` (`aep_core/core/intents.py:595`).

**5.4 Crash injection is in-process only.** §F1. No separate-process `SIGKILL`
in the suite, no partition test. Phase 1B added a real-crash *probe*
(`tests/aof_rewind_probe.py`) but it is a manual experiment, not coverage.

**5.5 No production vault or connector exists.** §1.7, NC-11.

---

## 6. Evidence index

| Artifact | Role |
|---|---|
| `aep_core/core/intents.py:428-692` | Intent CAS script — enforcement point for P1 and the state machine |
| `aep_core/core/intents.py:697-730` | Pre-dispatch preflight, including the Phase 1B authorization check (`:728`) |
| `aep_core/core/intents.py:738-764` | Dispatch-authorization script (Phase 1B) |
| `aep_core/core/intents.py:1181-1262` | `authorize_dispatch`: consumes the ack, then writes the authorization |
| `aep_core/core/intents.py:66-97`, `:505-517` | Exhaustive transition table, Python and Lua copies |
| `aep_core/core/durability.py:62-176` | `dispatch_scope`, `DurabilityAck`, the in-process guard registry, and its module-internal issuer |
| `aep_core/core/durability.py:229-332` | WAITAOF capability validation and the fsync barrier |
| `aep_core/core/connector_contract.py` | The production response-class contract and total classification |
| `aep_core/core/connector_contract.py:314-372`, `aep_core/core/intent_recovery.py:473-512`, `aep_core/core/intent_workflow.py:336-398` | Phase 56: the negative-only decision rule, its recovery branch, and the `a0` read |
| `tests/test_negative_only_readback.py`, `experiments/mock_api/tests/test_aggregate.py` | Phase 56: the class's tests, including 2^53 vs 2^53 + 1, key mismatch and non-monotone, and one test per mock knob |
| `aep_core/core/intent_recovery.py:198-325` | Fault-isolated scan pass and surviving `run_forever` |
| `aep_core/core/intent_recovery.py:381-570` | Claim-and-reconcile, typed-contract classification |
| `aep_core/core/intent_workflow.py:47-60`, `:234-317` | `DispatchMode` and the composition gate |
| `aep_core/core/request_vault.py:321-451` | The evaluation vault |
| `aep_core/core/storage.py:159-268` | Phase 1 base CAS, including Phase 2 state protection |
| `aep_core/core/locks.py:35-70`, `:119-240`, `:244-432` | Lease primitives and the capped auto-renewing lease |
| `tests/test_residual_probes.py` | Executable probes for R1-3 and R3-5 |
| `tests/aof_rewind_probe.py` | Real-crash AOF probe (manual experiment) |
| `redis/phase2.conf`, `compose.phase2.yml` | AOF configuration, image digest, loopback publication |
| `docs/06-phase2-design.md:178-294`, `:345-413` | Atomicity/durability boundary, crash table, capability contract, non-goals |
| `docs/07-phase2-gap-audit.md` | Prior adversarial audit; §5 records which findings remain open |
