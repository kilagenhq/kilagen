# Changelog

Notable changes to the `kilagen` package.

This project follows [semantic versioning](https://semver.org).

## [Unreleased]

### Added

- `program/model/evidence.yml`, the evidence catalog: each piece of evidence is declared once, with an id, a name and, when known, its freshness, owner, what it is expected to contain, its collector and the link to where it is kept. `kilagen build` writes it into `registry.json` under `model.evidence`.
- `program/model/evidence-state.yml`: the day each entry was last collected, keyed by its id, apart from the catalog so that refreshing it never rewrites a declaration.
- `kilagen check` fails when two catalog entries share an id, when an id carries a period (`2026`, `q3`, `h1`), when an owner is not an existing role, and when a requirement or the state file uses an id the catalog does not declare.
- `migrated_from:` on every document type: where a migrated document came from, a list of `{url, date}` (several for a merged document). Optional. The dashboard shows it under Source in the right panel, with no banner: unlike `source_of_truth`, the original no longer rules. The registry carries it.
- `history:` on every document type: the revision and approval table, newest first, each entry a `version`, `date`, `change` and optional `approved_by` roles. `kilagen check refs` fails when the top entry is not the document's `version`, when a date goes back down the table, or when an approver is not a role. The dashboard draws it as the first section of the document, closed, with the approvers by role name and the origins from `migrated_from` as its last rows (the date of the migration in the Change column, so the dated rows stay newest first); a printed copy expands every section, so it carries the table at the top.
- `kilagen check history`: compares every document with its copy where the branch left the base (`--base`, or `GITHUB_BASE_REF` in a pull request; the merge base, so entries the base gained later are not blamed on the branch) and fails when an existing entry was edited or when `version` or `last_reviewed` changed with no new entry on top. Skipped, saying so, when no base is known. The scaffold's lint workflow fetches the full history and runs it.
- Headings among a standard's requirements: an entry with a `title` and no `text` groups the requirements under it (`2.4 Audit Log Review` over 2.4.1 to 2.4.3). It carries no `frameworks`, `evidence` or `how_demonstrated`, is left out of the requirement index, coverage, evidence and every count, and nothing can be filed against it. The Requirements and Mappings tabs show it. `kilagen check refs` notes, without failing, a `ref` deeper than three levels.
- `objectives:` on a policy, numbered statements of intent (`{ref, text}`), and `implements:` on a standard or on one of its headings, one reference (`pol-x#3`) or a list. `kilagen check refs` fails when an `implements` names no objective of a policy, and when a policy numbers an objective twice. `registry.json` carries every objective with what implements it (`objectives`). The policy's page lists each objective with the standards that implement it and their requirements, evidence and open gaps (a standard that implements it through a heading opens on that heading, `?tab=requirements&req=<heading>`), and says when nothing implements one; the objectives start open, as a standard's requirements do, and a policy with no body opens on them; a standard shows what it implements in its panel and beside a heading, named by the policy and the number ("Information Security Policy, objective 3"), with the reference and the objective's text on hover.
- Sections beneath a framework clause: a clause in a framework file may carry `clauses:`, one level deep (10.1 to 10.7 under 10). A requirement may map to a section; the clause is mapped when it or any of its sections is, and coverage still counts the clauses only, so no figure moves. `registry.json` gives each such clause its `sections`, and Compliance and the audit pack show which sections are reached (Compliance counts them only when at least one is). `kilagen check` fails on a section numbered outside its clause or repeated. `pci_dss_4_0_1` ships its 63 sections, labelled in our own words.
- `pci_dss_4_0_1_a1`: PCI DSS v4.0.1 Appendix A1 (multi-tenant service providers), with A1.1 and A1.2, as its own framework id.
- A requirement may carry a `title` beside its `text`: a clause with a title and a text of its own, such as a lead-in paragraph over the clauses numbered under it. It is a requirement (counted, mapped, proven) drawn as a heading with its text under it, its number said once (in the Requirements tab, on the record, which copies the key, under a heading that carries the title alone); the entries numbered under it are drawn inside it and take its scope. An entry with a `title` and no `text` stays a heading, and only a heading carries `implements`. `registry.json` gives such a requirement its `title`, and the audit pack and a gap's page show it above the text.
- `scope:` on a requirement or a heading: where it applies when not everywhere (`cde`), an id from the new, optional `program/model/scopes.yml` (`model-scopes.schema.json`). A heading's scope covers every entry numbered under it. `kilagen check refs` fails on an id the vocabulary does not declare and on an entry that contradicts its heading. The build writes the resolved scope on each requirement in `registry.json`. The dashboard labels a scoped requirement (record, Content, heading, audit pack), and, once two scopes are in use, a framework's page in Compliance filters by what applies in a scope (`?scope=cde`): the requirements written for it and those with no scope, which apply everywhere. It combines with the standard filter.

### Changed

- A build from a branch with unreleased changes reports the next version with a development suffix (`0.2.0.dev0`), not the last release's number. A test ties the two: entries under Unreleased require a `.devN` version ahead of the last release, and a release drops the suffix in the commit that dates this file.
- The `draft-document` skill is shorter: four steps, then only what `kilagen check` cannot catch (never invent a fact or a framework mapping, never add a vocabulary entry to pass, a requirement is one statement and the body does not repeat the requirements, evidence is a catalog id).
- A standard's Content tab is the whole document, in a fixed order: History (closed), the body, then the requirements as numbered text under their headings, with no evidence or mappings. The requirements start open with the first section of the text: in a standard they are the document, and a standard with no body opens on them. A requirement's number opens its record in the Requirements tab (`?tab=requirements&req=<ref>`, a link that can be shared). A `###` folds inside its `##`. Printing Content prints that order. The standard template's body section `## Requirements` is now `## Rationale`, since the requirements follow the body on their own.
- A requirement's text is drawn as markdown wherever it appears in full (the Requirements tab, the audit pack, a gap's or an exception's page), so a list inside it stays a list and a relative link opens from the standard that states it; the matrix and other tables keep its first line. The shipped standard template writes it as a literal block (`text: |`).
- The audit pack names the standard above each requirement, before its number, so a standard's "4.4" under a framework's clause is not read as the clause's own number.
- **Breaking: schema 4.** A requirement's `evidence:` is now a list of catalog ids, `evidence: [access-review]`, in place of inline entries. `kilagen update content` moves every inline entry to the catalog and its `collected:` date to the state file; identical entries become one. An id is made from the entry's name, so one that comes out dated is reported and has to be renamed by hand before `kilagen check` passes.
- `kilagen check evidence` reports by evidence: one that has gone stale is one line, with the requirements that use it. It also lists evidence no requirement uses and evidence with no owner, and its report is laid out as a title, the totals and one list per finding.
- `kilagen update evidence` runs each collector once per evidence and writes only `program/model/evidence-state.yml`; standards and the catalog are never rewritten. A collector that returns another link than the catalog's is reported, not applied.
- The dashboard reads evidence from the catalog: a requirement shows the evidence's id and owner beside its name, and the name links to where the evidence is kept.

### Fixed

- The dashboard no longer asks for a missing `branding.css` on every load: a program without `program/branding.css` gets an empty one from `kilagen build`, so the console and the server log carry no 404.
- `kilagen update content --apply` names the files that keep it from running, an untracked folder file by file, instead of only saying the tree is dirty. When the migration rewrites no document and only the `schema_version` stamp is left, only `program/config.yml` has to be clean.
- `kilagen update config --apply` writes every file it can when one cannot be written (a read-only folder, a sandbox): that file is named in one line with the reason, keeps its old record in the manifest so the next run offers it again, and the command exits 1. It used to stop with a traceback at the first such file and write none.
- `kilagen check evidence` lists a requirement with no evidence on one line, the first line of its text, and in number order; a text with a list broke the report over several lines.
- Requirement refs are listed by number, not as text, wherever a list of them is drawn: a clause's requirements in `registry.json`, Compliance and the audit pack, and the refs `check refs` names when a reference resolves to nothing. 3.1.2 now comes before 3.1.10.
- The frontmatter ends at a `---` line of its own. It ended at the first `---` anywhere, so a markdown table in a requirement's text (`|---|`) cut it there and the document failed to validate, in `kilagen check` and in the dashboard.
- The scaffold's `kilagen-link-check.yml` no longer fails on a program with no links yet (`failIfEmpty: false`).

## 0.1.0 - 2026-09-21

### Added

- The framework, the CLI and the dashboard.
- Compliance regulations: PCI DSS v4.0.1, ISO/IEC 27001, SOC 2, NIST CSF, ISO/IEC 27017, ISO/IEC 27018, CIS v8 and the HIPAA Security Rule.



