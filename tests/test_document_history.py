"""Where a document comes from, and how it changed: `migrated_from` and `history`.

Both are optional on every document type, so content that validated before
they existed still validates. What they refuse is what would make them
unreadable to an auditor: an origin with no address or no date, a revision
table whose top entry is not the document's version.
"""

from __future__ import annotations

import contextlib
import io
import os
import subprocess
import unittest
from unittest import mock

import yaml
from jsonschema import Draft202012Validator

from kilagen.libs import check_history, keel_lib
from kilagen.libs import validate_semantic_refs as vsr
from kilagen.libs.keel_lib import StringLoader
from kilagen.libs.validate_frontmatter import load_schema

from tests import support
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

    def test_two_origins_can_be_told_apart_by_a_label(self):
        self.assertTrue(valid(POLICY + "migrated_from:\n"
                              "  - url: https://docs.example.com/d/in-force\n"
                              "    date: 2026-12-02\n"
                              "    label: Version 2.0, in force\n"
                              "  - url: https://docs.example.com/d/form\n"
                              "    date: 2026-12-02\n"
                              "    label: Form 7.1.5\n"))
        self.assertFalse(valid(POLICY + "migrated_from:\n"
                                        "  - url: https://docs.example.com/d/in-force\n"
                                        "    date: 2026-12-02\n"
                                        "    label: \"\"\n"))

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



HISTORY = """\
history:
  - version: "1.2"
    date: 2026-12-02
    change: Migrated to the repository. Wording unchanged.
    approved_by: [role-owner]
  - version: "1.1"
    date: 2026-01-04
    change: Annual review.
"""


class HistorySchemaTests(unittest.TestCase):
    def test_a_table_newest_first_is_valid(self):
        self.assertTrue(valid(POLICY + HISTORY))

    def test_approved_by_is_optional_on_an_entry(self):
        self.assertTrue(valid(POLICY + "history:\n  - version: \"1.2\"\n    date: 2026-12-02\n"
                                       "    change: Typo fixed.\n"))

    def test_an_entry_without_a_change_is_refused(self):
        self.assertFalse(valid(POLICY + "history:\n  - version: \"1.2\"\n    date: 2026-12-02\n"))

    def test_an_unquoted_version_is_refused(self):
        # 1.10 read as a number is 1.1: the schema wants the string.
        self.assertFalse(valid(POLICY + "history:\n  - version: 1.2\n    date: 2026-12-02\n"
                                        "    change: Typo fixed.\n"))

    def test_an_approver_that_is_not_a_role_id_is_refused(self):
        self.assertFalse(valid(POLICY + "history:\n  - version: \"1.2\"\n    date: 2026-12-02\n"
                                        "    change: Approved.\n    approved_by: [Jane Doe]\n"))

    def test_an_unknown_key_in_an_entry_is_refused(self):
        self.assertFalse(valid(POLICY + "history:\n  - version: \"1.2\"\n    date: 2026-12-02\n"
                                        "    change: Approved.\n    author: someone\n"))

    def test_an_empty_table_is_refused(self):
        self.assertFalse(valid(POLICY + "history: []\n"))


STANDARD_HISTORY = """\
version: "1.2"
history:
  - version: "1.2"
    date: 2026-12-02
    change: Migrated to the repository.
    approved_by: [role-owner]
  - version: "1.1"
    date: 2026-01-04
    change: Annual review.
"""


