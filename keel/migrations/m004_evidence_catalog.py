"""Schema 3 -> 4: evidence is declared once, and a requirement points at it.

Until now each requirement carried its evidence inline: a name, a link, a date,
a renewal period. One artefact that proved three requirements was typed three
times, and the three copies could disagree. There was also nothing to name: the
place the artefacts are kept could not be organised by evidence, because an
evidence had no identity outside the requirement it sat under.

1. **Every inline entry becomes an entry of `model/evidence.yml`**, with an id,
   and the requirement keeps only that id: `evidence: [access-review]`.

2. **`collected:` moves to `model/evidence-state.yml`**, keyed by the same id.
   What an evidence *is* almost never changes; the day it was last produced
   changes every period. Kept apart, refreshing one never rewrites the other.

3. **Two entries that are identical become one.** That is the duplication this
   release removes. Two entries that would get the same id and differ in
   anything are a judgement — which one is right? — so the migration refuses
   and names them.

The id is the entry's name, lowercased, with everything that is not a letter
or a digit turned into a hyphen. That is mechanical on purpose: an inline name
usually carries its period ("Access review Q3 2026"), an id must not, and which
part of a free-text name is the period is not something a migration can know.
So a dated id is written as it comes out and reported, and `check` fails on it
until a person renames it — a value that fails loudly rather than a guess that
passes.

Nothing is written until everything has been read: a refusal leaves the tree
exactly as it found it.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import yaml

from ..libs.keel_lib import StringLoader, periods_in_id, write_text_atomic
from . import MigrationError

FROM_VERSION = 3
TO_VERSION = 4

_FRONTMATTER = re.compile(r"\A---\r?\n(.*?\n)---\r?\n", re.S)
_EVIDENCE_KEY = re.compile(r"^([ \t]+)evidence:[ \t]*\r?$")

# What an inline entry could carry, and where each part now lives.
_DECLARED = ("name", "freshness", "collector", "url")
_KNOWN = (*_DECLARED, "collected")

CATALOG = Path("model") / "evidence.yml"
STATE = Path("model") / "evidence-state.yml"

_CATALOG_HEADER = (
    "# The evidence catalog: each piece of evidence, declared once.\n"
    "# A requirement points at an entry by its id.\n"
)
_STATE_HEADER = (
    "# The day each entry of the evidence catalog was last collected.\n"
    "# 'kilagen update evidence' rewrites this file: a comment added here is not kept.\n"
)

# A scalar YAML reads back as the same string without quotes: it starts with a
# letter, and holds neither of the two sequences that end a plain scalar.
_PLAIN = re.compile(r"^[A-Za-z](?:(?!: | #)[^\n\r\t])*[^\s:]$")
_RESERVED = {"true", "false", "yes", "no", "on", "off", "null", "y", "n"}


def slug(name: str) -> str:
    """An id from a name: lowercase, and hyphens for everything else."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")


def _scalar(value: str) -> str:
    if _PLAIN.match(value) and value.lower() not in _RESERVED:
        return value
    return json.dumps(value, ensure_ascii=False)


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def _inline_blocks(lines: list[str]) -> list[tuple[int, int, int]]:
    """Every `evidence:` key that opens a block, as (start, end, entries).

    Only a key that is indented and has nothing after the colon: a
    requirement's own, written as a block. `evidence: [a, b]` is already the
    new shape and is not matched, which is what makes a second run a no-op.
    """
    blocks = []
    i = 0
    while i < len(lines):
        match = _EVIDENCE_KEY.match(lines[i])
        if not match:
            i += 1
            continue
        key_indent = len(match.group(1))
        end = i + 1
        item_indent = None
        entries = 0
        while end < len(lines):
            line = lines[end]
            if not line.strip():
                break
            current = _indent(line)
            is_item = line.lstrip(" \t").startswith("- ")
            # YAML lets a list sit at its key's own indent, so an item there
            # still belongs to this key; anything else at that depth, or
            # shallower, is the next key.
            if current < key_indent or (current == key_indent and not is_item):
                break
            if is_item and (item_indent is None or current == item_indent):
                item_indent = current
                entries += 1
            end += 1
        blocks.append((i, end, entries))
        i = end
    return blocks


