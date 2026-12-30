#!/usr/bin/env bash
# Build the ICML 2027 port of the manuscript (paper-icml/main.tex).
#
# This is the ICML-side counterpart of scripts/build_paper.sh. It never
# writes under paper/ (the IEEE tree is left exactly where it is). A
# completed build lands in paper-icml/ (main.pdf, main-anon.pdf), promoted
# atomically from a scratch directory in .scratch/paper-icml-build/, just
# like the IEEE build.
#
# Usage, from the repository root:
#   bash scripts/build_icml_paper.sh               # normal   -> paper-icml/main.pdf
#   bash scripts/build_icml_paper.sh --anonymous   # anon     -> paper-icml/main-anon.pdf
#
# The ICML build reads paper/generated/ and paper/figures/ by path (via
# TEXINPUTS below), so the number macros and figures do not need to be
# copied into paper-icml/. That is the invariant docs/41 S3 asked for:
# one generated source, two paper trees.
#
# ANONYMOUS BUILD. The icml2027 class already removes the typeset author
# block in submission mode, but this is belt and braces: when ANON=1 we
#   (a) define \ANONYMOUS before reading main.tex, so the \ifanonymous
#       branch in paper-icml/main.tex empties the author macros at the
#       source level (not just the typeset layer);
#   (b) pass pdfTeX primitives to suppress /PTEX.FileName, /CreationDate,
#       /ModDate and /ID -- the same four primitives the IEEE build uses,
#       chosen for the same reasons (see scripts/build_paper.sh lines
#       45-65 for the measurement notes);
#   (c) run scripts/check_icml_anonymity.py on the staged PDF, which
#       scans both the extracted text and the raw bytes for the author's
#       name, affiliation and repository owner. The gate must pass on the
#       anonymous build before the PDF is promoted.
#
# PATH GATE and AI-LANGUAGE GATE run on EVERY build (both normal and
# anonymous), same as scripts/build_paper.sh, because a repository path or
# an AI-tool word is wrong in every variant. The one exception is the AI
# Disclosure Statement, which ICML 2027 requires (phase 110).
#
# PAGE GATE (phase 72) runs on every build too: scripts/check_icml_pages.py
# measures the main text (everything before the References heading) in the
# staged PDF and fails above the ICML 8-page limit (docs/42 section 13).
set -euo pipefail

ANON=0
JOB="main"
TEXINPUT="main.tex"

if [ "${1:-}" = "--anonymous" ]; then
  ANON=1
  JOB="main-anon"
  # The three pdfTeX primitives are here rather than in main.tex so the
  # non-anonymous build is untouched by construction.
  #   \pdfsuppressptexinfo=-1 stops pdfTeX writing /PTEX.FileName etc
  #     into embedded figures (which otherwise carry the absolute build
  #     path and so, by search, the repository owner's name).
  #   \pdfinfoomitdate=1 omits /CreationDate and /ModDate (both carry a
  #     +hh'mm' locality offset).
  #   \pdftrailerid{} removes the last per-build varying identifier.
  TEXINPUT="\pdfsuppressptexinfo=-1 \pdfinfoomitdate=1 \pdftrailerid{}\def\ANONYMOUS{}\input{main.tex}"
elif [ "$#" -ne 0 ]; then
  echo "usage: $0 [--anonymous]" >&2
  exit 2
fi

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PAPER_ICML="${AEP_PAPER_ICML_DIR:-${ROOT}/paper-icml}"
PAPER_IEEE="${AEP_PAPER_DIR:-${ROOT}/paper}"
PDFLATEX="${AEP_PDFLATEX:-pdflatex}"
BIBTEX="${AEP_BIBTEX:-bibtex}"

# Resolve every required command before touching any existing output.
# Mirrors scripts/build_paper.sh so an environment that cannot run the
# IEEE build also cannot run this one.
required_commands=("$PDFLATEX" "$BIBTEX" grep head mktemp mkdir cp mv rm)
for required in "${required_commands[@]}"; do
  if ! command -v "$required" >/dev/null 2>&1; then
    echo "required paper-build command not found: $required" >&2
    exit 127
  fi
