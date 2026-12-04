# Compliance — standards, requirements, and the only coverage this program claims

For the structural design, see [`design.md`](design.md).

## The two levels

A **policy** (`pol-*`) states what the organization intends and who has the
authority to issue standards. A **standard** (`std-*`) turns that into numbered
**requirements**, and the requirements are where the work is.

A requirement lives in the standard's frontmatter, not in its body:

```yaml
requirements:
  - ref: "1.2"
    text: Every user is identified by a unique account.
    evidence: [account-inventory]
    frameworks:
      pci_dss: ["8"]
      nist_csf: ["PR.AA"]
```

That is what makes it addressable. A framework clause maps to `1.2`, and a gap
or an exception is filed against `std-access-control#1.2` — never against "the
document".

The text is markdown, so a clause that is one requirement with a list in it
stays a list. Write it as a literal block (`|`): a folded one (`>`) joins the
lines, and the list with them.

```yaml
  - ref: "2.3"
    text: |
      Production data may be copied out of production only with:

      - a documented business need;
      - the data owner's approval;
      - encrypted media.
```

The originals group their clauses under numbered headings, and so can a
standard. An entry with a `title` and no `text` is a **heading**: it groups the
requirements numbered under it and is nothing else. It is not a requirement, so
it carries no `frameworks`, `evidence` or `how_demonstrated`, nothing is filed
against it, and no count includes it.

```yaml
  - ref: "2.4"
    title: Audit Log Review
  - ref: "2.4.1"
    text: Audit logs are processed automatically by the log analysis platform.
```

A clause that has a title and a text of its own (a lead-in paragraph, then the
clauses under it) is an entry with both. It is a requirement, mapped and
proven like any other, and it is drawn as a heading with its text under it. The
entries numbered under it are drawn inside it and take its scope, as under a
heading, and it may carry `implements` like a heading.

```yaml
  - ref: "3.2"
    title: Visitors
    text: A visitor to an office is registered at reception before entering.
  - ref: "3.2.1"
    text: A visitor is escorted at all times beyond reception.
```

A requirement that applies only somewhere — the cardholder data environment,
production — says so with `scope`, an id from `program/model/scopes.yml`. On a
heading, the scope covers every entry numbered under it, which may not declare
another one. So one standard holds the general requirements and the ones that
bind a smaller part of the estate, and neither reads as the other.

```yaml
# program/model/scopes.yml
scopes:
  - id: cde
    name: Cardholder data environment
    description: The systems that store, process or transmit cardholder data.

# in the standard
  - ref: "2.5"
    title: Cardholder data environment
    scope: cde
  - ref: "2.5.3"
    text: Logs of the cardholder data environment are reviewed daily.
```

The file is optional, like `systems.yml`: `kilagen check refs` asks for it only
once a scope is used. The dashboard labels a scoped requirement. Once two scopes
are in use, a framework's page in Compliance can be narrowed to what applies in
one of them: the requirements written for it, and those with no scope, which
apply everywhere.

A scope is not a framework. A requirement mapped to PCI DSS that binds the whole
company takes no scope; `frameworks` already says what it answers.

A `ref` deeper than three levels (`3.1.2.4`) passes, with a note from `kilagen
check refs`: such a clause is usually one point of a list, and reads better in
the text of its parent.

The proof is declared once, in `program/model/evidence.yml`, and a requirement
points at it by id. Several requirements may share one entry:

```yaml
evidence:
  - id: account-inventory
    name: Account inventory with no shared administrative accounts
    freshness: quarterly
    owner: role-it-manager
    url: https://evidence.example.com/account-inventory   # the folder, never one file
```

An id never carries a period: `account-inventory`, not
`account-inventory-q3-2026`. The periods are folders inside `url`, and the day
the newest one was collected lives in `program/model/evidence-state.yml`.

## The traceability chain

```
PCI DSS clause 8            (from the shipped vocabulary, in scope via program/config.yml)
  ← mapped by std-access-control requirement 1.2
    → contested by gap-shared-admin-accounts   (nobody approved this)
    → and by exc-legacy-batch-account          (somebody did, until 2026-12-31)
```

Above the requirement, the policy it serves. A policy numbers its objectives,
and a standard says which one it implements, as a whole or through one of its
headings:

```yaml
# pol-acceptable-use
objectives:
  - ref: "3"
    text: Data and equipment on the corporate systems belong to the company.

# std-acceptable-use
requirements:
  - ref: "3"
    title: General Use and Ownership
    implements: pol-acceptable-use#3
```

```
pol-acceptable-use objective 3
  ← implemented by std-acceptable-use, heading 3 (the requirements numbered 3.x)
```

The policy's page lists, under each objective, the standards that implement it
with their number of requirements, how many have evidence, and the gaps still
open against them; an objective nothing implements says so.

Every arrow in that chain is checked. A clause that is not in the vocabulary, a
framework that is not in `config.yml`, a requirement reference that resolves to
nothing, an `implements` that names no objective — each fails `kilagen check`.

