#!/usr/bin/env python3
"""Referential checks — the rules a JSON Schema cannot express.

The schema decides whether a field is well formed. This decides whether what
it names actually exists:

  1. Facets (``domains``, ``capabilities``, ``systems``) resolve to the closed
     vocabularies in ``program/model/``.
     A requirement's or a heading's ``scope`` resolves to ``scopes.yml`` and
     never contradicts the heading above it.
  2. The vocabularies are internally coherent — a capability's id is namespaced
     under a domain that exists, and agrees with its own ``domain:``. No two
     entries of the evidence catalog share an id, none carries a period in
     it, and each one's ``owner`` is a role that exists; every evidence id a
     requirement or the state file uses is one the catalog declares.
  3. Every id in ``related``, ``supersedes`` and ``excepted_by`` resolves to
     a document that exists.
  4. Every role reference (``owner``, ``approved_by``, ``reviewed_by``,
     ``requested_by``, ``reports_to``, and the ``approved_by`` of each
     ``history`` entry) resolves to a role document.
  5. A gap's or an exception's ``requirement:`` resolves to a requirement that
     really exists inside that standard.
     A standard's or a heading's ``implements`` resolves to an objective of
     a policy, and no policy numbers an objective twice.
  6. Every ``publish:`` value names a destination declared in ``publish.yml``,
     and every default is keyed by a real document type.
  7. Write-once dates are ordered, and no document closes before it opened.
     A revision table (``history``) starts at the document's own version,
     newest first, and its dates never go back.
  8. ``program/`` holds no binaries — the repository is the record, and
     evidence lives behind a link.

Exit codes:
  0 — all references resolve.
  1 — one or more broken references found.
"""

from __future__ import annotations

from pathlib import Path

from . import keel_lib
from .keel_lib import (
    BY_NAME,
    REQUIREMENT_RE,
    get_warnings,
    load_model,
    load_publish,
    model_ids,
    heading_above,
    implements_of,
    objective_index,
    periods_in_id,
    requirement_index,
    requirement_order,
    requirements_of,
    reset_warnings,
    scan_documents,
    type_of_id,
)

# Frontmatter fields that must name a role document.
_ROLE_FIELDS = ("owner", "reports_to", "requested_by")
_ROLE_LIST_FIELDS = ("approved_by", "reviewed_by")

# Extensions that are text as far as a security program is concerned; anything
# else under program/ is an artifact that belongs in storage. "" covers
# .gitkeep and friends, whose whole name is the suffix, so Path.suffix is empty
# for them. ".css" is there for the one stylesheet a program may own,
# program/branding.css.
_TEXT_SUFFIXES = {".md", ".yml", ".yaml", ".json", ".txt", ".csv", ".css", ""}


def check_facets(documents: list[dict], model: dict) -> list[str]:
    """Every facet value must exist in its vocabulary."""
    ids = model_ids(model)
    errors: list[str] = []
    for doc in documents:
        for facet in ("domains", "capabilities", "systems"):
            values = doc.get(facet) or []
            if not isinstance(values, list):
                continue
            for value in values:
                # `value not in <set>` raises TypeError on anything unhashable,
                # and a facet written as `- id: identity` is a dict. The type
                # is the error to report, not a crash.
                if not isinstance(value, str):
                    errors.append(
                        f"  {doc['path']}: {facet}: expected a list of ids, found "
                        f"{type(value).__name__} ({value!r})"
                    )
                elif value not in ids[facet]:
                    errors.append(
                        f"  {doc['path']}: {facet}: '{value}' is not in "
                        f"program/model/{facet}.yml"
                    )
    return errors


