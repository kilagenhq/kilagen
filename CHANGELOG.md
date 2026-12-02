# Changelog

Notable changes to the `kilagen` package.

This project follows [semantic versioning](https://semver.org).

## [Unreleased]

### Added

- `program/model/evidence.yml`, the evidence catalog: each piece of evidence is declared once, with an id, a name and, when known, its freshness, owner, what it is expected to contain, its collector and the link to where it is kept. `kilagen build` writes it into `registry.json` under `model.evidence`.
- `program/model/evidence-state.yml`: the day each entry was last collected, keyed by its id, apart from the catalog so that refreshing it never rewrites a declaration.
- `kilagen check` fails when two catalog entries share an id, when an id carries a period (`2026`, `q3`, `h1`), when an owner is not an existing role, and when a requirement or the state file uses an id the catalog does not declare.
- `migrated_from:` on every document type: where a migrated document came from, a list of `{url, date}` (several for a merged document). Optional. The dashboard shows it under Source in the right panel, with no banner: unlike `source_of_truth`, the original no longer rules. The registry carries it.

### Changed

- **Breaking: schema 4.** A requirement's `evidence:` is now a list of catalog ids, `evidence: [access-review]`, in place of inline entries. `kilagen update content` moves every inline entry to the catalog and its `collected:` date to the state file; identical entries become one. An id is made from the entry's name, so one that comes out dated is reported and has to be renamed by hand before `kilagen check` passes.
- `kilagen check evidence` reports by evidence: one that has gone stale is one line, with the requirements that use it. It also lists evidence no requirement uses and evidence with no owner, and its report is laid out as a title, the totals and one list per finding.
- `kilagen update evidence` runs each collector once per evidence and writes only `program/model/evidence-state.yml`; standards and the catalog are never rewritten. A collector that returns another link than the catalog's is reported, not applied.
- The dashboard reads evidence from the catalog: a requirement shows the evidence's id and owner beside its name, and the name links to where the evidence is kept.

## 0.1.0 - 2026-09-21

### Added

- The framework, the CLI and the dashboard.
- Compliance regulations: PCI DSS v4.0.1, ISO/IEC 27001, SOC 2, NIST CSF, ISO/IEC 27017, ISO/IEC 27018, CIS v8 and the HIPAA Security Rule.