## Requirement, gap, exception

| | Requirement | Gap | Exception |
|---|---|---|---|
| What it is | The norm | A deviation nobody approved | A deviation somebody approved |
| Where it lives | Inside a standard | `gaps/<year>/gap-*.md` | `exceptions/<year>/exc-*.md` |
| How it ends | Superseded | `remediated:` or `excepted_by:` | `expires:` or `revoked:` |
| Who owns the work | — | The tracker, via `tracker:` | The approver, until the expiry |

A shortfall with no written requirement behind it cannot be filed as a gap.
That is deliberate: either the standard is missing and should be written, or
the thing was a risk, not a gap. See
[`adrs/adr-gaps-are-documents-not-a-register.md`](adrs/adr-gaps-are-documents-not-a-register.md).

An exception's expiry is the point of it. On that date it stops authorizing
anything and the deviation is unapproved again — which the Schedule lens says
before it happens, not after.

## Coverage

`build` computes, for every clause of every in-scope framework: which
requirements map to it, which gaps against those requirements are open, and
which exceptions are live. That is the whole of it.

**Coverage is not compliance.** It records whether a clause is addressed by a
written requirement, never whether it is met — sufficiency is a human
judgement, and the generator asserts a single posture, `not-assessed`, and only
where nothing maps at all. A validator fails the build if anything ever writes
`met`, `gap` or `exception` into a computed posture.

This is the only coverage the program computes, because it is the only one with
an external, finite denominator: the framework publishes its clause list. See
[`adrs/adr-no-capability-assessment.md`](adrs/adr-no-capability-assessment.md).

## Putting a framework in scope

Kilagen ships the clause vocabularies, so there is nothing to write down:

1. Add it to `frameworks:` in `program/config.yml`, with its `binding` level.
2. Add `frameworks:` mappings to the requirements it bears on.

Coverage regenerates on the next `kilagen build`. An id that resolves to no
vocabulary is an error, and `kilagen check` lists the ids it does know.

### What ships, and at what granularity

| id | Edition | Clauses |
|---|---|---|
| `nist_csf` | NIST Cybersecurity Framework 2.0 | 22 categories |
| `pci_dss` | PCI DSS v4.0 | 12 top-level requirements |
| `iso_27001` | ISO/IEC 27001:2022 | 93 Annex A controls |
| `soc2` | SOC 2 Trust Services Criteria | 38 criteria: 33 Common Criteria plus A1 and C1 |
| `iso_27017` | ISO/IEC 27017:2015 | the 7 cloud-specific CLD controls |
| `pci_dss_4_0_1` | PCI DSS v4.0.1 | the 12 top-level requirements, each with its sections (10.1 to 10.7) |
| `pci_dss_4_0_1_a1` | PCI DSS v4.0.1 Appendix A1 | A1, with A1.1 and A1.2: multi-tenant service providers only |
| `cis_v8` | CIS Critical Security Controls v8 | the 18 top-level Controls |
| `hipaa_security` | HIPAA Security Rule | the 22 standards of 45 CFR Part 164 Subpart C |
| `iso_27018` | ISO/IEC 27018:2019 | 25 Annex A controls |

Each file records its own granularity, because the denominator is half of any
coverage figure. **The id is the edition**: when a publisher issues a new one it
becomes a new id, never an edit of an existing list — a coverage figure someone
published must not move underneath them. The one exception is a change in how
an edition is counted, never in what it lists: `pci_dss_4_0_1` is counted by its
sections from 0.2.0 on, so its figure moved once, from out of 12 to out of 63
(see adr-framework-sections).

A clause may carry its **sections**, one level beneath it: `pci_dss_4_0_1`
ships 10.1 to 10.7 under 10, and the same for the other eleven. A requirement
maps to a section to say which part of the clause it answers, or to the clause
itself. A clause is mapped when it, or any of its sections, is, and its row in
Compliance shows which sections are reached. The figure counts a clause with
sections by its sections, so PCI DSS v4.0.1 is out of 63, and only a mapping to
a section counts: a mapping to the whole clause still lists the requirement
under it, counts towards none of its sections, and `kilagen check refs` notes
it.

```yaml
    frameworks:
      pci_dss_4_0_1: ["10.4"]     # counts as section 10.4 of 63
```

### Overriding one, or adding your own

Drop a file at `program/model/frameworks/<id>.yml` and it wins over the shipped
edition of the same id. Same schema, and the same two shapes: a flat `clauses:`
list, or `groups:` when the framework publishes a structure. That is also how
you declare a framework Kilagen does not ship, including an internal one.

### Binding levels

The line between them is **who checks**.

- **`mandatory`** — a law, a regulator or a contract requires it. Somebody else audits you against it.
- **`voluntary`** — you audit yourself against it by choice, and assert conformity.
- **`reference`** — you use it as guidance and assert nothing.