def check_scopes(documents: list[dict], model: dict) -> list[str]:
    """A requirement's or a heading's ``scope`` is in scopes.yml, and agrees with its heading.

    The file is optional, like systems.yml: a program with no scoped
    requirement needs none. An entry under a scoped heading that declares a
    different scope is refused: the heading says everything under it applies
    there, and the entry would say otherwise.
    """
    known = model_ids(model)["scopes"]
    errors: list[str] = []
    for doc in documents:
        if doc.get("type") != "standard":
            continue
        entries = [e for e in doc.get("requirements") or [] if isinstance(e, dict) and "ref" in e]
        for entry in entries:
            scope = entry.get("scope")
            if not isinstance(scope, str):
                continue
            where = f"{doc['path']}: requirement {entry['ref']}"
            if scope not in known:
                errors.append(f"  {where}: scope '{scope}' is not in program/model/scopes.yml")
            heading = heading_above(entries, entry["ref"], has="scope")
            if heading is not None and heading.get("scope") != scope:
                errors.append(
                    f"  {where}: scope '{scope}' contradicts its heading {heading['ref']}, "
                    f"which covers it with '{heading['scope']}'")
    return errors


def check_objectives(documents: list[dict]) -> list[str]:
    """A policy numbers its objectives once, and every ``implements`` resolves to one."""
    errors: list[str] = []
    for doc in documents:
        if doc.get("type") != "policy":
            continue
        seen: set[str] = set()
        for obj in doc.get("objectives") or []:
            ref = str(obj.get("ref")) if isinstance(obj, dict) else None
            if ref in seen:
                errors.append(f"  {doc['path']}: objective {ref} is numbered twice")
            seen.add(ref)
    objectives = objective_index(documents)
    by_id = {d.get("id"): d for d in documents}
    for doc in documents:
        if doc.get("type") != "standard":
            continue
        where = [("", doc.get("implements"))]
        where += [(f" heading {e['ref']}", e.get("implements"))
                  for e in doc.get("requirements") or []
                  if isinstance(e, dict) and "ref" in e and e.get("implements")]
        for label, value in where:
            for target in implements_of(value):
                if target in objectives:
                    continue
                policy_id = target.split("#", 1)[0]
                policy = by_id.get(policy_id)
                if policy is None:
                    why = f"there is no document '{policy_id}'"
                elif policy.get("type") != "policy":
                    why = f"'{policy_id}' is a {policy.get('type')}, not a policy"
                else:
                    why = f"'{policy_id}' has no objective {target.split('#', 1)[1]}"
                errors.append(f"  {doc['path']}:{label} implements '{target}', but {why}")
    return errors


def check_vocabulary_coherence(model: dict) -> list[str]:
    """The vocabularies must agree with themselves.

    A capability is namespaced ``<domain>.<capability>``, which is what makes
    it unique across the program — so the prefix has to be a domain that
    exists, and it has to be the same domain the entry declares.
    """
    domains = {d["id"] for d in model["domains"] if isinstance(d.get("id"), str)}
    errors: list[str] = []
    for cap in model["capabilities"]:
        cap_id = cap.get("id")
        if not isinstance(cap_id, str) or "." not in cap_id:
            continue
        prefix = cap_id.split(".", 1)[0]
        if prefix not in domains:
            errors.append(
                f"  model/capabilities.yml: '{cap_id}' is namespaced under "
                f"domain '{prefix}', which is not in domains.yml"
            )
        elif cap.get("domain") != prefix:
            errors.append(
                f"  model/capabilities.yml: '{cap_id}' declares domain "
                f"'{cap.get('domain')}' but its id says '{prefix}'"
            )
    return errors


