"""Shared style for every matplotlib figure in the ICML version.

Phase 81 (ICML-14). Before this module each matplotlib figure set its
own ``rcParams`` block. The result was inconsistency: Figure 2 used
TeX Gyre Termes + STIX, the IEEE-tree matplotlib figures (3 and 5)
used matplotlib's default DejaVu Sans, and font sizes varied.

**One style, one palette, one minimum size.** Every ICML matplotlib
figure imports ``apply_style()`` and then uses the ``SYSTEM_COLORS``,
``SYSTEM_HATCHES`` and ``OKABE_ITO`` palettes defined here.

Design brief (phase 81 prompt):

* Serif body font = TeX Gyre Termes (Times-metric, open, embeds as
  TrueType/Type 42 subsets via matplotlib's default path). Falls back
  to Nimbus Roman No9 L (also Times-metric, from urw-base35) and then
  DejaVu Serif (a plain TrueType last-resort so a bare CI image still
  works). Math glyphs come from STIX General.
* Minimum text size **7 pt** at the final printed size. Axes labels
  and ticks default to 7 pt; titles to 8 pt (slight emphasis, still
  legible).
* Line widths >= 0.8 pt.
* No top / right spines; light dotted grid on the value axis only.
* No legend when a direct label on the series fits (the prompt).

Colour-blind-safe palette: the eight Okabe--Ito colours. Each system
AEP-full / B3 / B0 / B1 / B2 / B4 / B4b is pinned to one colour and
one hatch pattern, so the same system reads the same way in every
figure AND stays distinguishable in greyscale (hatch survives).

Determinism: pdffonts/pdftoppm confirms byte-identical output across
two runs. The style sets ``pdf.fonttype = 42`` (TrueType subset
embedding, no Type 3 bitmaps); the figure call sets
``metadata={...}`` with empty DocInfo. Font-path leakage (which the
anonymity gate would catch) is verified in the companion test.

Type 1 fonts (phase 110): ``savefig_pdf`` sets the text with LaTeX
(``mathptmx``, the paper's own Times face), so the figure carries Type 1
fonts only, as the ICML format asks. ``apply_style(..., tex=False)`` or a
machine without ``latex`` gives the earlier OpenType embedding, which the
next note describes.

CID warning note: with TeX Gyre Termes (an OpenType-CFF font) matplotlib
emits a ``CID Type 0C (OT)`` descriptor, which pdffonts labels as a
"Mismatch between font type and embedded font file" syntax warning.
The PDF is valid, the font IS embedded and subsetted (not Type 3), and
readiness checks 04c and 04d PASS. Switching the family to "DejaVu
Serif" removes the warning at the cost of visual mismatch with the
body font. Kept as-is per the design brief, documented in docs/42.
"""

from __future__ import annotations

import re
import shutil


#: Okabe--Ito 8-colour palette (Okabe & Ito 2008). Colour-blind-safe,
#: and each entry is distinct in greyscale IF combined with a second
#: cue (marker shape or hatch pattern); the ``SYSTEM_HATCHES`` below is
#: the second cue, so "readable in greyscale" is a property of the
#: SYSTEM pin, not of this palette alone.
OKABE_ITO: dict[str, str] = {
    "black":        "#000000",
    "orange":       "#E69F00",
    "sky_blue":     "#56B4E9",
    "bluish_green": "#009E73",
    "yellow":       "#F0E442",
    "blue":         "#0072B2",
    "vermillion":   "#D55E00",
    "purple":       "#CC79A7",
}