done

# The runner used for Python-side gates (check_icml_anonymity.py,
# check_no_repo_paths.py, check_no_ai_language.py). Same resolution
# strategy scripts/build_paper.sh uses, so a configured override, uv, or
# python3 all work.
RUNNER=()
if [ -n "${AEP_NUMBER_PYTHON:-}" ]; then
  if ! command -v "$AEP_NUMBER_PYTHON" >/dev/null 2>&1; then
    echo "configured paper-number Python not found: $AEP_NUMBER_PYTHON" >&2
    exit 127
  fi
  RUNNER=("$AEP_NUMBER_PYTHON")
elif command -v uv >/dev/null 2>&1; then
  RUNNER=(uv run --frozen python)
elif [ -x "${HOME}/.local/bin/uv" ]; then
  RUNNER=("${HOME}/.local/bin/uv" run --frozen python)
elif command -v python3 >/dev/null 2>&1; then
  RUNNER=(python3)
else
  echo "required paper-number command not found: uv or python3" >&2
  exit 127
fi

SCRATCH_PARENT="${ROOT}/.scratch/paper-icml-build"
mkdir -p "$SCRATCH_PARENT"
BUILD_DIR="$(mktemp -d "${SCRATCH_PARENT}/${JOB}.XXXXXX")"
STAGED_PDF="${PAPER_ICML}/.${JOB}.pdf.stage.$$"
STAGED_LOG="${PAPER_ICML}/.${JOB}.log.stage.$$"
STAGED_BBL="${PAPER_ICML}/.${JOB}.bbl.stage.$$"
STAGED_BLG="${PAPER_ICML}/.${JOB}.blg.stage.$$"

cleanup() {
  # Leave the scratch directory before deleting it: the script cds into it,
  # and removing the cwd made later shell calls print
  # "getcwd() failed: No such file or directory" on exit.
  cd "$ROOT" 2>/dev/null || cd / || true
  rm -rf -- "$BUILD_DIR" || true
  rm -f -- "$STAGED_PDF" "$STAGED_LOG" "$STAGED_BBL" "$STAGED_BLG" || true
}
trap cleanup EXIT

# TEXINPUTS covers BOTH trees. paper-icml/ is searched first (own main.tex,
# sections, bibliography-style, style files), then paper/ so
# "\input{generated/numbers}" and "\includegraphics{figures/*}" resolve
# without any copy of those two directories under paper-icml/.
#
# The leading "." is load-bearing (see scripts/build_paper.sh comment);
# it keeps the scratch directory at the front so the .bbl bibtex just
# wrote is the one pdflatex opens, and not a stale paper-icml/main.bbl
# left from a previous run.
export TEXINPUTS=".:${PAPER_ICML}//:${PAPER_IEEE}//:${TEXINPUTS:-}"
export BIBINPUTS=".:${PAPER_ICML}:${PAPER_IEEE}:${BIBINPUTS:-}"
# Phase 66. bibtex finds its .bst through BSTINPUTS, NOT TEXINPUTS. The IEEE
# build uses a .bst from the TeX distribution, so it never needed this; the
# ICML build uses the vendored paper-icml/icml2027.bst, and without this line
# bibtex stopped with "I couldn't open style file icml2027.bst" (exit 2),
# which set -e turned into a silent exit 2. Not recursive: the vendor .bst
# sits at the top of paper-icml/.
export BSTINPUTS=".:${PAPER_ICML}:${BSTINPUTS:-}"

# Phase 81. pdflatex wraps log lines at 79 columns (`max_print_line`
# default), which can split the `(./${JOB}.bbl` token that the bbl-identity
# grep below searches for on a single line. A wrap happened mid-phase-80:
# the grep returned nothing and `set -e` exited with no visible cause.
# Setting `max_print_line` to 10000 keeps every log line intact so the
# bbl-identity check stays honest. See docs/42 section 18.3 and
# reports/phase-report-80-icml-polish-2026-12-17.md.
export max_print_line=10000

