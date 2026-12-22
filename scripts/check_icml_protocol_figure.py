r"""Agreement gate for ICML Figure 2, the path of one call.

Phase 92. The figure draws the steps of one call, the six crash points on that
path, and which mechanism gives detection and which gives prevention. Nothing
in it is measured, so what can go wrong is the drawing: a step out of order, a
crash point on the wrong side of a step, a mechanism credited with the other
one's guarantee. This gate derives each of those from the source that decides
it and compares it with the figure's companion data JSON, and then requires
every string of that JSON to be in the PDF itself.

What decides each element:

* **steps and their order** -- the main path of ``WriteAheadRunner.execute``
  (``aep_core/core/intent_workflow.py``), read with ``ast``. Exception handlers
  are the refusal paths and are skipped.
* **crash points and their place** -- the same walk's ``_checkpoint`` names,
  through ``ROADMAP_CRASH_POINTS``. A point in ``DEFERRED_CRASH_POINTS`` is
  armed before a step and delivered inside it, so it belongs to that step.
* **the state at each crash point** -- the rows of ``tab:crashpoints``.
* **prevention** -- the barrier's acknowledgment is an argument of the
  authorization, and the authorization is an argument of the preflight, so
  without the first there is no call.
* **detection** -- no transition returns to ABOUT_TO_FIRE, recovery never calls
  the connector's mutation, and in ``tab:trilemma`` B3 (AEP without the barrier)
  answers as AEP-full does. If the last of these changed, the barrier would have
  a share in detection and the figure would be wrong.

Usage::

    python scripts/check_icml_protocol_figure.py
    python scripts/check_icml_protocol_figure.py --data D --pdf P \
        --appendix A --workflow W      # scratch copies
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FIGURES = ROOT / "paper-icml" / "figures"
DEFAULT_DATA = FIGURES / "icml-fig-protocol.data.json"
DEFAULT_PDF = FIGURES / "icml-fig-protocol.pdf"
DEFAULT_APPENDIX = ROOT / "paper-icml" / "appendix.tex"
DEFAULT_WORKFLOW = ROOT / "aep_core" / "core" / "intent_workflow.py"
RECOVERY = ROOT / "aep_core" / "core" / "intent_recovery.py"

#: Method called on the main path -> the step the figure draws for it.
STEP_OF_CALL = {
    "_acquire_with_jitter": "lease",
    "create_intent": "intent",
    "_confirm_dispatch_barrier": "barrier",
    "authorize_dispatch": "authorize",
    "preflight": "preflight",
    "mutate": "call",
    "transition_intent": "resolve",
    "_confirm_barrier": "barrier-2",
}
PREVENTION_STEPS = ["barrier", "authorize", "preflight"]


def _calls(node: ast.AST) -> list[ast.Call]:
    """Calls below ``node`` in source order, exception handlers left out."""
    out: list[ast.Call] = []

    def visit(n: ast.AST) -> None:
        if isinstance(n, ast.ExceptHandler):
            return
        if isinstance(n, ast.Call):
            out.append(n)
        for child in ast.iter_child_nodes(n):
            visit(child)

    visit(node)
    return sorted(out, key=lambda c: (c.lineno, c.col_offset))


def _name(call: ast.Call) -> str:
    return call.func.attr if isinstance(call.func, ast.Attribute) else ""


def _assigned_from(execute: ast.AST, method: str) -> str | None:
    """The variable the main path assigns ``method``'s result to."""
    for n in ast.walk(execute):
        if isinstance(n, ast.Assign) and any(
                _name(c) == method for c in _calls(n.value)):
            target = n.targets[0]
            return target.id if isinstance(target, ast.Name) else None
    return None


def derive_path(workflow: Path) -> tuple[list[str], list[dict], list[str]]:
    """``(steps, crash points, problems)`` as the code has them."""
    from experiments.harness.crash_points import (
        DEFERRED_CRASH_POINTS, ROADMAP_CRASH_POINTS)

    tree = ast.parse(workflow.read_text(encoding="utf-8"))
    execute = next(n for n in ast.walk(tree)
                   if isinstance(n, ast.AsyncFunctionDef)
                   and n.name == "execute")
    roadmap = {p.value: name for name, p in ROADMAP_CRASH_POINTS.items()}
    deferred = {p.value for p in DEFERRED_CRASH_POINTS}
    steps: list[str] = []
    crashes: list[dict] = []
    keywords: dict[str, dict[str, str]] = {}
    for call in _calls(execute):
        name = _name(call)
        if name == "_checkpoint":
            point = getattr(call.args[0], "value", None)
            if point in roadmap:
                crashes.append({"name": roadmap[point],
                                "after": steps[-1] if steps else None,
                                "index": len(steps),
                                "inside": point in deferred})
        elif name in STEP_OF_CALL:
            steps.append(STEP_OF_CALL[name])
            keywords[name] = {k.arg: k.value.id for k in call.keywords
                              if k.arg and isinstance(k.value, ast.Name)}
    for crash in crashes:
        following = crash.pop("index")
        if crash.pop("inside"):
            crash["after"] = None
            crash["in"] = steps[following]

    problems = []
    ack = _assigned_from(execute, "_confirm_dispatch_barrier")
    if ack is None or keywords.get("authorize_dispatch", {}).get("ack") != ack:
        problems.append("prevention: the authorization no longer takes the "
                        "barrier's acknowledgment")
    auth = _assigned_from(execute, "authorize_dispatch")
    if auth is None or keywords.get("preflight", {}).get(
            "authorization") != auth:
        problems.append("prevention: the preflight no longer takes the "
                        "dispatch authorization")
    if [c["name"] for c in crashes] != list(ROADMAP_CRASH_POINTS):
        problems.append("the workflow does not reach the six crash points in "
                        f"order: {[c['name'] for c in crashes]}")
    return steps, crashes, problems


