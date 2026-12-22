#!/usr/bin/env bash
# =============================================================================
# scripts/check_icml_submission_ready.sh -- one-command readiness check for
# the Version A ICML 2027 submission (phase 78, ICML-11).
#
# Purpose
# -------
# Before the author submits anything to OpenReview, this script answers the
# question "is the submission package ready?" with PASS/FAIL per check and
# a non-zero exit when any check fails. The intent is that the author runs
# this once, reads the output, resolves anything that FAILs, and runs it
# again until it exits 0.
#
# What it checks (in order; every check is a FAIL that counts, none is a
# silent warning):
#
#   01  PDF build (normal)             -- scripts/build_icml_paper.sh
#   02  PDF build (anonymous)          -- scripts/build_icml_paper.sh --anonymous
#   03  Page gate                      -- scripts/check_icml_pages.py
#   04a US letter page size            -- pdfinfo paper-icml/main-anon.pdf
#   04b File size under docs/41 F2 limit (50 MB)
#   04c All fonts embedded             -- pdffonts
#   04d No Type 3 fonts                -- pdffonts
#   04e Total page count reported      -- pdfinfo
#   04f References start-page reported -- check_icml_pages.py --sections
#   04g PDF metadata is anonymous      -- pdfinfo on main-anon.pdf
#   04h Anonymous byline present       -- pdftotext front matter
#   05a No leftover TODO/FIXME/AUTHOR/placeholder in sources
#   05b No leftover marker in the anon PDF text (incl. "??")
#   06  No undefined citation/reference in the log
#   07a Supplement built from current HEAD
#   07b Supplement passes the audit gate
#   07c Supplement hash printed
#   08a Working tree clean on paper-icml/, scripts/, formal/, aep_core/
#   08b HEAD commit hash printed
#   09  OpenReview metadata equals the PDF abstract
#   10  Body, appendix and formal model agree
#                                      -- scripts/check_icml_consistency.py
#
# Each FAIL counts once toward a non-zero exit. The script reports the full
# commit hash it checked so the author can confirm what was tested.
#
# Flags
# -----
# This is deliberately optionless for the author's "go / no go" invocation.
# Developers who want to iterate quickly can set env vars:
#
#   AEP_READY_SKIP_BUILDS=1   Skip steps 01, 02 (reuse existing promoted
#                             PDFs). Not valid for a real readiness check,
#                             but useful when developing the gate itself.
#   AEP_READY_SKIP_SUPPLEMENT=1   Skip step 07. Same caveat.
#
# Dependency choices
# ------------------
# pdfinfo, pdftotext and pdffonts come with poppler-utils and are already
# required by scripts/build_icml_paper.sh (it calls pdfinfo for sanity).
# pdflatex / bibtex come with TeX Live. Python is resolved via uv if
# available, else python3 from PATH -- same discipline as
# scripts/build_icml_paper.sh.
#
# Policy
# ------
# A gate that cannot fail is decoration (docs/26 section 3). The paired
# tests (tests/test_check_icml_submission_ready.py) prove every new check
# fires on a crafted broken input (dirty tree, leftover TODO, scratch PDF
# with an embedded identifier, mutated abstract).
# =============================================================================

# NOTE: do NOT use `set -e`. We want EVERY check to run so the author sees
# all failures in one pass; we aggregate the count manually and exit at the
# end. pipefail is fine.
set -u
set -o pipefail

# -----------------------------------------------------------------------------
# Resolution
# -----------------------------------------------------------------------------
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PAPER_ICML="${AEP_PAPER_ICML_DIR:-${ROOT}/paper-icml}"
ANON_PDF="${PAPER_ICML}/main-anon.pdf"
NORMAL_PDF="${PAPER_ICML}/main.pdf"
ANON_LOG="${PAPER_ICML}/main-anon.log"

