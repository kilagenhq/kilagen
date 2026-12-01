#!/usr/bin/env python3
"""Report requirements with no evidence, and evidence that has gone stale.

Evidence has an implicit expiry that nothing else in the model captures. A
quarterly access review proves something about the quarter it covers and
nothing about the one after it, so the day an entry of the catalog was last
collected, set against its `freshness:`, is the only thing that can say "this
used to be true".

Evidence is declared once, in `model/evidence.yml`, and a requirement points
at it; the day it was collected is in `model/evidence-state.yml`. So this
reports by evidence: one that has gone stale is one line, with the
requirements that lean on it, however many they are. It is fixed in one place,
and it is reported in one.

Like ``check reviews`` this **informs**. A requirement without evidence is not
a broken contract — it is a requirement nobody has been asked to prove yet,
and a check a healthy program can never pass is a check everybody learns to
ignore. ``--strict`` is how a CI asks for the opposite.

The last report is the vendor certification nobody dated: a claim about a
third party, copied by hand, with no record of when anyone checked it.

Invoked by the CLI; not runnable on its own:
    kilagen check evidence [--strict]
"""

from __future__ import annotations

from datetime import date, timedelta

from .keel_lib import get_warnings, load_model, reset_warnings, scan_documents

# How long a piece of evidence stays good, in the closed set schedule.yml
# already uses for recurrence. One vocabulary of periodicity, not two.
FRESHNESS_DAYS = {
    "monthly": 31,
    "quarterly": 92,
    "semi-annually": 183,
    "annually": 366,
    "every-2-years": 731,
    "every-3-years": 1096,
}

# Each report: its key in what `collect` returns, its title, and the sentence
# that says why it matters. In the order they are worth reading.
REPORTS = (
    ("stale", "Stale",
     "past its freshness. It proved something once; it does not now."),
    ("undated", "Not collected yet",
     "declared, with no date behind it."),
    ("unscheduled", "No renewal period",
     "it has a date and nothing to measure it against, so it can never go stale."),
    ("unproven", "Requirements with no evidence",
     "what you say you do, with nothing to show it."),
    ("unused", "Not used",
     "declared, and no requirement points at it."),
    ("unowned", "No owner",
     "nobody is named to produce it."),
    ("uncertified", "Vendor certifications nobody dated",
     "a claim about somebody else needs the day it was checked."),
)


def collect(documents: list[dict], model: dict | None = None,
            today: str | None = None) -> dict[str, list[tuple]]:
    """Sort every requirement, evidence and certification into what needs attention.

    Every row is a tuple of the columns the report prints, the first being
    what has to be fixed.
    """
    today = today or date.today().isoformat()
    model = model or {}
    catalog = {entry["id"]: entry for entry in model.get("evidence") or []
               if isinstance(entry, dict) and isinstance(entry.get("id"), str)}
    state = model.get("evidence_state") or {}
    found: dict[str, list[tuple]] = {key: [] for key, _, _ in REPORTS}

    used: dict[str, list[tuple[str, str]]] = {}
    for doc in documents:
        path = doc.get("path", "")
        if doc.get("type") == "standard":
            for req in doc.get("requirements") or []:
                if not isinstance(req, dict):
                    continue
                standard, ref = str(doc.get("id", "")), str(req.get("ref", ""))
                # Only an id the catalog declares counts. One it does not is a
                # broken reference, which `check refs` fails on; counting it
                # here is how a requirement comes to look proven by a typo.
                declared = [ref_id for ref_id in req.get("evidence") or []
                            if isinstance(ref_id, str) and ref_id in catalog]
                if not declared:
                    found["unproven"].append(
                        (f"{standard}#{ref}", str(req.get("text", "")).strip()[:60]))
                for ref_id in declared:
                    used.setdefault(ref_id, []).append((standard, ref))

        if doc.get("type") == "vendor":
            for cert in doc.get("certifications") or []:
                if isinstance(cert, dict) and not cert.get("verified"):
                    found["uncertified"].append((doc.get("id", ""), cert.get("name", "")))

    for entry_id, entry in catalog.items():
        if not entry.get("owner"):
            found["unowned"].append((entry_id,))
        if entry_id not in used:
            # Evidence nothing leans on proves nothing, so whether it is in
            # date is not a question yet.
            found["unused"].append((entry_id,))
            continue
        users = _used_by(used[entry_id])
        entry_state = state.get(entry_id)
        collected = entry_state.get("collected") if isinstance(entry_state, dict) else None
        if not collected:
            found["undated"].append((entry_id, "", users))
            continue
        try:
            opened = date.fromisoformat(str(collected))
        except ValueError:
            found["undated"].append((entry_id, f"collected: {collected!r} is not a date", users))
            continue
        window = FRESHNESS_DAYS.get(entry.get("freshness", ""))
        if not window:
            # No renewal period, or one this vocabulary does not know.
            # Defaulting to a window would invent a fact; the honest answer is
            # that nothing can say when this stopped being true.
            found["unscheduled"].append(
                (entry_id, f"freshness: {entry.get('freshness') or 'none'}", users))
            continue
        expires = (opened + timedelta(days=window)).isoformat()
        if expires < today:
            found["stale"].append((entry_id, f"expired {expires}", users))

    for bucket in found.values():
        bucket.sort()
    return found


