---
id: adr-one-document
type: adr   # the framework's own convention, not a program document type
title: "A standard reads as one document, in a fixed order"
description: >
  Content draws the history, the body and the requirements as text, always in that order;
  the Requirements tab stays the working view, and a requirement's number leads there.
status: active
owner: role-maintainer
decided: 2026-12-02
related: [adr-revision-history, adr-one-way-publishing]
---

# A standard reads as one document, in a fixed order

## Context

A standard's prose is its markdown body and its requirements are its frontmatter. The dashboard showed them in two tabs, Content and Requirements, so neither was the whole document. Migrated standards made up for it by hand: an index of the requirements in the body and a link to the tab (`#doc/<path>?tab=requirements`), which means nothing outside the dashboard and fails markdownlint. A printed copy had either the prose or the cards, never the document an auditor asks for.

## Decision

Content draws the whole standard, always in the same order, with no option to place a part elsewhere:

1. History, closed ([adr-revision-history](adr-revision-history.md)).
2. The body.
3. A `Requirements` section: each heading as a `###`, each requirement as its number and its text (markdown), and nothing else.

The order is fixed because placement logic is a second way to write the same document, and every copy of it would differ. A body that wants to talk about the requirements says so in prose; it does not index them.

The Requirements tab stays as it is: the working view, with evidence, mappings and what is filed against each requirement. In Content a requirement's number is a link to its record there. The link is a clickable element, not an in-page anchor, and the record it opens is in the query string (`?tab=requirements&req=2.4.1`), so it can be pasted into a ticket like any other view.

A `###` folds inside its `##`. Nested sections start open; the top-level ones keep the existing rule, where only the first opens.

## What it deliberately does not do

- It does not turn the requirements into body text in the file. They stay frontmatter, addressable and checked; the dashboard writes them out.
- It does not draw evidence, mappings or gaps in Content. That is the working view, and a printed standard is the norm, not its state.
- It ships no Confluence publisher ([adr-one-way-publishing](adr-one-way-publishing.md)). The printed page follows the order; a sync tool that publishes a standard should follow it too, reading the requirements from the registry.

## Consequences

- A standard's body no longer needs, and should not have, a copy or an index of its requirements; the shipped template's `## Requirements` section is now `## Rationale`.
- A body that already lists its requirements in prose shows them twice until that prose is removed.
