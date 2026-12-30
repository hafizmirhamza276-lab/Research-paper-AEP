#!/usr/bin/env python3
"""Rule 5: a cell's prediction is committed before its first data commit.

``docs/26`` §3 rule 5 requires a pre-registration whose commit predates the data
it predicts, and rule 4 requires the issued prompt to be committed before the
phase's first data commit. Both have been asserted, cell by cell, in individual
phase reports. **Nothing has ever checked them across the whole history at
once**, which is what an artifact evaluator would do.

**The enumeration runs from the DATA, never from the predictions.** Listing
prediction files and confirming each has data would only confirm what exists; a
cell collected with no pre-registration at all would be invisible to it. So
every tracked collection root is discovered from ``git ls-files``, and a root
with no entry in ``EXPECTED`` is a **failure**, not a silent skip. Adding a
collection therefore forces a decision about its pre-registration.

**Both orderings are checked**, because a rebase, a cherry-pick or a clock skew
makes them disagree:

* by **commit date** -- what a reader sees in the log;
* by **ancestry** -- whether the prediction commit is genuinely reachable from
  the data commit, which is the property that survives a rewritten timeline.

``docs/25`` R14, ten instances: a green check means green over the domain it can
see. This one's domain is stated in ``DOMAIN`` below and printed on every run.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: What this check establishes, and what it cannot. Printed every run, because
#: an unstated domain is how ten R14 instances happened.
DOMAIN = """\
COVERS  : the ORDER of commits -- prediction before prompt before first data --
          by date and by ancestry, for every tracked collection root.
