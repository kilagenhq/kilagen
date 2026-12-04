"""The frontmatter law: what the schema accepts, and what it refuses.

The refusals matter more than the acceptances. Each one is a decision the
refactor made — no assessment fields, no mirrored tracker state, no grouped
relations — and a schema that quietly started accepting them again would undo
that decision without anyone noticing.
"""

from __future__ import annotations

import json
import unittest

import yaml
from jsonschema import Draft202012Validator

from kilagen.libs.keel_lib import BY_NAME, TYPES, StringLoader, type_of_id
from kilagen.libs.validate_frontmatter import load_schema

VALIDATOR = Draft202012Validator(load_schema("frontmatter.schema.json"))

POLICY = """\
id: pol-information-security
type: policy
title: Information Security Policy
description: What the organization requires of itself.
status: active
owner: role-ciso
last_reviewed: 2026-01-15
next_review: 2027-01-15
"""


def valid(text: str) -> bool:
    return not list(VALIDATOR.iter_errors(yaml.load(text, Loader=StringLoader)))


class BaselineTests(unittest.TestCase):
    def test_a_minimal_policy_is_valid(self):
        self.assertTrue(valid(POLICY))

    def test_every_type_in_the_registry_has_a_schema_branch(self):
        branches = {b["properties"]["type"]["const"]
                    for b in load_schema("frontmatter.schema.json")["oneOf"]}
        self.assertEqual(branches, {t.name for t in TYPES})

    def test_every_prefix_resolves_to_its_type(self):
        for doc_type in TYPES:
            self.assertIs(type_of_id(f"{doc_type.prefix}-example"), doc_type)

    def test_an_unknown_prefix_resolves_to_nothing(self):
        self.assertIsNone(type_of_id("wiki-how-to-reset-a-password"))


class IdTests(unittest.TestCase):
    def test_uppercase_ids_are_refused(self):
        self.assertFalse(valid(POLICY.replace("pol-information", "POL-information")))

    def test_an_id_without_its_type_prefix_is_refused(self):
        self.assertFalse(valid(POLICY.replace("pol-information-security", "information-security")))

    def test_an_id_with_the_wrong_prefix_for_its_type_is_refused(self):
        self.assertFalse(valid(POLICY.replace("pol-information-security", "std-information-security")))


class BannedFieldTests(unittest.TestCase):
    """Fields the refactor removed, which unevaluatedProperties keeps out."""

    def test_maturity_is_refused(self):
        self.assertFalse(valid(POLICY + "maturity: L3-integrated\n"))

    def test_the_singular_domain_field_is_refused(self):
        self.assertFalse(valid(POLICY + "domain: grc\n"))

    def test_grouped_related_is_refused(self):
        self.assertFalse(valid(POLICY + "related:\n  standards: [std-access-control]\n"))

    def test_flat_related_is_accepted(self):
        self.assertTrue(valid(POLICY + "related: [std-access-control]\n"))

    def test_an_invented_field_is_refused(self):
        self.assertFalse(valid(POLICY + "confidence_level: high\n"))


class OwnershipTests(unittest.TestCase):
    def test_owner_must_be_a_role_id(self):
        self.assertFalse(valid(POLICY.replace("owner: role-ciso", "owner: alice")))

    def test_owner_is_required(self):
        self.assertFalse(valid(POLICY.replace("owner: role-ciso\n", "")))


class LifecycleTests(unittest.TestCase):
    DECISION = """\
id: dec-lowercase-ids
type: decision
title: Lowercase ids
description: Why ids are lowercase.
status: active
owner: role-ciso
decided: 2026-03-04
"""

    def test_an_immutable_type_records_the_event_date(self):
        self.assertTrue(valid(self.DECISION))

    def test_an_immutable_type_refuses_a_review_cycle(self):
        # A decision cannot be revised, so a date that asks somebody to
        # revisit it would put a permanent false entry in the schedule.
        self.assertFalse(valid(self.DECISION + "next_review: 2027-03-04\n"))

    def test_a_reviewed_type_requires_both_dates(self):
        self.assertFalse(valid(POLICY.replace("next_review: 2027-01-15\n", "")))


