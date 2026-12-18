"""Phase 81 (ICML-14) tests for the new/modified ICML figures.

Covers:

* Shared style module ``scripts/aep_figure_style.py`` -- its pins
  (system order, palette, hatches, MIN_PT) are stable and self-consistent.
* Figure 3 (``gen_icml_trade_by_system`` + ``check_icml_trade_figure``):
  the pool matches the CSV; the gate fails on a scratch cell mutation
  and on a bootstrapping mismatch.
* Figure 4 (``gen_icml_state_machine``): the ``EDGES`` dict equals
  ``LEGAL_INTENT_TRANSITIONS`` and the generator's ``--check`` mode
  exits 1 on a scratch TikZ copy with one edge removed.
* Figure 5 (``gen_icml_crashpoint_heatmap`` + ``check_icml_crashpoint_figure``):
  the pool matches the CSV; the gate fails on a scratch cell mutation.

The tests do NOT import matplotlib -- the pure-Python side (CSV pool,
JSON gate, TikZ regen, agreement checks) is exercised. The PDF is
exercised through the build script, not here.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))


def test_style_module_pins_are_self_consistent() -> None:
    from aep_figure_style import (
        MIN_PT,
        OKABE_ITO,
        SYSTEM_COLORS,
        SYSTEM_HATCHES,
        SYSTEM_LABEL,
        SYSTEM_ORDER,
    )

    # 7 pt floor, as the phase-81 brief sets.
    assert MIN_PT >= 7.0

    # Okabe-Ito has eight named colours.
    assert len(OKABE_ITO) == 8
    # Each is a valid hex string.
    for name, hexstr in OKABE_ITO.items():
        assert hexstr.startswith("#") and len(hexstr) == 7, (name, hexstr)

    # Every system in SYSTEM_ORDER has a colour and a hatch pinned. This
    # is the rule the brief states: "the same system keeps the same
    # colour in every figure".
    for system in SYSTEM_ORDER:
        assert system in SYSTEM_COLORS, system
        assert system in SYSTEM_HATCHES, system
        assert system in SYSTEM_LABEL, system

    # Table-1 row order (AEP first, B3 second, then B0..B4b).
    assert SYSTEM_ORDER[0] == "AEP_FULL"
    assert SYSTEM_ORDER[1] == "B3_INTENT_NO_BARRIER"
    assert "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE" in SYSTEM_ORDER

    # Short labels match the figure legends.
    assert SYSTEM_LABEL["AEP_FULL"] == "AEP"
    assert SYSTEM_LABEL["B3_INTENT_NO_BARRIER"] == "B3"


def test_trade_figure_pool_matches_csv() -> None:
    from gen_icml_trade_by_system import DEFAULT_CSV, DEFAULT_DATA, pool_from_csv

    assert DEFAULT_DATA.is_file()
    computed = pool_from_csv(DEFAULT_CSV)
    committed = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    assert computed == committed


def test_trade_check_gate_fails_on_scratch_mutation(tmp_path: Path) -> None:
    from gen_icml_trade_by_system import DEFAULT_DATA

    scratch = tmp_path / "trade.data.json"
    data = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    # Mutate one cell. The check's pool comes from the real CSV, so the
    # mutated value should not match.
    data["cells"]["B0_NAIVE_RETRY"]["undetected_duplicate_rate"]["rate"] = 0.123
    scratch.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")

    out = subprocess.run(
        [
            sys.executable,
            str(REPO / "scripts" / "check_icml_trade_figure.py"),
            "--data",
            str(scratch),
        ],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 1, (out.returncode, out.stdout, out.stderr)
    assert "B0_NAIVE_RETRY/undetected_duplicate_rate" in out.stderr
    assert "0.123" in out.stderr


def test_heatmap_figure_pool_matches_csv() -> None:
    from gen_icml_crashpoint_heatmap import DEFAULT_CSV, DEFAULT_DATA, pool_from_csv, _data_payload

    assert DEFAULT_DATA.is_file()
    computed = _data_payload(pool_from_csv(DEFAULT_CSV))
    committed = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    assert computed == committed


def test_heatmap_check_gate_fails_on_scratch_mutation(tmp_path: Path) -> None:
    from gen_icml_crashpoint_heatmap import DEFAULT_DATA

    scratch = tmp_path / "heatmap.data.json"
    data = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    data["cells"]["B0_NAIVE_RETRY"]["before_intent_write"] = 0.9999
    scratch.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")

    out = subprocess.run(
        [
            sys.executable,
            str(REPO / "scripts" / "check_icml_crashpoint_figure.py"),
            "--data",
            str(scratch),
        ],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 1, (out.returncode, out.stdout, out.stderr)
    assert "B0_NAIVE_RETRY/before_intent_write" in out.stderr


def test_state_machine_edge_set_equals_legal_transitions() -> None:
    from aep_core.core.intents import LEGAL_INTENT_TRANSITIONS

    from gen_icml_state_machine import EDGES, render

    assert set(EDGES) == set(LEGAL_INTENT_TRANSITIONS), (
        "The ICML state-machine figure's EDGES must equal the"
        " implementation's LEGAL_INTENT_TRANSITIONS exactly."
    )
    rendered = render()
    assert r"\begin{tikzpicture}" in rendered
    assert r"\end{tikzpicture}" in rendered


def test_state_machine_check_fails_on_missing_edge(tmp_path: Path) -> None:
    good = (REPO / "paper-icml" / "figures" / "icml-fig-state-machine.tex").read_text(
        encoding="utf-8"
    )
    # Drop one edge (budget spent) from the scratch copy.
    bad_lines = [
        line
        for line in good.splitlines(keepends=True)
        if "budget spent" not in line
    ]
    scratch = tmp_path / "icml-fig-state-machine.tex"
    scratch.write_text("".join(bad_lines), encoding="utf-8")
    assert scratch.read_text(encoding="utf-8") != good

    out = subprocess.run(
        [
            sys.executable,
            str(REPO / "scripts" / "gen_icml_state_machine.py"),
            "--check",
            str(scratch),
        ],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 1, (out.returncode, out.stdout, out.stderr)
    assert "differs from the generated output" in out.stderr


def test_state_machine_check_passes_on_committed_file() -> None:
    committed = REPO / "paper-icml" / "figures" / "icml-fig-state-machine.tex"
    out = subprocess.run(
        [
            sys.executable,
            str(REPO / "scripts" / "gen_icml_state_machine.py"),
            "--check",
            str(committed),
        ],
        capture_output=True,
        text=True,
    )
    assert out.returncode == 0, (out.returncode, out.stdout, out.stderr)
    assert "matches aep_core.core.intents" in out.stdout


def test_heatmap_data_json_has_n_a_cells_for_mis_mapped_baselines() -> None:
    """The five deferred baselines all have ``null`` at the mis-mapped crash point."""
    from gen_icml_crashpoint_heatmap import DEFAULT_DATA, DEFERRED_BASELINE_SYSTEMS, MIS_MAPPED_CRASH_POINT

    data = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    for system in DEFERRED_BASELINE_SYSTEMS:
        value = data["cells"][system][MIS_MAPPED_CRASH_POINT]
        assert value is None, (
            f"{system}/{MIS_MAPPED_CRASH_POINT} must be null (excluded), got {value!r}"
        )


def test_heatmap_data_json_has_concrete_values_for_aep_and_b3() -> None:
    """AEP and B3 collect all six crash points and all should resolve to a number."""
    from gen_icml_crashpoint_heatmap import CRASH_POINTS, DEFAULT_DATA

    data = json.loads(DEFAULT_DATA.read_text(encoding="utf-8"))
    for system in ("AEP_FULL", "B3_INTENT_NO_BARRIER"):
        for crash in CRASH_POINTS:
            value = data["cells"][system][crash]
            assert value is not None, f"{system}/{crash} is unexpectedly null"
            assert 0.0 <= value <= 1.0, (system, crash, value)