class HistoryFileCheckTests(ProgramTestCase):
    """What `kilagen check refs` says about a table, on the file alone."""

    def with_history(self, text: str = STANDARD_HISTORY):
        self.edit("standards/std-access-control.md", "domains: [iam]\n", "domains: [iam]\n" + text)

    def test_a_consistent_table_passes(self):
        self.with_history()
        self.assertEqual(vsr.check_history(self.documents()), [])
        self.assertEqual(vsr.check_roles(self.documents()), [])

    def test_a_first_entry_that_is_not_the_documents_version_is_reported(self):
        self.with_history(STANDARD_HISTORY.replace('version: "1.2"\nhistory', 'version: "1.3"\nhistory'))
        errors = vsr.check_history(self.documents())
        self.assertTrue(any("first entry is version '1.2'" in e and "'1.3'" in e for e in errors), errors)

    def test_a_table_on_a_document_with_no_version_is_reported(self):
        self.with_history(STANDARD_HISTORY.replace('version: "1.2"\nhistory', 'history'))
        errors = vsr.check_history(self.documents())
        self.assertTrue(any("no version" in e for e in errors), errors)

    def test_a_date_that_goes_back_is_reported(self):
        self.with_history(STANDARD_HISTORY.replace("date: 2026-01-04", "date: 2027-01-04"))
        errors = vsr.check_history(self.documents())
        self.assertTrue(any("dated before the entry below it" in e for e in errors), errors)

    def test_two_entries_on_the_same_day_are_fine(self):
        self.with_history(STANDARD_HISTORY.replace("date: 2026-01-04", "date: 2026-12-02"))
        self.assertEqual(vsr.check_history(self.documents()), [])

    def test_an_unapproved_version_in_force_is_noted_and_passes(self):
        self.with_history(STANDARD_HISTORY.replace("    approved_by: [role-owner]\n", ""))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = vsr.main()
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("version '1.2' is in force but was never approved (last approved: none)",
                      out.getvalue())

    def test_an_approver_that_is_no_role_is_reported(self):
        self.with_history(STANDARD_HISTORY.replace("approved_by: [role-owner]", "approved_by: [role-ghost]"))
        errors = vsr.check_roles(self.documents())
        self.assertTrue(any("history[0].approved_by" in e and "role-ghost" in e for e in errors), errors)


def _doc(*entries, status="active", migrated=None):
    """A document dict as scan_documents gives it: entries are (version, date, approved)."""
    doc = {"path": "program/standards/std-x.md", "status": status,
           "history": [{"version": v, "date": d, "change": "A change.",
                        **({"approved_by": ["role-owner"]} if ok else {})}
                       for v, d, ok in entries]}
    if migrated:
        doc["migrated_from"] = [{"url": "https://docs.example.com/x", "date": d} for d in migrated]
    return doc


class UnapprovedVersionTests(unittest.TestCase):
    """The text in force was never approved: a note from `check refs`, never a failure."""

    def test_an_approved_newest_entry_says_nothing(self):
        self.assertEqual(vsr.note_unapproved_versions([_doc(("1.1", "2026-02-01", True),
                                                            ("1", "2026-01-01", False))]), [])

    def test_an_unapproved_newest_entry_is_noted_with_the_last_approved_one(self):
        notes = vsr.note_unapproved_versions([_doc(("2.0", "2026-09-15", False),
                                                   ("1", "2026-02-10", True))])
        self.assertEqual(len(notes), 1)
        self.assertIn("version '2.0' is in force but was never approved (last approved: version '1')",
                      notes[0])

    def test_the_migration_entry_is_not_an_approval_of_the_text(self):
        # 2.1 records the move on the day of the migration; 2.0 is the text, unapproved.
        notes = vsr.note_unapproved_versions([_doc(("2.1", "2026-12-01", True),
                                                   ("2.0", "2026-09-15", False),
                                                   ("1", "2026-02-10", True),
                                                   migrated=["2026-12-01", "2026-12-01"])])
        self.assertEqual(len(notes), 1)
        self.assertIn("version '2.0'", notes[0])

    def test_a_version_that_was_never_approved_at_all_says_none(self):
        notes = vsr.note_unapproved_versions([_doc(("1.2", "2026-12-01", True),
                                                   ("1.1", "2026-05-20", False),
                                                   migrated=["2026-12-01"])])
        self.assertIn("(last approved: none)", notes[0])

    def test_a_version_approved_after_the_migration_says_nothing(self):
        self.assertEqual(vsr.note_unapproved_versions([_doc(("1.3", "2027-02-15", True),
                                                            ("1.2", "2026-12-01", True),
                                                            ("1.1", "2026-05-20", False),
                                                            migrated=["2026-12-01"])]), [])

    def test_a_draft_is_not_in_force(self):
        self.assertEqual(vsr.note_unapproved_versions([_doc(("0.1", "2026-12-01", False),
                                                            status="draft")]), [])



def _git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


