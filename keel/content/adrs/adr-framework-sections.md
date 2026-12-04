---
id: adr-framework-sections
type: adr   # the framework's own convention, not a program document type
title: "A framework with sections is counted by its sections"
description: >
  A framework clause may list its sections one level down; a requirement may map to one,
  the clause is mapped when it or any section is, and the figure counts the sections.
status: active
owner: role-maintainer
decided: 2026-12-02
related: [adr-no-capability-assessment]
---

# A framework with sections is counted by its sections

## Context

The shipped `pci_dss_4_0_1` listed the twelve requirements only. Procedures cite sections (10.2, 10.5) and assessors ask for evidence per section, so one logging standard mapped to "10" covered all of requirement 10 and the figure said little.

A first version of this decision kept the twelve as the denominator, so that no published figure would move, and showed the sections only as information under each clause. Migrating a program showed that figure was useless: a single document that touches one section of every requirement makes the twelve read as complete, while most of the 63 sections are answered by nothing. Sections had not been released yet, so they are counted from the first release that carries them.

This is the one time an edition's figure moves: the edition lists the same twelve requirements, and what changes is how it is counted, not what it contains.

## Decision

- A clause in a framework file may carry `clauses:`, its **sections**, one level deep. A section's ref starts with its clause's ref and a dot, and none repeats; `kilagen check` fails otherwise.
- A requirement maps to a section (`pci_dss_4_0_1: ["10.4"]`) or to the clause as before (`["10"]`). Both validate.
- A clause is mapped when a requirement maps to it or to any of its sections; its `requirements`, gaps and exceptions are those of all of them, and `sections` in `registry.json` says which section each mapping reached.
- The figure counts a clause with sections by its sections, and a clause without them once. PCI DSS v4.0.1 is out of 63. A section counts when a requirement maps to that section; a mapping to the whole clause ("10") counts towards none of them. It still validates and still lists the requirement under the clause, and `kilagen check refs` notes it, without failing, so it can be narrowed to the sections it answers.
- The dashboard shows, on each clause in Compliance and in the audit pack, which sections are reached and by what, and which are not.
- `pci_dss_4_0_1` ships its 63 sections. Their names are short labels in our own words, not the published titles (reference-not-copy): the number is the identifier.
- Appendix A1 ships as its own id, `pci_dss_4_0_1_a1`, with A1.1 and A1.2. It applies only to multi-tenant service providers, and coverage has no "not applicable": as a thirteenth clause of the main file it would move every figure and leave every other program with a clause it can never map. A program it applies to declares both ids in `config.yml`.

## Rejected

- **The twelve as the figure** (the first version of this decision): says nothing after the first few documents.
- **A mapping to "10" counts all seven sections**: one broad mapping would claim the whole requirement, the inflation that made the twelve useless.
- **Both figures side by side**: two numbers for one question, and the twelve would still be the one read first.
- **A1 in the main file**, counted always or only once something maps to it: the first breaks the figure for everyone; the second makes the denominator depend on the content, the one thing a denominator must not do.
- **Deeper levels** (8.3.1): a third level is what an override is for; the shipped file pins the level procedures and assessors use.

## Consequences

- A mapping says which part of a clause a requirement answers, and both the clause's row and the figure show the parts nobody answers.
- The PCI DSS v4.0.1 figure moves from out of 12 to out of 63 for a program that computed it with an earlier release. Sections had not shipped before, so no figure counted by them moves.
