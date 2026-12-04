"""Headings among a standard's requirements.

An entry with a `title` and no `text` groups the requirements numbered under
it, the way the originals do (2.4 Audit Log Review over 2.4.1 to 2.4.3). It is
not a requirement: nothing maps to it, proves it or is filed against it, and
no count includes it. With a `text` too, it is a requirement whose clause has a
title, and it still holds what is numbered under it.
"""

from __future__ import annotations

import contextlib
import io
import unittest

from kilagen.libs import check_evidence, keel_lib
from kilagen.libs import validate_frontmatter as vf
from kilagen.libs import validate_semantic_refs as vsr
from kilagen.libs.generate_coverage import build_requirement_state

from tests.support import ProgramTestCase

HEADED = """\
requirements:
  - ref: "1"
    title: Accounts
  - ref: "1.1"
    text: Access is granted through an approved request."""


class HeadingTests(ProgramTestCase):
    def setUp(self):
        super().setUp()
        self.edit("standards/std-access-control.md",
                  'requirements:\n  - ref: "1.1"\n    text: Access is granted through an approved request.',
                  HEADED)

    def schema_errors(self):
        # The shared fixture's gap and exception are not this test's concern.
        return [e for e in vf.validate_documents(vf.load_schema("frontmatter.schema.json"))
                if "std-access-control" in e]

    def test_a_heading_validates(self):
        self.assertEqual(self.schema_errors(), [])
        self.assertTrue(keel_lib.is_heading({"ref": "1", "title": "Accounts"}))
        self.assertFalse(keel_lib.is_heading({"ref": "1.1", "text": "A requirement."}))

    def test_a_heading_with_a_mapping_is_refused_and_says_why(self):
        self.edit("standards/std-access-control.md", "    title: Accounts\n",
                  "    title: Accounts\n    frameworks:\n      pci_dss: [\"7\"]\n")
        errors = self.schema_errors()
        self.assertTrue(any("'frameworks' is not allowed on a heading" in e and "give it a text" in e
                            for e in errors), errors)

    def test_a_title_with_text_is_a_requirement_with_a_title(self):
        # 3.2 Visitors: a paragraph of its own, then 3.2.1 and on.
        self.edit("standards/std-access-control.md", "    title: Accounts\n",
                  "    title: Accounts\n    text: Accounts are managed centrally.\n"
                  "    frameworks:\n      pci_dss: [\"7\"]\n")
        self.assertEqual(self.schema_errors(), [])
        index = keel_lib.requirement_index(self.documents())
        self.assertEqual(index["std-access-control#1"]["title"], "Accounts")
        self.assertIn("std-access-control#1", build_requirement_state(self.documents()))
        self.assertNotIn("title", index["std-access-control#1.1"])

    def test_a_requirement_with_a_title_holds_the_scope_of_what_is_under_it(self):
        self.write("model/scopes.yml", "scopes:\n  - id: cde\n    name: CDE\n    description: Card data.\n")
        self.edit("standards/std-access-control.md", "    title: Accounts\n",
                  "    title: Accounts\n    text: Accounts are managed centrally.\n    scope: cde\n")
        doc = next(d for d in self.documents() if d["id"] == "std-access-control")
        self.assertEqual(keel_lib.scopes_of(doc), {"1": "cde", "1.1": "cde", "1.2": "cde"})
        self.edit("standards/std-access-control.md",
                  "    text: Access is granted through an approved request.",
                  "    text: Access is granted through an approved request.\n    scope: corp")
        errors = vsr.check_scopes(self.documents(), keel_lib.load_model())
        self.assertTrue(any("contradicts its heading 1" in e for e in errors), errors)

    def test_a_requirement_with_a_title_may_implement_an_objective(self):
        # A section with text of its own answers an objective like a heading
        # does; test_policy_objectives covers what it brings.
        self.edit("standards/std-access-control.md", "    title: Accounts\n",
                  "    title: Accounts\n    text: Accounts are managed centrally.\n"
                  "    implements: pol-info-sec#1\n")
        self.assertEqual(self.schema_errors(), [])

    def test_an_entry_with_neither_text_nor_title_is_refused_and_says_what_it_needs(self):
        self.edit("standards/std-access-control.md", "    title: Accounts\n", "")
        errors = self.schema_errors()
        self.assertTrue(any("needs a 'text' (a requirement) or a 'title' (a heading" in e
                            for e in errors), errors)

    def test_a_heading_is_not_a_requirement(self):
        index = keel_lib.requirement_index(self.documents())
        self.assertNotIn("std-access-control#1", index)
        self.assertIn("std-access-control#1.1", index)
        self.assertNotIn("std-access-control#1", build_requirement_state(self.documents()))

    def test_nothing_is_filed_against_a_heading(self):
        self.edit("gaps/2026/gap-shared-accounts.md",
                  "requirement: std-access-control#1.2", "requirement: std-access-control#1")
        errors = vsr.check_requirements(self.documents())
        self.assertTrue(any("std-access-control#1'" in e and "resolves to nothing" in e
                            for e in errors), errors)

    def test_the_evidence_count_leaves_headings_out(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            check_evidence.main()
        self.assertIn("Requirements:  2 ", out.getvalue())


class MarkdownTableInTextTests(ProgramTestCase):
    """A table in a requirement's text carries a `|---|` rule; the frontmatter
    ends at the `---` line of its own, not there."""

    def test_a_table_in_a_requirement_does_not_cut_the_frontmatter(self):
        self.edit("standards/std-access-control.md",
                  "    text: Every user has a unique account.",
                  "    text: |\n      Alerts reach a human within:\n\n"
                  "      | Severity | Time |\n      |---|---|\n      | High | 30 minutes |")
        doc = next(d for d in self.documents() if d["id"] == "std-access-control")
        self.assertIn("|---|---|", doc["requirements"][1]["text"])
        self.assertEqual(doc["owner"], "role-owner")
        self.assertEqual(keel_lib.frontmatter_end("---\na: |\n  |---|\n---\nbody"), 17)
        self.assertIsNone(keel_lib.frontmatter_end("---\na: 1\n"))


class DepthNoteTests(ProgramTestCase):
    def test_a_ref_four_levels_deep_is_a_note_that_does_not_fail(self):
        self.edit("standards/std-access-control.md", 'ref: "1.2"', 'ref: "1.2.3.4"')
        self.edit("gaps/2026/gap-shared-accounts.md", "#1.2", "#1.2.3.4")
        self.edit("exceptions/2026/exc-batch-account.md", "#1.2", "#1.2.3.4")
        notes = vsr.note_deep_refs(self.documents())
        self.assertEqual(len(notes), 1)
        self.assertIn("1.2.3.4 is 4 levels deep", notes[0])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = vsr.main()
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("These do not fail", out.getvalue())

    def test_three_levels_is_fine(self):
        self.edit("standards/std-access-control.md", 'ref: "1.2"', 'ref: "1.2.3"')
        self.assertEqual(vsr.note_deep_refs(self.documents()), [])


if __name__ == "__main__":
    unittest.main()