def _read(program: Path) -> tuple[list[dict], dict[str, dict], dict[str, str]]:
    """Plan the whole migration, or refuse.

    Returns the documents to rewrite, the catalog entries by id and the
    collected date by id.
    """
    rewrites: list[dict] = []
    entries: dict[str, dict] = {}
    origin: dict[str, str] = {}
    problems: list[str] = []

    for path in sorted(program.rglob("*.md")):
        text = path.read_text(encoding="utf-8-sig")
        match = _FRONTMATTER.match(text)
        if not match:
            continue
        try:
            frontmatter = yaml.load(match.group(1), Loader=StringLoader)
        except yaml.YAMLError:
            continue  # check reports a document it cannot parse
        if not isinstance(frontmatter, dict) or frontmatter.get("type") != "standard":
            continue
        where = str(path.relative_to(program))

        inline = []
        for req in frontmatter.get("requirements") or []:
            if not isinstance(req, dict):
                continue
            evidence = req.get("evidence")
            if isinstance(evidence, list) and any(isinstance(e, dict) for e in evidence):
                inline.append((str(req.get("ref", "?")), evidence))

        lines = text[match.start(1):match.end(1)].split("\n")
        blocks = _inline_blocks(lines)
        if not inline and not blocks:
            continue
        if len(blocks) != len(inline) or any(
                count != len(evidence) for (_, _, count), (_, evidence) in zip(blocks, inline)):
            problems.append(
                f"{where}: the evidence: blocks in the text do not line up with the "
                f"evidence the frontmatter parses to ({len(blocks)} block(s) against "
                f"{len(inline)} requirement(s) with entries). Refusing to rewrite a "
                f"block this migration cannot read in full")
            continue

        replacements = []
        for (start, end, _), (ref, evidence) in zip(blocks, inline):
            ids = []
            for item in evidence:
                spot = f"{where}: {ref}"
                if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                    problems.append(f"{spot}: an evidence entry has no name to make an id from")
                    continue
                unknown = sorted(set(item) - set(_KNOWN))
                if unknown:
                    problems.append(f"{spot}: '{item['name']}' carries {', '.join(unknown)}, "
                                    f"which the catalog has no place for")
                    continue
                entry_id = slug(item["name"])
                if not entry_id:
                    problems.append(f"{spot}: '{item['name']}' has no letter or digit to "
                                    f"make an id from")
                    continue
                entry = {key: item[key] for key in _KNOWN if item.get(key) is not None}
                if entry_id in entries and entries[entry_id] != entry:
                    problems.append(
                        f"{spot}: '{item['name']}' would get the id '{entry_id}', which "
                        f"{origin[entry_id]} already uses for an entry that differs. "
                        f"Make the two identical, or give one another name")
                    continue
                entries.setdefault(entry_id, entry)
                origin.setdefault(entry_id, spot)
                if entry_id not in ids:
                    ids.append(entry_id)
            replacements.append((start, end, ref, ids))
        rewrites.append({"path": path, "where": where, "text": text,
                         "span": (match.start(1), match.end(1)),
                         "lines": lines, "replacements": replacements})

    if problems:
        raise MigrationError(
            "The evidence cannot be moved to the catalog as it is:\n  "
            + "\n  ".join(problems)
            + "\nNothing was written.")

    declared = {entry_id: {"id": entry_id, **{k: v for k, v in entry.items() if k in _DECLARED}}
                for entry_id, entry in entries.items()}
    collected = {entry_id: str(entry["collected"])
                 for entry_id, entry in entries.items() if "collected" in entry}
    return rewrites, declared, collected


