"""A policy's numbered objectives, and the standards that implement them.

A policy states what it intends; a standard states the requirements. The link
between the two was `related`, like any other. `objectives` numbers the first,
and `implements` on a standard or on one of its entries with a title (a
heading, or a requirement with a title) names which one it answers.
"""

from __future__ import annotations

import unittest

from kilagen.libs import keel_lib
from kilagen.libs import validate_frontmatter as vf
from kilagen.libs import validate_semantic_refs as vsr

from tests.support import ProgramTestCase


POLICY = """\
---
id: pol-access
type: policy
title: "Access"
description: Who may reach what.
status: active
owner: role-owner
last_reviewed: 2026-01-01
next_review: 2030-01-01
objectives:
  - ref: "1"
    text: Access follows need.
  - ref: "2"
    text: Accounts are personal.
---

# Access
"""


class ObjectiveTests(ProgramTestCase):
    def setUp(self):
        super().setUp()
        self.policy_path, self.policy_id = "policies/pol-access.md", "pol-access"
        self.write(self.policy_path, POLICY)
        self.edit("standards/std-access-control.md",
                  'requirements:\n  - ref: "1.1"',
                  f'requirements:\n  - ref: "1"\n    title: Accounts\n'
                  f'    implements: {self.policy_id}#2\n  - ref: "1.1"')

    def schema_errors(self):
        return [e for e in vf.validate_documents(vf.load_schema("frontmatter.schema.json"))
                if "std-access-control" in e or self.policy_id in e]

    def test_objectives_and_implements_validate(self):
        self.assertEqual(self.schema_errors(), [])
        self.assertEqual(vsr.check_objectives(self.documents()), [])

    def test_a_heading_brings_what_is_numbered_under_it(self):
        found = keel_lib.implementations(self.documents())
        self.assertEqual(found[f"{self.policy_id}#2"], [{
            "standard": "std-access-control", "heading": "1",
            "requirements": ["std-access-control#1.1", "std-access-control#1.2"]}])
        # Nobody implements objective 1, and it is still listed.
        self.assertEqual(found[f"{self.policy_id}#1"], [])

    def test_a_requirement_with_a_title_brings_itself_and_what_is_under_it(self):
        # 1.1 Vendor qualification: a sentence of its own, then the steps.
        self.edit("standards/std-access-control.md", "    title: Accounts\n",
                  "    title: Accounts\n    text: Accounts are managed centrally.\n")
        self.assertEqual(self.schema_errors(), [])
        self.assertEqual(vsr.check_objectives(self.documents()), [])
        found = keel_lib.implementations(self.documents())
        self.assertEqual(found[f"{self.policy_id}#2"], [{
            "standard": "std-access-control", "heading": "1",
            "requirements": ["std-access-control#1", "std-access-control#1.1",
                             "std-access-control#1.2"]}])

    def test_a_whole_standard_can_implement_one_or_several(self):
        self.edit("standards/std-access-control.md", "domains: [iam]\n",
                  f"domains: [iam]\nimplements: [{self.policy_id}#1]\n")
        self.assertEqual(self.schema_errors(), [])
        found = keel_lib.implementations(self.documents())
        self.assertEqual(found[f"{self.policy_id}#1"][0]["heading"], None)
        self.assertEqual(len(found[f"{self.policy_id}#1"][0]["requirements"]), 2)

    def test_an_objective_that_does_not_exist_fails(self):
        self.edit("standards/std-access-control.md", f"{self.policy_id}#2", f"{self.policy_id}#9")
        errors = vsr.check_objectives(self.documents())
        self.assertTrue(any(f"has no objective 9" in e and "heading 1" in e for e in errors), errors)

    def test_implementing_something_that_is_not_a_policy_fails(self):
        self.edit("standards/std-access-control.md", f"{self.policy_id}#2", "pol-nothing#2")
        errors = vsr.check_objectives(self.documents())
        self.assertTrue(any("there is no document 'pol-nothing'" in e for e in errors), errors)

    def test_an_objective_numbered_twice_fails(self):
        self.edit(self.policy_path, 'ref: "2"', 'ref: "1"')
        errors = vsr.check_objectives(self.documents())
        self.assertTrue(any("objective 1 is numbered twice" in e for e in errors), errors)

    def test_a_requirement_cannot_implement_and_says_why(self):
        self.edit("standards/std-access-control.md",
                  "    text: Every user has a unique account.\n",
                  f"    text: Every user has a unique account.\n    implements: {self.policy_id}#1\n")
        errors = self.schema_errors()
        self.assertTrue(any("'implements' is not allowed on a requirement without a title" in e
                            for e in errors), errors)

    def test_the_registry_carries_each_objective_with_its_implementers(self):
        from kilagen.libs import build_site
        registry = build_site.build_registry_json(
            {"name": "Test"}, self.documents(), keel_lib.load_model(), {}, {}, {})
        entry = registry["objectives"][f"{self.policy_id}#2"]
        self.assertEqual(entry["text"], "Accounts are personal.")
        self.assertEqual(entry["implemented_by"][0]["standard"], "std-access-control")
        self.assertEqual(registry["objectives"][f"{self.policy_id}#1"]["implemented_by"], [])


if __name__ == "__main__":
    unittest.main()
