"""Phase 69: the N1 and TLA+ macros in ``paper/generated/numbers-n1.tex``.

Three things are pinned:

* **Agreement with the authoritative reports, without typing the numbers.**
  Each N1 value the generator emits must appear, as written, in the sentence of
  ``reports/phase-report-61-n1-results-2026-12-16.md`` that reports it; each
  TLA+ value in the phase-57 report. The test reads both files, so neither the
  test nor the generator carries a typed copy of a result.
* **The generator refuses instead of guessing** (rule 13): a cross-check that
  disagrees, an EXPECT header that disagrees with the stored TLC run, or a
  stored run whose summary line disagrees with its rows all stop it.
* **The committed file is what the generator writes** -- the same drift
  property ``check_paper_numbers.py`` enforces, checked here directly and
  deterministically.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest

from scripts.paper_tables import (
    CAPABILITY_SOURCE,
    N1_ANALYSIS,
    N1_PROGRESS,
    ROOT,
    TLA_CONFIGS,
    TLA_FINAL_SUITE_HEADING,
    TLA_REPORT,
    emit_n1_numbers,
    n1_macros,
    tex_int,
    tlc_suite_rows,
)

REPORT_61 = ROOT / "reports" / "phase-report-61-n1-results-2026-12-16.md"


def _macros(**overrides: Path) -> dict[str, str]:
    args = {
        "analysis_path": N1_ANALYSIS,
        "progress_path": N1_PROGRESS,
        "configs": TLA_CONFIGS,
        "tla_report": TLA_REPORT,
        "capability_source": CAPABILITY_SOURCE,
    }
    args.update(overrides)
    return {name: value for name, value, *_ in n1_macros(**args)}


def _plain(value: str) -> str:
    r"""``1\,080`` as the reports print it: ``1 080``."""
    return value.replace(r"\,", " ")


def _report_line(report: Path, needle: str) -> str:
    for line in report.read_text(encoding="utf-8").splitlines():
        if needle in line:
            return line
    raise AssertionError(f"no line containing {needle!r} in {report.name}")


def test_formatting_matches_the_existing_macros() -> None:
    assert tex_int(1080) == r"1\,080"
    assert tex_int(5861174) == r"5\,861\,174"
    assert tex_int(29) == "29"


#: (macro, a phrase that locates the authoritative sentence in report 61).
#: The phrases are anchors into the report, not values.
REPORT_61_ANCHORS = [
    ("NegOnlyCells", "completed runs"),
    ("NegOnlyRuns", "| collection |"),
    ("NegOnlyExecutions", "| collection |"),
    ("NegOnlyWallHours", "| collection |"),
    ("NegOnlyHOneRuns", "Over 12 cells"),
    ("NegOnlyHOneExecutions", "Over 12 cells"),
    ("NegOnlyHOneUnsound", "Over 12 cells"),
    ("NegOnlyHOneRuleOfThree", "rule of three over executions"),
    ("NegOnlyHTwoShare", "removed_share **"),
    ("NegOnlyHTwoShareLow", "removed_share **"),
    ("NegOnlyHTwoShareHigh", "removed_share **"),
    ("NegOnlyHTwoOracle", "oracle_removable_fraction"),
    ("NegOnlyHTwoPrimeShare", "removed_share(ρ)"),
    ("NegOnlyHTwoPrimeShareLow", "removed_share(ρ)"),
    ("NegOnlyHTwoPrimeShareHigh", "removed_share(ρ)"),
    ("NegOnlyHTwoPrimeBound", "does not exceed bound(a)"),
    ("NegOnlyHThreeUnsoundLow", "count(q = 0.5) ="),
    ("NegOnlyHThreeUnsoundHigh", "count(q = 0.5) ="),
    ("NegOnlyDisagreeRuns", "UNSOUND executions across all"),
    ("NegOnlyDisagreeUnsound", "UNSOUND executions across all"),
    ("NegOnlyHOneVerdict", "**H1 (soundness"),
    ("NegOnlyHTwoVerdict", "**H2 (benefit"),
    ("NegOnlyHTwoPrimeVerdict", "**H2′"),
    ("NegOnlyHThreeVerdict", "**H3 (boundary"),
]


@pytest.mark.parametrize(("macro", "anchor"), REPORT_61_ANCHORS)
def test_every_n1_value_appears_in_its_report_61_sentence(
    macro: str, anchor: str
) -> None:
    value = _plain(_macros()[macro])
    line = _report_line(REPORT_61, anchor)
    assert re.search(rf"(?<![\d.]){re.escape(value)}(?![\d])", line), (
        f"\\{macro} = {value!r} not in report 61 line: {line!r}"
    )


def test_tla_values_appear_in_the_phase_57_report() -> None:
    macros = _macros()
    text = TLA_REPORT.read_text(encoding="utf-8")
    assert f"all {macros['NumTlcTotal']} configuration(s) matched" in text
    assert (f"all {macros['NumTlcPreNegOnly']} configuration(s) matched"
            in text)
    states = macros["TlcNegOnlyStates"].replace(r"\,", ",")
    row = _report_line(TLA_REPORT, "| `negative-only` (H1) |")
    assert states in row and f"| {macros['TlcNegOnlyDepth']} |" in row
    readme = (ROOT / "formal" / "README.md").read_text(encoding="utf-8")
    assert int(macros["NumTlcPassing"]) + int(macros["NumTlcMustFail"]) == int(
        macros["NumTlcTotal"])
    assert "Twenty-six configurations" in readme  # prose agrees with the count


def test_the_committed_file_is_what_the_generator_writes(tmp_path: Path) -> None:
    emit_n1_numbers(tmp_path)
    first = (tmp_path / "numbers-n1.tex").read_bytes()
    emit_n1_numbers(tmp_path)
    assert (tmp_path / "numbers-n1.tex").read_bytes() == first
    committed = ROOT / "paper" / "generated" / "numbers-n1.tex"
    assert committed.read_bytes() == first


def test_every_macro_has_provenance_and_a_sources_header(tmp_path: Path) -> None:
    emit_n1_numbers(tmp_path)
    lines = (tmp_path / "numbers-n1.tex").read_text(encoding="utf-8").splitlines()
    assert any(re.match(r"^%\s*Sources?:", line) for line in lines)
    for i, line in enumerate(lines):
        if line.startswith("\\newcommand"):
            assert lines[i - 1].startswith("% "), line


def _scratch_json(tmp_path: Path, mutate) -> Path:
    payload = json.loads(N1_ANALYSIS.read_text(encoding="utf-8"))
    mutate(payload)
    path = tmp_path / "n1-analysis.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_a_changed_source_value_changes_the_macro(tmp_path: Path) -> None:
    def bump(d):
        d["h2"]["removed_share"]["point"] = 0.4511
    macros = _macros(analysis_path=_scratch_json(tmp_path, bump))
    assert macros["NegOnlyHTwoShare"] == "0.451"
    assert _macros()["NegOnlyHTwoShare"] != "0.451"


def test_refuses_when_h1_disagrees_with_its_cells(tmp_path: Path) -> None:
    def break_h1(d):
        d["h1"]["lost_effects"] = 1
    with pytest.raises(SystemExit, match="h1.lost_effects"):
        _macros(analysis_path=_scratch_json(tmp_path, break_h1))


def test_refuses_the_rule_of_three_on_a_nonzero_count(tmp_path: Path) -> None:
    def nonzero(d):
        d["h1"]["unsound_refutations"] = 2
        for cell in d["per_cell"]:
            if (cell["arm"] == "NEGATIVE_ONLY_READBACK" and cell["q"] == 0
                    and cell["UNSOUND_refuted"] == 0):
                cell["UNSOUND_refuted"] = 2
                break
    with pytest.raises(SystemExit, match="rule-of-three"):
        _macros(analysis_path=_scratch_json(tmp_path, nonzero))


def test_refuses_when_the_disagreeing_runs_do_not_carry_every_unsound(
    tmp_path: Path,
) -> None:
    rows = [json.loads(line) for line in
            N1_PROGRESS.read_text(encoding="utf-8").splitlines() if line.strip()]
    first = next(r for r in rows if r["agrees"] is False)
    first["agrees"] = True
    path = tmp_path / "matrix-progress.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n",
                    encoding="utf-8")
    with pytest.raises(SystemExit, match="lost_effect_executions"):
        _macros(progress_path=path)


def _scratch_configs(tmp_path: Path) -> Path:
    target = tmp_path / "configs"
    shutil.copytree(TLA_CONFIGS, target)
    return target


def test_refuses_when_an_expect_header_disagrees_with_the_stored_run(
    tmp_path: Path,
) -> None:
    configs = _scratch_configs(tmp_path)
    cfg = configs / "base.cfg"
    text = cfg.read_text(encoding="utf-8")
    cfg.write_text(text.replace("\\* EXPECT: pass", "\\* EXPECT: fail NoLostEffect", 1),
                   encoding="utf-8")
    with pytest.raises(SystemExit, match="EXPECT header says"):
        _macros(configs=configs)


def test_refuses_when_a_config_is_added_without_a_stored_run(
    tmp_path: Path,
) -> None:
    configs = _scratch_configs(tmp_path)
    (configs / "new-one.cfg").write_text("\\* EXPECT: pass\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="name different configurations"):
        _macros(configs=configs)


def test_refuses_a_config_without_an_expect_header(tmp_path: Path) -> None:
    configs = _scratch_configs(tmp_path)
    (configs / "base.cfg").write_text("SPECIFICATION Spec\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="not an EXPECT header"):
        _macros(configs=configs)


def test_refuses_a_stored_run_whose_summary_disagrees(tmp_path: Path) -> None:
    report = tmp_path / "report.md"
    text = TLA_REPORT.read_text(encoding="utf-8")
    count = len(tlc_suite_rows(TLA_REPORT, TLA_FINAL_SUITE_HEADING))
    report.write_text(
        text.replace(f"all {count} configuration(s) matched",
                     f"all {count + 1} configuration(s) matched", 1),
        encoding="utf-8")
    with pytest.raises(SystemExit, match="summary line says"):
        tlc_suite_rows(report, TLA_FINAL_SUITE_HEADING)


def test_refuses_a_missing_heading(tmp_path: Path) -> None:
    report = tmp_path / "report.md"
    report.write_text("# nothing here\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="want exactly 1"):
        tlc_suite_rows(report, TLA_FINAL_SUITE_HEADING)


def test_capability_count_is_parsed_from_the_enum(tmp_path: Path) -> None:
    source = tmp_path / "contract.py"
    text = CAPABILITY_SOURCE.read_text(encoding="utf-8")
    source.write_text(
        text.replace('    NO_READBACK = "NO_READBACK"\n', ""), encoding="utf-8")
    before = int(_macros()["NumCapabilityClasses"])
    assert int(_macros(capability_source=source)["NumCapabilityClasses"]) == (
        before - 1)


def test_the_report_agreement_check_can_fail() -> None:
    """Rule 13 for the parametrized check above: a wrong value is not found."""
    line = _report_line(REPORT_61, "removed_share **")
    assert not re.search(r"(?<![\d.])0\.451(?![\d])", line)
    assert not re.search(r"(?<![\d.])0\.35(?![\d])", line)  # a prefix is not a match
