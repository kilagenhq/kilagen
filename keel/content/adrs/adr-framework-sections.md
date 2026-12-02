---
id: adr-framework-sections
type: adr   # the framework's own convention, not a program document type
title: "A clause's sections count towards it, never on their own"
description: >
  A framework clause may list its sections one level down; a requirement may map to one,
  the clause is mapped when it or any section is, and the denominator does not change.
status: active
owner: role-maintainer
decided: 2026-12-02
related: [adr-no-capability-assessment]
---

# A clause's sections count towards it, never on their own

## Context

The shipped `pci_dss_4_0_1` listed the twelve requirements only. Procedures cite sections (10.2, 10.5) and assessors ask for evidence per section, so one logging standard mapped to "10" covered all of requirement 10 and the figure said little. The obvious fix, the sixty-odd sections as clauses, changes the denominator from 12 to 63 and moves every PCI figure anyone has published, which the catalogue promises never to do: an edition's figure does not move underneath whoever published it.

## Decision

- A clause in a framework file may carry `clauses:`, its **sections**, one level deep. A section's ref starts with its clause's ref and a dot, and none repeats; `kilagen check` fails otherwise.
- A requirement maps to a section (`pci_dss_4_0_1: ["10.4"]`) or to the clause as before (`["10"]`). Both validate.
- Coverage counts the clauses, never the sections. A clause is mapped when a requirement maps to it or to any of its sections; its `requirements`, gaps and exceptions are those of all of them, and `sections` in `registry.json` says which section each mapping reached. Adding sections to an edition therefore moves no figure: what was mapped stays mapped, and nothing could map to a section before.
- The dashboard shows, on each clause in Compliance and in the audit pack, which sections are reached and by what, and which are not.
- `pci_dss_4_0_1` ships its 63 sections. Their names are short labels in our own words, not the published titles (reference-not-copy): the number is the identifier.
- Appendix A1 ships as its own id, `pci_dss_4_0_1_a1`, with A1.1 and A1.2. It applies only to multi-tenant service providers, and coverage has no "not applicable": as a thirteenth clause of the main file it would move every figure and leave every other program with a clause it can never map. A program it applies to declares both ids in `config.yml`.

## Rejected

- **Sections as clauses** (denominator 63): moves every published figure, and makes a requirement that answers all of 10 look like one-seventh of it.
- **A1 in the main file**, counted always or only once something maps to it: the first breaks the figure for everyone; the second makes the denominator depend on the content, the one thing a denominator must not do.
- **Deeper levels** (8.3.1): a third level is what an override is for; the shipped file pins the level procedures and assessors use.

## Consequences

- A mapping can say which part of a clause a requirement answers, and the clause's row shows the parts nobody answers, without any figure changing.
- The section count of a clause is information, not a second coverage figure, and is never summed.
