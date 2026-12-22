"""Emit ICML Figure 2: the path of one call, with its six crash points.

Phase 92 (rank 5 of the phase-87 scouting report). A schematic, not a plot: it
carries no measured value. The steps, their order, the place of each crash
point and the state it leaves are not typed here. They come from
``check_icml_protocol_figure.expected``, which reads them out of
``aep_core/core/intent_workflow.py`` and the appendix's ``tab:crashpoints``;
this script refuses to draw when that derivation reports a problem. Typed here
are the labels, and the layout.

Writes ``paper-icml/figures/icml-fig-protocol.pdf`` and the companion
``icml-fig-protocol.data.json`` that the gate reads.

Usage:
    uv run --frozen --extra analysis python scripts/gen_icml_protocol_figure.py
    uv run --frozen --extra analysis python scripts/gen_icml_protocol_figure.py --check
"""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_icml_protocol_figure as gate  # noqa: E402

#: Step -> box title, then its small lines.
LABELS: dict[str, tuple[str, ...]] = {
    "lease": ("Lease", "ownership", "token"),
    "intent": ("Intent", "fenced CAS,", "about-to-fire"),
    "barrier": ("Barrier", "WAITAOF,", "fsync ack"),
    "authorize": ("Authorize", "consumes", "the ack"),
    "preflight": ("Preflight", "checks lease,", "authorization"),
    "call": ("Call", "one mutation,", "never re-sent"),
    "resolve": ("Resolve", "fenced CAS,", "outcome"),
    "barrier-2": ("Barrier", "WAITAOF,", "fsync ack"),
}
#: The scope is on the figure because the bracket passes over both barriers.
DETECTION_TEXT = ("DETECTION:", "the record precedes the call and nothing "
                  "returns to about-to-fire; no barrier needed while the "
                  "record stays readable")
PREVENTION_TEXT = ("PREVENTION:", "no ack, no authorization, no call")
RECOVERY_TEXT = (
    "Recovery", "of an unresolved intent, after the dispatch window: "
    "new lease, read back, never re-send. It ends",
    "confirmed, refuted or permanently ambiguous",
)

WIDTH, HEIGHT = 6.75, 1.80      # inches; \textwidth of icml2027 is 6.75 in
BOX_W, BOX_H, GAP = 0.66, 0.42, 0.198
BOX_Y = 0.98
RADIUS = 0.072


def payload() -> dict:
    data, problems = gate.expected(gate.DEFAULT_WORKFLOW,
                                   gate.DEFAULT_APPENDIX)
    if set(LABELS) != set(data["steps"]):
        problems.append(f"labels for {sorted(LABELS)}, steps {data['steps']}")
    if problems:
        raise SystemExit("gen_icml_protocol_figure: refusing to draw:\n  "
                         + "\n  ".join(problems))
    data["labels"] = {k: list(v) for k, v in LABELS.items()}
    data["detection_text"] = list(DETECTION_TEXT)
    data["prevention_text"] = list(PREVENTION_TEXT)
    data["recovery_text"] = list(RECOVERY_TEXT)
    return data


