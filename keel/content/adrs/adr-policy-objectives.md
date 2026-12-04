---
id: adr-policy-objectives
type: adr   # the framework's own convention, not a program document type
title: "A standard implements a policy's numbered objectives"
description: >
  objectives number what a policy intends; implements, on a standard or one of its headings,
  is the typed link from the norm to the intent, checked, and counted on the policy's page.
status: active
owner: role-maintainer
decided: 2026-12-02
related: [adr-lowercase-prefixed-ids, adr-one-document]
---

# A standard implements a policy's numbered objectives

## Context

A policy states what the program intends and a standard the requirements that carry it out. The only link between the two was `related`, which is flat and untyped by design ([adr-lowercase-prefixed-ids](adr-lowercase-prefixed-ids.md)): it says two documents are connected, not that one answers the other, nor which part of it. Migrated policies wrote one sentence of objective per section and linked the standard by hand.

## Decision

- A policy may carry `objectives`, a list of `{ref, text}`, addressable as `<policy-id>#<ref>` like a requirement.
- A standard implements one with `implements: <policy-id>#<ref>`, on the whole standard or on one of its entries with a **title**: a heading, or a requirement with a title (a section with a lead-in sentence of its own). One reference or a list: a standard, or a section of it, can answer several objectives. Not on a requirement without a title: an objective is answered by a body of requirements, and a link per clause would turn the policy page into a second mapping matrix. An entry with a title brings itself, when it is a requirement, and the requirements numbered under it; the whole standard brings all of them.
- `kilagen check refs` fails when an `implements` names a document that does not exist, one that is not a policy, or an objective the policy does not have, and when a policy numbers an objective twice.
- The build resolves, for every objective, what implements it and which requirements that brings, and writes it in `registry.json` under `objectives`, every objective present, with an empty list when nothing implements it.
- The policy's page draws the objectives after the body, in the fixed order of [adr-one-document](adr-one-document.md). Under each, the standards (or headings) that implement it with three counts: requirements, how many have evidence, and open gaps. An objective nothing implements says so. A standard shows what it implements in its panel, and a heading shows it beside its title.

## What it deliberately does not do

An objective nobody implements does not fail `check`. A policy is often approved before its standards are written, and a check that fails on every new policy is a check people learn to ignore. The page shows it; that is where somebody decides it matters.

The counts are not a measure of how well an objective is met: like coverage, they say what is written against it, not whether it is enough.

## Consequences

- `related` stays for what it is, a loose connection; the policy-to-standard link is typed and checked.
- Renumbering a policy's objectives breaks every `implements` that pointed at them, loudly.
