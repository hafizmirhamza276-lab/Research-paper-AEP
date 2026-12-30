# Phase 111 engine pilot: raw records

**Exploratory pilot. Not pre-registered. Nothing here may be used as a paper result.**

Session `pilot-20261230T102615Z`, run by the author on 2026-12-30.

| file | what it is |
|---|---|
| `executions.jsonl` | one record per execution, byte for byte as the harness wrote it. The table needs only this |
| `ledger.csv` | the mock API's ledger, one row per applied call, exported from `ledger.sqlite3`. The independent count of effects |
| `manifest.json` | seed, versions, image, kernel, commit; byte for byte |
| `SHA256SUMS` | hashes of the three files |

```bash
.venv/bin/python -m experiments.engine_pilot.table reports/phase-111-engine-pilot-data
```

**Why it is not under `reports/raw/`.** `scripts/check_prereg_order.py` fails on every tracked
root there that has no pre-registration, and this pilot has none. The only exemption in that
script means "collected before the rule existed", which would be false here. That check does not
look in this directory, so this file says it instead.

**Not kept here:** worker logs, the root device log and the saved SQLite copies. They exist only
in `.scratch/phase-111`, which is not in git.