# docs/41 row F2: single PDF <= 50 MB at submission. The limit is stated
# here so a change in docs/41 forces a change in this script too.
MAX_PDF_BYTES_F2=$((50 * 1024 * 1024))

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
  echo "FAIL  no python runner available (set AEP_NUMBER_PYTHON, install uv, or install python3)" >&2
  exit 127
fi

# Required external tools. We fail closed if any is missing: the readiness
# check must not silently skip a check it meant to run.
REQUIRED_TOOLS=(git grep awk sed pdfinfo pdftotext pdffonts)
for t in "${REQUIRED_TOOLS[@]}"; do
  if ! command -v "$t" >/dev/null 2>&1; then
    echo "FAIL  required tool not on PATH: $t" >&2
    exit 127
  fi
done

FAIL=0
PASS_CHECKS=0
FAIL_CHECKS=0
pass() {
  # $1 label; $2 (optional) detail line.
  printf 'PASS  %s\n' "$1"
  if [ "$#" -ge 2 ] && [ -n "$2" ]; then
    printf '        %s\n' "$2"
  fi
  PASS_CHECKS=$((PASS_CHECKS + 1))
}
fail() {
  # $1 label; $2 reason.
  printf 'FAIL  %s\n' "$1"
  if [ "$#" -ge 2 ] && [ -n "$2" ]; then
    printf '        %s\n' "$2"
  fi
  FAIL_CHECKS=$((FAIL_CHECKS + 1))
  FAIL=$((FAIL + 1))
}

SCRATCH="${ROOT}/.scratch/phase-78"
mkdir -p "$SCRATCH"

# -----------------------------------------------------------------------------
# Header: identify what we are checking.
# -----------------------------------------------------------------------------
COMMIT="$(git rev-parse HEAD 2>/dev/null || echo UNKNOWN)"
BRANCH="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo UNKNOWN)"
echo "==============================================================================="
echo "ICML 2027 submission readiness check"
echo "commit:  $COMMIT"
echo "branch:  $BRANCH"
echo "date:    $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
echo "==============================================================================="
echo

# -----------------------------------------------------------------------------
# 01 + 02: PDF builds (normal, anonymous)
# -----------------------------------------------------------------------------
if [ "${AEP_READY_SKIP_BUILDS:-0}" = "1" ]; then
  echo "SKIP  01 PDF build (normal): AEP_READY_SKIP_BUILDS=1"
  echo "SKIP  02 PDF build (anonymous): AEP_READY_SKIP_BUILDS=1"
  echo "      (reusing existing $NORMAL_PDF and $ANON_PDF)"
else
  echo "=== 01 PDF build (normal) ==="
  if bash scripts/build_icml_paper.sh > "$SCRATCH/build-normal.log" 2>&1; then
    pass "01 PDF build (normal)" "promoted $NORMAL_PDF"
  else
    fail "01 PDF build (normal)" "see $SCRATCH/build-normal.log"
  fi
  echo
  echo "=== 02 PDF build (anonymous) ==="
  if bash scripts/build_icml_paper.sh --anonymous > "$SCRATCH/build-anon.log" 2>&1; then
    pass "02 PDF build (anonymous)" "promoted $ANON_PDF"
  else
    fail "02 PDF build (anonymous)" "see $SCRATCH/build-anon.log"
  fi
fi
echo

# -----------------------------------------------------------------------------
# From here on we need the anonymous PDF to exist; refuse to continue if not.
# -----------------------------------------------------------------------------
if [ ! -s "$ANON_PDF" ]; then
  fail "the anonymous PDF is missing or empty" "$ANON_PDF"
  echo
  echo "readiness FAIL  $FAIL_CHECKS failure(s), $PASS_CHECKS pass(es)"
  echo "commit checked: $COMMIT"
  exit 1
fi

# -----------------------------------------------------------------------------
# 03 Page gate (already run by build, but re-run explicitly so the author
#     sees the per-section numbers in this output).
# -----------------------------------------------------------------------------
echo "=== 03 Page gate (main text <= 8 pages) ==="
if "${RUNNER[@]}" scripts/check_icml_pages.py "$ANON_PDF" \
   > "$SCRATCH/page-gate.txt" 2>&1; then
  summary="$(tail -n 1 "$SCRATCH/page-gate.txt")"
  pass "03 page gate" "$summary"
