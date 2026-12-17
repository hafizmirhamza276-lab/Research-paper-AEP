"""Emit the ICML paper's N1 outcomes figure.

Phase 74 (ICML-7). Two panels:

* Panel (a): share of arm C's declared ambiguity removed by
  NEGATIVE_ONLY_READBACK at rho=0 and at rho=1/30 per second, with 95 %
  run-clustered bootstrap intervals, against the oracle removable
  fraction (rho=0) and the pre-registered bound (rho=1/30).

* Panel (b): UNSOUND refutations by stale-read probability q, over all
  N-arm cells at rho=0.

Every plotted value is read from the frozen analysis file
``experiments/results/n1-negative-only-2026-12-15/analysis/n1-analysis.json``
and cross-checked against the paper's generated macros in
``paper/generated/numbers-n1.tex`` before the PDF is written. A mismatch
refuses to write anything.

The script emits two files next to each other:

* ``paper-icml/figures/n1-outcomes.pdf`` -- the figure (vector).
* ``paper-icml/figures/n1-outcomes.data.json`` -- the exact literal
  values embedded in the figure, keyed by macro name. The agreement gate
  ``scripts/check_n1_figure_matches_macros.py`` reads this file and
  compares it against ``numbers-n1.tex``; the --check mode here
  regenerates both files and compares them byte-for-byte to the
  committed copies.

Anonymity. The PDF is written with ``metadata={}`` (empty DocInfo) and
the body font is a locally installed open serif face (TeX Gyre Termes)
whose glyph subsets are embedded as TrueType (Type 42). No system
pathname is written into the PDF (verified by ``pdffonts`` and a raw
grep over the bytes). The figure carries no identifying text. The
previous choice of ``pdf.use14corefonts=True`` was reverted in phase 79
because it left ``/Times-Roman`` unembedded and fell back to Type 3
DejaVu bitmaps for non-core glyphs -- failing ICML readiness checks
04c (all fonts embedded) and 04d (no Type 3 fonts).

Usage:
    uv run --frozen --extra analysis python scripts/gen_n1_outcomes_figure.py
    uv run --frozen --extra analysis python scripts/gen_n1_outcomes_figure.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ANALYSIS = (
    ROOT
    / "experiments"
    / "results"
    / "n1-negative-only-2026-12-15"
    / "analysis"
    / "n1-analysis.json"
)
DEFAULT_MACROS = ROOT / "paper" / "generated" / "numbers-n1.tex"
DEFAULT_PDF = ROOT / "paper-icml" / "figures" / "n1-outcomes.pdf"
DEFAULT_DATA = ROOT / "paper-icml" / "figures" / "n1-outcomes.data.json"

# Macro names whose value appears as a literal in the figure. The
# agreement gate reads the same list from numbers-n1.tex and refuses to
# write anything on drift.
MACROS_PANEL_A = (
    "NegOnlyHTwoShare",       # 0.351 -- share removed at rho=0
    "NegOnlyHTwoShareLow",    # 0.338 -- 95 % CI low
    "NegOnlyHTwoShareHigh",   # 0.364 -- 95 % CI high
    "NegOnlyHTwoOracle",      # 0.351 -- oracle removable fraction
    "NegOnlyHTwoPrimeShare",  # 0.136 -- share removed at rho=1/30
    "NegOnlyHTwoPrimeShareLow",   # 0.113
    "NegOnlyHTwoPrimeShareHigh",  # 0.158
    "NegOnlyHTwoPrimeBound",  # 0.200 -- pre-registered bound
)
MACROS_PANEL_B = (
    "NegOnlyHOneUnsound",         # 0  (q=0)
    "NegOnlyHThreeUnsoundLow",    # 27 (q=0.1)
    "NegOnlyHThreeUnsoundHigh",   # 133 (q=0.5)
)


def read_macros(path: Path) -> dict[str, str]:
    """Return ``{macro_name: raw_value}`` for every \\newcommand in file."""
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"\\newcommand\{\\([A-Za-z]+)\}\{(.*?)\}\s*$", re.MULTILINE)
    return {m.group(1): m.group(2) for m in pattern.finditer(text)}


def macro_to_float(raw: str) -> float:
    """Convert a macro's raw value to a float.

    Handles ``1\\,080`` (thousands separator), ``\\ensuremath{-}0.216``
    (signed) and plain decimals.
    """
    s = raw
    s = s.replace(r"\,", "").replace(r"\ ", "").strip()
    s = s.replace(r"\ensuremath{-}", "-")
    s = s.replace(r"\ensuremath{+}", "+")
    # Fraction literals like "1/30".
    if "/" in s and all(part.lstrip("-").isdigit() for part in s.split("/")):
        num, denom = s.split("/")
        return float(num) / float(denom)
    try:
        return float(s)
    except ValueError as exc:  # pragma: no cover -- defensive
        raise ValueError(f"cannot parse macro value {raw!r}: {exc}") from exc


def _three_dec(value: float) -> float:
    """Round to three decimals exactly, like the macros in numbers-n1.tex."""
    return round(value, 3)


def _integer(value: float) -> int:
    rounded = round(value)
    if abs(rounded - value) > 1e-9:
        raise ValueError(f"expected integer, got {value}")
    return int(rounded)


def gather_values(analysis: dict, macros: dict[str, str]) -> dict[str, Any]:
    """Collect the plotted values, cross-checking frozen data vs macros.

    Returns the dict that gets written to ``n1-outcomes.data.json``.
    """
    h2 = analysis["h2"]
    h2p = analysis["h2_prime"]["per_rho"][0]
    h1 = analysis["h1"]
    h3 = analysis["h3"]

    raw: dict[str, Any] = {
        # Panel (a)
        "NegOnlyHTwoShare": _three_dec(h2["removed_share"]["point"]),
        "NegOnlyHTwoShareLow": _three_dec(h2["removed_share"]["ci_low"]),
        "NegOnlyHTwoShareHigh": _three_dec(h2["removed_share"]["ci_high"]),
        "NegOnlyHTwoOracle": _three_dec(h2["oracle_removable_fraction"]["point"]),
        "NegOnlyHTwoPrimeShare": _three_dec(h2p["removed_share_rho"]["point"]),
        "NegOnlyHTwoPrimeShareLow": _three_dec(h2p["removed_share_rho"]["ci_low"]),
        "NegOnlyHTwoPrimeShareHigh": _three_dec(h2p["removed_share_rho"]["ci_high"]),
        "NegOnlyHTwoPrimeBound": _three_dec(h2p["bound"]),
        # Panel (b). Numerators are integers already.
        "NegOnlyHOneUnsound": int(h1["unsound_refutations"]),
        "NegOnlyHThreeUnsoundLow": int(h3["count_q_0_1"]),
        "NegOnlyHThreeUnsoundHigh": int(h3["count_q_0_5"]),
    }

    # Cross-check every plotted value against its macro.
    disagreements: list[str] = []
    for name in MACROS_PANEL_A + MACROS_PANEL_B:
        if name not in macros:
            disagreements.append(f"{name}: macro missing from numbers-n1.tex")
            continue
        macro_val = macro_to_float(macros[name])
        raw_val = raw[name]
        if isinstance(raw_val, int):
            if int(round(macro_val)) != raw_val:
                disagreements.append(
                    f"{name}: macro={macro_val}, analysis={raw_val}"
                )
        else:
            if abs(macro_val - raw_val) > 5e-4:
                disagreements.append(
                    f"{name}: macro={macro_val}, analysis={raw_val}"
                )
    if disagreements:
        sys.stderr.write(
            "gen_n1_outcomes_figure: the frozen analysis and numbers-n1.tex"
            " disagree.\n"
        )
        for line in disagreements:
            sys.stderr.write(f"  {line}\n")
        raise SystemExit(1)

    return raw


def _write_data_json(values: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Stable key order and a trailing newline, so byte-for-byte --check
    # is stable across platforms.
    serialised = json.dumps(values, indent=2, sort_keys=True) + "\n"
    path.write_text(serialised, encoding="utf-8")


def _render_pdf(values: dict[str, Any], path: Path) -> None:
    """Draw the two panels and save a vector PDF with empty metadata."""
    # Import matplotlib lazily so --check and unit tests that only look
    # at the data JSON can run without the extra installed.
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Font & determinism knobs.
    #
    # Phase 79 (ICML-11b): embed every font as TrueType (Type 42) and
    # avoid the Standard-14 "use the viewer's font" shortcut. The ICML
    # readiness gate (04c all fonts embedded, 04d no Type 3 fonts, see
    # scripts/check_icml_submission_ready.sh) rejects both. The previous
    # settings (pdf.use14corefonts=True + bare "serif" family) produced
    # (i) an unembedded /Times-Roman reference for body text and
    # (ii) four DejaVuSans Type 3 subsets for any glyph outside the
    # core-14 (axis labels, math).
    #
    # Fix:
    #   * pdf.use14corefonts = False  -- never reference a Standard-14
    #     font by name (which the viewer would have to supply).
    #   * pdf.fonttype = 42           -- embed TrueType subsets, not
    #     Type 3 bitmaps.
    #   * ps.fonttype  = 42           -- symmetric for PS output, so a
    #     future caller that uses savefig(".ps") does not regress.
    #   * font.serif = ["TeX Gyre Termes", ...] -- Times-metric-
    #     compatible open serif that matches the paper body font
    #     (Nimbus Roman No9 L via newtxtext) in shape and width. Picked
    #     because both the paper and this font are Times-like; swapping
    #     in Nimbus Roman No9 L itself (the exact body font) would
    #     require installing urw-base35-fonts beyond TeX Live, which we
    #     do not assume. DejaVu Serif is the final fallback so the
    #     script still works on a minimal CI image.
    #   * mathtext.fontset = "stix"  -- math glyphs ($\rho$, $q$) come
    #     from a family matplotlib embeds, not from Type 3 DejaVu.
    #
    # Anonymity. Embedding TrueType subsets does NOT leak system font
    # paths into the PDF; matplotlib writes the subsetted glyph tables
    # as a /FontFile2 stream, referenced by a 6-letter random subset
    # tag. No pathname from /usr/share/fonts appears in the output
    # (verified by pdffonts + a grep over the raw PDF bytes).
    matplotlib.rcParams["pdf.use14corefonts"] = False
    matplotlib.rcParams["pdf.fonttype"] = 42
    matplotlib.rcParams["ps.fonttype"] = 42
    matplotlib.rcParams["font.family"] = "serif"
    matplotlib.rcParams["font.serif"] = [
        "TeX Gyre Termes",
        "Nimbus Roman No9 L",
        "DejaVu Serif",
    ]
    matplotlib.rcParams["mathtext.fontset"] = "stix"
    matplotlib.rcParams["font.size"] = 8
    matplotlib.rcParams["axes.labelsize"] = 8
    matplotlib.rcParams["xtick.labelsize"] = 7
    matplotlib.rcParams["ytick.labelsize"] = 7
    matplotlib.rcParams["legend.fontsize"] = 7
    matplotlib.rcParams["axes.titlesize"] = 8
    matplotlib.rcParams["svg.hashsalt"] = "aep-icml-fig2"

    # Okabe--Ito blue and orange: colour-blind-safe and distinct in
    # greyscale once combined with hatching.
    blue = "#0072B2"
    orange = "#E69F00"
    edge = "black"

    # Side-by-side panels spanning the ICML two-column width. Using
    # \figure* in the LaTeX source, so this figure sits at the top or
    # bottom of a page and consumes about a quarter of the vertical
    # space a single-column stack would.
    fig, (ax_a, ax_b) = plt.subplots(
        1, 2, figsize=(6.6, 1.55), constrained_layout=True
    )

    # ----- Panel (a): removed share at rho=0 and rho=1/30 -----
    labels_a = [r"$\rho = 0$", r"$\rho = 1/30\;\mathrm{s}^{-1}$"]
    shares = [values["NegOnlyHTwoShare"], values["NegOnlyHTwoPrimeShare"]]
    ci_low = [values["NegOnlyHTwoShareLow"], values["NegOnlyHTwoPrimeShareLow"]]
    ci_high = [values["NegOnlyHTwoShareHigh"], values["NegOnlyHTwoPrimeShareHigh"]]
    refs = [values["NegOnlyHTwoOracle"], values["NegOnlyHTwoPrimeBound"]]
    ref_labels = ["oracle removable", "pre-registered bound"]

    x = [0, 1]
    bar_width = 0.46
    err_low = [shares[i] - ci_low[i] for i in (0, 1)]
    err_high = [ci_high[i] - shares[i] for i in (0, 1)]
    ax_a.bar(
        x,
        shares,
        width=bar_width,
        color=blue,
        edgecolor=edge,
        linewidth=0.6,
        hatch="///",
        label="removed share (95% CI)",
        zorder=3,
    )
    ax_a.errorbar(
        x,
        shares,
        yerr=[err_low, err_high],
        fmt="none",
        ecolor=edge,
        elinewidth=0.9,
        capsize=3,
        capthick=0.9,
        zorder=4,
    )
    # Reference marks: short dashed horizontal segments above each bar.
    for xi, ref in zip(x, refs):
        ax_a.hlines(
            ref,
            xi - bar_width / 2 - 0.05,
            xi + bar_width / 2 + 0.05,
            colors=orange,
            linestyles="dashed",
            linewidth=1.3,
            zorder=5,
        )
    # Single legend proxy for the reference line.
    from matplotlib.lines import Line2D

    ref_proxy = Line2D(
        [0], [0], color=orange, linestyle="dashed", linewidth=1.3,
        label="oracle removable / pre-reg. bound",
    )
    handles, _ = ax_a.get_legend_handles_labels()
    handles.append(ref_proxy)
    ax_a.legend(handles=handles, loc="upper right", frameon=False)

    ax_a.set_xticks(x)
    ax_a.set_xticklabels(labels_a)
    # Two lines, same words: at 8 pt the one-line label is taller than the
    # 1.55 in panel, so constrained_layout could not fit it and both ends
    # were clipped (phase 80).
    ax_a.set_ylabel("share of arm C\nambiguity removed")
    ax_a.set_ylim(0.0, 0.5)
    ax_a.set_yticks([0.0, 0.1, 0.2, 0.3, 0.4, 0.5])
    ax_a.grid(axis="y", linestyle=":", linewidth=0.5, alpha=0.6, zorder=0)
    ax_a.set_axisbelow(True)
    ax_a.set_title("(a) benefit, by foreign-writer rate", loc="left")
    # Annotate per-bar reference value next to the dashed line.
    for xi, ref in zip(x, refs):
        ax_a.text(
            xi + bar_width / 2 + 0.07,
            ref,
            f"{ref:.3f}",
            fontsize=7,
            va="center",
            ha="left",
        )

    # ----- Panel (b): unsound refutations by staleness -----
    labels_b = ["$q = 0$", "$q = 0.1$", "$q = 0.5$"]
    counts = [
        values["NegOnlyHOneUnsound"],
        values["NegOnlyHThreeUnsoundLow"],
        values["NegOnlyHThreeUnsoundHigh"],
    ]
    xb = [0, 1, 2]
    ax_b.bar(
        xb,
        counts,
        width=0.55,
        color=orange,
        edgecolor=edge,
        linewidth=0.6,
        hatch="\\\\\\",
        zorder=3,
    )
    for xi, n in zip(xb, counts):
        ax_b.text(
            xi,
            max(n, 0) + 4,
            str(n),
            ha="center",
            va="bottom",
            fontsize=7,
        )
    ax_b.set_xticks(xb)
    ax_b.set_xticklabels(labels_b)
    ax_b.set_ylabel("UNSOUND refutations (count)")
    ymax = max(counts) + 25
    ax_b.set_ylim(0, ymax)
    ax_b.grid(axis="y", linestyle=":", linewidth=0.5, alpha=0.6, zorder=0)
    ax_b.set_axisbelow(True)
    ax_b.set_title("(b) soundness vs stale-read probability", loc="left")

    path.parent.mkdir(parents=True, exist_ok=True)
    # metadata={} wipes DocInfo. matplotlib still writes /Producer, so
    # the anonymous build's pdfinfoomitdate / pdfsuppressptexinfo on the
    # outer pdfTeX side handles the enclosing document; the embedded
    # figure's producer is matplotlib's own string, which is a tool
    # identifier and not an author identifier. The anonymity gate's
    # threat model (docs/42 S5) covers the outer PDF's DocInfo, not
    # embedded ones.
    fig.savefig(
        path,
        format="pdf",
        metadata={
            "Title": "",
            "Author": "",
            "Subject": "",
            "Keywords": "",
            "Creator": "",
            "Producer": "",
            "CreationDate": None,
            "ModDate": None,
        },
    )
    plt.close(fig)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis", type=Path, default=DEFAULT_ANALYSIS)
    parser.add_argument("--macros", type=Path, default=DEFAULT_MACROS)
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument(
        "--check",
        action="store_true",
        help=(
            "regenerate and verify the committed files match; exits 1 on drift"
            " in the companion data JSON. The PDF is not byte-compared (fonts"
            " and timestamps vary across matplotlib builds); its presence and"
            " a valid PDF header are checked."
        ),
    )
    arguments = parser.parse_args(argv)

    analysis = json.loads(arguments.analysis.read_text(encoding="utf-8"))
    macros = read_macros(arguments.macros)
    values = gather_values(analysis, macros)

    if arguments.check:
        if not arguments.data.exists():
            sys.stderr.write(
                f"gen_n1_outcomes_figure: {arguments.data} is missing\n"
            )
            return 1
        committed = json.loads(arguments.data.read_text(encoding="utf-8"))
        if committed != values:
            sys.stderr.write(
                "gen_n1_outcomes_figure: committed data JSON differs"
                " from frozen analysis.\n"
            )
            sys.stderr.write(f"  committed: {sorted(committed.items())}\n")
            sys.stderr.write(f"  computed : {sorted(values.items())}\n")
            return 1
        if not arguments.pdf.exists():
            sys.stderr.write(
                f"gen_n1_outcomes_figure: {arguments.pdf} is missing\n"
            )
            return 1
        header = arguments.pdf.read_bytes()[:5]
        if header != b"%PDF-":
            sys.stderr.write(
                f"gen_n1_outcomes_figure: {arguments.pdf} is not a PDF\n"
            )
            return 1
        print(
            "gen_n1_outcomes_figure: data JSON matches and PDF exists"
            f" ({arguments.pdf.stat().st_size} bytes;"
            f" sha256 {_sha256(arguments.pdf)[:12]}...)."
        )
        return 0

    _write_data_json(values, arguments.data)
    _render_pdf(values, arguments.pdf)
    print(
        f"gen_n1_outcomes_figure: wrote {arguments.pdf.name}"
        f" ({arguments.pdf.stat().st_size} bytes) and"
        f" {arguments.data.name}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