def _used_by(requirements: list[tuple[str, str]]) -> str:
    """`std-a#1.1, #1.2; std-b#3.4` — a standard is named once."""
    by_standard: dict[str, list[str]] = {}
    for standard, ref in requirements:
        by_standard.setdefault(standard, []).append(ref)
    return "; ".join(
        f"{standard}#{refs[0]}" + "".join(f", #{ref}" for ref in refs[1:])
        for standard, refs in sorted(by_standard.items()))


def _report(title: str, note: str, rows: list[tuple]) -> None:
    print(f"\n{title} ({len(rows)}): {note}\n")
    columns = max(len(row) for row in rows)
    widths = [max(len(str(row[i])) for row in rows if i < len(row)) for i in range(columns)]
    for row in rows:
        # A column nobody filled is not printed: it would only push the next
        # one to the right.
        cells = [str(cell).ljust(widths[i]) for i, cell in enumerate(row) if widths[i]]
        print(("  * " + "    ".join(cells)).rstrip())


def main(strict: bool = False) -> int:
    """Return 1 when something needs attention, 0 when nothing does.

    That is not an exit code: ``cmd_check`` decides what a finding means, and
    without ``--strict`` it means a warning.
    """
    reset_warnings()
    documents = scan_documents()
    model = load_model()
    found = collect(documents, model)
    # A document that could not be read was dropped from `documents`, so every
    # count below is of a smaller program than the one on disk. Saying nothing
    # is wrong on that is saying "proven" about requirements nobody looked at.
    warnings = get_warnings()
    requirements = sum(len(d.get("requirements") or [])
                       for d in documents if d.get("type") == "standard")
    proven = requirements - len(found["unproven"])
    print("Evidence check\n")
    print(f"Evidence:      {len(model.get('evidence') or [])} declared")
    print(f"Requirements:  {requirements} ({proven} with evidence)")

    if warnings:
        print(f"\nFAILED — {len(warnings)} document(s) could not be read and were "
              f"skipped, so this report is incomplete:")
        for warning in warnings:
            print(f"  {warning}")
        return 1

    attention = sum(len(rows) for rows in found.values())
    if not attention:
        print("\nNothing to fix: every requirement has evidence, and all of it is in date.")
        return 0

    for key, title, note in REPORTS:
        if found[key]:
            _report(title, note, found[key])

    things = "1 thing" if attention == 1 else f"{attention} things"
    print(f"\n{things} to fix. "
          + ("Failing, because --strict was given." if strict
             else "This check only reports; add --strict to make it fail."))
    return 1
