"""Where a document comes from, and how it changed: `migrated_from` and `history`.

Both are optional on every document type, so content that validated before
they existed still validates. What they refuse is what would make them
unreadable to an auditor: an origin with no address or no date, a revision
table whose top entry is not the document's version.
"""

from __future__ import annotations

import unittest

import yaml
from jsonschema import Draft202012Validator

from kilagen.libs import keel_lib
from kilagen.libs.keel_lib import StringLoader
from kilagen.libs.validate_frontmatter import load_schema

from tests.support import ProgramTestCase

VALIDATOR = Draft202012Validator(load_schema("frontmatter.schema.json"))

POLICY = """\
id: pol-acceptable-use
type: policy
title: Acceptable Use Policy
description: What people may do with the organization's systems.
status: active
owner: role-owner
version: "1.2"
last_reviewed: 2026-01-04
next_review: 2027-01-04
"""


def valid(text: str) -> bool:
    return not list(VALIDATOR.iter_errors(yaml.load(text, Loader=StringLoader)))


class MigratedFromSchemaTests(unittest.TestCase):
    def test_a_document_without_it_is_still_valid(self):
        self.assertTrue(valid(POLICY))

    def test_one_origin_with_an_address_and_a_date_is_valid(self):
        self.assertTrue(valid(POLICY + "migrated_from:\n"
                              "  - url: https://docs.example.com/d/original\n"
                              "    date: 2026-12-02\n"))

    def test_a_merged_document_names_every_origin(self):
        self.assertTrue(valid(POLICY + "migrated_from:\n"
                              "  - url: https://docs.example.com/d/one\n"
                              "    date: 2026-12-02\n"
                              "  - url: https://docs.example.com/d/two\n"
                              "    date: 2026-12-02\n"))

    def test_every_type_accepts_it(self):
        # A role is the type with the fewest fields of its own.
        role = ("id: role-owner\ntype: role\ntitle: Owner\ndescription: The role.\n"
                "status: active\nowner: role-owner\nlast_reviewed: 2026-01-01\n"
                "next_review: 2027-01-01\n")
        self.assertTrue(valid(role + "migrated_from:\n"
                                     "  - url: https://docs.example.com/d/role\n"
                                     "    date: 2026-12-02\n"))

    def test_an_empty_list_is_refused(self):
        self.assertFalse(valid(POLICY + "migrated_from: []\n"))

    def test_an_origin_without_a_date_is_refused(self):
        self.assertFalse(valid(POLICY + "migrated_from:\n"
                                        "  - url: https://docs.example.com/d/original\n"))

    def test_an_origin_that_is_not_a_web_address_is_refused(self):
        self.assertFalse(valid(POLICY + "migrated_from:\n"
                                        "  - url: the shared drive\n"
                                        "    date: 2026-12-02\n"))

    def test_a_date_that_is_not_a_day_is_refused(self):
        self.assertFalse(valid(POLICY + "migrated_from:\n"
                                        "  - url: https://docs.example.com/d/original\n"
                                        "    date: 2026-12\n"))

    def test_a_bare_url_is_refused(self):
        # The shape is a list of entries, so the date can never be forgotten.
        self.assertFalse(valid(POLICY + "migrated_from: https://docs.example.com/d/x\n"))


class MigratedFromRegistryTests(ProgramTestCase):
    def test_the_registry_carries_it(self):
        self.edit("standards/std-access-control.md", "domains: [iam]\n",
                  "domains: [iam]\nmigrated_from:\n"
                  "  - url: https://docs.example.com/d/original\n"
                  "    date: 2026-12-02\n")
        doc = next(d for d in keel_lib.scan_documents() if d["id"] == "std-access-control")
        self.assertEqual(doc["migrated_from"],
                         [{"url": "https://docs.example.com/d/original", "date": "2026-12-02"}])


if __name__ == "__main__":
    unittest.main()
