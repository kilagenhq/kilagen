"""Where a requirement applies, when it does not apply everywhere.

A standard holds the general requirements and those that bind only part of the
estate (the cardholder data environment). `scope` says which, from
`program/model/scopes.yml`; on a heading it covers everything numbered under it.
"""

from __future__ import annotations

import unittest

from kilagen.libs import keel_lib
from kilagen.libs import validate_frontmatter as vf
from kilagen.libs import validate_semantic_refs as vsr

from tests.support import ProgramTestCase

SCOPED = """\
requirements:
  - ref: "1"
    title: Accounts
    scope: cde
  - ref: "1.1"
    text: Access is granted through an approved request."""

SCOPES = """\
scopes:
  - id: cde
    name: Cardholder data environment
    description: The systems that store, process or transmit cardholder data.
  - id: prod
    name: Production
"""


class ScopeTests(ProgramTestCase):
    def setUp(self):
        super().setUp()
        self.edit("standards/std-access-control.md",
                  'requirements:\n  - ref: "1.1"\n    text: Access is granted through an approved request.',
                  SCOPED)
        self.write("model/scopes.yml", SCOPES)

    def errors(self):
        return vsr.check_scopes(self.documents(), keel_lib.load_model())

    def test_a_scope_on_a_heading_or_a_requirement_validates(self):
        schema = [e for e in vf.validate_documents(vf.load_schema("frontmatter.schema.json"))
                  if "std-access-control" in e]
        self.assertEqual(schema, [])
        self.assertEqual(vf.validate_vocabularies(), [])
        self.assertEqual(self.errors(), [])

    def test_a_heading_covers_what_is_numbered_under_it(self):
        index = keel_lib.requirement_index(self.documents())
        self.assertEqual(index["std-access-control#1.1"]["scope"], "cde")
        # Numbering decides, not position: 1.2 is under 1 wherever it is written.
        self.assertEqual(index["std-access-control#1.2"]["scope"], "cde")

    def test_a_requirement_outside_the_heading_is_not_covered(self):
        self.edit("standards/std-access-control.md", 'ref: "1.2"', 'ref: "2.1"')
        self.edit("gaps/2026/gap-shared-accounts.md", "#1.2", "#2.1")
        self.edit("exceptions/2026/exc-batch-account.md", "#1.2", "#2.1")
        index = keel_lib.requirement_index(self.documents())
        self.assertNotIn("scope", index["std-access-control#2.1"])

    def test_its_own_scope_is_kept_when_no_heading_has_one(self):
        self.edit("standards/std-access-control.md", "    scope: cde\n", "")
        self.edit("standards/std-access-control.md",
                  "    text: Every user has a unique account.\n",
                  "    text: Every user has a unique account.\n    scope: prod\n")
        index = keel_lib.requirement_index(self.documents())
        self.assertEqual(index["std-access-control#1.2"]["scope"], "prod")
        self.assertNotIn("scope", index["std-access-control#1.1"])
        self.assertEqual(self.errors(), [])

    def test_a_scope_the_vocabulary_does_not_declare_fails(self):
        self.edit("standards/std-access-control.md", "scope: cde", "scope: cdee")
        errors = self.errors()
        self.assertTrue(any("scope 'cdee' is not in program/model/scopes.yml" in e for e in errors), errors)

    def test_a_scope_with_no_vocabulary_at_all_fails(self):
        self.remove("model/scopes.yml")
        errors = self.errors()
        self.assertTrue(any("not in program/model/scopes.yml" in e for e in errors), errors)

    def test_no_scope_needs_no_vocabulary(self):
        self.edit("standards/std-access-control.md", "    scope: cde\n", "")
        self.remove("model/scopes.yml")
        self.assertEqual(self.errors(), [])
        self.assertEqual(vf.validate_vocabularies(), [])

    def test_an_entry_that_contradicts_its_heading_fails(self):
        self.edit("standards/std-access-control.md",
                  "    text: Every user has a unique account.\n",
                  "    text: Every user has a unique account.\n    scope: prod\n")
        errors = self.errors()
        self.assertTrue(any("scope 'prod' contradicts its heading 1" in e for e in errors), errors)

    def test_the_registry_carries_the_resolved_scope_and_the_vocabulary(self):
        from kilagen.libs import build_site
        from kilagen.libs.generate_coverage import build_requirement_state
        documents = self.documents()
        registry = build_site.build_registry_json(
            {"name": "Test"}, documents, keel_lib.load_model(), {}, {},
            build_requirement_state(documents))
        self.assertEqual(registry["requirements"]["std-access-control#1.1"]["scope"], "cde")
        self.assertEqual([s["id"] for s in registry["model"]["scopes"]], ["cde", "prod"])

    def test_the_vocabulary_is_validated_by_its_schema(self):
        self.write("model/scopes.yml", "scopes:\n  - id: CDE\n    name: x\n")
        self.assertTrue(any("scopes.yml" in e for e in vf.validate_vocabularies()))


if __name__ == "__main__":
    unittest.main()