def _table(appendix: Path, label: str) -> str:
    text = re.sub(r"(?m)(?<!\\)%.*$", "", appendix.read_text(encoding="utf-8"))
    env = next(e for e in re.findall(
        r"\\begin\{table\*?\}.*?\\end\{table\*?\}", text, re.S)
        if rf"\label{{{label}}}" in e)
    return env[env.index(r"\midrule"):env.index(r"\bottomrule")]


def crash_states(appendix: Path) -> dict[str, str]:
    """``tab:crashpoints``: crash point -> state when the worker dies."""
    rows = re.findall(r"\\path\{(\w+)\}\s*&(.*?)\\\\",
                      _table(appendix, "tab:crashpoints"), re.S)
    return {name: " ".join(re.sub(r"\\textbf\{([^}]*)\}", r"\1", s).split())
            for name, s in rows}


def detection_problems(appendix: Path) -> list[str]:
    from aep_core.core.intents import (
        LEGAL_INTENT_TRANSITIONS, NONE_STATE, IntentStatus)

    out = []
    back = [a for a, b in LEGAL_INTENT_TRANSITIONS
            if b == IntentStatus.ABOUT_TO_FIRE.value and a != NONE_STATE]
    if back:
        out.append(f"detection: {back} can return to ABOUT_TO_FIRE")
    recovery = ast.parse(RECOVERY.read_text(encoding="utf-8"))
    if any(_name(c) == "mutate" for c in _calls(recovery)):
        out.append("detection: recovery calls the connector's mutation")
    answers = {}
    for row in _table(appendix, "tab:trilemma").split(r"\\" + "\n"):
        cells = row.split("&")
        for system in ("B3", "AEP-full"):
            if re.search(rf"(^|\s){system}\b", cells[0]) and len(cells) == 4:
                answers[system] = ["yes" if "yes" in c else "no"
                                   for c in cells[1:]]
    if answers.get("B3") != ["no", "no", "yes"] \
            or answers.get("AEP-full") != answers.get("B3"):
        out.append("detection: tab:trilemma no longer gives B3 and AEP-full "
                   f"the same answers: {answers}")
    return out


def expected(workflow: Path, appendix: Path) -> tuple[dict, list[str]]:
    """The structural part of the figure's data, and why it may not hold."""
    steps, crashes, problems = derive_path(workflow)
    states = crash_states(appendix)
    for crash in crashes:
        crash["state"] = states.get(crash["name"], "MISSING FROM TABLE")
    if set(states) != {c["name"] for c in crashes}:
        problems.append("tab:crashpoints lists other crash points: "
                        f"{sorted(states)}")
    problems += detection_problems(appendix)
    return {"steps": steps, "crash_points": crashes,
            "prevention_steps": PREVENTION_STEPS,
            "detection_step": "intent"}, problems


def printed_strings(data: dict) -> list[str]:
    out = [*data["detection_text"], *data["prevention_text"],
           *data["recovery_text"]]
    for title, *lines in data["labels"].values():
        out += [title, *lines]
    for crash in data["crash_points"]:
        out += [crash["name"], crash["state"]]
    return out


def pdf_problems(data: dict, pdf: Path) -> list[str]:
    """Every word of the data is printed. Words, not strings: the long names
    are broken over two lines and pdftotext interleaves the columns. A word
    clipped at the page edge is missing from the extracted text."""
    boxes = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], check=True,
                           capture_output=True, text=True).stdout
    words = re.findall(r">([^<>\n]+)</word>", boxes)
    text = " ".join(words)
    out = []
    for s in printed_strings(data):
        for word in s.replace("_", "_ ").split():
            if word not in text:
                out.append(f"{pdf.name}: {word!r} (from {s!r}) is not printed")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    parser.add_argument("--appendix", type=Path, default=DEFAULT_APPENDIX)
    parser.add_argument("--workflow", type=Path, default=DEFAULT_WORKFLOW)
    args = parser.parse_args(argv)

    data = json.loads(args.data.read_text(encoding="utf-8"))
    want, problems = expected(args.workflow, args.appendix)
    for key, value in want.items():
        if data.get(key) != value:
            problems.append(f"{key}: the figure has {data.get(key)}, the "
                            f"source has {value}")
    if set(data["labels"]) != set(want["steps"]):
        problems.append("a step has no label, or a label has no step")
    problems += pdf_problems(data, args.pdf)
    for problem in problems:
        print(f"  FAIL  {problem}")
    if not problems:
        print(f"  PASS  protocol figure: {len(want['steps'])} steps and "
              f"{len(want['crash_points'])} crash points match the code and "
              "tab:crashpoints; detection and prevention match the ablation")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
