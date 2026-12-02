#!/usr/bin/env python3
"""Run the collector each evidence names and record the day it was collected.

A collector goes and gets the artefact that proves a requirement — the access
review export, the pentest report, the configuration snapshot — puts it wherever
the organisation keeps such things, and comes back with two facts: where it
lives, and the day it was produced.

**The day is the only thing written into the repository**, and into one file:
``model/evidence-state.yml``. The catalog, where the evidence is declared, is
never rewritten: where an evidence is kept almost never changes, so a link the
collector found that differs from the catalog's is reported for a person to
settle. Not the CSV, not the PDF, not a copy of anything. A committed blob is recoverable by hash
long after it is deleted, the clone grows without bound, and evidence is exactly
the category most likely to hold personal data — which is why `check` refuses
binaries under `program/` and why this refuses to write one.

Resolution is the same two-layer rule the frameworks use: the instance's
``collectors/<name>.py`` wins, and ``keel/collectors/<name>.py`` is the
fallback, so a program can override a shipped collector without forking it.

Invoked by the CLI; not runnable on its own:
    kilagen update evidence [--apply]
"""

from __future__ import annotations

import importlib.util
import re
from datetime import date
from pathlib import Path
from types import ModuleType

from . import keel_lib
from .keel_lib import KEEL

# PROGRAM is read through the module rather than imported by name: a from-import
# freezes the value at import time, which is the one thing that makes a lib
# non-re-entrant. KEEL is the package's own directory and never moves, so it may
# be bound directly.

KEEL_COLLECTORS = KEEL / "collectors"
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# The same shape the frontmatter schema requires. Repeated here because this is
# where the name becomes a path and the file behind it is executed, and the
# schema is not a gate on that path: `update evidence` does not run validation.
COLLECTOR_NAME = re.compile(r"^[a-z][a-z0-9-]*$")


class CollectorError(Exception):
    """A collector that could not be found, loaded, or believed."""


def collector_path(name: str, root: Path | None = None) -> Path:
    """Where a collector lives: the instance's first, then the shipped one."""
    if not isinstance(name, str) or not COLLECTOR_NAME.match(name):
        raise CollectorError(
            f"{name!r} is not a collector name — lowercase letters, digits and "
            f"hyphens, starting with a letter. A name is turned into a path and "
            f"the file behind it is executed, so it is never taken on trust.")
    root = root or keel_lib.PROGRAM.parent
    local = root / "collectors" / f"{name}.py"
    if local.is_file():
        return _contained(local, root / "collectors")
    shipped = KEEL_COLLECTORS / f"{name}.py"
    if shipped.is_file():
        return _contained(shipped, KEEL_COLLECTORS)
    raise CollectorError(
        f"no collector named {name} — expected collectors/{name}.py in this "
        f"repository, or one shipped with the framework")


def _contained(path: Path, folder: Path) -> Path:
    """The path, once it is proved to sit directly inside folder.

    Belt to the name check's braces: a symlink inside collectors/ can point
    anywhere, and what is at the end of it gets executed.
    """
    resolved = path.resolve()
    if resolved.parent != folder.resolve():
        raise CollectorError(
            f"{path} resolves to {resolved}, outside {folder} — refusing to run it")
    return path


