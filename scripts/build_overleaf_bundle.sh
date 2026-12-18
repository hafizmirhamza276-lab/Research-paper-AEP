#!/usr/bin/env bash
# Build the anonymous Overleaf project for the ICML paper (phase 82, ICML-12).
#
#   bash scripts/build_overleaf_bundle.sh            # overleaf-icml/ + overleaf-icml.zip,
#                                                    # identifier audit, standalone
#                                                    # compile check vs main-anon.pdf
#   bash scripts/build_overleaf_bundle.sh --check    # no write; exit 1 on drift
#   bash scripts/build_overleaf_bundle.sh --private  # non-anonymous variant into
#                                                    # .scratch/overleaf-icml-private/
#   bash scripts/build_overleaf_bundle.sh --no-compile  # skip the compile check
#
# Rebuild paper-icml/main-anon.pdf first (scripts/build_icml_paper.sh
# --anonymous): the compile check compares against it. All logic lives in
# scripts/build_overleaf_bundle.py; see its docstring and docs/42 section 19.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

RUNNER=()
if [ -n "${AEP_NUMBER_PYTHON:-}" ]; then
  RUNNER=("$AEP_NUMBER_PYTHON")
elif command -v uv >/dev/null 2>&1; then
  RUNNER=(uv run --frozen python)
elif [ -x "${HOME}/.local/bin/uv" ]; then
  RUNNER=("${HOME}/.local/bin/uv" run --frozen python)
elif command -v python3 >/dev/null 2>&1; then
  RUNNER=(python3)
else
  echo "required command not found: uv or python3" >&2
  exit 127
fi

ARGS=()
COMPILE=1
for a in "$@"; do
  case "$a" in
    --no-compile) COMPILE=0 ;;
    --check|--private) COMPILE=0; ARGS+=("$a") ;;
    *) ARGS+=("$a") ;;
  esac
done
if [ "$COMPILE" -eq 1 ]; then
  ARGS+=(--compile-check)
fi

exec "${RUNNER[@]}" scripts/build_overleaf_bundle.py "${ARGS[@]}"
