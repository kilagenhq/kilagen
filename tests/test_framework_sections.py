"""Sections beneath a framework clause: 10.1 to 10.7 under 10.

A requirement maps to a section to say which part of the clause it answers;
the clause is mapped when it, or any of its sections, is. A framework with
sections is counted by them: PCI DSS v4.0.1 is out of 63, and a mapping to a
whole clause counts towards none of its sections.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from kilagen.libs import keel_lib
from kilagen.libs import validate_frontmatter as vf
from kilagen.libs import validate_semantic_refs as vsr
from kilagen.libs.generate_coverage import build_coverage, summarize

from tests.support import ProgramTestCase

VOCAB = """\
name: PCI DSS
groups:
  - id: access
    name: Access
    clauses:
      - ref: "7"
        name: Restrict access
      - ref: "8"
        name: Identify users
        clauses:
          - ref: "8.2"
            name: Accounts
          - ref: "8.3"
            name: Authentication
      - "9"
"""


class SectionTests(ProgramTestCase):
    def setUp(self):
        super().setUp()
        self.write("model/frameworks/pci_dss.yml", VOCAB)

    def coverage(self):
        return build_coverage(keel_lib.load_config(), self.documents(),
                              keel_lib.load_framework_vocab(),
                              keel_lib.load_framework_sections())["pci_dss"]

    def test_the_vocabulary_validates_and_the_denominator_is_the_clauses(self):
        self.assertEqual(vf.validate_framework_vocab(vf.load_schema("framework-vocab.schema.json")), [])
        self.assertEqual(sorted(keel_lib.load_framework_vocab()["pci_dss"]), ["7", "8", "9"])
        self.assertEqual(keel_lib.load_framework_sections()["pci_dss"], {"8": ["8.2", "8.3"]})
        self.assertEqual(sorted(self.coverage()), ["7", "8", "9"])

    def test_a_mapping_to_a_section_validates_and_maps_its_clause(self):
        self.edit("standards/std-access-control.md", 'pci_dss: ["8"]', 'pci_dss: ["8.3"]')
        self.assertEqual(vf.validate_framework_coverage_refs(), [])
        clause = self.coverage()["8"]
        self.assertEqual(clause["coverage"], "mapped")
        self.assertEqual(clause["requirements"], ["std-access-control#1.2"])
        self.assertEqual(clause["sections"]["8.3"]["requirements"], ["std-access-control#1.2"])
        self.assertEqual(clause["sections"]["8.2"], {"coverage": "unmapped", "requirements": []})
        # The open gap against 1.2 still stands against the clause.
        self.assertEqual(clause["gaps"], ["gap-shared-accounts"])

    def test_a_mapping_to_the_whole_clause_keeps_validating(self):
        self.assertEqual(vf.validate_framework_coverage_refs(), [])
        clause = self.coverage()["8"]
        self.assertEqual(clause["coverage"], "mapped")
        self.assertTrue(all(s["coverage"] == "unmapped" for s in clause["sections"].values()))

    def test_the_figure_counts_sections_where_a_clause_has_them(self):
        # 7 and 9 have no sections and count once each; 8 counts as 8.2 and 8.3.
        # The fixture maps 1.1 to 7 and 1.2 to 8 as a whole.
        counts = summarize({"pci_dss": self.coverage()})["pci_dss"]
        self.assertEqual((counts["total"], counts["mapped"]), (4, 1))
        # A mapping to a section counts; the whole clause reached none.
        self.edit("standards/std-access-control.md", 'pci_dss: ["8"]', 'pci_dss: ["8.3"]')
        counts = summarize({"pci_dss": self.coverage()})["pci_dss"]
        self.assertEqual((counts["total"], counts["mapped"]), (4, 2))

    def test_a_mapping_to_a_whole_clause_with_sections_is_noted(self):
        notes = vsr.note_whole_clause_mappings(self.documents())
        self.assertEqual(len(notes), 1, notes)
        self.assertIn("1.2 maps to pci_dss 8, which is counted by its sections (8.2 to 8.3)", notes[0])
        self.edit("standards/std-access-control.md", 'pci_dss: ["8"]', 'pci_dss: ["8.3"]')
        self.assertEqual(vsr.note_whole_clause_mappings(self.documents()), [])

    def test_a_section_unknown_to_the_vocabulary_fails(self):
        self.edit("standards/std-access-control.md", 'pci_dss: ["8"]', 'pci_dss: ["8.9"]')
        errors = vf.validate_framework_coverage_refs()
        self.assertTrue(any("'pci_dss:8.9' resolves to no entry" in e for e in errors), errors)

    def test_a_section_numbered_outside_its_clause_fails(self):
        self.write("model/frameworks/pci_dss.yml", VOCAB.replace('"8.3"', '"9.3"'))
        errors = vf.validate_framework_vocab(vf.load_schema("framework-vocab.schema.json"))
        self.assertTrue(any("section '9.3' is under clause '8'" in e for e in errors), errors)

    def test_sections_go_one_level_deep(self):
        self.write("model/frameworks/pci_dss.yml", VOCAB.replace(
            '            name: Authentication\n',
            '            name: Authentication\n            clauses: ["8.3.1"]\n'))
        errors = vf.validate_framework_vocab(vf.load_schema("framework-vocab.schema.json"))
        self.assertTrue(errors)

    def test_the_dashboard_gets_the_section_names(self):
        meta = keel_lib.load_framework_meta()["pci_dss"]
        eight = next(c for c in meta["groups"][0]["clauses"] if c["ref"] == "8")
        self.assertEqual([s["ref"] for s in eight["sections"]], ["8.2", "8.3"])
        self.assertEqual(eight["sections"][1]["name"], "Authentication")


class ShippedPciTests(unittest.TestCase):
    def test_every_requirement_has_its_sections_and_the_figure_is_out_of_63(self):
        vocab = keel_lib.load_framework_vocab(frameworks_dir=Path("/nonexistent"))
        sections = keel_lib.load_framework_sections(frameworks_dir=Path("/nonexistent"))
        self.assertEqual(len(vocab["pci_dss_4_0_1"]), 12)
        self.assertEqual(sorted(sections["pci_dss_4_0_1"], key=int), [str(n) for n in range(1, 13)])
        self.assertEqual(sections["pci_dss_4_0_1"]["10"], [f"10.{n}" for n in range(1, 8)])
        self.assertEqual(sections["pci_dss_4_0_1"]["12"][-1], "12.10")
        self.assertEqual(sum(len(v) for v in sections["pci_dss_4_0_1"].values()), 63)

    def test_appendix_a1_is_its_own_id(self):
        vocab = keel_lib.load_framework_vocab(frameworks_dir=Path("/nonexistent"))
        sections = keel_lib.load_framework_sections(frameworks_dir=Path("/nonexistent"))
        self.assertEqual(vocab["pci_dss_4_0_1_a1"], ["A1"])
        self.assertEqual(sections["pci_dss_4_0_1_a1"], {"A1": ["A1.1", "A1.2"]})


if __name__ == "__main__":
    unittest.main()
