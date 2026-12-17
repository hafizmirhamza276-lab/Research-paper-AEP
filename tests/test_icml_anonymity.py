"""Anonymity regression for the ICML build.

The point of this file is to exercise ``scripts/check_icml_anonymity.py``
end-to-end AND on deliberately broken inputs, per standing rule 13 (a
gate that cannot fail is decoration). The split is:

* **Rule-13 demonstration (always runs).** Feed synthetic PDF bytes and
  synthetic text that DO contain the identifying strings the gate
  should refuse, and assert the gate reports them. These do not need
  pdflatex.

* **Real-build regression (skips when pdflatex is missing).** Build
  ``paper-icml/main-anon.pdf`` with scripts/build_icml_paper.sh and
  check the real artifact passes. Also build the non-anonymous
  ``main.pdf`` the same way and verify that running the anonymity gate
  on that non-anonymous PDF FAILS -- the rule-13 pairing on a real
  artifact, not a synthetic one.

The split is what keeps this test file meaningful in an environment
without TeX Live: the always-runs half still proves the scanning logic
works, so the gate is not decoration.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_icml_anonymity as gate  # noqa: E402


# ---------------------------------------------------------------------------
# Rule-13 demonstrations: synthetic bytes with known identifiers, no TeX.
# ---------------------------------------------------------------------------


def _public_byline_fixture(tmp_path: Path, byline: str) -> Path:
    """A bytes blob that mimics the fields pdftotext reads.

    The gate reads the public PDF to derive identifiers; the fixture
    gives it a byline on page 1 and an ORCID in the body.
    """
    text = (
        "AEP: Declared Ambiguity for Non-Idempotent APIs\n"
        "Without Idempotency Keys\n"
        f"{byline}\n"
        "Abstract\n"
        "Many enterprise APIs are non-idempotent ...\n"
        "ORCID: 0009-0005-9380-2188\n"
    )
    fake = tmp_path / "fake-public.pdf"
    # Minimal valid-ish PDF the gate's pdftotext call needs. We do not
    # actually parse this; the real text layer is provided via a direct
    # function-level test below. This exists only so the file-based
    # smoke test for derive_identifiers has something on disk.
    fake.write_bytes(b"%PDF-1.4\n% fake fixture for test only\n%%EOF\n")
    return fake


def test_find_identity_in_pdf_bytes_catches_author_name():
    """Rule 13: synthetic bytes with the author's name -> gate fires."""
    needles = ["Jane Doe", "FAST-NUCES", "hafizmirhamza276-lab"]
    raw = (
        b"%PDF-1.4\n"
        b"<< /Author (Jane Doe) /Title () /Subject () >>\n"
        b"stream ... FAST-NUCES ... endstream\n"
        b"/PTEX.FileName (/home/hafizmirhamza276-lab/aep/paper-icml/figures/f.pdf)\n"
        b"/CreationDate (D:20270115120000+05'00')\n"
        b"%%EOF\n"
    )
    hits = gate.find_identity_in_pdf_bytes(raw, needles)
    # Each of the planted leaks must be caught.
    joined = "\n".join(hits)
    assert "DocInfo /Author is populated" in joined
    assert "CreationDate/ModDate present" in joined
    assert "/PTEX.FileName in a figure" in joined
    assert "'Jane Doe'" in joined
    assert "'FAST-NUCES'" in joined
    assert "'hafizmirhamza276-lab'" in joined


def test_find_identity_in_pdf_bytes_passes_on_clean_bytes():
    """A clean PDF-shaped blob must pass. Otherwise rule 13 is backwards."""
    needles = ["Jane Doe", "FAST-NUCES"]
    raw = (
        b"%PDF-1.4\n"
        b"<< /Author () /Title () /Subject () /Keywords () "
        b"/Creator () /Producer () >>\n"
        b"stream ... anonymised body ... endstream\n"
        b"%%EOF\n"
    )
    hits = gate.find_identity_in_pdf_bytes(raw, needles)
    assert hits == [], f"expected zero hits on clean bytes, got: {hits!r}"


def test_find_identity_in_pdf_text_catches_name_and_requires_anonymous_byline():
    """Rule 13: synthetic extracted text with the author's name -> gate fires."""
    needles = ["Hamza Khan", "FAST-NUCES"]
    text = (
        "AEP: Declared Ambiguity for Non-Idempotent APIs\n"
        "Hamza Khan\n"
        "FAST-NUCES, Islamabad, Pakistan\n"
        "Abstract. Many enterprise APIs are non-idempotent ...\n"
    )
    hits = gate.find_identity_in_pdf_text(text, needles)
    joined = "\n".join(hits)
    assert "'Hamza Khan'" in joined
    assert "'FAST-NUCES'" in joined
    # The anonymous byline is not present, and that is itself a problem.
    assert "the 'Anonymous' byline is missing" in joined


