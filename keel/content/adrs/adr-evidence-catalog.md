---
id: adr-evidence-catalog
type: adr   # the framework's own convention, not a program document type
title: "Evidence is declared once and referenced by id; its state is kept apart"
description: >
  The catalog declares each evidence once, with an id and its folder; requirements
  point at it by id; the day it was last collected lives in a file of its own.
status: active
owner: role-maintainer
decided: 2026-12-02
related: [adr-record-not-evidence, adr-truth-boundaries]
---

# Evidence is declared once and referenced by id; its state is kept apart

## Context

Evidence was written inline on every requirement, as a name, a link and the day it was collected. An artefact that proves three requirements was typed three times, and the three copies could disagree. Nothing could be filed, owned or asked for by evidence, because an evidence had no id: an auditor's request for "the access reviews" had no single thing to point at.

The inline link pointed at one period's file, so it went stale every quarter, and the collected date sat in the standards: every refresh rewrote documents people approve, for a fact that belongs to the storage.

## Decision

**Each evidence is declared once, in `program/model/evidence.yml`, and a requirement points at it by id.** Several requirements may share one entry. An entry is one thing with one cadence and one owner: if two teams produce it, or it is due at two rhythms, it is two entries.

```yaml
# program/model/evidence.yml
evidence:
  - id: access-review
    name: Quarterly user access review
    freshness: quarterly
    owner: role-it-manager
    expects: The full user export of each system, and the signed review.
    collector: manual
    url: https://evidence.example.com/access-review

# program/model/evidence-state.yml
evidence:
  access-review:
    collected: 2026-09-30

# a requirement
evidence: [access-review]
```

**`url` is the evidence's folder, never one file.** Each period is a folder inside it, so one link serves every period and every audit window.

**What changes every period lives apart.** `program/model/evidence-state.yml` holds the day each evidence was last collected, and it is the only file `kilagen update evidence` writes. A collector that returns another link than the catalog's is reported, and a person decides which one is right.

**An id never carries a period.** `kilagen check` fails on a year, a quarter or a half as one of its pieces (`access-review-q3-2026`, `iso-27001-2022-certificate`), with no exception for a standard's edition year.

## Consequences

- A refresh is a diff of dates in one file; the catalog's history moves only when an evidence really changes, and the standards are never rewritten by a collector.
- `kilagen check evidence` reports by evidence: one stale entry is one line, with the requirements that use it, and an entry no requirement uses is listed.
- A missing or old date errs towards "stale", never towards "fresh".
- Programs move with a schema migration. It builds each id from the inline name and cannot tell which part of a free-text name is the period, so dated ids are reported and renamed by hand: a value that fails loudly is better than a guess that passes.
- Documents that are not requirements (an incident, a vendor, a threat model) keep their own links, `source_of_truth:` and `certifications:`; evidence ids at document level are a separate decision.
