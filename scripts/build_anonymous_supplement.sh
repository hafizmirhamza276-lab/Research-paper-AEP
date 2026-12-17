#!/usr/bin/env bash
# Build the ICML anonymous supplementary zip from tracked files only.
#
# Thin wrapper: all logic lives in the Python companion so we get zipfile's
# deterministic byte layout (sorted entries, fixed 1980-01-01 mtime, fixed
# external_attr, no extra fields, no zip comment) without reimplementing it
# in shell.
#
# See docs/43-icml-supplement.md for the policy this script implements.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$here/build_anonymous_supplement.py" "$@"