else
  fail "03 page gate" "see $SCRATCH/page-gate.txt"
fi
echo

# -----------------------------------------------------------------------------
# 04 PDF properties of main-anon.pdf
# -----------------------------------------------------------------------------
echo "=== 04 PDF properties of main-anon.pdf ==="
INFO="$(pdfinfo "$ANON_PDF" 2>/dev/null)"
PAGE_SIZE="$(printf '%s\n' "$INFO" | awk -F: '/^Page size:/{sub(/^ +/,"",$2); print $2}')"
PAGE_COUNT="$(printf '%s\n' "$INFO" | awk -F: '/^Pages:/{sub(/^ +/,"",$2); print $2}')"
FILE_BYTES="$(stat -c%s "$ANON_PDF" 2>/dev/null)"
TITLE_META="$(printf '%s\n' "$INFO" | awk -F: '/^Title:/{sub(/^ +/,"",$2); print $2}')"
AUTHOR_META="$(printf '%s\n' "$INFO" | awk -F: '/^Author:/{sub(/^ +/,"",$2); print $2}')"
SUBJECT_META="$(printf '%s\n' "$INFO" | awk -F: '/^Subject:/{sub(/^ +/,"",$2); print $2}')"
KEYWORDS_META="$(printf '%s\n' "$INFO" | awk -F: '/^Keywords:/{sub(/^ +/,"",$2); print $2}')"
CREATOR_META="$(printf '%s\n' "$INFO" | awk -F: '/^Creator:/{sub(/^ +/,"",$2); print $2}')"
PRODUCER_META="$(printf '%s\n' "$INFO" | awk -F: '/^Producer:/{sub(/^ +/,"",$2); print $2}')"
CREATION_DATE="$(printf '%s\n' "$INFO" | awk -F: '/^CreationDate:/{sub(/^ +/,"",$2); print $2}')"
MOD_DATE="$(printf '%s\n' "$INFO" | awk -F: '/^ModDate:/{sub(/^ +/,"",$2); print $2}')"

# 04a US letter.
case "$PAGE_SIZE" in
  *"612 x 792"*)
    pass "04a US letter page size (docs/41 F4)" "$PAGE_SIZE" ;;
  *)
    fail "04a US letter page size (docs/41 F4)" "got: $PAGE_SIZE" ;;
esac

# 04b File size under the docs/41 F2 50 MB limit.
if [ -n "$FILE_BYTES" ] && [ "$FILE_BYTES" -le "$MAX_PDF_BYTES_F2" ]; then
  pass "04b file size under 50 MB (docs/41 F2)" \
       "$(printf '%s bytes = %.2f MiB' "$FILE_BYTES" \
          "$(awk "BEGIN{print $FILE_BYTES/1048576}")")"
else
  fail "04b file size under 50 MB (docs/41 F2)" \
       "got $FILE_BYTES bytes, limit $MAX_PDF_BYTES_F2"
fi

# 04c All fonts embedded. pdffonts emb column is the 4th from the right
# (emb sub uni object ID). The simplest robust test: look for " no " in the
# "emb" column of each non-header row and count rows where emb=="no".
FONTS_OUT="$SCRATCH/fonts.txt"
pdffonts "$ANON_PDF" > "$FONTS_OUT" 2>&1
NOT_EMBEDDED=$(awk 'NR>2 { emb=$(NF-3); if (emb=="no") print $0 }' "$FONTS_OUT" | wc -l)
if [ "$NOT_EMBEDDED" -eq 0 ]; then
  pass "04c all fonts embedded (ICML AuthorInstructions, docs/41 F3)"
else
  fail "04c all fonts embedded (ICML AuthorInstructions, docs/41 F3)" \
       "$NOT_EMBEDDED font(s) NOT embedded (see $FONTS_OUT; often the N1 matplotlib figure using core-14 fonts)"