def _existing(path: Path, kind: type) -> object:
    """What a file this migration is about to write already holds."""
    if not path.is_file():
        return kind()
    try:
        data = yaml.load(path.read_text(encoding="utf-8-sig"), Loader=StringLoader)
    except yaml.YAMLError as err:
        raise MigrationError(f"{path.name} exists and cannot be parsed: {err}") from err
    found = data.get("evidence") if isinstance(data, dict) else None
    if found is None:
        return kind()
    if not isinstance(found, kind):
        raise MigrationError(f"{path.name} exists and its 'evidence' is not a {kind.__name__}")
    return found


def _catalog_text(entries: list[dict]) -> str:
    out = [_CATALOG_HEADER, "evidence:\n"]
    for entry in entries:
        out.append(f"  - id: {entry['id']}\n")
        for key, value in entry.items():
            if key != "id":
                out.append(f"    {key}: {_scalar(str(value))}\n")
    return "".join(out)


def _state_text(state: dict[str, dict]) -> str:
    out = [_STATE_HEADER, "evidence:\n"]
    for entry_id, value in state.items():
        out.append(f"  {entry_id}:\n")
        for key, item in value.items():
            out.append(f"    {key}: '{item}'\n")
    return "".join(out)


def apply(program: Path, dry_run: bool) -> list[str]:
    rewrites, declared, collected = _read(program)
    if not rewrites:
        return []
    changed: list[str] = []

    # The catalog. A run interrupted after this file was written finds it
    # again here, so an entry already present and identical is simply kept.
    catalog = [e for e in _existing(program / CATALOG, list) if isinstance(e, dict)]
    known = {e.get("id"): e for e in catalog}
    for entry_id, entry in declared.items():
        if entry_id in known:
            if known[entry_id] != entry:
                raise MigrationError(
                    f"{CATALOG} already declares '{entry_id}' and it differs from the "
                    f"inline entry of the same name. Nothing was written.")
            continue
        catalog.append(entry)
        changed.append(f"{CATALOG}: + {entry_id}  ({entry['name']})")
        periods = periods_in_id(entry_id)
        if periods:
            changed.append(
                f"{CATALOG}: NEEDS YOU — '{entry_id}' carries a period "
                f"({', '.join(periods)}). An id names the thing and the period is a "
                f"folder under it: rename it here, in {STATE.name} and on the "
                f"requirements that use it. check will fail until you do.")

    state = {key: value for key, value in _existing(program / STATE, dict).items()
             if isinstance(value, dict)}
    for entry_id, day in collected.items():
        if entry_id in state:
            continue
        state[entry_id] = {"collected": day}
        changed.append(f"{STATE}: + {entry_id}  (collected {day})")

    catalog_text = _catalog_text(catalog)
    state_text = _state_text(state)
    # Both files are written as text, by hand, so read them back: a name this
    # could not quote correctly is found here rather than by the next check.
    if yaml.load(catalog_text, Loader=StringLoader) != {"evidence": catalog}:
        raise MigrationError(f"{CATALOG}: what would be written does not read back as "
                             f"what was meant. Nothing was written.")
    if state and yaml.load(state_text, Loader=StringLoader) != {"evidence": state}:
        raise MigrationError(f"{STATE}: what would be written does not read back as "
                             f"what was meant. Nothing was written.")

    documents = []
    for doc in rewrites:
        lines = list(doc["lines"])
        # Bottom up, so an earlier block's line numbers survive a later rewrite.
        for start, end, ref, ids in sorted(doc["replacements"], reverse=True):
            key = lines[start]
            eol = "\r" if key.endswith("\r") else ""
            indent = key[:_indent(key)]
            lines[start:end] = [f"{indent}evidence: [{', '.join(ids)}]{eol}"]
            changed.append(f"{doc['where']}: {ref}: evidence -> [{', '.join(ids)}]")
        a, b = doc["span"]
        documents.append((doc["path"], doc["text"][:a] + "\n".join(lines) + doc["text"][b:]))

    if not dry_run:
        (program / CATALOG).parent.mkdir(parents=True, exist_ok=True)
        write_text_atomic(program / CATALOG, catalog_text)
        if state:
            write_text_atomic(program / STATE, state_text)
        for path, text in documents:
            write_text_atomic(path, text)
    return changed