class StandardTests(unittest.TestCase):
    STANDARD = """\
id: std-access-control
type: standard
title: Access Control
description: How access is granted.
status: active
owner: role-ciso
last_reviewed: 2026-01-15
next_review: 2027-01-15
requirements:
  - ref: "1.1"
    text: Access is granted through an approved request.
    frameworks:
      pci_dss: ["7"]
"""

    def test_a_standard_maps_frameworks_per_requirement(self):
        self.assertTrue(valid(self.STANDARD))

    def test_a_standard_may_not_map_frameworks_at_the_document_level(self):
        # Coverage is auditable because a clause resolves to a requirement, not
        # to "the document". A document-level map would break that.
        self.assertFalse(valid(self.STANDARD + 'frameworks:\n  pci_dss: ["8"]\n'))

    def test_a_standard_without_requirements_is_refused(self):
        without = self.STANDARD[:self.STANDARD.index("requirements:")]
        self.assertFalse(valid(without))

    def test_a_requirement_needs_its_text(self):
        self.assertFalse(valid(self.STANDARD.replace(
            "    text: Access is granted through an approved request.\n", "")))

    def test_only_a_requirement_may_map_to_a_framework(self):
        # A document-level tag rendered as a badge and fed nothing: coverage is
        # computed from requirements[].frameworks inside a standard, and only
        # from there. A field that implies a mapping nobody counts is worse
        # than a missing one.
        self.assertFalse(valid(POLICY + 'frameworks:\n  pci_dss: ["7"]\n'))


class TriangleTests(unittest.TestCase):
    GAP = """\
id: gap-shared-accounts
type: gap
title: Shared accounts
description: Two hosts share a local account.
owner: role-ciso
requirement: std-access-control#1.2
source: audit
found: 2026-02-01
"""

    def test_a_gap_is_valid_with_a_requirement_reference(self):
        self.assertTrue(valid(self.GAP))

    def test_a_gap_requires_its_requirement(self):
        self.assertFalse(valid(self.GAP.replace(
            "requirement: std-access-control#1.2\n", "")))

    def test_a_requirement_reference_must_be_lowercase(self):
        self.assertFalse(valid(self.GAP.replace("std-access-control#1.2",
                                                "STD-access-control#1.2")))

    def test_a_requirement_reference_needs_a_clause(self):
        self.assertFalse(valid(self.GAP.replace("std-access-control#1.2",
                                                "std-access-control")))

    def test_closure_is_a_write_once_date(self):
        self.assertTrue(valid(self.GAP + "remediated: 2026-06-01\n"))

    def test_a_gap_closed_by_an_exception_says_so_in_its_own_word(self):
        # `superseded_by` also meant "a newer version replaced this document",
        # which is a different relationship that happens to end the same way.
        self.assertTrue(valid(self.GAP + "excepted_by: exc-batch-account\n"))
        self.assertFalse(valid(self.GAP + "superseded_by: exc-batch-account\n"))

    def test_neither_side_of_the_triangle_carries_a_review_cycle(self):
        # A gap is due attention so many days after `found`, an exception ends
        # at `expires`. A second clock could only disagree with the first.
        self.assertFalse(valid(self.GAP + "last_reviewed: 2026-02-01\nnext_review: 2026-05-01\n"))

    def test_neither_side_of_the_triangle_may_declare_a_status(self):
        # Their state is computed from the write-once facts. A declared one
        # could only agree redundantly or disagree silently.
        self.assertFalse(valid(self.GAP + "status: active\n"))

    def test_an_exception_must_expire(self):
        exception = """\
id: exc-batch-account
type: exception
title: Batch account
description: A job uses a shared service account.
owner: role-ciso
requirement: std-access-control#1.2
approved_by: [role-ciso]
"""
        self.assertFalse(valid(exception))
        self.assertTrue(valid(exception + "expires: 2027-02-01\n"))