fi

# 04d No Type 3 fonts. Type 3 fonts are bitmapped and look poor in most
# PDF readers; conference papercheck systems (CVPR, NeurIPS) reject them.
# ICML 2027's AuthorInstructions do not explicitly forbid Type 3 in the
# page we read on 2026-12-16; this check still fails on them because the
# papercheck step is downstream, and finding the Type 3 source (matplotlib
# figure without use14corefonts) is strictly easier here than after
# papercheck.icml.cc rejects the submission.
TYPE3_COUNT=$(awk 'NR>2 && /Type 3/ { print }' "$FONTS_OUT" | wc -l)
if [ "$TYPE3_COUNT" -eq 0 ]; then
  pass "04d no Type 3 fonts"
else
  fail "04d no Type 3 fonts" \
       "$TYPE3_COUNT Type 3 font(s) present (see $FONTS_OUT; usually a matplotlib figure without pdf.use14corefonts)"
fi

# 04e Total page count (informational PASS -- this is a report, not a gate,
# but it is checked because docs/41 F1 allows unlimited uncounted pages).
if [ -n "$PAGE_COUNT" ]; then
  pass "04e total page count" "$PAGE_COUNT pages"
else
  fail "04e total page count" "pdfinfo did not report a page count"
fi

# 04f Page where the references start. --sections prints a table; parse it.
REFS_LINE=$("${RUNNER[@]}" scripts/check_icml_pages.py --sections "$ANON_PDF" 2>/dev/null \
            | awk '/References$/ {print; exit}')
if [ -n "$REFS_LINE" ]; then
  pass "04f References heading located" "$REFS_LINE"
else
  fail "04f References heading located" \
       "could not locate the References heading in --sections output"
fi

# 04g PDF metadata anonymous. For main-anon.pdf these must all be empty
# (phase-67 ensured this). Creator/Producer are allowed to be empty too;
# pdfTeX would otherwise leak a fingerprint.
meta_fail=0
anon_meta_check() {
  local label="$1" value="$2"
  if [ -n "$value" ]; then
    printf '        (DocInfo %s = %q -- not empty)\n' "$label" "$value" >&2
    meta_fail=1
  fi
}
anon_meta_check "Title" "$TITLE_META"
anon_meta_check "Author" "$AUTHOR_META"
anon_meta_check "Subject" "$SUBJECT_META"
anon_meta_check "Keywords" "$KEYWORDS_META"
anon_meta_check "Creator" "$CREATOR_META"
anon_meta_check "Producer" "$PRODUCER_META"
anon_meta_check "CreationDate" "$CREATION_DATE"
anon_meta_check "ModDate" "$MOD_DATE"
if [ "$meta_fail" -eq 0 ]; then
  pass "04g PDF metadata anonymous (every DocInfo key empty)"
else
  fail "04g PDF metadata anonymous" "see stderr lines above for the leaked key(s)"
fi

# 04h The anonymous byline must be typeset. icml2027.sty prints "Anonymous
# Authors" when the submission branch is taken; missing byline would mean
# the author list went empty without the class noticing.
ANON_TEXT_RAW="$(pdftotext -raw "$ANON_PDF" - 2>/dev/null | head -c 4096)"
if printf '%s' "$ANON_TEXT_RAW" | grep -Fq 'Anonymous Authors'; then
  pass "04h anonymous byline 'Anonymous Authors' present"
else
  fail "04h anonymous byline 'Anonymous Authors' present" \
       "pdftotext did not find 'Anonymous Authors' in the first 4096 bytes of main-anon.pdf"
fi