class HistoryAgainstBaseTests(ProgramTestCase):
    """The pull-request half: a table only grows from the base branch.

    The repository needs `commit.gpgsign` off where it is on globally; the
    suite is run with GIT_CONFIG_* for that, as the other git-backed tests are.
    """

    def setUp(self):
        super().setUp()
        self.edit("standards/std-access-control.md", "domains: [iam]\n", "domains: [iam]\n" + STANDARD_HISTORY)
        _git("init", "-q", "-b", "main", ".", cwd=self.repo)
        _git("config", "user.email", "test@example.com", cwd=self.repo)
        _git("config", "user.name", "Test", cwd=self.repo)
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "base", cwd=self.repo)
        _git("checkout", "-q", "-b", "change", cwd=self.repo)

    def run_check(self, base="main"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_history.main(base)
        return code, out.getvalue()

    def test_an_unchanged_program_passes(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_a_new_version_with_a_new_entry_on_top_passes(self):
        self.edit("standards/std-access-control.md", 'version: "1.2"\nhistory:\n',
                  'version: "1.3"\nhistory:\n  - version: "1.3"\n    date: 2026-12-10\n'
                  '    change: Retention shortened.\n')
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_a_new_version_with_no_new_entry_fails(self):
        self.edit("standards/std-access-control.md", 'version: "1.2"\nhistory:\n  - version: "1.2"',
                  'version: "1.3"\nhistory:\n  - version: "1.3"')
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("edited or removed", out)
        self.assertIn("version (1.2 → 1.3) changed but no entry was added", out)

    def test_a_new_review_date_needs_an_entry_too(self):
        self.edit("standards/std-access-control.md", "last_reviewed: 2026-01-01", "last_reviewed: 2026-12-10")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("last_reviewed", out)

    def test_rewording_an_old_entry_fails(self):
        self.edit("standards/std-access-control.md", "change: Annual review.", "change: Annual review, approved.")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("edited or removed", out)

    def test_a_document_new_on_the_branch_is_not_compared(self):
        self.write("policies/pol-new.md", "---\nid: pol-new\ntype: policy\ntitle: New\n"
                   "description: New.\nstatus: draft\nowner: role-owner\nversion: \"1.0\"\n"
                   "last_reviewed: 2026-12-01\nnext_review: 2027-12-01\n" + HISTORY.replace('"1.2"', '"1.0"')
                   + "---\n\n# New\n")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_a_document_that_never_adopted_history_is_not_held_to_it(self):
        self.remove("standards/std-access-control.md")
        self.write("standards/std-access-control.md", support.STANDARD)
        _git("add", "-A", cwd=self.repo)
        _git("commit", "-qm", "no history", cwd=self.repo)
        _git("branch", "-f", "plain", cwd=self.repo)
        self.edit("standards/std-access-control.md", "last_reviewed: 2026-01-01", "last_reviewed: 2026-12-10")
        code, out = self.run_check("plain")
        self.assertEqual(code, 0, out)

    def test_an_entry_the_base_gained_after_the_fork_is_not_blamed_on_the_branch(self):
        _git("checkout", "-q", "main", cwd=self.repo)
        self.edit("standards/std-access-control.md", 'version: "1.2"\nhistory:\n',
                  'version: "1.3"\nhistory:\n  - version: "1.3"\n    date: 2026-12-10\n'
                  '    change: Retention shortened.\n')
        _git("commit", "-qam", "base moves on", cwd=self.repo)
        _git("checkout", "-q", "change", cwd=self.repo)
        self.edit("standards/std-access-control.md", "# Access Control\n",
                  "# Access Control\n\nA sentence the branch adds.\n")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_no_base_skips_and_says_so(self):
        with mock.patch.dict(os.environ, {"GITHUB_BASE_REF": ""}):
            code, out = self.run_check(None)
        self.assertEqual(code, 0)
        self.assertIn("SKIPPED", out)

    def test_the_pull_request_base_is_read_from_the_environment(self):
        with mock.patch.dict(os.environ, {"GITHUB_BASE_REF": "main"}):
            self.assertEqual(check_history.resolve_base(None), "origin/main")
        self.assertEqual(check_history.resolve_base("develop"), "develop")

    def test_a_base_that_does_not_resolve_fails(self):
        code, out = self.run_check("origin/nowhere")
        self.assertEqual(code, 1)
        self.assertIn("does not resolve", out)


if __name__ == "__main__":
    unittest.main()