class ApproverTests(unittest.TestCase):
    """A procedure is approved like a policy: the auditor asks who approved it."""

    PREFIXES = {"process": "pro", "runbook": "rb", "playbook": "pb", "guideline": "gl"}

    def _doc(self, kind: str, prefix: str, extra: str = "") -> str:
        return f"""\
id: {prefix}-account-review
type: {kind}
title: Account review
description: How accounts are reviewed.
status: active
owner: role-ciso
last_reviewed: 2026-01-01
next_review: 2027-01-01
""" + extra

    def test_a_procedure_may_name_its_approvers(self):
        for kind, prefix in self.PREFIXES.items():
            with self.subTest(kind=kind):
                self.assertTrue(valid(self._doc(kind, prefix)))
                self.assertTrue(valid(self._doc(kind, prefix, "approved_by: [role-ciso]\n")))

    def test_an_approver_is_a_role_not_a_name(self):
        for kind, prefix in self.PREFIXES.items():
            with self.subTest(kind=kind):
                self.assertFalse(valid(self._doc(kind, prefix, "approved_by: [Jane Doe]\n")))

    def test_a_role_still_carries_no_approver(self):
        self.assertFalse(valid(self._doc("role", "role", "approved_by: [role-ciso]\n")))

class EvidenceTests(unittest.TestCase):
    """Evidence demonstrates a requirement, so it lives inside one.

    Nobody asks for "the evidence of the Access Control Standard"; they ask for
    the evidence that entitlements are certified, which is a requirement.
    """

    STANDARD = """\
id: std-access-control
type: standard
title: Access control
description: Who may reach what.
status: active
owner: role-ciso
last_reviewed: 2026-01-01
next_review: 2027-01-01
requirements:
  - ref: "1.1"
    text: Every user has a unique account.
"""

    def _with(self, block):
        return valid(self.STANDARD + block)

    def test_evidence_is_a_list_of_catalog_ids_on_a_requirement(self):
        self.assertTrue(self._with("    evidence: [access-review, offboarding-log]\n"))

    def test_a_requirement_may_have_no_evidence_yet(self):
        self.assertTrue(self._with("    evidence: []\n"))

    def test_an_inline_entry_is_no_longer_evidence(self):
        # Declared once, in the catalog: an entry typed under a requirement is
        # the copy that used to disagree with the other two.
        self.assertFalse(self._with(
            '    evidence:\n      - name: "SOC 2"\n        url: "https://example.com/soc2"\n'))

    def test_an_evidence_id_is_lowercase_kebab_case(self):
        self.assertFalse(self._with("    evidence: [Access_Review]\n"))

    def test_the_same_evidence_is_not_listed_twice(self):
        self.assertFalse(self._with("    evidence: [access-review, access-review]\n"))

    def test_a_document_may_no_longer_carry_evidence(self):
        self.assertFalse(valid(POLICY + "evidence: [access-review]\n"))

    def test_how_demonstrated_is_the_method_not_the_proof(self):
        self.assertTrue(self._with('    how_demonstrated: Quarterly access review export.\n'))
        self.assertFalse(self._with('    how_demonstrated:\n      - name: "SOC 2"\n'))