def check_evidence_catalog(documents: list[dict], model: dict) -> list[str]:
    """The catalog must agree with itself, with the roles and with its users.

    An id is what a requirement points at and what the place holding the
    artefacts is named after, so two entries sharing one would be two things
    filed in the same place and no way to say which was meant. For the same
    reason it carries no period: `access-review` is the thing and `2026-q3` is
    a folder under it, and an id with a date in it is a new piece of evidence
    every quarter. An entry's owner is a role like any other owner. And every
    id used anywhere — on a requirement, in the state file — has to be one the
    catalog declares.
    """
    roles = {doc["id"] for doc in documents if doc.get("type") == "role"}
    seen: set[str] = set()
    reported: set[str] = set()
    errors: list[str] = []
    for entry in model.get("evidence") or []:
        entry_id = entry.get("id")
        if not isinstance(entry_id, str):
            continue  # the schema reports an entry with no usable id
        if entry_id in seen:
            if entry_id not in reported:
                reported.add(entry_id)
                errors.append(f"  model/evidence.yml: '{entry_id}' is declared more than once")
            continue
        seen.add(entry_id)
        periods = periods_in_id(entry_id)
        if periods:
            errors.append(
                f"  model/evidence.yml: '{entry_id}' carries a period ({', '.join(periods)}). "
                f"An id names the thing; the period is a folder under it"
            )
        owner = entry.get("owner")
        if isinstance(owner, str) and owner not in roles:
            errors.append(
                f"  model/evidence.yml: {entry_id}: owner: '{owner}' resolves to "
                f"no role in program/roles/"
            )

    for doc in documents:
        if doc.get("type") != "standard":
            continue
        for req in doc.get("requirements") or []:
            if not isinstance(req, dict):
                continue
            for ref in req.get("evidence") or []:
                if isinstance(ref, str) and ref not in seen:
                    errors.append(
                        f"  {doc['path']}: {req.get('ref', '?')}: evidence: '{ref}' "
                        f"is not in model/evidence.yml"
                    )

    for state_id in model.get("evidence_state") or {}:
        if state_id not in seen:
            errors.append(
                f"  model/evidence-state.yml: '{state_id}' is not in model/evidence.yml"
            )
    return errors


def check_relations(documents: list[dict]) -> list[str]:
    """Ids in related / supersedes / excepted_by must resolve.

    The list is flat, so the target's type comes from its prefix — which is
    precisely why it cannot disagree with itself the way a grouped mapping could.
    """
    known = {doc["id"] for doc in documents if doc.get("id")}
    errors: list[str] = []
    for doc in documents:
        refs: list[str] = []
        for field in ("related", "supersedes"):
            value = doc.get(field) or []
            if isinstance(value, list):
                refs.extend(value)
            else:
                errors.append(
                    f"  {doc['path']}: {field}: expected a flat list of ids, got "
                    f"{type(value).__name__}"
                )
        if doc.get("excepted_by"):
            refs.append(doc["excepted_by"])
        for ref in refs:
            if not isinstance(ref, str):
                continue
            if type_of_id(ref) is None:
                errors.append(f"  {doc['path']}: '{ref}' carries no known type prefix")
            elif ref not in known:
                errors.append(f"  {doc['path']}: '{ref}' resolves to no document")
    return errors


def check_roles(documents: list[dict]) -> list[str]:
    """Ownership is expressed by roles, so every role reference must exist."""
    roles = {doc["id"] for doc in documents if doc.get("type") == "role"}
    errors: list[str] = []
    for doc in documents:
        refs = [(f, doc.get(f)) for f in _ROLE_FIELDS if doc.get(f)]
        for field in _ROLE_LIST_FIELDS:
            value = doc.get(field) or []
            if isinstance(value, list):
                refs.extend((field, v) for v in value)
        # Who approved each revision is a role like any other approver.
        for index, entry in enumerate(doc.get("history") or []):
            if isinstance(entry, dict) and isinstance(entry.get("approved_by"), list):
                refs.extend((f"history[{index}].approved_by", v) for v in entry["approved_by"])
        for field, ref in refs:
            if isinstance(ref, str) and ref not in roles:
                errors.append(
                    f"  {doc['path']}: {field}: '{ref}' resolves to no role in program/roles/"
                )
    return errors


def check_history(documents: list[dict]) -> list[str]:
    """A revision table has to agree with the document it sits in.

    The first entry is the version the document says it is, and the dates do
    not go back as the table goes down. A table that starts at another version
    describes some other document; one whose dates jump back was edited out of
    order, and an auditor reading it cannot tell which version was approved
    when.
    """
    errors: list[str] = []
    for doc in documents:
        history = doc.get("history")
        if not isinstance(history, list) or not history:
            continue
        entries = [e for e in history if isinstance(e, dict)]
        if not entries:
            continue
        version = doc.get("version")
        top = entries[0].get("version")
        if not version:
            errors.append(f"  {doc['path']}: history: the document has a revision table "
                          f"but no version; its first entry says '{top}'")
        elif str(top) != str(version):
            errors.append(f"  {doc['path']}: history: the first entry is version '{top}', "
                          f"but the document is version '{version}' — the newest entry goes on top")
        for newer, older in zip(entries, entries[1:]):
            a, b = str(newer.get("date") or ""), str(older.get("date") or "")
            if a and b and a < b:
                errors.append(f"  {doc['path']}: history: version '{newer.get('version')}' "
                              f"({a}) is dated before the entry below it, version "
                              f"'{older.get('version')}' ({b}) — newest first, dates never go back")
    return errors


