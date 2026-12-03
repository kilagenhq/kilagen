---
id: adr-requirement-scope
type: adr   # the framework's own convention, not a program document type
title: "A requirement's scope is one id, inherited by numbering"
description: >
  scope names where a requirement applies, from an optional vocabulary; a heading's scope
  covers the refs numbered under it, a contradiction is refused, and the build resolves it.
status: active
owner: role-maintainer
decided: 2026-12-02
related: [adr-folders-are-storage-not-ontology]
---

# A requirement's scope is one id, inherited by numbering

## Context

A program that writes one standard per topic holds general requirements and requirements that bind only part of the estate, typically the cardholder data environment, side by side. Without a way to say so, a PCI-only requirement in a general standard reads as if it bound the whole company, and the only alternative is splitting the topic across documents by audience.

## Decision

- `scope` is one id, on a requirement or on a heading, from `program/model/scopes.yml`. One, not a list: a requirement that applies in two places applies in a place with a name, and a list of scopes is the first step towards a second taxonomy of the estate. It is not a facet: facets classify documents, scope qualifies one requirement inside one.
- The vocabulary is optional, like `systems.yml`. `kilagen check refs` asks for it only once a scope is used, and fails on an id it does not declare.
- A heading's scope covers every entry **numbered** under it (`2.5` covers `2.5.3`), wherever it is written: the reader goes by the number, so the check does too.
- An entry under a scoped heading may repeat the heading's scope, never declare another. The heading says everything under it applies there; an entry that says otherwise is a contradiction, and it is refused rather than resolved by a precedence rule nobody reads.
- The build resolves inheritance once and writes the result on each requirement in `registry.json` (`requirements["std-x#2.5.3"].scope`), so no reader walks the numbering again.
- The dashboard labels a scoped requirement, in the record, in Content and on a heading, as a word that prints. A framework's page in Compliance can be narrowed to what applies in a scope, as it already could by standard, and both filters combine. A requirement with no scope applies everywhere, so it applies in every scope and stays: "what applies in the cardholder data environment" is the general requirements plus the ones written for it alone. The filter is offered only once two scopes are in use; with one, it would change nothing.
- A requirement mapped to a framework does not take a scope for that reason. `frameworks` says which standard a requirement answers; `scope` says where it binds, and only when that is narrower than everywhere. Tagging every requirement mapped to PCI DSS with `cde` would say the general ones bind only there.

## What it deliberately does not do

Scope does not touch coverage. A clause reached only by CDE requirements is still mapped; whether the program has covered it everywhere it should is a human judgement, like every sufficiency question ([adr-no-capability-assessment](adr-no-capability-assessment.md)).

## Consequences

- One standard per topic is possible without a reader mistaking where a requirement binds.
- Renumbering a requirement out of a scoped heading changes its scope. That is the honest result: its number said it belonged there.