# 04i No visible link borders. Hyperref's compiled-in default is a 1-pt
# coloured rectangle around every cite and cross-reference; icml2027.sty
# tries to suppress it but the \ifdefined\hypersetup guard runs before
# hyperref is loaded, so the defaults leak unless paper-icml/main.tex
# calls \hypersetup again. Rerun here (the build script also runs it) so
# a stale PDF left from a pre-phase-85 build is caught too.
LINK_OUT="$SCRATCH/link-borders.txt"
if "${RUNNER[@]}" scripts/check_icml_link_borders.py "$ANON_PDF" \
   > "$LINK_OUT" 2>&1; then
  pass "04i link annotations have no visible /Border or coloured box" \
       "$(head -n 1 "$LINK_OUT")"
else
  fail "04i link annotations have no visible /Border or coloured box" \
       "see $LINK_OUT"
fi
echo

# -----------------------------------------------------------------------------
# 05 Leftover markers. docs/26 section 3 forbids placeholders in the paper;
#    "??" is pdflatex's rendering of an unresolved \ref/\cref/\cite.
# -----------------------------------------------------------------------------
echo "=== 05 Leftover markers ==="
MARKER_RE='TODO|FIXME|XXX|PLACEHOLDER'
MARKER_SRC_FILES=$(git ls-files paper-icml 2>/dev/null \
                   | grep -E '\.(tex|bib|json|py|sh)$' || true)
SRC_HITS="$SCRATCH/source-markers.txt"
: > "$SRC_HITS"
if [ -n "$MARKER_SRC_FILES" ]; then
  # Case-sensitive match on marker tokens. "AUTHOR" is matched as its own
  # word so common words like "AUTHORITATIVE" (the small-caps capability
  # class) and "AUTHORS" (in the "Anonymous Authors" byline) are NOT hits;
  # a stray "AUTHOR:" or "AUTHOR_" still is.
  for f in $MARKER_SRC_FILES; do
    # Use grep with -nH; a 0-exit means hits found.
    hits=$(grep -nHE "($MARKER_RE|\\bAUTHOR\\b(?!(S|ITATIVE)))" "$f" 2>/dev/null || true)
    if [ -n "$hits" ]; then
      printf '%s\n' "$hits" >> "$SRC_HITS"
    fi
  done
fi
if [ -s "$SRC_HITS" ]; then
  COUNT=$(wc -l < "$SRC_HITS")
  fail "05a no leftover markers in sources" "$COUNT hit(s); see $SRC_HITS"
else
  pass "05a no leftover markers in sources"
fi

# PDF text: look for the same markers plus "??", which pdflatex renders for
# unresolved references. Extract text with -raw so column breaks do not
# split "TODO" or "??" across lines.
PDF_TEXT="$SCRATCH/anon-text.txt"
pdftotext -raw "$ANON_PDF" "$PDF_TEXT"
# "??" alone appears in some legitimate contexts (e.g. questions), so look
# for the specific pdflatex pattern: "??" preceded by whitespace or an
# opening bracket, i.e. in a citation / reference slot.
PDF_HITS="$SCRATCH/pdf-markers.txt"
: > "$PDF_HITS"
grep -nE "($MARKER_RE|\\bAUTHOR\\b|\\bplaceholder\\b)" "$PDF_TEXT" \
  >> "$PDF_HITS" 2>/dev/null || true
grep -nE '(^|[[:space:][{(])\?\?($|[],.;)[:space:]])' "$PDF_TEXT" \
  >> "$PDF_HITS" 2>/dev/null || true
# De-dup.
sort -u -o "$PDF_HITS" "$PDF_HITS"
# "AUTHOR" inside typeset small-caps like AUTHORITATIVE is caught by
# \\bAUTHOR\\b (word boundary) only if followed by a non-letter -- which
# "AUTHORITATIVE" fails anyway. Keep hits that are standalone AUTHOR.
# (On a clean PDF this should be empty.)
if [ -s "$PDF_HITS" ]; then
  COUNT=$(wc -l < "$PDF_HITS")
  fail "05b no leftover markers in the PDF text" "$COUNT hit(s); see $PDF_HITS"
else
  pass "05b no leftover markers in the PDF text"
fi
echo

