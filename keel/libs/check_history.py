#!/usr/bin/env python3
"""The revision table only grows: the pull-request half of the ``history`` rule.

A document's ``history`` is its revision and approval table, newest entry on
top. On the file alone, ``kilagen check refs`` can say whether the table
agrees with the document. What it cannot say is whether the table was
*kept*: that a new version added an entry rather than rewriting the last one,
and that an approval recorded last year still reads the way it was recorded.
That needs the document as it was before the change, which is the base branch
of a pull request.

So this check compares every document with its copy on the base:

  1. Entries that existed where the branch left the base are still there, unchanged, at the
     bottom of the table. History is appended to, never edited.
  2. When ``version`` or ``last_reviewed`` changed, at least one entry was
     added on top.

It applies only to documents that carry a ``history`` on either side; the
field is optional, and a document that never adopted it is not held to it. A
document that is new on the branch has nothing to compare with.

The base comes from ``--base`` or, inside a GitHub pull request, from
``GITHUB_BASE_REF``. With neither, the check is skipped and says so: run
locally, there is usually no base to speak of.

Exit codes:
  0 — every table grew the way it should, or no base was known.
  1 — a table was edited, or a change of version came with no new entry.
"""

from __future__ import annotations

import os
import subprocess

import yaml

from . import keel_lib
from .keel_lib import StringLoader

# What counts as a new revision: the version moved, or the document was
# reviewed again. Either one is something an auditor reads the table for.
_REVISION_FIELDS = ("version", "last_reviewed")


def resolve_base(base: str | None) -> str | None:
    """The ref to compare with: the one given, or the pull request's base."""
    if base:
        return base
    branch = os.environ.get("GITHUB_BASE_REF", "").strip()
    return f"origin/{branch}" if branch else None


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=keel_lib.REPO, capture_output=True, text=True)


def _frontmatter_of(text: str) -> dict | None:
    if not text.startswith("---"):
        return None
    end = keel_lib.frontmatter_end(text)
    if end is None:
        return None
    try:
        data = yaml.load(text[3:end], Loader=StringLoader)
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else None


def base_frontmatter(base: str, rel: str) -> dict | None:
    """The document's frontmatter on the base, or None when it did not exist."""
    shown = _git("show", f"{base}:./{rel}")  # ./ : relative to the program, not the git root
    if shown.returncode != 0:
        return None
    return _frontmatter_of(shown.stdout.lstrip("﻿"))


def _entries(fm: dict) -> list:
    history = fm.get("history")
    return history if isinstance(history, list) else []


def compare(rel: str, base: str, before: dict, after: dict) -> list[str]:
    """What is wrong with how one document's table changed since the base."""
    old, new = _entries(before), _entries(after)
    if not old and not new:
        return []
    errors: list[str] = []
    if old and (len(new) < len(old) or new[len(new) - len(old):] != old):
        errors.append(
            f"  {rel}: history: an entry that is on {base} was edited or removed. "
            "Entries are never rewritten; add a new one on top instead"
        )
    moved = [field for field in _REVISION_FIELDS
             if str(before.get(field) or "") != str(after.get(field) or "")]
    if moved and len(new) <= len(old):
        what = " and ".join(f"{field} ({before.get(field) or 'none'} → {after.get(field) or 'none'})"
                            for field in moved)
        errors.append(
            f"  {rel}: history: {what} changed but no entry was added on top of the table"
        )
    return errors


def fork_point(ref: str) -> str:
    """Where this branch left ``ref``: what the branch is compared with.

    Comparing with the tip of the base would blame the branch for entries the
    base gained after it forked. Inside a pull request on GitHub, HEAD is the
    merge commit and the fork point is the tip itself.
    """
    found = _git("merge-base", ref, "HEAD")
    return found.stdout.strip() if found.returncode == 0 and found.stdout.strip() else ref


def collect(base: str, label: str | None = None) -> list[str]:
    """Every document's table compared with its copy on ``base``."""
    label = label or base
    errors: list[str] = []
    for path in keel_lib.document_files():
        after = keel_lib.extract_frontmatter(path)
        if not after:
            continue  # check frontmatter reports a file it cannot read
        rel = path.relative_to(keel_lib.REPO).as_posix()
        before = base_frontmatter(base, rel)
        if before is None:
            continue  # new on this branch: nothing to compare with
        errors.extend(compare(rel, label, before, after))
    return errors


def main(base: str | None = None) -> int:
    """Run the check. Returns 1 when a table was not kept, 0 otherwise."""
    print("Revision history against the base branch")
    ref = resolve_base(base)
    if not ref:
        print("  SKIPPED — no base branch known. Pass --base <ref>; in a pull request "
              "on GitHub it is read from GITHUB_BASE_REF.")
        return 0
    if _git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode != 0:
        print(f"  FAILED — the base '{ref}' does not resolve to a commit here. "
              "Fetch it first (actions/checkout needs fetch-depth: 0).")
        return 1
    errors = collect(fork_point(ref), ref)
    if errors:
        print(f"  FAILED — {len(errors)} revision table(s) not kept, compared with {ref}:\n")
        for line in errors:
            print(line)
        return 1
    print(f"  PASSED — every revision table grew from {ref} the way it should")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
