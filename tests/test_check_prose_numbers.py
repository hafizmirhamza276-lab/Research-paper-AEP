"""Phase 69: ``scripts/check_prose_numbers.py``, the hand-typed-number gate.

Rule 13 throughout: every branch that should fail is driven to fail on a
synthetic tree under ``tmp_path``; the real ``paper-icml/`` is only read.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from scripts import check_prose_numbers as cpn

ROOT = Path(__file__).resolve().parents[1]


def _literals(text: str) -> list[str]:
    return [hit.literal for hit in cpn.scan_text(text, "x.tex")]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (r"removed 0.351 [0.338, 0.364]", ["0.351", "0.338", "0.364"]),
        (r"a 95\% interval", [r"95\%"]),
        (r"removed 35.1\,\% of it", [r"35.1\,\%"]),
        (r"over 1\,080 runs and 10,800 executions", [r"1\,080", "10,800"]),
        (r"5{,}861 states and 1~080 runs", ["5{,}861", "1~080"]),
        (r"27 at q = 0.1", ["27", "0.1"]),
        (r"in 2026", ["2026"]),
    ],
)
def test_measured_value_like_literals_are_hits(text: str, expected: list[str]) -> None:
    assert _literals(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        r"\NegOnlyRuns{} runs and \NumTlcTotal{} configurations",
        r"two workers, S0--S5, Proposition 1, 7 runs",
        r"see \cite{fischer1985impossibility,lamport2002} and \cref{sec:12}",
        r"\label{tab:2026} \ref{fig:10} \eqref{eq:42}",
        r"% removed 0.351 of it -- a comment",
        r"\includegraphics[width=0.48\linewidth]{figures/fig-10.pdf}",
        r"\vspace{-12pt} \hspace{1.5em}",
        r"\renewcommand{\arraystretch}{1.08}",
        r"\url{https://example.org/v2.0/123}",
        r"\begin{table*}\end{table*}",
    ],
)
def test_references_macros_layout_and_comments_are_not_hits(text: str) -> None:
    assert _literals(text) == []


def test_a_hand_typed_newcommand_in_prose_is_still_a_hit() -> None:
    # Only \arraystretch is stripped; a value defined in a section is caught.
    assert _literals(r"\newcommand{\Share}{0.351}") == ["0.351"]


def test_only_the_abstract_of_main_tex_is_scanned(tmp_path: Path) -> None:
    main = tmp_path / "main.tex"
    main.write_text(
        "\\setlength{\\x}{12pt} preamble 2027\n"
        "\\begin{abstract}\n"
        "We removed 0.351 of it.\n"
        "\\end{abstract}\n"
        "after 99\n",
        encoding="utf-8",
    )
    hits = cpn.scan_paths([main], tmp_path)
    assert [(h.line, h.literal) for h in hits] == [(3, "0.351")]


def _tree(tmp_path: Path, body: str, allow: str = "", baseline: str | None = None) -> Path:
    paper = tmp_path / "paper-icml"
    (paper / "sections").mkdir(parents=True)
    (paper / "main.tex").write_text("\\begin{abstract}\nClean.\n\\end{abstract}\n",
                                    encoding="utf-8")
    (paper / "appendix.tex").write_text("Clean.\n", encoding="utf-8")
    (paper / "sections" / "01-a.tex").write_text(body, encoding="utf-8")
    (paper / "prose-number-allowlist.txt").write_text(allow, encoding="utf-8")
    if baseline is not None:
        (paper / "prose-number-baseline.txt").write_text(baseline, encoding="utf-8")
    return paper


def _run(paper: Path, *extra: str) -> int:
    return cpn.main(["--paper", str(paper), "--root", str(paper.parent), *extra])


def test_clean_text_passes(tmp_path: Path, capsys) -> None:
    paper = _tree(tmp_path, "We removed \\NegOnlyHTwoShare{} of it in two runs.\n")
    assert _run(paper) == 0
    assert "0 failing" in capsys.readouterr().out


def test_a_hand_typed_measured_value_fails_with_file_line_literal(
    tmp_path: Path, capsys
) -> None:
    paper = _tree(tmp_path, "Intro.\nWe removed 35.1\\% of it.\n")
    assert _run(paper) == 1
    assert "FAIL    paper-icml/sections/01-a.tex:2: 35.1\\%" in capsys.readouterr().out


def test_an_allowlist_entry_covers_only_literals_inside_its_context(
    tmp_path: Path, capsys
) -> None:
    allow = "paper-icml/sections/01-a.tex | Redis~7.2.5 | software version\n"
    paper = _tree(tmp_path, "On Redis~7.2.5 we removed 0.351 of it.\n", allow)
    assert _run(paper) == 1
    out = capsys.readouterr().out
    assert ": 0.351" in out and ": 7.2" not in out.replace("Redis~7.2.5", "")


def test_an_allowlist_entry_is_per_file(tmp_path: Path) -> None:
    allow = "paper-icml/sections/99-other.tex | Redis~7.2 | software version\n"
    paper = _tree(tmp_path, "On Redis~7.2 only.\n", allow)
    # The hit fails AND the entry is stale.
    assert _run(paper) == 1


def test_a_stale_allowlist_entry_fails(tmp_path: Path, capsys) -> None:
    allow = "paper-icml/sections/01-a.tex | Python~3.13 | software version\n"
    paper = _tree(tmp_path, "No numbers here.\n", allow)
    assert _run(paper) == 1
    assert "STALE" in capsys.readouterr().out


def test_an_allowlist_entry_needs_a_reason(tmp_path: Path) -> None:
    allow = "paper-icml/sections/01-a.tex | Redis~7.2 |\n"
    paper = _tree(tmp_path, "On Redis~7.2.\n", allow)
    with pytest.raises(SystemExit, match="all three non-empty"):
        _run(paper)


def test_baselined_hits_are_reported_and_new_ones_fail(tmp_path: Path, capsys) -> None:
    paper = _tree(tmp_path, "In 82 of 90 executions.\n")
    assert _run(paper, "--write-baseline") == 0  # bootstrap: no file yet
    assert _run(paper) == 0
    assert "REPORT" in capsys.readouterr().out
    section = paper / "sections" / "01-a.tex"
    section.write_text("In 82 of 90 executions.\nAnd 0.351 removed.\n",
                       encoding="utf-8")
    assert _run(paper) == 1
    assert "FAIL    paper-icml/sections/01-a.tex:2: 0.351" in capsys.readouterr().out
    assert _run(paper, "--no-baseline") == 1


def test_the_baseline_cannot_grow_without_bootstrap(tmp_path: Path, capsys) -> None:
    paper = _tree(tmp_path, "In 82 of 90 executions.\n")
    assert _run(paper, "--write-baseline") == 0
    (paper / "sections" / "01-a.tex").write_text(
        "In 82 of 90 executions.\nAnd 0.351 removed.\n", encoding="utf-8")
    assert _run(paper, "--write-baseline") == 1
    assert "REFUSED" in capsys.readouterr().out
    assert "0.351" not in (paper / "prose-number-baseline.txt").read_text(
        encoding="utf-8")
    assert _run(paper) == 1


def test_a_removed_baselined_number_leaves_a_stale_line(tmp_path: Path, capsys) -> None:
    paper = _tree(tmp_path, "In 82 executions.\n")
    assert _run(paper, "--write-baseline") == 0
    (paper / "sections" / "01-a.tex").write_text("In \\Foo{} executions.\n",
                                                 encoding="utf-8")
    assert _run(paper) == 1
    assert "STALE" in capsys.readouterr().out


def test_the_committed_icml_tree_passes_and_reports(capsys) -> None:
    assert cpn.main([]) == 0
    out = capsys.readouterr().out
    assert "0 failing" in out and "0 stale" in out


def test_the_committed_baseline_is_exactly_the_unlisted_hits(tmp_path: Path) -> None:
    """Regenerating the committed baseline changes nothing."""
    copy = tmp_path / "paper-icml"
    shutil.copytree(ROOT / "paper-icml" / "sections", copy / "sections")
    for name in ("main.tex", "appendix.tex", "prose-number-allowlist.txt",
                 "prose-number-baseline.txt"):
        shutil.copy(ROOT / "paper-icml" / name, copy / name)
    before = (copy / "prose-number-baseline.txt").read_bytes()
    assert _run(copy, "--write-baseline") == 0
    assert (copy / "prose-number-baseline.txt").read_bytes() == before