# -----------------------------------------------------------------------------
# 06 No undefined citation / reference in the LaTeX log. Same regex the
#    build script uses; re-run here so a different log (older build) is
#    caught.
# -----------------------------------------------------------------------------
echo "=== 06 Undefined citation / reference ==="
if [ ! -s "$ANON_LOG" ]; then
  fail "06 undefined citation / reference" \
       "no $ANON_LOG to check (anonymous build log missing)"
else
  UNDEF=$(grep -iE 'Warning.*(undefined|Citation)' "$ANON_LOG" \
          | grep -v Font || true)
  if [ -z "$UNDEF" ]; then
    pass "06 no undefined citation / reference in main-anon.log"
  else
    COUNT=$(printf '%s\n' "$UNDEF" | wc -l)
    fail "06 undefined citation / reference" "$COUNT warning(s) in main-anon.log"
  fi
fi
echo

# -----------------------------------------------------------------------------
# 07 Supplement builds from the current HEAD and passes the audit gate.
# -----------------------------------------------------------------------------
if [ "${AEP_READY_SKIP_SUPPLEMENT:-0}" = "1" ]; then
  echo "SKIP  07 supplement (AEP_READY_SKIP_SUPPLEMENT=1)"
else
  echo "=== 07 Anonymous supplement (built from HEAD, audited) ==="
  SUPP_OUT="$SCRATCH/supplement.zip"
  SUPP_STAGING="$SCRATCH/supplement-staging"
  SUPP_LOG="$SCRATCH/supplement-build.log"
  rm -rf -- "$SUPP_STAGING" "$SUPP_OUT" 2>/dev/null || true
  if bash scripts/build_anonymous_supplement.sh \
         --out "$SUPP_OUT" \
         --staging "$SUPP_STAGING" \
         > "$SUPP_LOG" 2>&1; then
    SUPP_SHA=$(awk '/^ *sha256:/ {print $2}' "$SUPP_LOG")
    SUPP_FILES=$(awk '/^ *files:/ {print $2}' "$SUPP_LOG")
    SUPP_SIZE=$(awk '/^ *size:/ {for (i=2; i<=NF; i++) printf "%s ", $i; print ""}' "$SUPP_LOG")
    pass "07a supplement built from HEAD" \
         "$SUPP_OUT; files=${SUPP_FILES}; size=${SUPP_SIZE}"
    pass "07c supplement sha256" "$SUPP_SHA"
    if "${RUNNER[@]}" scripts/check_anonymous_supplement.py "$SUPP_OUT" \
       > "$SCRATCH/supplement-audit.txt" 2>&1; then
      pass "07b supplement passes the audit gate"
    else
      fail "07b supplement passes the audit gate" \
           "see $SCRATCH/supplement-audit.txt"
    fi
  else
    fail "07a supplement built from HEAD" "see $SUPP_LOG"
    fail "07b supplement passes the audit gate" "no supplement to audit"
  fi
fi
echo

# -----------------------------------------------------------------------------
# 08 Working tree state. We refuse the readiness check when a tracked file
#    under paper-icml, scripts, formal or aep_core has changed -- the built
#    PDF would then not correspond to HEAD.
# -----------------------------------------------------------------------------
echo "=== 08 Working tree state ==="
# The output of `git diff --name-only HEAD` lists tracked modifications.
# Untracked files are NOT a readiness FAIL per se: the prompt phase-78
# task creates new files that are deliberately uncommitted (prompts/,
# reports/, scripts/check_icml_submission_ready.*). They are reported.
TRACKED_MODIFIED=$(git diff --name-only HEAD -- paper-icml scripts formal aep_core 2>/dev/null || true)
if [ -n "$TRACKED_MODIFIED" ]; then
  COUNT=$(printf '%s\n' "$TRACKED_MODIFIED" | wc -l)
  fail "08a tracked files in paper-icml/scripts/formal/aep_core clean" \
       "$COUNT modified; HEAD-built PDF/supplement would not match the tree"
  printf '%s\n' "$TRACKED_MODIFIED" | sed 's/^/        modified: /'