#: Per-system colour pin. The "canonical system" list of the paper's
#: Table 1 is AEP-full, B3, B0, B1, B2, B4b, B4.  Phase-74's Figure 2
#: already used blue (#0072B2) for the measured bar; we extend the same
#: palette so Figure 2's blue, Figure 3's AEP bar and Figure 5's AEP row
#: are the same colour.
#: Key: canonical SYSTEM name (SYSTEM_ORDER entries, full enum-style
#: names). The full name is how the CSV writes it and how
#: ``aep_core`` / ``experiments`` reference it; the shorter display
#: label is only for axes and legends and lives in SYSTEM_LABEL.
SYSTEM_COLORS: dict[str, str] = {
    "AEP_FULL":                          OKABE_ITO["blue"],         # #0072B2, kept from Figure 2
    "B3_INTENT_NO_BARRIER":              OKABE_ITO["bluish_green"],
    "B0_NAIVE_RETRY":                    OKABE_ITO["orange"],       # #E69F00, kept as the "unsafe baseline" colour
    "B1_LEASE_ONLY":                     OKABE_ITO["vermillion"],
    "B2_CAS_ONLY":                       OKABE_ITO["purple"],
    "B4_DURABLE_WORKFLOW":               OKABE_ITO["sky_blue"],
    "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE": OKABE_ITO["yellow"],
}

#: Per-system hatch pattern. Matplotlib hatches are ASCII characters
#: repeated; "///" vs "\\\" vs "xx" etc survive greyscale. One pattern
#: per system, in the same order as SYSTEM_COLORS, so the pair of
#: (colour, hatch) is unique.
SYSTEM_HATCHES: dict[str, str] = {
    "AEP_FULL":                          "///",
    "B3_INTENT_NO_BARRIER":              "\\\\\\",
    "B0_NAIVE_RETRY":                    "xxx",
    "B1_LEASE_ONLY":                     "...",
    "B2_CAS_ONLY":                       "oo",
    "B4_DURABLE_WORKFLOW":               "||",
    "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE": "--",
}

#: System display label. Short, used on axes and in direct labels so
#: the two-column body width fits.
SYSTEM_LABEL: dict[str, str] = {
    "AEP_FULL":                           "AEP",
    "B3_INTENT_NO_BARRIER":               "B3",
    "B0_NAIVE_RETRY":                     "B0",
    "B1_LEASE_ONLY":                      "B1",
    "B2_CAS_ONLY":                        "B2",
    "B4_DURABLE_WORKFLOW":                "B4",
    "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE":  "B4b",
}

#: The pinned system order the paper uses in Table 1 (``docs/41`` and
#: phase 74). Every figure that lists systems in order imports this.
SYSTEM_ORDER: tuple[str, ...] = (
    "AEP_FULL",
    "B3_INTENT_NO_BARRIER",
    "B0_NAIVE_RETRY",
    "B1_LEASE_ONLY",
    "B2_CAS_ONLY",
    "B4_DURABLE_WORKFLOW",
    "B4B_DURABLE_WORKFLOW_AT_MOST_ONCE",
)

#: Minimum printed text size. Enforced by the style and asserted by
#: phase 81's font-size audit in the tests.
MIN_PT: float = 7.0

#: Default dpi for off-screen rasterisation (previews only). PDFs are
#: vector; the figure's own canvas has no raster resolution.
PREVIEW_DPI: int = 150