class EvidenceCatalogTests(unittest.TestCase):
    """program/model/evidence.yml: each piece of evidence, declared once.

    Only `id` and `name` are required, on purpose: an entry is declared before
    anything is filed, and a catalog that demanded a link and a date up front
    would be written after the fact or not at all.
    """

    CATALOG = Draft202012Validator(load_schema("model-evidence.schema.json"))

    FULL = """\
evidence:
  - id: access-review
    name: Quarterly user access review
    freshness: quarterly
    owner: role-it-manager
    expects: The full user export of each system, and the signed review.
    collector: manual
    url: https://evidence.example.com/access-review
"""

    MINIMAL = """\
evidence:
  - id: pentest-report
    name: Annual penetration test
"""

    def _valid(self, text: str) -> bool:
        return not list(self.CATALOG.iter_errors(yaml.load(text, Loader=StringLoader)))

    def test_a_complete_entry_is_valid(self):
        self.assertTrue(self._valid(self.FULL))

    def test_an_entry_needs_only_its_id_and_its_name(self):
        self.assertTrue(self._valid(self.MINIMAL))

    def test_a_catalog_may_be_empty(self):
        self.assertTrue(self._valid("evidence: []\n"))

    def test_the_file_is_a_mapping_like_every_other_vocabulary(self):
        self.assertFalse(self._valid("- id: pentest-report\n  name: Annual penetration test\n"))

    def test_an_entry_without_a_name_is_refused(self):
        self.assertFalse(self._valid("evidence:\n  - id: pentest-report\n"))

    def test_an_entry_without_an_id_is_refused(self):
        self.assertFalse(self._valid("evidence:\n  - name: Annual penetration test\n"))

    def test_an_id_is_lowercase_kebab_case(self):
        # The id names the place the artefacts are kept, so it has to survive
        # being a folder name on anything.
        for bad in ("Access_Review", "access review", "-access-review"):
            self.assertFalse(self._valid(self.MINIMAL.replace("pentest-report", bad)), bad)

    def test_freshness_is_the_same_closed_set_as_the_schedule(self):
        self.assertFalse(self._valid(self.FULL.replace("quarterly", "weekly")))
        entry = load_schema("model-evidence.schema.json")["properties"]["evidence"]["items"]
        activity = load_schema("schedule.schema.json")["$defs"]["activity"]
        self.assertEqual(entry["properties"]["freshness"]["enum"],
                         activity["properties"]["frequency"]["enum"])

    def test_the_owner_is_a_role_and_never_a_person(self):
        self.assertFalse(self._valid(self.FULL.replace("role-it-manager", "jane.doe")))

    def test_a_relative_path_is_not_where_evidence_lives(self):
        self.assertFalse(self._valid(
            self.FULL.replace("https://evidence.example.com/access-review", "./access-review")))

    def test_the_day_it_was_collected_is_not_part_of_the_declaration(self):
        # It changes every period; the catalog holds what does not.
        self.assertFalse(self._valid(self.MINIMAL + "    collected: 2026-09-30\n"))

    def test_an_invented_field_is_refused(self):
        # `status: ok` is the obvious one: whether evidence is fresh is
        # computed from its date, and a typed-in answer would only go stale.
        self.assertFalse(self._valid(self.MINIMAL + "    status: ok\n"))


class EvidenceStateTests(unittest.TestCase):
    """program/model/evidence-state.yml: what was last found, by evidence id."""

    STATE = Draft202012Validator(load_schema("model-evidence-state.schema.json"))

    def _valid(self, text: str) -> bool:
        return not list(self.STATE.iter_errors(yaml.load(text, Loader=StringLoader)))

    def test_a_collected_date_per_evidence_id_is_valid(self):
        self.assertTrue(self._valid("evidence:\n  access-review:\n    collected: 2026-09-30\n"))

    def test_nothing_found_yet_is_valid(self):
        self.assertTrue(self._valid("evidence: {}\n"))

    def test_it_is_keyed_by_id_so_an_evidence_has_one_state(self):
        self.assertFalse(self._valid("evidence:\n  - id: access-review\n    collected: 2026-09-30\n"))

    def test_collected_is_an_iso_date(self):
        self.assertFalse(self._valid("evidence:\n  access-review:\n    collected: 30/09/2026\n"))

    def test_an_entry_says_when_it_was_collected(self):
        self.assertFalse(self._valid("evidence:\n  access-review: {}\n"))

    def test_a_key_is_shaped_like_an_evidence_id(self):
        self.assertFalse(self._valid("evidence:\n  Access_Review:\n    collected: 2026-09-30\n"))

    def test_the_declaration_does_not_leak_into_the_state(self):
        self.assertFalse(self._valid(
            "evidence:\n  access-review:\n    collected: 2026-09-30\n    url: https://example.com/a\n"))


class PublishTests(unittest.TestCase):
    def test_publish_accepts_the_two_keywords_and_a_list(self):
        for value in ("none", "all", "[confluence]"):
            self.assertTrue(valid(POLICY + f"publish: {value}\n"), value)

    def test_publish_refuses_anything_else(self):
        self.assertFalse(valid(POLICY + "publish: maybe\n"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