def test_find_identity_in_pdf_text_passes_on_anonymous_text():
    needles = ["Hamza Khan", "FAST-NUCES"]
    text = (
        "AEP: Declared Ambiguity for Non-Idempotent APIs\n"
        "Anonymous Authors\n"
        "Preliminary work. Under review ...\n"
        "Abstract. Many enterprise APIs are non-idempotent ...\n"
    )
    hits = gate.find_identity_in_pdf_text(text, needles)
    assert hits == [], f"expected zero hits on anonymous text, got: {hits!r}"


def test_find_identity_in_pdf_bytes_catches_repo_owner_in_url():
    """A URL containing the repository owner is an identifier in raw bytes."""
    needles = ["hafizmirhamza276-lab"]
    raw = (
        b"%PDF-1.4\n"
        b"stream github.com/hafizmirhamza276-lab/Research-paper-AEP endstream\n"
        b"%%EOF\n"
    )
    hits = gate.find_identity_in_pdf_bytes(raw, needles)
    assert any("hafizmirhamza276-lab" in h for h in hits), hits


def test_check_pdf_reports_missing_file(tmp_path):
    """A gate that cannot find the file must FAIL (not pass silently)."""
    nonexistent = tmp_path / "no-such.pdf"
    problems = gate.check_pdf(nonexistent)
    assert any("does not exist" in p for p in problems)


def test_derive_identifiers_excludes_the_protocol_name_keeps_repo_path():
    """Phase 67 ruling: "AEP"/"aep" is the protocol's name, not an identifier.

    Until phase 66 the repo basename ('aep') was a needle, so the gate
    could never pass on a paper about AEP. The absolute path stays.
    """
    needles = gate.derive_identifiers(public_pdf=None)
    labels = [n.label if isinstance(n, gate.Identifier) else n
              for n in needles]
    assert str(ROOT) in labels
    assert not any(label.lower() == "aep" for label in labels), labels


# ---------------------------------------------------------------------------
# Phase 67: identifiers derived from paper-icml/main.tex, one test per family.
# ---------------------------------------------------------------------------

_ANON_PAGE = (
    "AEP: Declared Ambiguity for Non-Idempotent APIs\n"
    "Anonymous Authors1\n"
    "Abstract\n"
    "We present AEP, a fail-closed protocol. aep_core deletes the aep:*\n"
    "namespace. In 16th USENIX Conference on File and Storage\n"
    "Technologies (FAST), pp. 15-32, 2018.\n"
    "1Anonymous Institution, Anonymous City, Anonymous Region, Anonymous\n"
    "Country. Correspondence to: Anonymous Author <anon.email@domain.com>.\n"
)


def _source_needles():
    return gate.derive_identifiers(public_pdf=None)


def test_a_text_with_only_aep_passes():
    """The anonymous first page, with AEP, aep_core, aep:* and the USENIX
    (FAST) venue in it, must pass. Otherwise every leak test below is moot."""
    hits = gate.find_identity_in_pdf_text(_ANON_PAGE, _source_needles())
    assert hits == [], hits
    raw = b"%PDF-1.4\nstream AEP aep_core aep:* endstream\n%%EOF\n"
    assert gate.find_identity_in_pdf_bytes(raw, _source_needles()) == []


def test_every_derived_identifier_fails_when_present():
    """Each identifier derived from main.tex, planted in the clean page."""
    identifiers = gate.identifiers_from_source()
    labels = {i.label for i in identifiers}
    # The families the author named must all be derived.
    for required in ("FAST", "NUCES", "Islamabad", "FAST-NUCES"):
        assert required in labels, f"{required} not derived: {labels}"
    assert len(identifiers) >= 10
    for ident in identifiers:
        text = _ANON_PAGE + f"\nThis work was done by {ident.label} .\n"
        hits = gate.find_identity_in_pdf_text(text, identifiers)
        assert any(repr(ident.label) in h for h in hits), (
            f"{ident.label!r} planted but not caught: {hits}")