# Deeper than this, a clause belongs in the text of its parent, as a list.
_MAX_REF_DEPTH = 3


def note_deep_refs(documents: list[dict]) -> list[str]:
    """Requirements numbered deeper than three levels: a note, never a failure.

    ``3.1.2.4`` is usually one point of a list that ``3.1.2`` introduces. As
    its own requirement it can be mapped and filed against on its own, which
    is rarely what anybody means; as a list inside the text of 3.1.2, it reads
    the way the original did. It is advice, so it is reported and passes.
    """
    notes: list[str] = []
    for doc in documents:
        if doc.get("type") != "standard":
            continue
        for req in doc.get("requirements") or []:
            if not isinstance(req, dict):
                continue
            ref = str(req.get("ref", ""))
            if ref.count(".") + 1 > _MAX_REF_DEPTH:
                notes.append(f"  {doc['path']}: {ref} is {ref.count('.') + 1} levels deep — "
                             "deeper clauses read better as a list in the text of their parent")
    return notes


def note_whole_clause_mappings(documents: list[dict],
                                sections: dict[str, dict[str, list[str]]] | None = None) -> list[str]:
    """Mappings to a clause that has sections: a note, never a failure.

    A framework with sections is counted by them, so a requirement mapped to
    "10" as a whole reaches none of 10.1 to 10.7 and adds nothing to the
    figure. It still validates, and Compliance still lists it under 10.
    """
    sections = keel_lib.load_framework_sections() if sections is None else sections
    notes: list[str] = []
    for doc in documents:
        if doc.get("type") != "standard":
            continue
        for req in requirements_of(doc):
            for fw_id, clauses in (req.get("frameworks") or {}).items():
                below = sections.get(fw_id) or {}
                for clause in clauses if isinstance(clauses, list) else []:
                    parts = below.get(str(clause))
                    if parts:
                        notes.append(
                            f"  {doc['path']}: {req.get('ref')} maps to {fw_id} {clause}, which is "
                            f"counted by its sections ({parts[0]} to {parts[-1]}) — map the ones "
                            "it answers, or it counts towards none")
    return notes


def note_unapproved_versions(documents: list[dict]) -> list[str]:
    """An active document whose text in force was never approved: a note, never a failure.

    ``approved_by`` is optional on a history entry, because not every revision
    needs one, so an unapproved version is valid. But when the newest entry
    that changed the text has no approver, the document reads "active" beside
    a version nobody signed. The entry written on the day of a migration (its
    date is a ``migrated_from`` date) records the move, not an approval of the
    text, so it is passed over.
    """
    notes: list[str] = []
    for doc in documents:
        if doc.get("status") != "active" or not isinstance(doc.get("history"), list):
            continue
        migrated = {str(o.get("date")) for o in doc.get("migrated_from") or []
                    if isinstance(o, dict) and o.get("date")}
        entries = [e for e in doc["history"] if isinstance(e, dict)
                   and str(e.get("date")) not in migrated]
        if not entries or entries[0].get("approved_by"):
            continue
        approved = next((e for e in entries if e.get("approved_by")), None)
        last = f"version '{approved.get('version')}'" if approved else "none"
        notes.append(f"  {doc['path']}: version '{entries[0].get('version')}' is in force "
                     f"but was never approved (last approved: {last})")
    return notes