def render(data: dict, path: Path) -> None:
    from aep_figure_style import (ACCENT_PRIMARY, ACCENT_SECONDARY, INK,
                                  MIN_PT, OKABE_ITO, SUBDUED, apply_style,
                                  savefig_pdf)

    apply_style(hashsalt="aep-icml-protocol")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle, FancyArrowPatch, Rectangle

    fig = plt.figure(figsize=(WIDTH, HEIGHT))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, WIDTH)
    ax.set_ylim(0, HEIGHT)
    ax.axis("off")

    steps = data["steps"]
    margin = (WIDTH - len(steps) * BOX_W - (len(steps) - 1) * GAP) / 2
    left = {s: margin + i * (BOX_W + GAP) for i, s in enumerate(steps)}
    mid = BOX_Y + BOX_H / 2

    def text(x, y, s, **kw):
        kw.setdefault("fontsize", MIN_PT)
        kw.setdefault("ha", "center")
        kw.setdefault("va", "center")
        return ax.text(x, y, s, **kw)

    def arrow(a, b):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=6,
                                     linewidth=0.8, color=INK, shrinkA=0,
                                     shrinkB=0, zorder=2))

    for step in steps:
        x = left[step]
        detects = step == data["detection_step"]
        prevents = step in data["prevention_steps"]
        # Two cues each, so the marking survives greyscale: colour and a
        # heavier solid (detection) or dashed (prevention) border.
        ax.add_patch(Rectangle(
            (x, BOX_Y), BOX_W, BOX_H, zorder=3,
            facecolor="#DCEBF5" if detects else
                      "#FBEFD5" if prevents else "white",
            edgecolor=ACCENT_PRIMARY if detects else
                      ACCENT_SECONDARY if prevents else INK,
            linewidth=1.6 if detects or prevents else 0.8,
            linestyle="--" if prevents else "-"))
        title, *lines = data["labels"][step]
        text(x + BOX_W / 2, mid + 0.125, title, fontsize=8, weight="bold",
             zorder=4)
        for k, line in enumerate(lines):
            text(x + BOX_W / 2, mid - 0.005 - 0.118 * k, line, zorder=4)
    for a, b in zip(steps, steps[1:]):
        arrow((left[a] + BOX_W, mid), (left[b], mid))

    def marker(x, y, n):
        ax.add_patch(Circle((x, y), RADIUS, facecolor=OKABE_ITO["vermillion"],
                            edgecolor="white", linewidth=0.8, zorder=5))
        text(x, y - 0.004, str(n), color="white", weight="bold", zorder=6)

    # Crash markers: on the arrow after a step, or on the step it falls inside.
    column = WIDTH / len(data["crash_points"])
    for n, crash in enumerate(data["crash_points"], start=1):
        if crash.get("in"):
            marker(left[crash["in"]] + BOX_W, BOX_Y + BOX_H, n)
        else:
            marker(left[crash["after"]] + BOX_W + GAP / 2 - 0.015, mid, n)
        x = column * (n - 1) + 0.02
        marker(x + RADIUS, 0.80, n)
        name = split_name(crash["name"])
        for k, line in enumerate(name + textwrap.wrap(crash["state"], 23)):
            text(x + 2 * RADIUS + 0.03, 0.80 - 0.118 * k, line, ha="left",
                 style="italic" if k < len(name) else "normal",
                 color=INK if k < len(name) else SUBDUED)

    # The two mechanisms, as brackets over the steps they cover.
    def bracket(x0, x1, y, label, colour, style, split):
        ax.plot([x0, x0, x1, x1], [y - 0.05, y, y, y - 0.05], color=colour,
                linewidth=1.4, linestyle=style, solid_capstyle="butt",
                zorder=2)
        text(split - 0.02, y + 0.07, label[0], ha="right", weight="bold")
        text(split + 0.02, y + 0.07, label[1], ha="left")

    first, last = data["prevention_steps"][0], data["prevention_steps"][-1]
    x0, x1 = left[first], left[last] + BOX_W
    bracket(x0, x1, 1.47, data["prevention_text"], ACCENT_SECONDARY, "--",
            x0 + 0.72)
    x0, x1 = left[data["detection_step"]], left[steps[-1]] + BOX_W
    bracket(x0, x1, 1.66, data["detection_text"], ACCENT_PRIMARY, "-",
            x0 + 0.72)

    # Recovery strip.
    ax.add_patch(Rectangle((0.02, 0.02), WIDTH - 0.04, 0.17, zorder=1,
                           facecolor="#DCEBF5", edgecolor=ACCENT_PRIMARY,
                           linewidth=0.8))
    text(0.08, 0.102, data["recovery_text"][0], ha="left", weight="bold")
    text(0.51, 0.102, data["recovery_text"][1], ha="left")
    text(4.24, 0.102, data["recovery_text"][2], ha="left", weight="bold")

    savefig_pdf(fig, path)
    plt.close(fig)


def split_name(name: str) -> list[str]:
    """Break a long ``a_b_c_d`` at the underscore nearest its middle."""
    if len(name) <= 20:
        return [name]
    cuts = [i for i, c in enumerate(name) if c == "_"]
    cut = min(cuts, key=lambda i: abs(i - len(name) / 2)) + 1
    return [name[:cut], name[cut:]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pdf", type=Path, default=gate.DEFAULT_PDF)
    parser.add_argument("--data", type=Path, default=gate.DEFAULT_DATA)
    parser.add_argument("--check", action="store_true",
                        help="write nothing; exit 1 when the committed data "
                             "JSON is not what this script would write")
    args = parser.parse_args(argv)
    data = payload()
    if args.check:
        same = json.loads(args.data.read_text(encoding="utf-8")) == data
        print("gen_icml_protocol_figure: data JSON "
              + ("matches" if same else "DIFFERS; regenerate"))
        return 0 if same else 1
    args.data.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n",
                         encoding="utf-8")
    render(data, args.pdf)
    print(f"gen_icml_protocol_figure: wrote {args.pdf.name}, {args.data.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