@pytest.mark.parametrize("planted,family", [
    ("Hamza Khan", "author name"),
    ("Hamza\nKhan", "author name, wrapped"),
    ("Dr. Khan", "author surname"),
    ("National University of Computer and\nEmerging Sciences", "institution"),
    ("FAST-NUCES", "institution acronym"),
    ("FAST NUCES", "institution acronym, space"),
    ("work at FAST in 2026", "acronym part FAST outside the venue"),
    ("NUCES", "acronym part"),
    ("Islamabad, Pakistan", "city/country"),
    ("hafizmirhamza276-lab", "GitHub handle"),
    ("hafizmirhamza276_lab", "GitHub handle, underscore"),
    ("HafizMirHamza276 Lab", "GitHub handle, case and space"),
    ("hafizmirhamza276", "GitHub handle, first component"),
    ("research-paper-aep", "repo slug"),
    ("Research_Paper_AEP", "repo slug, underscore"),
    ("researchpaperaep", "repo slug, no separator"),
    ("https://github.com/hafizmirhamza276-lab/Research-paper-AEP",
     "URL to the repo"),
    ("hafizmirhamza276@gmail.com", "author e-mail"),
    ("contact: someone@example.org", "any other e-mail address"),
])
def test_each_identifier_family_fails(planted, family):
    text = _ANON_PAGE + "\n" + planted + "\n"
    hits = gate.find_identity_in_pdf_text(text, _source_needles())
    assert hits, f"{family}: {planted!r} not caught"


def test_identifiers_also_caught_in_raw_bytes():
    raw = (b"%PDF-1.4\n/URI (https://github.com/hafizmirhamza276-lab/"
           b"Research-paper-AEP)\n%%EOF\n")
    hits = gate.find_identity_in_pdf_bytes(raw, _source_needles())
    joined = "\n".join(hits)
    assert "hafizmirhamza276-lab" in joined
    assert "Research-paper-AEP" in joined


def test_authorerr_is_a_failure():
    text = _ANON_PAGE + "AUTHORERR: Missing \\icmlcorrespondingauthor.\n"
    hits = gate.find_identity_in_pdf_text(text, _source_needles())
    assert any("AUTHORERR" in h for h in hits)


# -- Phase 76: the cited-work exemption for Sajjad Khan (arXiv 2608.03836) --
#
# icml2027.bst's author-year style renders the cited author as `Khan, S.` in
# the reference list and as `Khan, 2026` in body parentheticals. The plain
# string `Sajjad Khan` never appears in the rendered PDF, so the exemption
# matches the two bst-rendered forms.

def test_cited_khan_bibliography_entry_is_exempt():
    """A reference-list entry `Khan, S. ...` is exempt from the Khan rule."""
    text = (
        _ANON_PAGE
        + "\nKhan, S. Resume Means Resume: A Machine-Checked Conformance\n"
        + "Contract ... In Workflow Persistence Layers.\n"
        + "CoRR, abs/2608.03836, 2026.\n"
    )
    hits = gate.find_identity_in_pdf_text(text, _source_needles())
    assert hits == [], (
        f"a bibliography `Khan, S.` entry should not trip the Khan rule, "
        f"got: {hits}")


def test_cited_khan_body_parenthetical_is_exempt():
    """A body citation `(Khan, 2026)` is exempt from the Khan rule."""
    text = (
        _ANON_PAGE
        + "\nA six-property conformance contract (Khan, 2026) addresses "
        + "the persistence layer that resumes the caller.\n"
    )
    hits = gate.find_identity_in_pdf_text(text, _source_needles())
    assert hits == [], (
        f"a body `(Khan, 2026)` citation should not trip the Khan rule, "
        f"got: {hits}")


@pytest.mark.parametrize("planted,reason", [
    ("Dr. Khan is at this institution", "bare Khan, no citation context"),
    ("Hamza Khan did the work", "paper's own author (full name)"),
    ("Khan, H. wrote the paper", "paper's own author initialed"),
    ("Khan and colleagues report", "Khan without comma and marker"),
    ("Ahmed Khan works at the institution", "another full name + Khan"),
    # A year other than 2026 after Khan is not the cited work, and is a
    # suspicious pattern for a different author with the same surname.
    ("as Khan, 2024 shows", "Khan with a different year"),
    # Author's initial with the comma is the paper's own author, not the
    # cited Sajjad.
    ("Khan, H., proposes nothing here", "Khan, H. is the paper's author"),
], ids=["bare", "paper-author-full", "paper-author-initial",
        "no-marker", "other-full-name", "different-year", "H-initial"])
def test_khan_outside_citation_contexts_still_fails(planted, reason):
    """The exemption is narrow: only `Khan, S.` and `Khan, 2026` pass."""
    text = _ANON_PAGE + "\n" + planted + "\n"
    hits = gate.find_identity_in_pdf_text(text, _source_needles())
    assert hits, f"gate did not catch Khan in context: {reason}"


