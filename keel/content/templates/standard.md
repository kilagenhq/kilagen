---
id: std-replace-me
type: standard
title: "REPLACE ME"
description: >
  REPLACE ME — one or two sentences an agent can use to decide relevance. This
  is the field retrieval leans on hardest.
status: draft
owner: role-replace-me
version: "1.0"
approved_by: [role-replace-me]
# history:                   # the revision table, newest first; the top entry is this version
#   - version: "1.0"
#     date: 2026-01-01
#     change: First issue.
#     approved_by: [role-replace-me]
last_reviewed: 2026-01-01
next_review: 2027-01-01
requirements:                # the requirements themselves — text and mappings live here
  - ref: "1"                 # a heading: a title and no text, over the requirements numbered under it
                             # (with a text too, it is a requirement whose clause has a title)
    title: REPLACE ME
    # scope: replace-me      # optional, an id from program/model/scopes.yml; covers everything under 1
    # implements: pol-replace-me#1   # optional: the policy objective the requirements under 1 implement
  - ref: "1.1"
    text: |                  # a literal block, so a list inside stays a list
      REPLACE ME — one enforceable sentence. This is what a gap or an exception
      is filed against, as <this-id>#1.1.
    how_demonstrated: REPLACE ME — the method, in one sentence.
    evidence: []             # the proof itself: ids from program/model/evidence.yml, never a committed file
    frameworks:              # optional; omit for an internal requirement
      replace_me: ["REPLACE-ME"]
# implements: pol-replace-me#1   # optional: the policy objective(s) this whole standard implements
domains: []                  # ids from program/model/domains.yml — a document may declare several
capabilities: []             # ids from program/model/capabilities.yml
systems: []                  # ids from program/model/systems.yml
related: []                  # flat list of ids; the prefix says what each one is
# publish: [confluence]      # overrides the per-type default in program/publish.yml
# source_of_truth: https://example.com/replace-me   # the original lives there; this is the record
# migrated_from: [{url: https://example.com/replace-me, date: 2026-01-01}]   # migrated from there; this copy now rules
---

# REPLACE ME — Standard Title

## Scope

Which systems, environments and teams the requirements below bind.

## Rationale

The requirements live in the frontmatter, not here — that is what makes them
addressable — and the dashboard draws them after this body, numbered, under
their headings. Do not copy them here or write an index of them. Use this
section for context a requirement cannot carry: why the line is drawn where it
is, what is deliberately out of scope.

## Evidence

Where the proof lives for an audit. Declare it once in
`program/model/evidence.yml` and point at it with `evidence:` rather than
committing it.