else
  pass "08a tracked files in paper-icml/scripts/formal/aep_core clean"
fi
UNTRACKED=$(git ls-files -o --exclude-standard | grep -vE '^(reports/phase-report-63-n5-pilot-prediction-2026-12-16\.md)$' || true)
if [ -n "$UNTRACKED" ]; then
  UNT_COUNT=$(printf '%s\n' "$UNTRACKED" | wc -l)
  echo "        INFO: $UNT_COUNT untracked file(s) present (listed below); readiness does not fail on these but the author must decide whether they belong in the submission."
  printf '%s\n' "$UNTRACKED" | sed 's/^/        untracked: /'
fi
pass "08b HEAD commit" "$COMMIT ($BRANCH)"
echo

# -----------------------------------------------------------------------------
# 09 OpenReview metadata equality.
# -----------------------------------------------------------------------------
echo "=== 09 OpenReview metadata equals the PDF abstract ==="
META_OUT="$SCRATCH/openreview-metadata.txt"
if "${RUNNER[@]}" scripts/make_openreview_metadata.py \
   --pdf "$ANON_PDF" \
   --out "$META_OUT" > "$SCRATCH/metadata-run.txt" 2>&1; then
  SUMMARY=$(tail -n 1 "$SCRATCH/metadata-run.txt")
  pass "09 OpenReview abstract matches PDF" "$SUMMARY"
  pass "09 OpenReview metadata written" "$META_OUT"
else
  fail "09 OpenReview abstract matches PDF" "see $SCRATCH/metadata-run.txt"
fi
echo

# -----------------------------------------------------------------------------
# 10 Body, appendix and formal model agree (phase 88). The build runs this too;
#    re-run here so a skipped build cannot hide a contradiction.
# -----------------------------------------------------------------------------
echo "=== 10 Body, appendix and formal model agree ==="
CONSISTENCY_OUT="$SCRATCH/consistency.txt"
if "${RUNNER[@]}" scripts/check_icml_consistency.py --paper "$PAPER_ICML" \
   > "$CONSISTENCY_OUT" 2>&1; then
  pass "10 body, appendix and formal model agree" \
       "$(tail -n 1 "$CONSISTENCY_OUT")"
else
  fail "10 body, appendix and formal model agree" "see $CONSISTENCY_OUT"
fi
echo

# -----------------------------------------------------------------------------
# 11 The production recovery rule against the per-class model of the paper's
#    Proposition 3. Same companion check the build runs; re-run here so a
#    skipped build cannot hide a drift between the paper and aep_core. It is
#    a test of the implementation, not evidence for the proposition. The
#    --self-test flag also fails if a deliberately wrong rule stops being
#    caught, i.e. if the check itself became incapable of failing.
# -----------------------------------------------------------------------------
echo "=== 11 Recovery rule agrees with the per-class model (Proposition 3) ==="
MODEL_OUT="$SCRATCH/capability-model.txt"
if "${RUNNER[@]}" scripts/check_capability_tightness.py --self-test \
   > "$MODEL_OUT" 2>&1; then
  pass "11 aep_core's recovery rule agrees with the per-class model" \
       "$(tail -n 1 "$MODEL_OUT")"
else
  fail "11 aep_core's recovery rule agrees with the per-class model" "see $MODEL_OUT"
fi
echo

# -----------------------------------------------------------------------------
# Exit summary.
# -----------------------------------------------------------------------------
echo "==============================================================================="
if [ "$FAIL" -eq 0 ]; then
  echo "READY  all $PASS_CHECKS check(s) passed."
  echo "commit checked: $COMMIT  ($BRANCH)"
  echo "==============================================================================="
  exit 0
fi
echo "NOT READY  $FAIL_CHECKS failure(s), $PASS_CHECKS pass(es)."
echo "commit checked: $COMMIT  ($BRANCH)"
echo "==============================================================================="
exit 1