DOES NOT: (1) read the prediction's CONTENT, so a file committed early and
          rewritten later still passes here; git history shows the edit but this
          check does not inspect it.
          (2) know when data was COLLECTED, only when it was COMMITTED. A cell
          collected before its prediction and committed after would pass.
          (3) cover untracked collections -- the /root/aep* trees in docs/36 §4.
          Their ordering rests on the phase reports alone."""


@dataclass(frozen=True)
class Cell:
    """A collection root, and the files that pre-register it."""
    prediction: str | None
    prompt: str | None
    note: str = ""
    #: Set when the cell predates the rule that would have governed it. Rule 5
    #: was adopted in the phase 8 pre-registration (2026-08-27); a cell
    #: collected before it cannot retroactively acquire one, and pretending
    #: otherwise would be the audit lying about its own subject.
    predates_rule: bool = False


#: Every tracked collection root. A root missing from this table FAILS.
EXPECTED: dict[str, Cell] = {
    "experiments/results/matrix": Cell(
        None, None, predates_rule=True,
        note="The 432-run evaluation, collected across early August before "
             "rule 5 existed. Its design is recorded in the phase 2B and "
             "session-3 reports, not in a pre-registration.",
    ),
    "experiments/results/abd-immediate-2026-09-24": Cell(
        "prompts/phase-53-abd-immediate-2026-09-24.md",
        "prompts/phase-53-abd-immediate-2026-09-24.md",
        note="after_barrier_before_dispatch re-collected with "
             "SIGKILL_IMMEDIATE for the five baselines, because the mapping "
             "in experiments/baselines/crash_points.py delivered the original "
             "cell by the deferred watchdog. One file carries both the "
             "prediction and the issued scope; it is committed before the "
             "data and is NOT pooled with experiments/results/matrix, which "
             "is a different session.",
    ),
    "experiments/results/fsync-always": Cell(
        None, None, predates_rule=True,
        note="The three-run appendfsync=always cell, collected 2026-08-07 "
             "under amendment F0(iii). Same era as the matrix.",
    ),
    "experiments/results/stage3-replication-2026-08-13": Cell(
        None, None, predates_rule=True,
        note="Stage-3 replication, 2026-08-13, recovered onto main in phase "
             "29's branch reconciliation. Predates rule 5 by two weeks.",
    ),
    "experiments/results/b2-2026-08-21": Cell(
        "reports/phase-report-9-prediction-2026-08-21.md", None,
        note="Phase 9 prevention replication, session 0.",
    ),
    "experiments/results/b2-s1-2026-08-21": Cell(
        "reports/phase-report-9c-prediction-2026-08-21.md", None,
        note="Phase 9C sessions 1-3 share one pre-registration.",
    ),
    "experiments/results/b2-s2-2026-08-21": Cell(
        "reports/phase-report-9c-prediction-2026-08-21.md", None),
    "experiments/results/b2-s3-2026-08-21": Cell(
        "reports/phase-report-9c-prediction-2026-08-21.md", None),
    "experiments/results/b2-paired-s1-2026-08-28": Cell(
        "reports/phase-report-8-prediction-2026-08-27.md", None,
        note="Phase 8.4 paired sessions, v1.",
    ),
    "experiments/results/b2-paired-v2-s1-2026-08-28": Cell(
        "reports/phase-report-8-prediction-amendment-1-2026-08-28.md", None,
        note="v2: re-collected after amendment 1 introduced run-level "
             "interleaving.",
    ),
    "experiments/results/b2-paired-v2-s2-2026-08-28": Cell(
        "reports/phase-report-8-prediction-amendment-1-2026-08-28.md", None),
    "experiments/results/b2-paired-v2-s2-aborted-2026-08-28": Cell(
        "reports/phase-report-8-prediction-amendment-1-2026-08-28.md", None,
        note="Aborted and retained; a voided collection is evidence about the "
             "instrument.",
    ),
    "experiments/results/b2-paired-v2-s3-2026-08-28": Cell(
        "reports/phase-report-8-prediction-amendment-1-2026-08-28.md", None),
    "experiments/results/b2-paired-v2-s4-2026-08-28": Cell(
        "reports/phase-report-8-prediction-amendment-1-2026-08-28.md", None),
    "experiments/results/phase10-replication-drvfs-2026-09-02": Cell(
        "reports/phase-report-10-prediction-2026-09-02.md",
        "prompts/phase-10-wsl2-native-docker.md"),
    "experiments/results/phase10-replication-drvfs-arbb30-2026-09-02": Cell(
        "reports/phase-report-10-prediction-2026-09-02.md",
        "prompts/phase-10-wsl2-native-docker.md"),
    "experiments/results/phase10-replication-ext4-2026-09-02": Cell(
        "reports/phase-report-10-prediction-2026-09-02.md",
        "prompts/phase-10-wsl2-native-docker.md"),
    "experiments/results/phase10-replication-ext4-arbb30-2026-09-02": Cell(
        "reports/phase-report-10-prediction-2026-09-02.md",
        "prompts/phase-10-wsl2-native-docker.md"),
    "experiments/results/phase13-armA-s1-2026-09-03": Cell(
        "reports/phase-report-13-prediction-armA-2026-09-03.md",
        "prompts/phase-13-controlled-prevention.md"),
    "experiments/results/phase13-armA-s2-2026-09-03": Cell(
        "reports/phase-report-13-prediction-armA-2026-09-03.md",
        "prompts/phase-13-controlled-prevention.md"),
    "experiments/results/phase13-armA-s3-2026-09-03": Cell(
        "reports/phase-report-13-prediction-armA-2026-09-03.md",
        "prompts/phase-13-controlled-prevention.md"),
    "experiments/results/phase13-inflight-s1-2026-09-04": Cell(
        "reports/phase-report-13-prediction-inflight-2026-09-04.md",
        "prompts/phase-13-controlled-prevention.md"),
    "experiments/results/phase13-inflight-s2-2026-09-04": Cell(
        "reports/phase-report-13-prediction-inflight-2026-09-04.md",
        "prompts/phase-13-controlled-prevention.md"),
    "reports/raw/ws4-writeloss-s1-2026-09-07": Cell(
        "reports/phase-report-ws4-prediction-2026-09-04.md",
        "prompts/phase-14-write-loss.md"),
    "reports/raw/ws6-b5-s1-2026-09-08": Cell(
        "reports/phase-report-ws6-prediction-2026-09-07.md",
        "prompts/phase-15-b5-temporal.md",
        note="Attempts 1 and 2.",
    ),
    "reports/raw/ws6-b5-s1-2026-09-08-attempt3": Cell(
        "reports/phase-report-ws6-prediction-corrected-2026-09-08.md",
        "prompts/phase-15-b5-temporal.md",
        note="Attempt 3, under the corrected pre-registration.",
    ),
    "experiments/results/ws5-2026-09-10/t1-p0-everysec": Cell(
        "reports/phase-report-ws5-prediction-2026-09-10.md", None),
    "experiments/results/ws5-2026-09-10/t1-incomplete": Cell(
        "reports/phase-report-ws5-prediction-2026-09-10.md", None),
    "experiments/results/ws5-2026-09-10/t2-p30": Cell(
        "reports/phase-report-ws5-prediction-2026-09-10.md", None),
    "experiments/results/ws5-2026-09-10/t2-keying": Cell(
        "reports/phase-report-ws5-prediction-2026-09-10.md", None),
    "experiments/results/fsync-always-2026-09-14": Cell(
        "reports/phase-report-ws5-prediction-amendment-3-2026-09-14.md",
        "prompts/phase-21-ws5-always-launch.md",
        note="The 45-run always arm. Amendment 3 pinned the lower-mode "
             "threshold before a single run existed.",
    ),
    "reports/raw/INCIDENT-fsync-always-destroyed-2026-09-14": Cell(
        None, None, predates_rule=True,
        note="NOT a collection. Quarantined debris from a failed run, "
             "retained as incident evidence (phase 20 §6).",
    ),
    # Phase 97, the record-loss cell. It replaces phase 54, which is in RETIRED
    # below. Registered before any data exists: inert until discover() finds the
    # root, then order-checked. The date is the registration's, so this key never
    # has to change once data exists.
    "reports/raw/record-loss-2026-12-22": Cell(
        "reports/phase-report-97-record-loss-prediction-2026-12-22.md",
        "prompts/phase-97-record-loss-registration-2026-12-22.md",
        note="Detection when the intent record is destroyed: dm-flakey "
             "error_writes, kill, unmount, remount, restart, once per "
             "execution. 300 exposed executions per arm. STOPPED by the "
             "instrument after 10 and 4 exposed executions; kept as it is and "
             "not pooled with the second collection below.",
    ),
    # Phase 99, the second collection of the same cell, under its own
    # registration. Inert until discover() finds the root.
    "reports/raw/record-loss-v2-2026-12-23": Cell(
        "reports/phase-report-99-record-loss-v2-prediction-2026-12-23.md",
        "prompts/phase-99-record-loss-v2-2026-12-23.md",
        note="The record-loss cell again, with an unmount that also reaches "
             "copies of the mount in other mount namespaces. Question, arms, "
             "metrics, prediction, size and seed are those of phase 97.",
    ),
    # Phase 104, the same cell with a third arm, under its own registration.
    # Inert until discover() finds the root.
    "reports/raw/record-loss-v3-2026-12-24": Cell(
        "reports/phase-report-104-status-check-prediction-2026-12-24.md",
        "prompts/phase-104-status-check-2026-12-24.md",
        note="The record-loss cell with the arm B3C_INTENT_STATUS_CHECK: no "
             "barrier, but dispatch is withheld if Redis's INFO reports a "
             "persistence problem. AEP-full and B3 run again beside it. Not "
             "pooled with the two collections above. STOPPED after 270, 270 and "
             "280 exposed executions, once the computer had been suspended; kept "
             "as it is and not pooled with its repeat below.",
    ),
    # Phase 105, the repeat of that collection, under its own registration.
    # Inert until discover() finds the root.
    "reports/raw/record-loss-v4-2026-12-28": Cell(
        "reports/phase-report-105-status-check-v2-prediction-2026-12-28.md",
        "prompts/phase-105-status-check-v2-2026-12-28.md",
        note="The phase 104 cell again: arms, question, size, seed, fault, "
             "prediction and analysis are the same. New: it stops when the "
             "clocks show that the computer was suspended.",
    ),
    # Phase 107: one registration, two collections. Both inert until discover() finds
    # their roots.
    "reports/raw/record-loss-v5-2026-12-28": Cell(
        "reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md",
        "prompts/phase-107-reviewer-baselines-2026-12-28.md",
        note="The record-loss cell with B3 on a Redis with appendfsync always, and "
             "B3 on everysec beside it. Not pooled with the four collections above.",
    ),
    "experiments/results/reviewer-baselines-2026-12-28": Cell(
        "reports/phase-report-107-reviewer-baselines-prediction-2026-12-28.md",
        "prompts/phase-107-reviewer-baselines-2026-12-28.md",
        note="B4c (B4b that records a timeout as unknown) and B4r (B4 that reads "
             "back before it retries), with AEP-full beside them, at the four crash "
             "points all systems share and crash-free. Not pooled with the matrix.",
    ),
    # Phase 112. Inert until discover() finds the root.
    "experiments/results/combined-baseline-2026-12-30": Cell(
        "reports/phase-report-112-combined-baseline-prediction-2026-12-30.md",
        "prompts/phase-112-combined-baseline-2026-12-30.md",
        note="B4cr (B4c and B4r together) beside AEP-full, B4c and B4r with a prompt "
             "and truthful read-back, and beside AEP-full and B4r with one that is late "
             "or stale. A new seed; not pooled with phase 107 or the matrix.",
    ),
    "reports/raw/effect-block-2026-12-23": Cell(
        "reports/phase-101-effect-block-registration-2026-12-23.md",
        "prompts/phase-101-agent-study-harness-2026-12-23.md",
        note="The effect-block agent study, pilot and main run. The runner "
             "refuses to call a model until the registration is committed.",
    ),
    # Phase 40, the agent-reachability workstream. These four roots were
    # tracked and had no entry here, so this check failed on all four from
    # 2026-09-18 until 2026-09-24 -- correctly: the table did not say where
    # their pre-registration was. It exists. ``prompts/phase-40-agent-
    # reachability.md`` was committed 2026-09-17, before every one of them,
    # and each stage's governing amendment precedes its own data. The finding
    # and the ordering evidence are in
    # ``reports/prereg-order-phase40-2026-09-24.md``.
    #
    # The pre-registration goes in the PREDICTION slot although it lives under
    # ``prompts/``, because ``prediction_paths()`` is what ``check_blobs``
    # pins -- a phase 40 in the prompt slot would be order-checked and free to
    # be rewritten. Same shape as the phase 53 entry above.
    "reports/raw/phase40-deployment-2026-09-18": Cell(
        None, None, predates_rule=True,
        note="NOT a collection. Two Azure metadata files (account-show.json, "
             "deployment-show.json) captured as the evidence for amendment 1 "
             "-- the deployment reports an alias, not a version-pinned "
             "snapshot. No run directory, so nothing a prediction predicts. "
             "predates_rule is borrowed here as the not-a-collection escape, "
             "as it is for the INCIDENT root above; see "
             "reports/prereg-not-a-collection-flag-2026-09-24.md.",
    ),
    "reports/raw/phase40-stage-10-interactive-2026-09-21": Cell(
        "prompts/phase-40-agent-reachability.md", None,
        note="Phase 40 stage 10, re-run on the interactive loop. In force at "
             "collection: amendments 4 (interactive loop, 2026-09-18) and 5 "
             "(cost criterion, 2026-09-21), both committed before it. The "
             "live collection is outside the repository; this root is its "
             "tracked text evidence.",
    ),
    "reports/raw/phase40-stage-30-2026-09-21": Cell(
        "prompts/phase-40-agent-reachability.md", None,
        note="Phase 40 stage 30, the first collection under amendment 6 "
             "(same-payment re-decision, committed 2026-09-21T15:19, two and "
             "a half hours before the data).",
    ),
    "reports/raw/phase40-stage-100-2026-09-22": Cell(
        "prompts/phase-40-agent-reachability.md", None,
        note="Phase 40 stage 100 -- the stage that FAILED and closed the "
             "workstream by author decision. First collection under "
             "amendments 8 (paired seeding) and 9 (transmission boundary); "
             "amendment 7 withdrew the stage-30 clause before it.",
    ),
    # Phase 59 (N1.4b-1). Registered before any data exists, the shape phase
    # 54 used: inert until discover() finds the root, then order-checked.
    "experiments/results/n1-negative-only-2026-12-15": Cell(
        "reports/phase-report-58-n1-prediction-2026-12-15.md", None,
        note="N1 NEGATIVE_ONLY_READBACK collection, 1 080 runs, "
             "pre-registered in phase 58 (bb44175). Collection command in "
             "section 6 of the prediction file.",
    ),
    # Phase 63 (N5.2 pilot). Registered before any live API call, following
    # the same shape as the phase 54 and 59 entries: inert until discover()
    # finds the root, then order-checked. Amendment 5 (docs/40) authorises
    # the N5 study; the prediction file must be committed before the first
    # live call. The root does not exist yet.
    "experiments/results/n5-pilot-2026-12-16": Cell(
        "reports/phase-report-63-n5-pilot-prediction-2026-12-16.md", None,
        note="N5 agent-in-the-loop pilot, 140 episodes (T1-REFUND, faults "
             "F1-F3, arms 1-3, one model slot, one prompt slot). "
             "Pre-registered in phase 63. Amendment 5 (docs/40) authorises "
             "the N5 study. Author must commit the prediction file before "
             "any live LLM API call and add a prereg-blobs.json entry by "
             "hand after committing (do not use --update-blobs).",
    ),
}



@dataclass(frozen=True)
class Retired:
    """A pre-registration that was withdrawn before any data existed."""
    superseded_by: str
    #: Path prefix of the collection root it named. Nothing may EVER have been
    #: committed under it: "never collected" is checked, not taken on trust.
    root_prefix: str
    reason: str


#: Withdrawn pre-registrations. An entry is NOT an exemption. The file stays
#: pinned to its recorded blob like every other one, and ``check_retired`` adds
#: conditions that a registration in use does not have to meet.
RETIRED: dict[str, Retired] = {
    "prompts/phase-54-record-loss-restart-2026-09-24.md": Retired(
        superseded_by="reports/phase-report-97-record-loss-prediction-2026-12-22.md",
        root_prefix="experiments/results/b1-record-loss-",
        reason="Never collected. As written, its restart does not lose the "
               "record, two of its four delivery checks cannot work, and about "
               "one execution in ten meets the fault (phase 95 report, "
               "section 4).",
    ),
}


#: Tracked record of each prediction's blob at its FIRST commit.
#:
#: Phase 37 stated the audit's largest blind spot: it reads commit ORDER, never
#: the prediction's CONTENT, so a file committed early and rewritten later
#: passes. This closes it the way ``RAW-SHA256SUMS`` closes the equivalent gap
#: for raw trees -- it does not PREVENT a rewrite, it makes one visible.
#:
#: Two comparisons, because they catch different things:
#:   current vs recorded  -- the file was edited after being pre-registered
#:   first-commit vs recorded -- the HISTORY was rewritten under it
BLOBS = ROOT / "reports" / "prereg-blobs.json"



#: Pre-registrations whose current blob differs from their first, with the
#: ruling on each. An entry here does NOT excuse a future edit: the check
#: compares the CURRENT blob against the recorded current, so any further change
#: fails. It records that this difference was examined and classified.
EDITED: dict[str, str] = {
    "reports/phase-report-9-prediction-2026-08-21.md":
        "Two amendments appended in-file on 2026-08-21 at 19:55 and 20:09, "
        "SIX DAYS before the first data commit (2026-08-27). Ordering is "
        "sound; the deviation is that they were written into the original "
        "rather than as separate files, which is the convention rule 5 "
        "settled on later. 135 insertions, 0 deletions.",
    "reports/phase-report-ws6-prediction-corrected-2026-09-08.md":
        "Edited twice on 2026-09-09, AFTER the 2026-09-08 data commit. "
        "Examined: 104 insertions, 0 deletions, and the added text labels "
        "itself in its first line -- 'Recorded 8 September, after the "
        "corrected cell was read. Deliberately not fixed.' It documents a "
        "defect found in the verdict script and declines to change it, "
        "precisely because the script had read data. No hypothesis, "
        "threshold or margin was altered. So: a convention violation, not a "
        "changed prediction -- post-data material belongs in a report, not "
        "appended to the pre-registration, because a reader should not need "
        "git to tell which half is which.",
}


def first_blob(path: str, repo: Path = ROOT) -> str:
    """The blob hash of `path` as it stood in its first commit."""
    sha, _ = first_commit(path, repo)
    if not sha:
        return ""
    return git("rev-parse", f"{sha}:{path}", repo=repo)


def head_blob(path: str, repo: Path = ROOT) -> str:
    return git("rev-parse", f"HEAD:{path}", repo=repo)


def prediction_paths(table: dict[str, Cell]) -> list[str]:
    seen = {c.prediction for c in table.values() if c.prediction}
    return sorted(seen)


def pinned_paths(table: dict[str, Cell], retired: dict[str, Retired]) -> list[str]:
    """Every file whose blob is recorded: registrations in use, and retired ones."""
    return sorted({*prediction_paths(table), *retired})


def check_retired(repo: Path, table: dict[str, Cell],
                  retired: dict[str, Retired]) -> list[str]:
    """A retirement is honest only if nothing was collected under it."""
    problems: list[str] = []
    in_use = {p for c in table.values() for p in (c.prediction, c.prompt) if p}
    for rel, entry in sorted(retired.items()):
        if not git("ls-tree", "HEAD", "--", rel, repo=repo):
            problems.append(f"{rel}: retired, but the file is gone. A retired "
                            "pre-registration stays readable")
        if rel in in_use:
            problems.append(f"{rel}: retired, but a cell still names it")
        if entry.superseded_by not in prediction_paths(table):
            problems.append(f"{rel}: retired in favor of {entry.superseded_by}, "
                            "which pre-registers no cell")
        # All of history, not only today's tree: data that was committed and
        # deleted was still collected.
        if git("log", "--all", "--format=%H", "--", f"{entry.root_prefix}*",
               repo=repo):
            problems.append(f"{rel}: retired as never collected, but the history "
                            f"has files under {entry.root_prefix}*")
    return problems


def write_blobs(repo: Path = ROOT, table: dict[str, Cell] | None = None) -> int:
    retired = RETIRED if table is None else {}
    table = EXPECTED if table is None else table
    payload = {
        "note": (
            "Blob hash of each pre-registration at its FIRST commit. Written by "
            "scripts/check_prereg_order.py --update-blobs. A mismatch means the "
            "file was edited after it was pre-registered, or the history was "
            "rewritten under it. Rule 5: amendments are NEW FILES; the original "
            "stays unedited."
        ),
        "blobs": {
            rel: {
                "first": first_blob(rel, repo),
                "current": head_blob(rel, repo),
                **({"edited": EDITED[rel]} if rel in EDITED else {}),
            }
            for rel in pinned_paths(table, retired)
        },
    }
    # newline="\n" explicitly: the measurement host is Windows, and
    # write_text's default translates every "\n" to "\r\n" there. Without this
    # the first --update-blobs run on Windows rewrites all 60-odd lines of a
    # file whose whole purpose is to make a real change visible, and the
    # one-line addition it was run for is buried in the churn. Observed
    # 2026-09-24 while recording phase 40's blob.
    BLOBS.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n",
                     encoding="utf-8", newline="\n")
    print(f"wrote {BLOBS} ({len(payload['blobs'])} predictions)")
    return 0


def check_blobs(repo: Path = ROOT, table: dict[str, Cell] | None = None,
                blobs_path: Path | None = None,
                retired: dict[str, Retired] | None = None) -> list[str]:
    """Every pre-registration, in use or retired, is as first committed."""
    if retired is None:
        retired = RETIRED if table is None else {}
    table = EXPECTED if table is None else table
    # Repo-relative: the record lives in the repository being audited, not in
    # whichever checkout this module happens to be imported from. Using the
    # module constant made a synthetic repo read the real record.
    path = blobs_path or (repo / "reports" / "prereg-blobs.json")
    if not path.is_file():
        return [f"{path.name} is missing; run --update-blobs"]

    recorded = json.loads(path.read_text(encoding="utf-8")).get("blobs", {})
    problems: list[str] = []

    for rel in pinned_paths(table, retired):
        if rel not in recorded:
            problems.append(
                f"{rel}: pre-registered but has no recorded blob -- a new "
                "prediction was added without recording it, so a later edit "
                "to it would be invisible"
            )
            continue
        entry = recorded[rel]
        got_first = first_blob(rel, repo)
        got_head = head_blob(rel, repo)
        if got_first and got_first != entry.get("first"):
            problems.append(
                f"{rel}: first-commit blob {got_first[:8]} != recorded "
                f"{str(entry.get('first'))[:8]} -- the history was rewritten "
                "under it"
            )
        if got_head and got_head != entry.get("current"):
            problems.append(
                f"{rel}: current blob {got_head[:8]} != recorded "
                f"{str(entry.get('current'))[:8]} -- the pre-registration was "
                "EDITED. Rule 5: amendments are new files; the original stays "
                "unedited. If the edit is deliberate, classify it in EDITED "
                "and re-run --update-blobs, so the change is examined rather "
                "than absorbed"
            )
        # An unexamined divergence between first and current is a finding even
        # when both match the record, because the record was written from this
        # same history and would otherwise bless it silently.
        if (entry.get("first") != entry.get("current")
                and "edited" not in entry):
            problems.append(
                f"{rel}: recorded first and current blobs differ with no "
                "ruling in EDITED -- it was edited after pre-registration and "
                "nobody has said why"
            )
    for rel in sorted(set(recorded) - set(pinned_paths(table, retired))):
        problems.append(f"{rel}: recorded but no longer pre-registers any cell")
    return problems


def git(*args: str, repo: Path = ROOT) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args],
                          capture_output=True, text=True)
    return done.stdout.strip()


def first_commit(path: str, repo: Path = ROOT) -> tuple[str, str]:
    """(sha, iso date) of the earliest commit touching `path`."""
    # --all, so a file committed on an unmerged branch is FOUND and then
    # rejected by the ancestry check with a precise message, rather than
    # reported as "not in the history" for a file a reader can plainly see.
    out = git("log", "--all", "--reverse", "--format=%H|%cI", "--", path,
              repo=repo)
    if not out:
        return ("", "")
    sha, _, date = out.splitlines()[0].partition("|")
    return (sha, date)


def is_ancestor(a: str, b: str, repo: Path = ROOT) -> bool:
    if not a or not b:
        return False
    done = subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", a, b],
        capture_output=True)
    return done.returncode == 0


def discover(repo: Path = ROOT) -> set[str]:
    """Collection roots, from the tracked data."""
    roots: set[str] = set()
    for f in git("ls-files", repo=repo).splitlines():
        parts = f.split("/")
        if f.startswith("experiments/results/") and len(parts) > 3:
            if parts[2] == "ws5-2026-09-10" and len(parts) > 4:
                roots.add("/".join(parts[:4]))
            else:
                roots.add("/".join(parts[:3]))
        elif f.startswith("reports/raw/") and len(parts) > 3:
            roots.add("/".join(parts[:3]))
    return roots


def audit(repo: Path = ROOT, expected: dict[str, Cell] | None = None,
          retired: dict[str, Retired] | None = None) -> int:
    if retired is None:
        retired = RETIRED if expected is None else {}
    table = EXPECTED if expected is None else expected
    found = discover(repo)
    failures: list[str] = []
    rows: list[tuple[str, ...]] = []

    for root in sorted(found):
        cell = table.get(root)
        if cell is None:
            failures.append(
                f"{root}: tracked collection with no entry in EXPECTED. "
                "Either it is pre-registered and the table must say where, or "
                "it was collected without a pre-registration -- which is the "
                "finding this check exists to surface."
            )
            rows.append((root, "UNMAPPED", "", "", "", "FAIL"))
            continue

        data_sha, data_date = first_commit(root, repo)
        if cell.predates_rule:
            rows.append((root, "n/a", "n/a", data_sha[:7], data_date[:10],
                         "EXEMPT"))
            continue

        verdict = "ok"
        pre_sha = pre_date = pro_sha = pro_date = ""
        for label, rel in (("prediction", cell.prediction),
                           ("prompt", cell.prompt)):
            if rel is None:
                continue
            sha, date = first_commit(rel, repo)
            if label == "prediction":
                pre_sha, pre_date = sha, date
            else:
                pro_sha, pro_date = sha, date
            if not sha:
                failures.append(f"{root}: {label} {rel} is not in the history")
                verdict = "FAIL"
                continue
            if date > data_date:
                failures.append(
                    f"{root}: {label} committed {date[:10]} AFTER first data "
                    f"{data_date[:10]}"
                )
                verdict = "FAIL"
            if not is_ancestor(sha, data_sha, repo):
                failures.append(
                    f"{root}: {label} {sha[:7]} is not an ancestor of the "
                    f"first data commit {data_sha[:7]}"
                )
                verdict = "FAIL"
        rows.append((root, pre_sha[:7] or "-", pre_date[:10] or "-",
                     data_sha[:7], data_date[:10], verdict))

    print("=" * 100)
    print("RULE 5 / RULE 4 ORDER AUDIT")
    print("=" * 100)
    print(DOMAIN)
    print()
    print("%-52s %-9s %-11s %-9s %-11s %s"
          % ("collection root", "pred", "pred date", "data", "data date", "verdict"))
    print("-" * 100)
    for row in rows:
        print("%-52s %-9s %-11s %-9s %-11s %s" % row)
    print()
    blob_problems = check_blobs(repo, table, retired=retired)
    failures.extend(blob_problems)
    failures.extend(check_retired(repo, table, retired))
    for rel, entry in sorted(retired.items()):
        print(f"RETIRED: {rel}\n  replaced by {entry.superseded_by}\n  {entry.reason}")
    print(f"pre-registrations byte-identical to their first commit: "
          f"{'yes' if not blob_problems else 'NO'}")
    print()
    print(f"cells: {len(rows)}   "
          f"ok: {sum(1 for r in rows if r[-1] == 'ok')}   "
          f"exempt: {sum(1 for r in rows if r[-1] == 'EXEMPT')}   "
          f"failing: {sum(1 for r in rows if r[-1] == 'FAIL')}")
    if failures:
        print()
        print("FAILURES")
        for f in failures:
            print("  - " + f)
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument(
        "--update-blobs",
        action="store_true",
        help="record each pre-registration's first-commit blob and exit",
    )
    args = parser.parse_args(argv)
    if args.update_blobs:
        return write_blobs(args.repo)
    return audit(args.repo)


if __name__ == "__main__":
    sys.exit(main())