# Loud failure. Every pdflatex/bibtex pass runs through run_tex. On a non-zero
# exit it copies the log out of the scratch directory (which the EXIT trap
# deletes) to a retained location, prints the first error lines and that
# path, and exits non-zero. Before phase 66 the passes ran with stdout sent to
# /dev/null under set -e, so a failure printed nothing at all.
FAIL_DIR="${SCRATCH_PARENT}/last-failure"
run_tex() {
  # $1: label ("pdflatex pass N" / "bibtex"); $2: log file name; rest: command.
  local label="$1" logname="$2"
  shift 2
  local rc=0
  "$@" >"${BUILD_DIR}/${label// /-}.stdout" 2>&1 || rc=$?
  if [ "$rc" -eq 0 ]; then
    return 0
  fi
  mkdir -p "$FAIL_DIR"
  local kept="${FAIL_DIR}/${JOB}-${label// /-}.log"
  if [ -f "${BUILD_DIR}/${logname}" ]; then
    cp -- "${BUILD_DIR}/${logname}" "$kept"
  else
    cp -- "${BUILD_DIR}/${label// /-}.stdout" "$kept"
  fi
  {
    echo
    echo "BUILD FAILED: ${label} exited with status ${rc} (${JOB})."
    if [ "$logname" = "${JOB}.blg" ]; then
      echo "first bibtex errors:"
      grep -E "^I couldn't|^I found|---line|^Warning--|error message" "$kept" \
        | head -n 10 | sed 's/^/  /' || true
    else
      echo "first LaTeX errors (lines starting with '!'):"
      if ! grep -n -A2 '^!' "$kept" | head -n 15 | sed 's/^/  /'; then
        echo "  (no '!' line in the log; tail follows)"
        tail -n 15 "$kept" | sed 's/^/  /'
      fi
    fi
    echo "retained log: ${kept}"
  } >&2
  exit "$rc"
}

cd "$BUILD_DIR"

echo "=== pdflatex / bibtex / pdflatex x2-4 (${JOB}, staged) ==="
run_tex "pdflatex pass 1" "${JOB}.log" \
  "$PDFLATEX" -interaction=nonstopmode -halt-on-error -jobname="$JOB" "$TEXINPUT"
run_tex "bibtex" "${JOB}.blg" "$BIBTEX" "$JOB"
run_tex "pdflatex pass 2" "${JOB}.log" \
  "$PDFLATEX" -interaction=nonstopmode -halt-on-error -jobname="$JOB" "$TEXINPUT"
run_tex "pdflatex pass 3" "${JOB}.log" \
  "$PDFLATEX" -interaction=nonstopmode -halt-on-error -jobname="$JOB" "$TEXINPUT"
# Phase 66. Three passes are not always enough for this document: the third
# pass still logged "Label(s) may have changed. Rerun to get cross-references
# right." (measured 2026-12-16; a fourth pass settled it). Rerun, bounded, and
# let the gate below refuse a build whose labels never settled.
RERUN_RE='Rerun to get (cross-references|outlines) right|Label\(s\) may have changed'
passes=3
extra_pass=4
while grep -qE "$RERUN_RE" "${JOB}.log" && [ "$extra_pass" -le 5 ]; do
  run_tex "pdflatex pass ${extra_pass}" "${JOB}.log" \
    "$PDFLATEX" -interaction=nonstopmode -halt-on-error -jobname="$JOB" "$TEXINPUT"
  extra_pass=$((extra_pass + 1))
  passes=$((passes + 1))
done

# bbl identity -- the same check scripts/build_paper.sh runs. A .bbl
# pdflatex opens that this build did not write would mean the manuscript
# was typeset from a different bibliography than the one just produced.
if [ ! -f "${JOB}.log" ]; then
  echo "bbl identity: no ${JOB}.log to check -- refusing to assume" >&2
  exit 1
