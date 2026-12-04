# Changelog

Notable changes to the `kilagen` package.

This project follows [semantic versioning](https://semver.org).

## [Unreleased]

## [0.2.0] - 2026-12-04

### Added

- Evidence catalog: declare each piece of evidence once, in `program/model/evidence.yml`, and refer to it by id from your requirements. The day it was last collected goes in `program/model/evidence-state.yml`.
- Document history: `history:` keeps a document's revisions and approvals, shown at the top of the document. `kilagen check history` fails when a pull request edits an old entry, or changes the version without adding one.
- `migrated_from:` says where a migrated document came from; the dashboard links to the original.
- Headings and titles among a standard's requirements: group requirements under a heading (`2.4 Audit Log Review`), or give a requirement a title above its text.
- `scope:` says where a requirement or a heading applies (the cardholder data environment, say), from the scopes you declare in `program/model/scopes.yml`. Compliance can filter by it.
- Policy objectives: a policy numbers what it intends (`objectives:`) and a standard says which one it implements (`implements:`). Each page links to the other.
- Framework sections: a requirement can map to a section of a clause (PCI DSS 10.2 rather than all of 10). PCI DSS ships its 63 sections, and its Appendix A1 is a framework of its own, `pci_dss_4_0_1_a1`.
- `approved_by:` on processes, runbooks, playbooks and guidelines.

### Changed

- **Breaking: schema 4.** A requirement's `evidence:` is now a list of catalog ids. `kilagen update content --apply` moves your existing evidence to the catalog; an id that comes out with a date in it (`2026`, `q3`) has to be renamed by hand.
- PCI DSS coverage is counted by its 63 sections, not its 12 requirements, so its figure moves (n/12 becomes n/63). A requirement mapped to a whole requirement (`"10"`) no longer counts; `kilagen check refs` points it out.
- `last_reviewed` is optional on a draft.
- A standard's Content tab is the whole document: history, body, then the requirements. A requirement's number opens its record.
- A requirement's text is shown as markdown, so its lists and links work.
- `kilagen check evidence` reports by evidence, and lists evidence nobody uses or nobody owns.
- `kilagen update evidence` only writes `evidence-state.yml`.
- The audit pack names the standard above each requirement.
- Internal: a build from an unreleased branch reports a `.devN` version; the `draft-document` skill is shorter.

### Fixed

- Folders starting with a dot under `program/` (`.obsidian/`) no longer fail `kilagen check`.
- A frontmatter that does not parse is reported once, with its file and line, instead of a warning per check or a traceback.
- A markdown table in a requirement's text no longer breaks its document.
- Requirements are listed by number: 3.1.2 before 3.1.10.
- `kilagen update config --apply` writes every file it can and names those it cannot, instead of stopping at the first.
- `kilagen update content --apply` names the files that keep it from running.
- The dashboard no longer asks for a missing `branding.css`.
- The scaffold's link check no longer fails on a program with no links yet.

## 0.1.0 - 2026-09-21

### Added

- The framework, the CLI and the dashboard.
- Compliance regulations: PCI DSS v4.0.1, ISO/IEC 27001, SOC 2, NIST CSF, ISO/IEC 27017, ISO/IEC 27018, CIS v8 and the HIPAA Security Rule.