def load(name: str, root: Path | None = None, cache: dict | None = None) -> ModuleType:
    """Import a collector module by name, without putting it on sys.path.

    ``cache`` holds one module per name for the run: a collector named by
    several entries would otherwise be executed once per entry, repeating
    whatever its import does — authenticating, opening a session, reading a
    credential.
    """
    if cache is not None and name in cache:
        return cache[name]
    path = collector_path(name, root)
    spec = importlib.util.spec_from_file_location(f"kilagen_collector_{name.replace('-', '_')}", path)
    if spec is None or spec.loader is None:
        raise CollectorError(f"{path} is not importable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "collect"):
        raise CollectorError(f"{path} defines no collect(config) function")
    if cache is not None:
        cache[name] = module
    return module


def _validate(result: object, name: str) -> dict:
    """A collector returns a pointer and a date, or it returns nothing useful."""
    if not isinstance(result, dict):
        raise CollectorError(f"{name} returned {type(result).__name__}, expected a dict")
    url = result.get("url")
    collected = str(result.get("collected", ""))
    if not isinstance(url, str) or not url.startswith(("http://", "https://")):
        raise CollectorError(f"{name} returned no http(s) url")
    if not ISO_DATE.match(collected):
        raise CollectorError(f"{name} returned collected={collected!r}, expected YYYY-MM-DD")
    if collected > date.today().isoformat():
        raise CollectorError(f"{name} returned a date in the future ({collected})")
    return {"url": url, "collected": collected}


STATE_FILE = "evidence-state.yml"
STATE_HEADER = (
    "# The day each entry of the evidence catalog was last collected.\n"
    "# 'kilagen update evidence' rewrites this file: a comment added here is not kept.\n"
)

REPORTS = (
    ("collected", "Collected", "a newer date was found."),
    ("unchanged", "Unchanged", "the collector found what is already recorded."),
    ("link", "Link differs",
     "the collector found another link than the catalog's. Nothing is changed: "
     "set `url:` in model/evidence.yml if the collector is right."),
    ("failed", "Failed", "the collector could not be run or believed."),
)


def state_text(state: dict[str, dict]) -> str:
    """The whole state file, as it is written.

    Regenerated rather than edited: nobody writes this file by hand in a way
    worth preserving, and a file that is always written the same way has a
    diff that is only ever the dates that moved.
    """
    out = [STATE_HEADER, "evidence:"]
    if not state:
        return "".join(out) + " {}\n"
    out.append("\n")
    for entry_id, values in state.items():
        out.append(f"  {entry_id}:\n")
        for key, value in values.items():
            out.append(f"    {key}: '{value}'\n")
    return "".join(out)


def run(catalog: list[dict], state: dict[str, dict]) -> tuple[dict[str, list[tuple]], dict[str, dict]]:
    """Run each entry's collector once and say what it found.

    Returns the rows of each report and the state as it would be written. An
    entry whose collector failed keeps the date it had.
    """
    found: dict[str, list[tuple]] = {key: [] for key, _, _ in REPORTS}
    fresh_state = {entry_id: dict(values) for entry_id, values in state.items()
                   if isinstance(values, dict)}
    loaded: dict[str, ModuleType] = {}
    for entry in catalog:
        name = entry.get("collector")
        entry_id = entry.get("id")
        if not name or not isinstance(entry_id, str):
            continue
        before = fresh_state.get(entry_id, {}).get("collected")
        # The collector is handed the entry as it is declared, plus the date it
        # was last collected: enough to decide what to fetch without a second
        # configuration file.
        config = dict(entry)
        if before:
            config["collected"] = before
        try:
            module = load(name, cache=loaded)
            fresh = _validate(module.collect(config), name)
        except CollectorError as err:
            found["failed"].append((entry_id, str(err)))
            continue
        except Exception as err:  # a collector is somebody else's code
            found["failed"].append((entry_id, f"{name} raised {type(err).__name__}: {err}"))
            continue

        if fresh["url"] != entry.get("url"):
            found["link"].append((entry_id, f"catalog: {entry.get('url') or 'none'}",
                                  f"collector: {fresh['url']}"))
        if fresh["collected"] == before:
            found["unchanged"].append((entry_id, str(before), name))
            continue
        moved = f"{before} -> {fresh['collected']}" if before else fresh["collected"]
        found["collected"].append((entry_id, moved, name))
        fresh_state.setdefault(entry_id, {})["collected"] = fresh["collected"]
    return found, fresh_state


def main(apply: bool = False) -> int:
    model = keel_lib.load_model()
    catalog = [e for e in model.get("evidence") or [] if isinstance(e, dict)]
    state = model.get("evidence_state") or {}
    with_collector = [e for e in catalog if e.get("collector")]

    print("Evidence update\n")
    print(f"Evidence:  {len(catalog)} declared ({len(with_collector)} with a collector)")
    if not with_collector:
        print("\nNothing to run: no evidence declares a collector.")
        print("Add `collector: <name>` to an entry of program/model/evidence.yml, and a "
              "collectors/<name>.py beside program/.")
        return 0

    found, fresh_state = run(catalog, state)
    for key, title, note in REPORTS:
        if found[key]:
            keel_lib.report_block(title, note, found[key])

    print()
    failures = len(found["failed"])
    if failures:
        print(f"{failures} collector{'' if failures == 1 else 's'} failed.")
    where = f"program/model/{STATE_FILE}"
    if not found["collected"]:
        print("Nothing to record.")
    elif not apply:
        print("Nothing written. Add --apply to record it.")
    else:
        try:
            keel_lib.write_text_atomic(keel_lib.MODEL / STATE_FILE, state_text(fresh_state))
        except OSError as err:
            print(f"FAILED — could not write {where}: {err}")
            return 1
        print(f"Written to {where}. Review with: git diff")
    return 1 if failures else 0