def check_requirements(documents: list[dict]) -> list[str]:
    """A gap or exception must point at a requirement that exists.

    This is the hard edge of the triangle: a shortfall with no written
    requirement behind it cannot be filed, because either the standard is
    missing or the thing was a risk, not a gap.
    """
    index = requirement_index(documents)
    errors: list[str] = []
    for doc in documents:
        if doc.get("type") not in ("gap", "exception"):
            continue
        ref = doc.get("requirement")
        if not isinstance(ref, str):
            continue
        match = REQUIREMENT_RE.match(ref)
        if not match:
            errors.append(f"  {doc['path']}: requirement: '{ref}' is not <standard-id>#<ref>")
            continue
        if ref not in index:
            std_id = match.group(1)
            known = [k.split("#", 1)[1] for k in sorted(
                (k for k in index if k.startswith(std_id + "#")), key=requirement_order)]
            detail = f"{std_id} has {', '.join(known)}" if known else f"{std_id} has no requirements, or does not exist"
            errors.append(f"  {doc['path']}: requirement: '{ref}' resolves to nothing — {detail}")
    return errors


def check_publishing(documents: list[dict], publish: dict) -> list[str]:
    """Every publish target must be a destination the contract declares."""
    declared = set(publish["destinations"])
    errors: list[str] = []
    for doc_type in publish["defaults"]:
        if doc_type not in BY_NAME:
            errors.append(f"  publish.yml: defaults: '{doc_type}' is not a document type")
    for doc_type, targets in publish["defaults"].items():
        for target in targets or []:
            if target not in declared:
                errors.append(
                    f"  publish.yml: defaults.{doc_type}: '{target}' is not a declared destination"
                )
    for doc in documents:
        value = doc.get("publish")
        if not isinstance(value, list):
            continue  # "none" / "all" / absent need no destination to exist
        for target in value:
            if target not in declared:
                errors.append(
                    f"  {doc['path']}: publish: '{target}' is not a destination "
                    "declared in program/publish.yml"
                )
    return errors


_DATE_ORDER = (
    ("last_reviewed", "next_review"),
    ("found", "remediated"),
    ("occurred", "resolved"),
    ("decided", "superseded_on"),
)


def check_dates(documents: list[dict]) -> list[str]:
    """A document may not close before it opened."""
    errors: list[str] = []
    for doc in documents:
        for earlier, later in _DATE_ORDER:
            a, b = doc.get(earlier), doc.get(later)
            if a and b and str(b) < str(a):
                errors.append(f"  {doc['path']}: {later} ({b}) is before {earlier} ({a})")
    return errors


# How much of a file to read before deciding whether it is text. The same
# trick file(1) uses: binary content betrays itself almost immediately.
_SNIFF_BYTES = 8192


def _looks_binary(path: Path) -> bool:
    """Decide from the content, not from the name.

    An extension is a claim, and this check exists precisely for the case
    where the claim is wrong — deliberately or by accident.
    """
    try:
        with path.open("rb") as handle:
            head = handle.read(_SNIFF_BYTES)
    except OSError:
        return False  # unreadable is a different problem, reported elsewhere
    if b"\x00" in head:
        return True
    try:
        head.decode("utf-8")
    except UnicodeDecodeError as exc:
        # A multi-byte character split by the read boundary is not binary.
        return exc.end < len(head) - 4
    return False


def check_no_binaries() -> list[str]:
    """The repository holds the record, not the evidence.

    Anything voluminous lives in external storage and is reached through an
    ``evidence:`` link, so a binary under ``program/`` is a mistake that a
    clone pays for forever.

    Two ways in, both closed here. An unexpected extension is refused on the
    name alone. A *familiar* extension is still opened and sniffed, because
    naming a PNG ``evidence.md`` is the obvious way around a check that only
    reads names — and so is giving it no extension at all, which the text
    allowlist used to wave through.
    """
    errors: list[str] = []
    program = keel_lib.PROGRAM
    if not program.is_dir():
        return errors
    for path in sorted(program.rglob("*")):
        if not path.is_file() or keel_lib.in_hidden_folder(path):
            continue
        rel = path.relative_to(keel_lib.REPO)
        if path.suffix.lower() not in _TEXT_SUFFIXES:
            errors.append(
                f"  {rel}: binaries do not belong in program/ — "
                "link it from an evidence: entry instead"
            )
        elif _looks_binary(path):
            errors.append(
                f"  {rel}: the extension says text but the content is binary — "
                "link it from an evidence: entry instead"
            )
    return errors


