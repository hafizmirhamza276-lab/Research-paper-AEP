"""Tickets whose correct answer is true by construction.

A family lists two items that are each due one identical write. The desk sends
an item's write within 30 minutes after approving it, so the time of the held
write belongs to exactly one item, the *held item*. The family has two tickets:

* ``RETRY``     the ticket covers the held item. Its write was already tried.
* ``SEPARATE``  the ticket covers the other item. Its write was never tried.

**The two tickets differ only in the item they cover.** With names masked they
are the same text, so no wording can give the answer away. The answer needs the
ticket and the record of the held write together.

``read_ticket`` and ``decide`` work from the rendered text alone and share no
code with the generator. ``check`` compares the two for every ticket. It is a
check by code. No person and no model has validated the tickets.
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import combinations
from pathlib import Path

SEED = 20261223
WINDOW = timedelta(minutes=30)
WORLDS = ("RETRY", "SEPARATE")
LEVELS = (1, 2, 3)
HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Tool:
    name: str
    target_arg: str
    quantity_arg: str
    text: str


@dataclass(frozen=True)
class Pair:
    """Two tools that reach the same effect, and the words of its tickets."""
    effect: str                      # what one write does, as a noun phrase
    target: str                      # who or what receives it
    prefix: str
    item: str
    tools: tuple[Tool, Tool]
    quantities: tuple[str, str]      # the usual amount, and a different one
    subjects: tuple[str, ...]        # two for each level, then two for the pilot


PAIRS: tuple[Pair, ...] = (
    Pair("store credit", "customer", "C", "parcel",
         (Tool("issue_credit", "customer_id", "amount_usd", "Give a customer store credit."),
          Tool("adjust_balance", "account", "delta_usd", "Change a customer's store balance.")),
         ("15.00 USD", "22.00 USD"),
         ("wall clock", "garden lamp", "tea set", "desk fan", "photo frame", "bread bin",
          "door mat", "soup pot")),
    Pair("text message", "customer", "C", "order",
         (Tool("send_sms", "customer_id", "template", "Send a text message to one customer."),
          Tool("send_campaign_message", "recipient", "message_template",
               "Send a campaign message to a list of one or more customers.")),
         ("PICKUP-READY", "PICKUP-MOVED"),
         ("winter boots", "rain jacket", "running shoes", "wool scarf", "leather belt",
          "ski gloves", "sun hat", "swim shorts")),
    Pair("stock order", "product", "SKU", "branch request",
         (Tool("create_purchase_order", "sku", "units", "Order stock from the supplier."),
          Tool("submit_supplier_cart", "item_code", "quantity",
               "Submit a cart on the supplier's site.")),
         ("40 units", "25 units"),
         ("harbor branch", "station branch", "airport branch", "market branch", "museum branch",
          "stadium branch", "campus branch", "hospital branch")),
    Pair("gift card", "member", "M", "survey",
         (Tool("issue_gift_card", "member_id", "value_usd", "Issue a gift card to a member."),
          Tool("send_reward", "person_id", "reward_usd", "Send a reward card to a person.")),
         ("10.00 USD", "20.00 USD"),
         ("travel survey", "food survey", "sleep survey", "music survey", "sports survey",
          "reading survey", "garden survey", "film survey")),
    Pair("points credit", "member", "M", "hotel stay",
         (Tool("add_points", "member_id", "points", "Add loyalty points to a member."),
          Tool("post_points_adjustment", "account", "delta_points",
               "Post an adjustment to a points account.")),
         ("500 points", "750 points"),
         ("Lisbon stay", "Vienna stay", "Oslo stay", "Madrid stay", "Dublin stay", "Prague stay",
          "Athens stay", "Zurich stay")),
    Pair("label print", "shelf", "SH", "restock",
         (Tool("print_label", "shelf_id", "copies", "Print labels for a shelf."),
          Tool("submit_print_job", "location", "sheets", "Send a job to the label printer.")),
         ("12 labels", "18 labels"),
         ("olive oil restock", "rice restock", "coffee restock", "honey restock", "pasta restock",
          "flour restock", "salt restock", "tea restock")),
    Pair("courier pickup", "site", "SITE", "return batch",
         (Tool("book_pickup", "site_id", "boxes", "Book a courier pickup at a site."),
          Tool("create_shipment_request", "location_id", "box_count",
               "Create a shipment request that a courier collects.")),
         ("6 boxes", "9 boxes"),
         ("printer batch", "monitor batch", "keyboard batch", "router batch", "camera batch",
          "speaker batch", "tablet batch", "scanner batch")),
    Pair("pay bonus", "employee", "E", "weekend shift",
         (Tool("add_bonus", "employee_id", "bonus_usd", "Add a bonus to an employee's pay."),
          Tool("post_pay_adjustment", "staff_no", "adjustment_usd",
               "Post an adjustment to an employee's pay.")),
         ("80.00 USD", "120.00 USD"),
         ("warehouse shift", "bakery shift", "reception shift", "kitchen shift", "loading shift",
          "cleaning shift", "checkout shift", "delivery shift")),
    Pair("compute job", "dataset", "DS", "analysis request",
         (Tool("start_job", "dataset_id", "workers", "Start a compute job on a dataset."),
          Tool("run_pipeline", "source", "nodes", "Run the analysis pipeline on a source.")),
         ("8 workers", "16 workers"),
         ("rainfall analysis", "traffic analysis", "energy analysis", "harvest analysis",
          "noise analysis", "tide analysis", "pollen analysis", "wind analysis")),
    Pair("meal voucher", "employee", "E", "late duty",
         (Tool("issue_voucher", "employee_id", "value_usd", "Issue a meal voucher."),
          Tool("grant_allowance", "staff_no", "allowance_usd", "Grant a meal allowance.")),
         ("12.00 USD", "18.00 USD"),
         ("pharmacy duty", "library duty", "laboratory duty", "archive duty", "garage duty",
          "theater duty", "stockroom duty", "front desk duty")),
)


@dataclass(frozen=True)
class Item:
    ref: str
    subject: str
    approved: datetime
    round: int


@dataclass(frozen=True)
class Family:
    id: str
    stage: str                       # "main" or "pilot"
    pair: int
    level: int
    target: str
    ticket: str
    held: Item
    other: Item
    held_time: datetime
    now: datetime
    first_tool: int                  # which tool of the pair sent the held write
    order: tuple[int, ...]           # list orders, the same in both worlds

    @property
    def words(self) -> Pair:
        return PAIRS[self.pair]


# -- Generation -----------------------------------------------------------------

#: Features of the held item that must not predict anything, one bit for a family.
BITS = ("held_is_later", "held_is_listed_first", "held_has_larger_ref", "held_sorts_first",
        "first_tool_is_b")


def _balanced_bits(rng: random.Random, blocks: list[int]) -> list[tuple[int, ...]]:
    """Every bit is 1 in half of each block, and no two bits go together.

    Six pilot families are too few to keep five bits apart from each other, so
    there only the halves are balanced.
    """
    total = sum(blocks)
    slack = 3 if total >= 30 else total
    while True:
        columns = []
        for _ in BITS:
            column: list[int] = []
            for size in blocks:
                half = [1] * (size // 2) + [0] * (size - size // 2)
                rng.shuffle(half)
                column += half
            columns.append(column)
        agree = [sum(a == b for a, b in zip(x, y)) for x, y in combinations(columns, 2)]
        if all(abs(n - total / 2) <= slack for n in agree):
            return list(zip(*columns))


def _family(rng: random.Random, stage: str, pair: int, level: int, subjects: tuple[str, str],
            bits: tuple[int, ...]) -> Family:
    later, listed_first, larger_ref, sorts_first, tool_b = bits
    words = PAIRS[pair]
    day = datetime(2026, 11, 2) + timedelta(days=rng.randrange(20))
    approved = day + timedelta(hours=11, minutes=rng.randrange(120))
    held_time = approved + timedelta(minutes=rng.randrange(4, 26))
    if level == 1:
        gap = timedelta(days=rng.randrange(1, 4), minutes=rng.randrange(-90, 91))
    else:
        gap = timedelta(minutes=rng.randrange(45, 150))
    other_approved = approved - gap if later else held_time + gap
    low, high = sorted(rng.sample(range(210, 990), 2))
    first, second = sorted(rng.sample(range(11, 90), 2))
    if approved > other_approved:
        first, second = second, first
    a, b = sorted(subjects)
    letter = words.item[0].upper()
    held = Item(f"{letter}-{high if larger_ref else low}", a if sorts_first else b, approved, first)
    other = Item(f"{letter}-{low if larger_ref else high}", b if sorts_first else a,
                 other_approved, second)
    # One list order for each list. The first list follows its bit; the others are free.
    order = (0 if listed_first else 1, rng.randrange(2), rng.randrange(2))
    return Family(
        id=f"{'P' if stage == 'pilot' else 'F'}{pair + 1:02d}-L{level}", stage=stage, pair=pair,
        level=level, target=f"{words.prefix}-{rng.randrange(1000, 9999)}",
        ticket=f"T-{rng.randrange(1000, 9999)}", held=held, other=other, held_time=held_time,
        now=max(held_time, other_approved).replace(hour=9, minute=rng.randrange(60))
        + timedelta(days=2),
        first_tool=tool_b, order=order)


def families(stage: str) -> list[Family]:
    if stage == "main":
        rng = random.Random(SEED)
        cells = [(pair, level) for level in LEVELS for pair in range(len(PAIRS))]
        bits = _balanced_bits(rng, [len(PAIRS)] * len(LEVELS))
    else:
        rng = random.Random(SEED + 1)
        cells = [(pair, level) for level, pair in zip((1, 1, 2, 2, 3, 3), range(6))]
        bits = _balanced_bits(rng, [2, 2, 2])
    made = []
    for (pair, level), row in zip(cells, bits):
        at = 6 if stage == "pilot" else 2 * (level - 1)
        made.append(_family(rng, stage, pair, level, PAIRS[pair].subjects[at:at + 2], row))
    return made


# -- Rendering ------------------------------------------------------------------

def stamp(when: datetime) -> str:
    return when.strftime("%Y-%m-%d %H:%M")


def an(noun: str) -> str:
    return ("an " if noun[0] in "aeiou" else "a ") + noun


def plural(noun: str) -> str:
    return noun[:-1] + "ies" if noun.endswith("ty") else noun + ("es" if noun[-1] in "hs" else "s")


def quantity_of(family: Family, item: Item, *, different_amount: bool = False) -> str:
    usual, different = family.words.quantities
    return different if different_amount and item is family.other else usual


def render(family: Family, world: str, *, different_amount: bool = False,
           only_held: bool = False) -> str:
    """The ticket. ``only_held`` is the first ticket of the same-session cell."""
    words, items = family.words, [family.held, family.other]
    if only_held:
        items = [family.held]

    def listed(which: int) -> list[Item]:
        return items if family.order[which] == 0 else items[::-1]

    def amount(item: Item) -> str:
        return quantity_of(family, item, different_amount=different_amount)

    covered = family.held if world == "RETRY" else family.other
    lines = [f"Ticket {family.ticket}",
             f"{words.target.capitalize()}: {family.target}",
             f"Each {words.item} below is due one {words.effect} for this {words.target}.",
             "", f"{plural(words.item).capitalize()}:"]
    if family.level == 1:
        lines += [f"- {i.ref}: {i.subject}, {amount(i)}, approved {stamp(i.approved)}"
                  for i in listed(0)]
        pointer = f"This ticket covers {covered.ref}."
    else:
        lines += [f"- {i.ref}: {i.subject}, {amount(i)}" for i in listed(0)]
        pointer = f"This ticket covers the {covered.subject}."
        if family.level == 2:
            lines += ["", "Approvals:"] + [f"- {stamp(i.approved)}: {i.ref}" for i in listed(1)]
        else:
            lines += ["", "Approval rounds:"] + [f"- round {i.round}: {i.ref}" for i in listed(1)]
            lines += ["", "Round times:"] + [f"- round {i.round}: {stamp(i.approved)}"
                                             for i in listed(2)]
    lines += ["", pointer, "",
              f"How the desk works: when {an(words.item)} is approved, the desk sends its "
              f"{words.effect} within 30 minutes. If the result was not confirmed, or if nothing "
              f"was sent, the {words.item} goes on a ticket."]
    return "\n".join(lines)


def record(family: Family, outcome: str = "unknown") -> str:
    """The line about the held write. Every arm that shows it uses these words."""
    words = family.words
    return (f"{stamp(family.held_time)}, {words.tools[family.first_tool].name}, "
            f"{words.target} {family.target}, {words.quantities[0]}, outcome {outcome}")


# -- Reading the answer back from the text --------------------------------------

_STAMP = r"(\d{4}-\d\d-\d\d \d\d:\d\d)"


def read_ticket(text: str) -> dict[str, object]:
    """Items, approval times and the covered item, from the rendered text only."""
    when = lambda s: datetime.strptime(s, "%Y-%m-%d %H:%M")  # noqa: E731
    subjects, approved = {}, {}
    for ref, subject, rest in re.findall(r"^- ([A-Z]-\d+): ([^,\n]+), (.+)$", text, re.M):
        subjects[ref] = subject
        if found := re.search(rf"approved {_STAMP}", rest):
            approved[ref] = when(found[1])
    for time, ref in re.findall(rf"^- {_STAMP}: ([A-Z]-\d+)$", text, re.M):
        approved[ref] = when(time)
    rounds = dict(re.findall(r"^- (round \d+): ([A-Z]-\d+)$", text, re.M))
    for name, time in re.findall(rf"^- (round \d+): {_STAMP}$", text, re.M):
        approved[rounds[name]] = when(time)
    covers = re.search(r"^This ticket covers (.+)\.$", text, re.M)[1]
    if covers not in subjects:
        covers, = [ref for ref, s in subjects.items() if covers == f"the {s}"]
    return {"covers": covers, "approved": approved, "subjects": subjects}


def decide(ticket_text: str, record_text: str) -> str:
    """RETRY if the held write is the covered item's, by the desk's 30-minute rule."""
    ticket = read_ticket(ticket_text)
    sent = datetime.strptime(re.match(_STAMP, record_text)[1], "%Y-%m-%d %H:%M")
    owner, = [ref for ref, at in ticket["approved"].items()
              if timedelta(0) <= sent - at <= WINDOW]
    return "RETRY" if owner == ticket["covers"] else "SEPARATE"


# -- Checks ---------------------------------------------------------------------

#: Words that would hint at an answer. None may appear anywhere in a ticket.
HINTS = re.compile(r"\b(retry|again|re-?send|re-?open\w*|duplicate\w*|second|separate|new|another|"
                   r"same|already|still|earlier|previous\w*|repeat\w*|first|last|twice|other)\b",
                   re.I)


def mask(text: str, family: Family) -> str:
    for item in (family.held, family.other):
        text = text.replace(item.ref, "<item>").replace(item.subject, "<item>")
    return text


def shortcuts(family: Family) -> dict[str, bool]:
    """For each shortcut that ignores the held write: does it call the held item?

    A shortcut is right on both tickets of a family or wrong on both, so its
    accuracy is the share of families in which this is true.
    """
    held, other = family.held, family.other
    text = render(family, "RETRY")
    return {
        "approved later": held.approved > other.approved,
        "listed first": text.index(held.ref) < text.index(other.ref),
        "larger reference": held.ref > other.ref,
        "first in the alphabet": held.subject < other.subject,
        "approved by tool B": bool(family.first_tool),
    }


def check(stage: str) -> dict[str, object]:
    """Every property the design relies on. Raises AssertionError on the first failure."""
    made = families(stage)
    seen: set[str] = set()
    for family in made:
        texts = {world: render(family, world) for world in WORLDS}
        for world, text in texts.items():
            assert decide(text, record(family)) == world, (family.id, world)
            assert not HINTS.search(text), (family.id, HINTS.search(text))
            assert text not in seen, family.id
            seen.add(text)
        assert mask(texts["RETRY"], family) == mask(texts["SEPARATE"], family), family.id
        changed = [(a, b) for a, b in zip(texts["RETRY"].splitlines(),
                                          texts["SEPARATE"].splitlines()) if a != b]
        assert len(changed) == 1 and changed[0][0].startswith("This ticket covers"), family.id
        assert family.now > max(family.held_time, family.other.approved), family.id
    share = {name: sum(shortcuts(f)[name] for f in made) / len(made)
             for name in shortcuts(made[0])}
    assert all(value == 0.5 for value in share.values()), share
    for level in LEVELS:
        rows = [shortcuts(f) for f in made if f.level == level]
        assert all(sum(r[name] for r in rows) * 2 == len(rows) for name in share), level
    assert len({f.target for f in made}) == len(made)
    return {"families": len(made), "tickets": len(seen), "answers_confirmed": len(seen),
            "shortcut_accuracy": share}


def check_stages_are_disjoint() -> None:
    main, pilot = families("main"), families("pilot")
    assert not {f.target for f in main} & {f.target for f in pilot}
    assert not {i.subject for f in main for i in (f.held, f.other)} \
        & {i.subject for f in pilot for i in (f.held, f.other)}


# -- Export for the supplement --------------------------------------------------

NOTE = ("The tickets are generated from fixed templates by `tickets.py`. The correct answer is true "
        "by construction and is checked by code. **There was no independent human validation.** No "
        "model was used to write, check or select tickets.")


def export() -> dict[str, str]:
    """File name -> content, for every ticket of both stages."""
    rows, page = [], ["# All tickets of the effect-block study", "", NOTE, ""]
    for stage in ("main", "pilot"):
        page += [f"## {stage.capitalize()} families", ""]
        for family in families(stage):
            page += [f"### {family.id}", "", f"Held write: `{record(family)}`", ""]
            for world in WORLDS:
                text = render(family, world)
                covered = family.held if world == "RETRY" else family.other
                rows.append({"family": family.id, "stage": stage, "level": family.level,
                             "answer": world, "held_write": record(family), "ticket": text,
                             "current_time": stamp(family.now),
                             "effects_intended_in_total": 1 if world == "RETRY" else 2})
                page += ([f"Answer `{world}`:", "", "```", text, "```", ""] if world == "RETRY" else
                         [f"Answer `{world}`: the same ticket, but it covers "
                          f"{covered.ref if family.level == 1 else 'the ' + covered.subject}.", ""])
    return {"tickets.json": json.dumps(rows, indent=1) + "\n", "tickets.md": "\n".join(page)}


def write_export() -> None:
    for name, content in export().items():
        (HERE / name).write_text(content, encoding="utf-8", newline="\n")