fi
bbl_opens="$(grep -oE "\([^() ]*${JOB}\.bbl" "${JOB}.log" | sed 's/^(//' | sort -u)"
if [ -z "$bbl_opens" ]; then
  echo "bbl identity: ${JOB}.log records no ${JOB}.bbl being opened" >&2
  exit 1
fi
while IFS= read -r opened; do
  case "$opened" in
    ./*|"${BUILD_DIR}"/*) ;;
    *)
      echo "bbl identity: pdflatex opened ${opened}, not the staged ${JOB}.bbl" >&2
      exit 1
      ;;
  esac
done <<EOF
$bbl_opens
EOF
echo "bbl identity: pdflatex opened the staged ${JOB}.bbl"

REQUIRED_ARTIFACTS=("${JOB}.pdf" "${JOB}.log" "${JOB}.bbl" "${JOB}.blg")
for artifact in "${REQUIRED_ARTIFACTS[@]}"; do
  if [ ! -s "$artifact" ]; then
    echo "paper build did not produce a non-empty ${artifact}" >&2
    exit 1
  fi
done
if [ "$(head -c 5 "${JOB}.pdf")" != "%PDF-" ]; then
  echo "paper build produced an invalid PDF header: ${JOB}.pdf" >&2
  exit 1
fi
if command -v pdfinfo >/dev/null 2>&1; then
  pdfinfo "${JOB}.pdf" >/dev/null
fi

failures=0

echo
echo "=== bibtex parse errors (a blank bibliography compiles clean) ==="
if grep -iE "I was expecting|missing a field name|skipping whatever remains" \
  "${JOB}.blg"; then
  echo "  FAIL"
  failures=$((failures + 1))
else
  echo "  none"
fi

echo
echo "=== undefined references and citations (warnings, not errors) ==="
if grep -iE "Warning.*(undefined|Citation)" "${JOB}.log" | grep -v Font; then
  echo "  FAIL"
  failures=$((failures + 1))
else
  echo "  none"
fi

echo
echo "=== cross-references settled (no rerun request in the final log) ==="
if grep -E "$RERUN_RE" "${JOB}.log"; then
  echo "  FAIL  still unsettled after ${passes} pdflatex passes"
  failures=$((failures + 1))
else
  echo "  settled after ${passes} pdflatex passes"
fi

overfull_count="$(grep -c Overfull "${JOB}.log" || true)"
underfull_count="$(grep -c Underfull "${JOB}.log" || true)"
page_line="$(grep -oE "Output written on ${JOB}.pdf \([0-9]+ pages" "${JOB}.log" || true)"
echo
echo "=== staged output ==="
echo "${page_line}"
echo "overfull boxes: ${overfull_count}"
echo "underfull boxes: ${underfull_count}"

echo
echo "=== ICML-APPENDIX-STARTS-HERE marker ==="
marker_count="$(grep -c '% ICML-APPENDIX-STARTS-HERE' "${PAPER_ICML}/main.tex" || true)"
if [ "$marker_count" -ne 1 ]; then
  echo "  FAIL  marker occurs ${marker_count} times (want 1)" >&2
  failures=$((failures + 1))
else
  echo "  present once"
fi

echo
echo "=== repository paths in the rendered text ==="
cd "$ROOT"
# Phase 73. The anonymous build ALSO fails on this project's repo slug and
# GitHub organisation anywhere in the PDF, including inside a URL. The normal
# build's author block intentionally carries the URL, so it is only enforced
# on the --anonymous side.
REPO_PATHS_FLAGS=()
if [ "$ANON" -eq 1 ]; then
  REPO_PATHS_FLAGS+=(--anonymous)
fi
if ! "${RUNNER[@]}" scripts/check_no_repo_paths.py \
  "${REPO_PATHS_FLAGS[@]}" "$BUILD_DIR/${JOB}.pdf"; then
  failures=$((failures + 1))
fi

echo
echo "=== AI-tool language in the rendered text ==="
if ! "${RUNNER[@]}" scripts/check_no_ai_language.py --disclosure-section \
  "$BUILD_DIR/${JOB}.pdf"; then
  failures=$((failures + 1))
fi

# Phase 74 (ICML-7). Two agreement gates on the paper's figures. Both read
# repo sources (never the built PDF), so they run on every build. They fail
# closed on drift between the lattice figure and tab:capabilities, and between
# the N1 figure's embedded values and the macros in numbers-n1.tex.
echo
echo "=== capability lattice figure agrees with tab:capabilities ==="
if ! "${RUNNER[@]}" scripts/check_capability_lattice_matches_table.py; then
  failures=$((failures + 1))
fi

echo
echo "=== N1 outcomes figure agrees with numbers-n1.tex ==="
if ! "${RUNNER[@]}" scripts/check_n1_figure_matches_macros.py; then
  failures=$((failures + 1))
fi

# Phase 81 (ICML-14). Two new agreement gates for the two new matplotlib
# figures in the appendix: the ``trade per system`` restyle (Fig 3) and
# the ``undetected duplicate rate by crash point`` heatmap (Fig 5). Both
# re-pool experiments/results/matrix/analysis/per-cell-metrics.csv
# independently of the figure generator and refuse on drift against the
# figure's companion data JSON. The state-machine figure (Fig 4) has no
# separate check script -- its own generator refuses to write when the
# EDGES literal and aep_core.core.intents.LEGAL_INTENT_TRANSITIONS
# disagree, so an edge added or removed from the code surfaces as a
# generator failure the first time the generator runs, not quietly in
# the PDF; the pairing is the companion test instead of a build gate.
echo
echo "=== ICML Figure 3 (trade per system) agrees with per-cell CSV ==="
if ! "${RUNNER[@]}" scripts/check_icml_trade_figure.py; then
  failures=$((failures + 1))
fi

echo
echo "=== ICML Figure 5 (crash-point heatmap) agrees with per-cell CSV ==="
if ! "${RUNNER[@]}" scripts/check_icml_crashpoint_figure.py; then
  failures=$((failures + 1))
fi

# Phase 92. Figure 2 (the path of one call) carries no measured value. Its
# steps, crash points and mechanism marks are derived again from the runner's
# source, tab:crashpoints and tab:trilemma, and compared with the figure.
echo
echo "=== ICML Figure 2 (protocol path) agrees with the code and the tables ==="
if ! "${RUNNER[@]}" scripts/check_icml_protocol_figure.py; then
  failures=$((failures + 1))
fi

# Phase 69. Hand-typed measured values in the ICML prose. Reads the sources
# (abstract, sections, appendix), not the PDF, so it runs on both builds.
# Allowlisted literals (paper-icml/prose-number-allowlist.txt) pass;
# the phase-69 baseline (paper-icml/prose-number-baseline.txt) is reported,
# not failed, until ICML-5b converts it; every other literal fails.
echo
echo "=== hand-typed numbers in the prose ==="
if ! "${RUNNER[@]}" scripts/check_prose_numbers.py \
  --paper "$PAPER_ICML" --root "$(dirname "$PAPER_ICML")"; then
  failures=$((failures + 1))
fi

# Phase 88. The body, the appendix and formal/configs held to each other:
# scoped claims carry their scope, "X explains Y" pointers reach a block that
# contains Y, and the tables of must-fail configurations match the EXPECT
# lines. Reads sources, so it runs on both builds.
echo
echo "=== body, appendix and formal model agree ==="
if ! "${RUNNER[@]}" scripts/check_icml_consistency.py \
  --paper "$PAPER_ICML" --generated "$PAPER_IEEE/generated"; then
  failures=$((failures + 1))
fi

echo
echo "=== benefit law: exploratory numbers follow from the frozen runs ==="
# Phase 91. Recomputes the post hoc exp(-rho W) comparison from its rows (and
# the rows from the frozen runs, where those are present), and requires every
# paragraph that quotes it to say exploratory and post hoc.
if ! "${RUNNER[@]}" scripts/check_n1_benefit_law.py \
  --paper "$PAPER_ICML" --generated "$PAPER_IEEE/generated"; then
  failures=$((failures + 1))
fi

# Phase 89, corrected in phase 90. Runs the production recovery rule against
# the per-class model of the paper's Proposition 3 (a bounded, hand-written
# enumeration) and requires escalation on every observation outside it. This
# tests the implementation against the stated model; it is no evidence for the
# proposition. --self-test also runs deliberately wrong rules, each of which
# must be caught (docs/26 section 3).
echo
echo "=== recovery rule agrees with the per-class model (Proposition 3) ==="
if ! "${RUNNER[@]}" scripts/check_capability_tightness.py --self-test; then
  failures=$((failures + 1))
fi

# Phase 72 (ICML-6). The ICML page limit: at most 8 pages of main text, that
# is, of everything typeset before the References heading (docs/41 S1 row F1;
# references and appendix are uncounted). Measured from the staged PDF by the
# position of the References heading, column-aware; fails closed when the
# heading cannot be found. Runs on both builds: the limit applies to both.
echo
echo "=== ICML page limit (main text before the references) ==="
if ! "${RUNNER[@]}" scripts/check_icml_pages.py --sections \
  "$BUILD_DIR/${JOB}.pdf"; then
  failures=$((failures + 1))
fi

# Phase 83 (ICML-15). Layout gate for Figure 1 (capability lattice) and
# Figure 4 (state machine); since phase 92 also Figure 2 (protocol path) and
# the width of the comparison table (Table 3). The phase-81 agreement gates on those two
# figures (lattice vs. tab:capabilities; EDGES vs. LEGAL_INTENT_TRANSITIONS)
# do not look at the rendered PDF, so a note that sits ON a neighbour's
# border or an edge that strikes through its own label passed unnoticed.
# This one reads the built PDF with pdftotext -bbox-layout and a 300 dpi
# raster (Pillow) and refuses when two text lines collide in the figure
# region or a border line crosses a Figure 1 italic note.
echo
echo "=== ICML figure layout (text-text collisions and border crossings) ==="
if ! "${RUNNER[@]}" scripts/check_icml_figure_layout.py \
  "$BUILD_DIR/${JOB}.pdf"; then
  failures=$((failures + 1))
fi

# Phase 85 (ICML-17). Hyperref's defaults (coloured 1-pt rectangles around
# every cite and cross-reference) leak into the PDF when icml2027.sty's
# \hypersetup guard runs before hyperref is loaded. The fix is in
# paper-icml/main.tex; this gate is the companion check that refuses a
# build whose link annotations still carry a visible /Border or coloured
# box. Runs on both builds: the ICML style's intended invisible, dark-blue
# links apply to the normal PDF too.
echo
echo "=== link annotations have no visible /Border or coloured box ==="
if ! "${RUNNER[@]}" scripts/check_icml_link_borders.py \
  "$BUILD_DIR/${JOB}.pdf"; then
  failures=$((failures + 1))
fi

# Anonymity gate runs only on the anonymous build. On the normal build the
# author's name is expected to appear in metadata; failing there would
# make the normal build non-useful and would not catch a real leak anyway.
if [ "$ANON" -eq 1 ]; then
  echo
  echo "=== anonymity check on the staged PDF ==="
  if ! "${RUNNER[@]}" scripts/check_icml_anonymity.py \
    "$BUILD_DIR/${JOB}.pdf"; then
    failures=$((failures + 1))
  fi
fi

if [ "$failures" -ne 0 ]; then
  echo
  echo "DO NOT SUBMIT: ${failures} check(s) failed. Existing ${JOB}.pdf preserved."
  exit 1
fi

# Stage every promoted artifact first. Move the PDF last so a staging
# failure cannot replace the old PDF with a build whose supporting
# artifacts were not preserved. Same discipline as scripts/build_paper.sh.
cp -- "$BUILD_DIR/${JOB}.pdf" "$STAGED_PDF"
cp -- "$BUILD_DIR/${JOB}.log" "$STAGED_LOG"
cp -- "$BUILD_DIR/${JOB}.bbl" "$STAGED_BBL"
cp -- "$BUILD_DIR/${JOB}.blg" "$STAGED_BLG"
mv -f -- "$STAGED_LOG" "$PAPER_ICML/${JOB}.log"
mv -f -- "$STAGED_BBL" "$PAPER_ICML/${JOB}.bbl"
mv -f -- "$STAGED_BLG" "$PAPER_ICML/${JOB}.blg"
mv -f -- "$STAGED_PDF" "$PAPER_ICML/${JOB}.pdf"

echo
echo "build clean (${JOB}); artifacts promoted to ${PAPER_ICML}/${JOB}.pdf."