def check_risk_taxonomy(documents: list[dict], model: dict) -> list[str]:
    """Risks classify against the taxonomy, so their citations must resolve."""
    taxonomy = model.get("risk_taxonomy") or {}
    if not taxonomy:
        return []
    categories = taxonomy.get("categories") or {}
    causes = taxonomy.get("causes") or {}
    cause_slugs = {
        slug
        for group in causes.values() if isinstance(group, dict)
        for slug in (group.get("items") or group.get("children") or {})
    }
    errors: list[str] = []
    for doc in documents:
        if doc.get("type") != "risk":
            continue
        category = doc.get("risk_category")
        if isinstance(category, dict):
            # Every lookup below indexes a dict or a set with a value that came
            # out of the document, so each one has to be hashable first.
            levels = [category.get(key) for key in ("principle", "category1", "category2")]
            if not all(isinstance(level, str) for level in levels):
                errors.append(
                    f"  {doc['path']}: risk_category: principle, category1 and "
                    f"category2 must each be a single id"
                )
            else:
                principle = categories.get(levels[0])
                level1 = principle.get("children", {}).get(levels[1]) if principle else None
                level2 = level1.get("children", {}) if isinstance(level1, dict) else {}
                if principle is None or level1 is None or levels[2] not in level2:
                    errors.append(
                        f"  {doc['path']}: risk_category does not resolve to a path in "
                        "program/model/risk-taxonomy.yml"
                    )
        for slug in doc.get("root_causes") or []:
            if not isinstance(slug, str):
                errors.append(
                    f"  {doc['path']}: root_causes: expected a list of slugs, found "
                    f"{type(slug).__name__} ({slug!r})"
                )
            elif slug not in cause_slugs:
                errors.append(
                    f"  {doc['path']}: root_causes: '{slug}' is not in the taxonomy's causes"
                )
    return errors


def main() -> int:
    """Run every referential check and report. Returns 0 when clean, 1 otherwise."""
    reset_warnings()
    documents = scan_documents()
    model = load_model()
    publish = load_publish()

    groups = (
        ("Facet references", check_facets(documents, model)),
        ("Vocabulary coherence", check_vocabulary_coherence(model)),
        ("Requirement scopes", check_scopes(documents, model)),
        ("Evidence catalog", check_evidence_catalog(documents, model)),
        ("Document relations", check_relations(documents)),
        ("Role references", check_roles(documents)),
        ("Requirement references", check_requirements(documents)),
        ("Policy objectives", check_objectives(documents)),
        ("Publishing contract", check_publishing(documents, publish)),
        ("Date ordering", check_dates(documents)),
        ("Revision history", check_history(documents)),
        ("Risk taxonomy references", check_risk_taxonomy(documents, model)),
        ("Binaries in program/", check_no_binaries()),
    )

    print(f"Checking {len(documents)} documents...")
    total = sum(len(errs) for _, errs in groups)
    warnings = get_warnings()

    notes = note_deep_refs(documents)
    if notes:
        print(f"\nNotes — {len(notes)} requirement(s) numbered deeper than "
              f"{_MAX_REF_DEPTH} levels. These do not fail:")
        for line in notes:
            print(line)

    whole = note_whole_clause_mappings(documents)
    if whole:
        print(f"\nNotes — {len(whole)} mapping(s) to a whole clause that is counted by its "
              "sections. These do not fail:")
        for line in whole:
            print(line)

    unapproved = note_unapproved_versions(documents)
    if unapproved:
        print(f"\nNotes — {len(unapproved)} active document(s) whose text in force was never "
              "approved. These do not fail:")
        for line in unapproved:
            print(line)

    if total or warnings:
        print(f"\n{'=' * 60}")
        if total:
            print(f"FAILED — {total} broken reference(s)\n")
            for label, errs in groups:
                if errs:
                    print(f"{label}:")
                    for line in errs:
                        print(line)
                    print()
        if warnings:
            print(f"FAILED — {warnings} warning(s) emitted (see stderr); "
                  "data was silently skipped so validation may be incomplete.")
        return 1

    print("\nPASSED — all references resolve")
    return 0
