"""What fails the build, and what only reports.

The line matters more than it looks. A check a healthy program can never pass
is a check everybody learns to scroll past — and `kilagen check` in a real
program had been red since the day it was written, over gaps somebody was
already working on. Errors break the contract; deadlines are work to schedule.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import unittest
from datetime import date

from kilagen import cli
from kilagen.libs import check_reviews

from tests.support import ProgramTestCase

OVERDUE_POLICY = """\
---
id: pol-stale
type: policy
title: "Stale policy"
description: Nobody has looked at this in years.
status: active
owner: role-owner
domains: [grc]
last_reviewed: 2020-01-01
next_review: 2020-06-01
---

# Stale policy
"""


def _run(fn, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        result = fn(*args, **kwargs)
    return result, out.getvalue()


class ReviewsInformTests(ProgramTestCase):
    def setUp(self):
        super().setUp()
        self.write("policies/pol-stale.md", OVERDUE_POLICY)

    def test_an_overdue_review_is_reported_without_the_word_failed(self):
        found, output = _run(check_reviews.main)
        self.assertEqual(found, 1)
        self.assertIn("OVERDUE reviews", output)
        self.assertIn("need attention", output)
        self.assertNotIn("FAILED", output)

    def test_strict_is_how_you_ask_for_the_opposite(self):
        found, output = _run(check_reviews.main, strict=True)
        self.assertEqual(found, 1)
        self.assertIn("FAILED", output)

    def test_check_passes_while_something_is_merely_overdue(self):
        args = argparse.Namespace(target=["reviews"], strict=False)
        status, output = _run(cli.cmd_check, args)
        self.assertEqual(status, 0)
        self.assertIn("PASSED — no errors.", output)
        self.assertIn("These checks inform; they do not fail.", output)

    def test_check_strict_fails_on_the_same_program(self):
        args = argparse.Namespace(target=["reviews"], strict=True)
        status, output = _run(cli.cmd_check, args)
        self.assertEqual(status, 1)
        self.assertIn("FAILED — errors in: reviews", output)

    def test_a_broken_reference_is_still_an_error(self):
        # The distinction is only about deadlines: content that does not
        # resolve fails, with or without --strict.
        self.write("policies/pol-dangling.md", """\
            ---
            id: pol-dangling
            type: policy
            title: "Dangling"
            description: Points at a document that does not exist.
            status: active
            owner: role-owner
            domains: [grc]
            related: [std-that-does-not-exist]
            last_reviewed: 2026-01-01
            next_review: 2030-01-01
            ---

            # Dangling
            """)
        args = argparse.Namespace(target=["refs"], strict=False)
        status, output = _run(cli.cmd_check, args)
        self.assertEqual(status, 1)
        self.assertIn("FAILED — errors in: refs", output)


class UnreadableFrontmatterTests(ProgramTestCase):
    """A frontmatter that does not parse is one error, named once, with its line."""

    def setUp(self):
        super().setUp()
        path = self.edit("standards/std-access-control.md", "status: active",
                         "status: active\nsummary: Access: who gets it")
        self.line = path.read_text(encoding="utf-8").splitlines().index(
            "summary: Access: who gets it") + 1

    def _check(self, *targets):
        with contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(io.StringIO()) as err:
            status = cli.cmd_check(argparse.Namespace(target=list(targets), strict=False))
        return status, out.getvalue() + err.getvalue()

    def test_every_check_together_names_it_once_as_an_error(self):
        status, output = self._check()
        self.assertEqual(status, 1)
        where = f"program/standards/std-access-control.md:{self.line}: frontmatter does not parse"
        self.assertEqual(output.count("std-access-control.md"), 1, output)
        self.assertIn(where, output)
        self.assertNotIn("WARNING", output)
        self.assertIn("FAILED — errors in: frontmatter", output)

    def test_a_check_run_alone_still_says_so_and_fails(self):
        status, output = self._check("refs")
        self.assertEqual(status, 1)
        self.assertEqual(output.count("frontmatter does not parse"), 1, output)
        self.assertIn("ERROR: program/standards/std-access-control.md:", output)

    def test_the_reviews_report_says_it_is_incomplete_without_crashing(self):
        status, output = self._check("reviews")
        self.assertIn("could not be read and were skipped", output)
        self.assertEqual(output.count("frontmatter does not parse"), 1, output)


class ErrorMessageTests(ProgramTestCase):
    """What `check` says when a document is wrong, which is the whole product.

    A message that lists seven legal fields as "not allowed" teaches people to
    stop reading messages.
    """

    def _errors(self):
        from kilagen.libs import validate_frontmatter as vf
        return vf.validate_documents(vf.load_schema("frontmatter.schema.json"))

    def test_a_missing_field_is_reported_as_missing_and_nothing_else(self):
        self.edit("standards/std-access-control.md", "last_reviewed: 2026-01-01\n", "")
        errors = self._errors()
        self.assertTrue(any("'last_reviewed' is a required property" in e for e in errors), errors)
        # The consequence of the branch failing, not a second problem.
        self.assertFalse(any("Unevaluated properties" in e for e in errors), errors)
        self.assertFalse(any("not allowed" in e for e in errors), errors)

    def test_a_draft_that_was_never_reviewed_needs_no_review_date(self):
        self.edit("standards/std-access-control.md", "last_reviewed: 2026-01-01\n", "")
        self.edit("standards/std-access-control.md", "status: active", "status: draft")
        errors = [e for e in self._errors() if "std-access-control" in e]
        self.assertEqual(errors, [])
        # Still due somewhere: next_review stays required.
        self.edit("standards/std-access-control.md", "next_review: 2030-01-01\n", "")
        errors = [e for e in self._errors() if "std-access-control" in e]
        self.assertTrue(any("'next_review' is a required property" in e for e in errors), errors)

    def test_an_unknown_field_names_the_type_and_only_the_unknown_fields(self):
        self.edit("standards/std-access-control.md", "status: active",
                  "status: active\nmascot: a keel\nrto: 4h")
        errors = [e for e in self._errors() if "std-access-control" in e]
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("a standard has no field 'mascot', 'rto'", errors[0])
        # Every other field it carries is legal, and is not named.
        for legal in ("'status'", "'owner'", "'domains'", "'title'"):
            self.assertNotIn(legal, errors[0])


class ConfigSchemaTests(ProgramTestCase):
    """config.yml is the file every other check reads, so it has a schema."""

    def _errors(self):
        from kilagen.libs import validate_frontmatter as vf
        return vf.validate_config(vf.load_schema("config.schema.json"))

    def test_the_three_binding_levels_are_accepted(self):
        for level in ("mandatory", "voluntary", "reference"):
            self.edit("config.yml", "frameworks:",
                      f"frameworks:\n  - id: pci_dss\n    binding: {level}")
            self.assertEqual(self._errors(), [], level)
            self.edit("config.yml",
                      f"frameworks:\n  - id: pci_dss\n    binding: {level}", "frameworks:")

    def test_the_level_that_said_nothing_about_who_checks_is_gone(self):
        self.edit("config.yml", "frameworks:",
                  "frameworks:\n  - id: pci_dss\n    binding: comply-or-explain")
        errors = self._errors()
        self.assertTrue(any("comply-or-explain" in e for e in errors), errors)

    def test_a_field_nobody_declared_is_refused(self):
        self.edit("config.yml", "schema_version:", "mascot: a keel\nschema_version:")
        self.assertTrue(self._errors())


class EvidenceCatalogTests(ProgramTestCase):
    """The catalog is optional, and checked the moment it exists."""

    def _errors(self):
        from kilagen.libs import validate_frontmatter as vf
        return vf.validate_vocabularies()

    def test_a_program_without_a_catalog_passes(self):
        self.assertFalse((self.program / "model/evidence.yml").exists())
        self.assertEqual(self._errors(), [])

    def test_a_well_formed_catalog_passes(self):
        self.write("model/evidence.yml", """\
            evidence:
              - id: access-review
                name: Quarterly user access review
                freshness: quarterly
            """)
        self.assertEqual(self._errors(), [])

    def test_a_malformed_catalog_is_reported_with_its_path(self):
        self.write("model/evidence.yml", """\
            evidence:
              - id: access-review
                name: Quarterly user access review
                freshness: weekly
            """)
        errors = self._errors()
        self.assertTrue(any("program/model/evidence.yml" in e and "weekly" in e
                            for e in errors), errors)

    def test_the_catalog_is_a_file_check_knows_about(self):
        from kilagen.libs import validate_frontmatter as vf
        self.write("model/evidence.yml", "evidence: []\n")
        self.assertFalse(any("evidence.yml" in e for e in vf.validate_file_coverage()))


class EvidenceReportTests(ProgramTestCase):
    """`check evidence` reports by evidence, because that is where it is fixed."""

    TODAY = "2026-12-01"

    CATALOG = """\
        evidence:
          - id: access-review
            name: Quarterly user access review
            freshness: quarterly
            owner: role-owner
          - id: pentest-report
            name: Annual penetration test
            freshness: annually
          - id: old-vpn-logs
            name: VPN access logs
            freshness: monthly
            owner: role-owner
        """

    STATE = """\
        evidence:
          access-review:
            collected: 2026-06-30
        """

    def setUp(self):
        super().setUp()
        self.write("model/evidence.yml", self.CATALOG)
        self.write("model/evidence-state.yml", self.STATE)
        self._point("Access is granted through an approved request.", "[access-review]")
        self._point("Every user has a unique account.", "[access-review, pentest-report]")

    def _point(self, text: str, ids: str):
        self.edit("standards/std-access-control.md", f"    text: {text}\n",
                  f"    text: {text}\n    evidence: {ids}\n")

    def _found(self):
        from kilagen.libs import check_evidence, keel_lib
        return check_evidence.collect(self.documents(), keel_lib.load_model(), today=self.TODAY)

    def test_stale_evidence_is_one_line_however_many_requirements_use_it(self):
        self.assertEqual(self._found()["stale"],
                         [("access-review", "expired 2026-09-30", "std-access-control#1.1, #1.2")])

    def test_evidence_in_date_is_not_reported(self):
        self.write("model/evidence-state.yml", self.STATE.replace("2026-06-30", "2026-09-30"))
        self.assertEqual(self._found()["stale"], [])

    def test_declared_evidence_with_no_date_is_not_collected_yet(self):
        self.assertEqual(self._found()["undated"],
                         [("pentest-report", "", "std-access-control#1.2")])

    def test_evidence_no_requirement_uses_is_listed(self):
        self.assertEqual(self._found()["unused"], [("old-vpn-logs",)])

    def test_unused_evidence_is_not_also_called_undated(self):
        # Nothing leans on it, so whether it is in date is not a question yet.
        self.assertNotIn("old-vpn-logs", [row[0] for row in self._found()["undated"]])

    def test_evidence_with_no_owner_is_listed(self):
        self.assertEqual(self._found()["unowned"], [("pentest-report",)])

    def test_a_requirement_with_evidence_is_not_unproven(self):
        self.assertEqual(self._found()["unproven"], [])

    def test_an_id_the_catalog_does_not_declare_proves_nothing(self):
        # `check refs` fails on the id; here it must not make the requirement
        # look proven.
        self.edit("standards/std-access-control.md",
                  "evidence: [access-review, pentest-report]", "evidence: [no-such-thing]")
        self.assertEqual([row[0] for row in self._found()["unproven"]],
                         ["std-access-control#1.2"])

    def test_a_date_without_a_renewal_period_can_never_go_stale(self):
        self.write("model/evidence.yml", self.CATALOG.replace(
            "            freshness: quarterly\n", ""))
        self.assertEqual(self._found()["unscheduled"],
                         [("access-review", "freshness: none", "std-access-control#1.1, #1.2")])

    def test_the_report_says_what_to_fix_and_that_it_only_reports(self):
        from kilagen.libs import check_evidence
        found, output = _run(check_evidence.main)
        self.assertEqual(found, 1)
        self.assertIn("Evidence:      3 declared", output)
        self.assertIn("Requirements:  2 (2 with evidence)", output)
        self.assertIn("Stale (1): past its freshness.", output)
        self.assertIn("  * access-review    expired ", output)
        self.assertIn("Not used (1):", output)
        self.assertIn("This check only reports; add --strict to make it fail.", output)
        self.assertNotIn("FAILED", output)

    def test_strict_says_it_is_failing(self):
        from kilagen.libs import check_evidence
        _, output = _run(check_evidence.main, strict=True)
        self.assertIn("Failing, because --strict was given.", output)

    def test_a_program_with_nothing_to_fix_says_so(self):
        from kilagen.libs import check_evidence
        self.write("model/evidence.yml", """\
            evidence:
              - id: access-review
                name: Quarterly user access review
                freshness: every-3-years
                owner: role-owner
            """)
        self.write("model/evidence-state.yml",
                   f"evidence:\n  access-review:\n    collected: {date.today().isoformat()}\n")
        self.edit("standards/std-access-control.md",
                  "evidence: [access-review, pentest-report]", "evidence: [access-review]")
        found, output = _run(check_evidence.main)
        self.assertEqual(found, 0)
        self.assertIn("Nothing to fix", output)


class RiskScoringTests(ProgramTestCase):
    """A risk names its scores the way the schema allows: by label.

    The check that derives severity from the two scores was written against
    integers, which the schema does not accept — so on real content it skipped
    every risk and proved nothing. The fixture here is a document that
    validates.
    """

    TAXONOMY = """\
        severity:
          likelihood:
            - {{ value: 1, label: Negligible }}
            - {{ value: 2, label: Low }}
            - {{ value: 3, label: Medium }}
            - {{ value: 4, label: High }}
            - {{ value: 5, label: Critical }}
          impact:
            - {{ value: 1, label: Negligible }}
            - {{ value: 2, label: Low }}
            - {{ value: 3, label: Medium }}
            - {{ value: 4, label: High }}
            - {{ value: 5, label: Critical }}
          bands:
            - {{ id: negligible, min: 1, max: 1 }}
            - {{ id: low, min: 2, max: 2 }}
            - {{ id: medium, min: 3, max: 7 }}
            - {{ id: high, min: 8, max: 14 }}
            - {{ id: critical, min: 15, max: 25 }}
        """

    RISK = """\
        ---
        id: rsk-takeover
        type: risk
        title: "Account takeover"
        description: Somebody else logs in.
        status: active
        owner: role-owner
        domains: [iam]
        likelihood: {likelihood}
        impact: {impact}
        severity: {severity}
        last_reviewed: 2026-01-01
        next_review: 2030-01-01
        ---

        # Account takeover
        """

    def setUp(self):
        super().setUp()
        self.write("model/risk-taxonomy.yml", self.TAXONOMY.replace("{{", "{").replace("}}", "}"))

    def _errors(self, likelihood, impact, severity):
        from kilagen.libs import validate_frontmatter as vf
        self.write("risks/rsk-takeover.md",
                   self.RISK.format(likelihood=likelihood, impact=impact, severity=severity))
        return vf.validate_risk_severity()

    def test_a_severity_that_matches_the_scores_is_accepted(self):
        # Low (2) x Medium (3) = 6, which is the medium band.
        self.assertEqual(self._errors("low", "medium", "medium"), [])

    def test_a_severity_that_contradicts_the_scores_is_reported(self):
        errors = self._errors("low", "medium", "critical")
        self.assertTrue(any("rsk-takeover" in e for e in errors), errors)

    def test_the_label_is_matched_however_it_is_capitalised(self):
        self.assertEqual(self._errors("Low", "Medium", "medium"), [])

    def test_an_unscored_risk_is_left_alone(self):
        from kilagen.libs import validate_frontmatter as vf
        self.write("risks/rsk-takeover.md", self.RISK
                   .replace("likelihood: {likelihood}\n", "")
                   .replace("impact: {impact}\n", "")
                   .format(severity="medium"))
        self.assertEqual(vf.validate_risk_severity(), [])


if __name__ == "__main__":
    unittest.main()
