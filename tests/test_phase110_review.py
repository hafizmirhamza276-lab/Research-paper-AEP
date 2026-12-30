"""Phase 110: the macros, the count and the figure text that an external review led to."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import aep_figure_style as style
from scripts import count_n1_exposure as exposure
from scripts import paper_tables as tables
from scripts.analyse_n1 import ARM_C, ARM_N, RunData

ROOT = Path(__file__).resolve().parent.parent


# ------------------------------------------- which executions could show an error


def execution(applied: int, a0, a1, refutation="NONE") -> dict:
    return {"applied_effects": applied, "a0": a0, "a1": a1, "refutation": refutation}


def run(executions, arm=ARM_N, q=0.0, point="mid_dispatch"):
    fields = {f: None for f in RunData.__dataclass_fields__}
    fields.update(arm=arm, stale_read_probability=q, crash_point=point,
                  executions=executions)
    return RunData(**fields)


def test_only_an_applied_call_with_both_reads_is_exposed():
    total = exposure.count([run([
        execution(1, 5, 6), execution(0, 5, 5), execution(1, 5, None),
        execution(1, None, 6)])])["total"]
    assert (total["executions"], total["applied"], total["compared"],
            total["exposed"], total["runs_exposed"]) == (4, 3, 2, 1, 1)


def test_the_control_arm_and_stale_reads_are_left_out():
    hit = [execution(1, 5, 6)]
    total = exposure.count([run(hit, arm=ARM_C), run(hit, q=0.1)])["total"]
    assert total["runs"] == total["exposed"] == 0


def test_an_unsound_refutation_is_counted():
    total = exposure.count([run([execution(1, 5, 5, "UNSOUND")])])["total"]
    assert total["unsound_refutations"] == 1


# ------------------------------------------------------------------- the macros


@pytest.fixture(scope="module")
def macros() -> dict[str, str]:
    return {name: value for name, value, *_ in tables.review_macros()}


def test_the_removed_share_is_a_difference_of_two_rates(macros):
    analysis = json.loads(tables.N1_ANALYSIS.read_text(encoding="utf-8"))
    fall = float(macros["NegOnlyHTwoAmbC"]) - float(macros["NegOnlyHTwoAmbN"])
    share = analysis["h2"]["removed_share"]["point"]
    assert fall == pytest.approx(share, abs=0.001)
    # ... and not a share of arm C's ambiguity, which would be much larger.
    assert fall / float(macros["NegOnlyHTwoAmbC"]) > share + 0.1


def test_the_exact_bound_is_the_binomial_one():
    bound = tables.exact_zero_upper(54)
    assert (1 - bound) ** 54 == pytest.approx(0.05)
    assert bound > 0.0477          # the Wilson approximation is too low


def _exposure(tmp_path: Path, **total) -> Path:
    data = json.loads(tables.N1_EXPOSURE.read_text(encoding="utf-8"))
    data["total"].update(total)
    path = tmp_path / "exposure.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize("wrong", [{"runs": 179}, {"unsound_refutations": 1}])
def test_a_count_that_disagrees_with_h1_is_refused(tmp_path, wrong):
    with pytest.raises(SystemExit, match="phase-110 cross-check"):
        tables.review_macros(exposure_path=_exposure(tmp_path, **wrong))


# ----------------------------------------------------------------- figure text


def test_figure_labels_are_escaped_outside_math_only():
    assert style.tex_line("mid_dispatch 5%", "normal", "normal").endswith(
        r"mid\_dispatch 5\%")
    assert "$a_0$" in style.tex_line("$a_0$ b_c", "normal", "normal")
    assert r"\textbf{Call}" in style.tex_line("Call", "bold", "normal")


@pytest.mark.parametrize("name", ["icml-fig-protocol", "n1-outcomes",
                                  "icml-fig-crashpoint-heatmap",
                                  "icml-fig-trade-by-system"])
def test_the_committed_figures_embed_type_1_fonts_only(name):
    data = (ROOT / "paper-icml" / "figures" / f"{name}.pdf").read_bytes()
    assert b"/Subtype /Type1" in data
    assert not any(kind in data for kind in
                   (b"/TrueType", b"/Type3", b"/CIDFontType0", b"/CIDFontType2"))
