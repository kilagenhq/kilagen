---
id: adr-revision-history
type: adr   # the framework's own convention, not a program document type
title: "A document's revisions and its origin are frontmatter, written by hand"
description: >
  history is the revision and approval table, newest first, checked on the file and against
  the base branch; migrated_from names the originals a document was brought over from.
status: active
owner: role-maintainer
decided: 2026-12-02
related: [adr-truth-boundaries, adr-one-way-publishing]
---

# A document's revisions and its origin are frontmatter, written by hand

## Context

Auditors ask for the revision and approval table inside the document: each version, its date, what changed, who approved it. A program migrating its documents into the repository kept that table by hand in the body, as a `## History` section, which nothing could check and which every published copy placed wherever the author happened to put it.

Git looks like the answer and is not. An approval is not a commit, a typo fix is not a revision, and a copy exported to a wiki or a PDF has no git at all. A table derived from the log would list the wrong things and miss the one that matters.

A migrated document also had nowhere to say where it came from. `source_of_truth` means the opposite: the original still rules and this is a record of it, which is what its banner says. After a migration the copy in the repository rules, and the banner would be wrong.

## Decision

Two optional fields on every document type.

`migrated_from` is a list of `{url, date}`: the originals and the day each was brought over. A list, because a merged document has several origins and two documents split from one original each name it. It shows under Source in the dashboard's panel, one `Migrated from` with the originals listed under it, and in the History table, with no banner. In History the originals are not rows of their own: they follow the change of the entry dated on the day of the migration ("Migrated from: Version 2.0, Version 1"), so the date is the row's and is not repeated. A migration that no entry records gets one row for its day, in date order, with no version and no approver to miss.

`history` is the revision table, newest entry first, each entry a `version`, a `date`, a `change` and, when there was one, `approved_by` (roles). It is checked in two places:

- **On the file** (`kilagen check refs`): the top entry is the document's `version`, the dates never go back down the table, and every approver is a role that exists. It also notes, without failing, an `active` document whose text in force was never approved: the newest entry has no approver, once the entry dated on the day of a `migrated_from` is passed over, because that one records the move and not an approval of the text. No new field marks the migration entry; its date already does.
- **Against the base branch** (`kilagen check history`): an entry that exists on the base is still there, unchanged, at the bottom of the table; and a change of `version` or `last_reviewed` comes with at least one new entry on top. It reads the base from `--base` or, in a GitHub pull request, from `GITHUB_BASE_REF`, and compares with the point where the branch left it (`git merge-base`), so an entry the base gained since is not blamed on the branch; with neither it is skipped and says so. The scaffold's lint workflow runs it with the full history fetched.

The rule applies only to a document that carries `history` on either side: the field is optional, and a document that never adopted it is not held to it.

The dashboard draws the table as the first section of the document, under the title and closed, with "Not approved" where an entry has no approver, so the first section of the text is the one that opens. Printing a document expands every section, so a printed or saved-as-PDF copy carries the table at the top.

## What it deliberately does not do

The document-level `approved_by` and `last_reviewed` stay as they are, written by hand, and are neither derived from `history` nor compared with it. The two can legitimately disagree: the entry that records a migration is approved by whoever ran the migration, while the document's approver is still the role that approved its content.

Kilagen ships no publisher beyond the dashboard's printed page ([adr-one-way-publishing](adr-one-way-publishing.md)); a sync tool reads `history` from the registry like any other field.

## Consequences

- The hand-written `## History` section of a migrated document becomes frontmatter, and the table can no longer be rewritten without the pull request saying so.
- A rule that needs the base branch cannot run in `kilagen check` alone. Run locally with no `--base`, it reports that it was skipped rather than passing silently.
- An old entry with a typo stays a typo. Fixing it is an edit, and the check refuses edits: the honest fix is a new entry that says so.