def apply_style(*, hashsalt: str, tex: bool = True) -> None:
    """Apply the ICML figure style to ``matplotlib.rcParams``.

    Parameters
    ----------
    hashsalt:
        A per-figure string set as ``svg.hashsalt`` so matplotlib's
        subset-tag choices are deterministic given a stable glyph set.
        Usual values: ``aep-icml-fig1`` ... ``aep-icml-fig5``.
    """
    import matplotlib

    matplotlib.use("Agg")

    rc = matplotlib.rcParams

    # -- Font embedding --------------------------------------------
    # pdf.use14corefonts=False is critical: True would leave
    # /Times-Roman unembedded (readiness check 04c FAIL), and fall
    # back to Type 3 DejaVu bitmaps for anything outside the core-14
    # (readiness check 04d FAIL). See phase 79's report.
    rc["pdf.use14corefonts"] = False
    rc["pdf.fonttype"] = 42
    rc["ps.fonttype"] = 42

    # -- Family and sizes ------------------------------------------
    rc["font.family"] = "serif"
    rc["font.serif"] = [
        "TeX Gyre Termes",       # Times-metric open serif, usually present via TeX Live
        "Nimbus Roman No9 L",    # the paper's body font (urw-base35); fallback
        "DejaVu Serif",          # last-resort TrueType for bare CI
    ]
    rc["mathtext.fontset"] = "stix"
    rc["font.size"] = 8          # default; individual elements use MIN_PT or 8
    rc["axes.labelsize"] = MIN_PT
    rc["xtick.labelsize"] = MIN_PT
    rc["ytick.labelsize"] = MIN_PT
    rc["legend.fontsize"] = MIN_PT
    rc["axes.titlesize"] = 8      # one point above the floor for visual hierarchy
    rc["figure.titlesize"] = 8

    # -- Spines, grid, lines --------------------------------------
    rc["axes.spines.top"] = False
    rc["axes.spines.right"] = False
    rc["axes.linewidth"] = 0.8
    rc["xtick.major.width"] = 0.8
    rc["ytick.major.width"] = 0.8
    rc["lines.linewidth"] = 1.0
    rc["patch.linewidth"] = 0.8
    rc["grid.linewidth"] = 0.5
    rc["grid.linestyle"] = ":"
    rc["grid.alpha"] = 0.6
    rc["axes.grid"] = False        # per-axis opt-in with ax.grid(axis='y', ...)
    rc["axes.axisbelow"] = True    # grid behind bars/markers

    # -- Determinism ----------------------------------------------
    # matplotlib's subset-tag choices depend on the hash of the glyph
    # set; a per-figure salt keeps those tags stable across unrelated
    # changes elsewhere in the process.
    rc["svg.hashsalt"] = hashsalt

    # -- Type 1 text ----------------------------------------------
    rc["text.usetex"] = tex and tex_available()
    rc["text.latex.preamble"] = r"\usepackage[T1]{fontenc}\usepackage{mathptmx}"


def tex_available() -> bool:
    """Whether matplotlib's usetex path can run here."""
    return all(shutil.which(tool) for tool in ("latex", "kpsewhich"))


def tex_line(line: str, weight: object, style: str) -> str:
    """One line of label text as LaTeX. Text inside ``$...$`` is left alone.

    With usetex matplotlib ignores ``weight`` and ``style``, so both are
    written into the string.
    """
    parts = line.split("$")
    for i in range(0, len(parts), 2):          # outside math
        parts[i] = re.sub(r"([_%#&])", r"\\\1", parts[i])
    out = "$".join(parts)
    if weight == "bold":
        out = rf"\textbf{{{out}}}"
    if style == "italic":
        out = rf"\textit{{{out}}}"
    # Every line gets the same height and depth, so a centered label does not
    # move with its descenders.
    return r"\strut " + out


def _tex_labels(figure) -> None:
    from matplotlib.text import Text

    for label in figure.findobj(Text):
        text = label.get_text()
        if label.get_usetex() and text and "\\" not in text:
            label.set_text("\n".join(
                tex_line(line, label.get_weight(), label.get_style())
                for line in text.split("\n")))


#: The empty-DocInfo dict matplotlib writes when passed as ``metadata=``.
#: ``CreationDate`` and ``ModDate`` as ``None`` force omission; every
#: other key is set to the empty string. matplotlib still writes its own
#: ``/Producer`` tag ("Matplotlib <version>, https://matplotlib.org"),
#: which is a tool identifier not an author identifier; the anonymity
#: gate's threat model (docs/42 S5) covers the OUTER PDF's DocInfo and
#: not embedded figures.
EMPTY_PDF_METADATA: dict[str, object] = {
    "Title": "",
    "Author": "",
    "Subject": "",
    "Keywords": "",
    "Creator": "",
    "Producer": "",
    "CreationDate": None,
    "ModDate": None,
}


def savefig_pdf(figure, path) -> None:
    """``figure.savefig`` with the shared PDF options.

    Separated so every figure uses the same empty-DocInfo block and
    the ``metadata=`` dict does not drift across generators.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    _tex_labels(figure)
    figure.savefig(path, format="pdf", metadata=EMPTY_PDF_METADATA)


# -- Convenience exports -----------------------------------------
# A small set of named colours a figure can import without going
# through the SYSTEM_COLORS map.
ACCENT_PRIMARY = OKABE_ITO["blue"]          # #0072B2
ACCENT_SECONDARY = OKABE_ITO["orange"]      # #E69F00
INK = "black"
SUBDUED = "#555555"
