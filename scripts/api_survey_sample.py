#!/usr/bin/env python3
"""Phase 116: draw the API survey sample (rule: docs/45-api-survey-pilot-protocol.md).

Reads the pinned APIs.guru list, ranks providers, APIs and operations by
SHA-256(seed|item), and writes the ordered candidates of each stratum. It reads
local files only: the list, and the directory's own archive at the pinned commit
(github.com/APIs-guru/openapi-directory), plus JSON files from its gh-pages branch
for the few specifications the archive lacks. It makes no network request.

  python3 scripts/api_survey_sample.py --list list.json --directory DIR/APIs \
      --extra JSON --out candidates.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

import yaml

SEED = "aep-phase-116-2026-12-31"
LIST_SHA256 = "dfac835d2d1f13dfdb82723d72be1acf567df53c1b710bf6d68e28b795696e66"
STRATA = [
    ("S1", {"payment", "financial"}),
    ("S2", {"ecommerce", "customer_relation", "marketing", "enterprise",
            "project_management", "time_management", "support", "forms"}),
    ("S3", {"messaging", "email", "telecom", "social", "collaboration"}),
    ("S4", {"cloud", "hosting", "developer_tools", "security", "iot", "storage",
            "backend", "monitoring", "tools"}),
]
OTHER = "S5"
MAX_OPERATIONS = 5

EXCLUDED = set("""
search query list get find lookup fetch read retrieve count filter describe show view
validate validation verify verification check preview estimate calculate calculation compute
quote simulate simulation test tests sandbox example echo ping health status compare match
login logout signin signout auth authenticate authentication authorize authorization oauth
oauth2 token tokens session sessions refresh password credentials
export download convert parse analyze analyse analysis detect detection translate predict
prediction classify recognize extract score report reports graphql
batch bulk multi multiple import
delete remove cancel void update edit modify set reset change replace patch rename move
enable disable activate deactivate archive unarchive restore close reopen lock unlock
pause resume stop approve reject accept decline mark sync
""".split())


def rank(item: str) -> str:
    return hashlib.sha256(f"{SEED}|{item}".encode()).hexdigest()


def words(text: str) -> set[str]:
    text = re.sub(r"\{[^}]*\}", " ", text)
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return {w for w in re.split(r"[^A-Za-z0-9]+", text.lower()) if w}


def stratum(categories: list[str]) -> str:
    for name, members in STRATA:
        if members & set(categories):
            return name
    return OTHER


def operations(spec: dict) -> list[str]:
    found = []
    for path, item in (spec.get("paths") or {}).items():
        op = item.get("post") if isinstance(item, dict) else None
        if not isinstance(op, dict) or op.get("deprecated"):
            continue
        if words(path) & EXCLUDED or words(str(op.get("operationId", ""))) & EXCLUDED:
            continue
        found.append(f"POST {path}")
    return sorted(found, key=rank)


def load_spec(url: str, directory: Path, extra: Path) -> dict:
    """The published JSON file if we hold it, else the YAML source in the archive."""
    relative = url.split("/v2/specs/", 1)[1]
    if (extra / relative).exists():
        return json.loads((extra / relative).read_bytes())
    source = directory / relative.replace(".json", ".yaml")
    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    return yaml.load(source.read_text(encoding="utf-8"), Loader=loader)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--extra", type=Path, required=True,
                        help="JSON files from the gh-pages branch, for specs the archive lacks")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--depth", type=int, default=14, help="candidate providers per stratum")
    args = parser.parse_args()
    raw = args.list.read_bytes()
    if hashlib.sha256(raw).hexdigest() != LIST_SHA256:
        raise SystemExit("the directory list is not the pinned one")

    pools: dict[str, dict[str, list[str]]] = {}
    entries = json.loads(raw)
    for key, entry in entries.items():
        info = entry["versions"][entry["preferred"]]["info"]
        if info.get("x-unofficialSpec"):
            continue
        name = stratum(info.get("x-apisguru-categories") or [])
        pools.setdefault(name, {}).setdefault(key.split(":")[0], []).append(key)

    rows = []
    for name in [s for s, _ in STRATA] + [OTHER]:
        taken = 0
        for provider in sorted(pools[name], key=rank):
            if taken == args.depth:
                break
            for key in sorted(pools[name][provider], key=rank):
                version = entries[key]["versions"][entries[key]["preferred"]]
                try:
                    spec = load_spec(version["swaggerUrl"], args.directory, args.extra)
                except Exception as error:  # recorded, never hidden
                    rows.append([name, "", provider, key, "", f"spec not read: {error}", ""])
                    continue
                ops = operations(spec)
                if not ops:
                    continue
                taken += 1
                docs = (spec.get("externalDocs") or {}).get("url", "")
                for number, op in enumerate(ops[:MAX_OPERATIONS], 1):
                    rows.append([name, taken, provider, key, number, op, docs])
                break
    with args.out.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["stratum", "provider_order", "provider", "api", "operation_order",
                         "operation", "directory_docs_link"])
        writer.writerows(rows)
    print({name: len(pool) for name, pool in sorted(pools.items())}, "rows", len(rows))


if __name__ == "__main__":
    main()