def test_token_exemptions_has_khan_entry():
    """Regression: the Sajjad Khan citation exemption must be present."""
    assert "Khan" in gate.TOKEN_EXEMPTIONS
    import re as _re
    patterns = gate.TOKEN_EXEMPTIONS["Khan"]
    # Each of the two rendered forms must be exempted.
    assert any(_re.search(p, "Khan, S. Resume Means Resume") for p in patterns)
    assert any(_re.search(p, "(Khan, 2026)") for p in patterns)
    # And it does not cover the paper's own author.
    assert not any(_re.search(p, "Hamza Khan") for p in patterns)
    assert not any(_re.search(p, "Khan, H.") for p in patterns)


def test_derivation_fails_closed_without_author_macros(tmp_path):
    """A main.tex the gate cannot read identities from must not pass."""
    bare = tmp_path / "main.tex"
    bare.write_text("\\documentclass{article}\n\\begin{document}x"
                    "\\end{document}\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="could not derive"):
        gate.identifiers_from_source(bare)


def test_anonymous_branch_of_main_tex_calls_the_author_commands():
    """Phase 67 cause: an empty icmlauthorlist prints no 'Anonymous Authors'
    and makes the class typeset AUTHORERR. The anonymous branch must call
    all three commands (the class ignores their arguments in submission
    mode)."""
    tex = (ROOT / "paper-icml" / "main.tex").read_text(encoding="utf-8")
    anon = tex.split("\\ifanonymous\n    \\begin{icmlauthorlist}", 1)[1]
    anon = anon.split("\\else", 1)[0]
    for command in ("\\icmlauthor{", "\\icmlaffiliation{",
                    "\\icmlcorrespondingauthor{"):
        assert command in anon, f"{command} missing from the anonymous branch"


# ---------------------------------------------------------------------------
# Real-build regression (skips if the TeX toolchain is missing).
# ---------------------------------------------------------------------------


def _tex_available() -> bool:
    return bool(shutil.which("pdflatex") and shutil.which("bibtex"))


@pytest.mark.skipif(not _tex_available(),
                    reason="pdflatex/bibtex missing; see docs/42-icml-build.md "
                           "for the apt install command")
def test_real_anonymous_build_names_nobody(tmp_path):
    """Build paper-icml/main-anon.pdf and assert the gate reports zero problems.

    The build is routed through the script's own stage/promote, so this
    does land the PDF under paper-icml/. That is intentional: the test
    is the first defender of the submitted artifact.
    """
    env = os.environ.copy()
    completed = subprocess.run(
        ["bash", "scripts/build_icml_paper.sh", "--anonymous"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=300,
    )
    assert completed.returncode == 0, (
        f"anonymous build failed:\n"
        f"  stdout:\n{completed.stdout}\n  stderr:\n{completed.stderr}")
    anon = ROOT / "paper-icml" / "main-anon.pdf"
    assert anon.is_file(), "scripts/build_icml_paper.sh did not promote"
    # The build script already ran the anonymity gate; this is a second
    # independent run from the test harness.
    problems = gate.check_pdf(anon,
                              public_pdf=ROOT / "paper-icml" / "main.pdf")
    assert problems == [], f"anonymity leaks in main-anon.pdf: {problems}"


@pytest.mark.skipif(not _tex_available(),
                    reason="pdflatex/bibtex missing; see docs/42-icml-build.md "
                           "for the apt install command")
def test_real_nonanonymous_build_fails_the_anonymity_gate(tmp_path):
    """Rule 13 on a real artifact: the non-anonymous build must FAIL the gate.

    This is the paired check for the one above: if the gate passed on
    BOTH builds, it would be proving nothing about the anonymous build
    either. The scripts/build_icml_paper.sh non-anonymous path is run
    first, then the anonymity gate is pointed at that PDF and expected
    to report at least one problem.
    """
    env = os.environ.copy()
    completed = subprocess.run(
        ["bash", "scripts/build_icml_paper.sh"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=300,
    )
    assert completed.returncode == 0, (
        f"normal build failed:\n  stdout:\n{completed.stdout}\n"
        f"  stderr:\n{completed.stderr}")
    public = ROOT / "paper-icml" / "main.pdf"
    assert public.is_file()
    # Deliberately pass --identity so the gate has something concrete
    # to search for even if the icml2027 class suppressed the typeset
    # name. The build still carries PDF metadata when --anonymous is
    # not given, so the gate's DocInfo check should fire.
    problems = gate.check_pdf(public, public_pdf=None,
                              extra_identifiers=["Hamza Khan"])
    assert problems, (
        "the anonymity gate passed on the NON-anonymous build; it "
        "would therefore pass on the anonymous build for the wrong "
        "reason (rule 13).")
