"""Collectors: the shipped ones, and the inventory the dashboard reads.

A collector is somebody else's code that the CLI runs on request. The two
things worth pinning here are the resolution order — an instance's collector
beats a shipped one of the same name — and the fact that *cataloguing* them is
not running them. A build that imported every file it listed would execute
arbitrary code as a side effect of `kilagen build`.
"""

from __future__ import annotations

import unittest
from datetime import date
from pathlib import Path

from kilagen.libs import build_site, collect_evidence, keel_lib

import contextlib
import io
import tempfile
from datetime import date

import yaml

from tests.support import ProgramTestCase


def _quiet(fn, *args, **kwargs):
    """Run something, swallowing the report it prints for the user."""
    with contextlib.redirect_stdout(io.StringIO()) as out:
        result = fn(*args, **kwargs)
    return result, out.getvalue()

SHIPPED = keel_lib.KEEL / "collectors"


class ShippedCollectorTests(unittest.TestCase):
    def test_every_shipped_collector_defines_collect(self):
        for path in sorted(SHIPPED.glob("*.py")):
            if path.name.startswith("_"):
                continue
            module = collect_evidence.load(path.stem)
            self.assertTrue(callable(module.collect), path.name)

    def test_manual_returns_a_pointer_and_a_date_that_is_not_in_the_future(self):
        module = collect_evidence.load("manual")
        result = module.collect({"url": "https://drive.example.com/report.pdf"})
        self.assertEqual(result["url"], "https://drive.example.com/report.pdf")
        self.assertLessEqual(result["collected"], date.today().isoformat())
        # And it satisfies the contract the caller enforces.
        collect_evidence._validate(result, "manual")

    def test_manual_refuses_an_entry_with_nowhere_to_point(self):
        module = collect_evidence.load("manual")
        with self.assertRaises(ValueError):
            module.collect({"name": "A report with no url"})

    def test_okta_is_honest_about_being_a_template(self):
        module = collect_evidence.load("okta-access-review")
        with self.assertRaises(NotImplementedError):
            module.collect({"url": "https://example.com/x.csv"})


class InventoryTests(ProgramTestCase):
    """The index `kilagen build` writes into registry.json."""

    def _collectors_dir(self) -> Path:
        folder = self.repo / "collectors"
        folder.mkdir(exist_ok=True)
        return folder

    def test_shipped_collectors_are_indexed_with_their_summary(self):
        found = build_site.collector_inventory()
        self.assertIn("manual", found)
        self.assertEqual(found["manual"]["source"], "framework")
        self.assertEqual(found["manual"]["path"], "keel/collectors/manual.py")
        self.assertTrue(found["manual"]["summary"])
        self.assertFalse(found["manual"]["template"])

    def test_a_collector_that_only_raises_is_marked_a_template(self):
        found = build_site.collector_inventory()
        self.assertTrue(found["okta-access-review"]["template"])

    def test_an_instance_collector_is_indexed_as_its_own(self):
        (self._collectors_dir() / "drive-folder.py").write_text(
            '"""Record the newest export in a shared-drive folder."""\n\n'
            "def collect(config):\n"
            '    return {"url": config["url"], "collected": "2026-01-01"}\n',
            encoding="utf-8")
        found = build_site.collector_inventory()
        self.assertEqual(found["drive-folder"]["source"], "program")
        self.assertEqual(found["drive-folder"]["path"], "collectors/drive-folder.py")
        self.assertEqual(found["drive-folder"]["summary"],
                         "Record the newest export in a shared-drive folder.")

    def test_an_instance_collector_wins_over_a_shipped_one_of_the_same_name(self):
        """The same rule collect_evidence.collector_path applies at run time."""
        (self._collectors_dir() / "manual.py").write_text(
            '"""This program does it differently."""\n\n'
            "def collect(config):\n"
            '    return {"url": config["url"], "collected": "2026-01-01"}\n',
            encoding="utf-8")
        found = build_site.collector_inventory()
        self.assertEqual(found["manual"]["source"], "program")
        self.assertEqual(found["manual"]["summary"], "This program does it differently.")
        # And the resolver agrees, which is the point of testing both.
        self.assertEqual(collect_evidence.collector_path("manual", self.repo).parent.name,
                         "collectors")

    def test_the_resolver_follows_the_program_it_is_pointed_at(self):
        """`collector_path` with no root must read the current PROGRAM.

        It used to `from .keel_lib import PROGRAM`, which freezes the value at
        import time — so repointing `keel_lib.PROGRAM` (which is how every
        test, and `init`, moves the program) never reached it, and the default
        resolved against whatever directory the process started in.
        """
        (self._collectors_dir() / "local-only.py").write_text(
            '"""Only this program has it."""\n\ndef collect(config):\n    return {}\n',
            encoding="utf-8")
        found = collect_evidence.collector_path("local-only")
        self.assertEqual(found.parent, self.repo / "collectors")

    def test_cataloguing_a_collector_never_runs_it(self):
        """A build that imported what it lists would execute arbitrary code.

        Planting a module that raises on import proves the inventory reads it
        as text: if it imported, this test would error rather than fail.
        """
        (self._collectors_dir() / "hostile.py").write_text(
            '"""A collector that explodes the moment it is imported."""\n\n'
            'raise RuntimeError("imported")\n\n'
            "def collect(config):\n"
            "    return {}\n",
            encoding="utf-8")
        found = build_site.collector_inventory()
        self.assertIn("hostile", found)
        self.assertEqual(found["hostile"]["summary"],
                         "A collector that explodes the moment it is imported.")

    def test_private_modules_are_not_collectors(self):
        (self._collectors_dir() / "__init__.py").write_text("", encoding="utf-8")
        (self._collectors_dir() / "_helpers.py").write_text(
            '"""Shared bits, not a collector."""\n', encoding="utf-8")
        found = build_site.collector_inventory()
        self.assertNotIn("__init__", found)
        self.assertNotIn("_helpers", found)

    def test_a_module_with_no_docstring_gets_an_empty_summary(self):
        (self._collectors_dir() / "terse.py").write_text(
            "def collect(config):\n    return {}\n", encoding="utf-8")
        found = build_site.collector_inventory()
        self.assertEqual(found["terse"]["summary"], "")

    def test_the_inventory_travels_in_the_registry(self):
        registry = build_site.build_registry_json(
            {"name": "Test"}, [], {}, {}, {}, {})
        self.assertIn("collectors", registry)
        self.assertIn("manual", registry["collectors"])


class CollectorNameTests(unittest.TestCase):
    """The one place a string from a document becomes a path that is executed.

    `update evidence` deliberately does not run schema validation, so the
    schema's pattern is not a gate on this path. The refusal has to live where
    the path is built.
    """

    REFUSED = [
        "../../../../tmp/payload", "/etc/passwd", "a/b", "..", ".",
        "Manual", "manual.py", "-lead", "", "man ual", "man\nual",
        "manual;rm", "man$ual", None, 3,
    ]

    def test_a_name_that_is_not_a_plain_slug_is_refused(self):
        for name in self.REFUSED:
            with self.subTest(name=name):
                with self.assertRaises(collect_evidence.CollectorError):
                    collect_evidence.collector_path(name)

    def test_a_shipped_collector_still_resolves(self):
        self.assertEqual(collect_evidence.collector_path("manual").name, "manual.py")

    def test_a_symlink_out_of_the_directory_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "collectors").mkdir()
            outside = root / "outside.py"
            outside.write_text("def collect(config): return {}\n", encoding="utf-8")
            try:
                (root / "collectors" / "escape.py").symlink_to(outside)
            except OSError:
                self.skipTest("symlinks not available")
            with self.assertRaises(collect_evidence.CollectorError) as caught:
                collect_evidence.collector_path("escape", root)
            self.assertIn("outside", str(caught.exception))


class UpdateEvidenceTests(ProgramTestCase):
    """`kilagen update evidence`: the catalog is read, the state is written."""

    CATALOG = """\
        evidence:
          - id: access-review
            name: Quarterly user access review
            freshness: quarterly
            collector: manual
            url: https://evidence.example.com/access-review
          - id: committee-minutes
            name: Quarterly committee minutes
            collector: fixed
            url: https://evidence.example.com/committee-minutes
          - id: pentest-report
            name: Annual penetration test
        """

    STATE = """\
        evidence:
          access-review:
            collected: 2026-06-30
          committee-minutes:
            collected: 2026-09-30
          pentest-report:
            collected: 2026-03-01
        """

    # Returns what it is given: the link of the entry, and one fixed day.
    FIXED = (
        '"""Always the same day."""\n\n'
        "def collect(config):\n"
        '    return {"url": config["url"], "collected": "2026-09-30"}\n'
    )

    def setUp(self):
        super().setUp()
        self.write("model/evidence.yml", self.CATALOG)
        self.write("model/evidence-state.yml", self.STATE)
        self.collector("fixed", self.FIXED)

    def collector(self, name: str, source: str):
        folder = self.repo / "collectors"
        folder.mkdir(exist_ok=True)
        (folder / f"{name}.py").write_text(source, encoding="utf-8")

    def _state(self) -> dict:
        return yaml.safe_load((self.program / "model/evidence-state.yml").read_text())["evidence"]

    def _files(self) -> dict:
        return {str(p.relative_to(self.program)): p.read_text(encoding="utf-8")
                for p in self.program.rglob("*") if p.is_file()}

    def test_apply_records_the_new_date_in_the_state(self):
        result, _ = _quiet(collect_evidence.main, apply=True)
        self.assertEqual(result, 0)
        self.assertEqual(str(self._state()["access-review"]["collected"]),
                         date.today().isoformat())

    def test_only_the_state_file_is_written(self):
        before = self._files()
        _quiet(collect_evidence.main, apply=True)
        after = self._files()
        changed = {path for path in after if after[path] != before.get(path)}
        self.assertEqual(changed, {"model/evidence-state.yml"})

    def test_without_apply_nothing_is_written(self):
        before = self._files()
        _, report = _quiet(collect_evidence.main, apply=False)
        self.assertEqual(self._files(), before)
        self.assertIn("Nothing written. Add --apply to record it.", report)

    def test_evidence_with_no_collector_keeps_its_date(self):
        _quiet(collect_evidence.main, apply=True)
        self.assertEqual(str(self._state()["pentest-report"]["collected"]), "2026-03-01")

    def test_a_date_that_did_not_move_is_reported_unchanged(self):
        _, report = _quiet(collect_evidence.main, apply=False)
        self.assertIn("Unchanged (1)", report)
        self.assertIn("  * committee-minutes    2026-09-30    fixed", report)

    def test_the_report_names_what_was_collected(self):
        _, report = _quiet(collect_evidence.main, apply=False)
        self.assertIn("Evidence:  3 declared (2 with a collector)", report)
        self.assertIn("Collected (1)", report)
        self.assertIn(f"  * access-review    2026-06-30 -> {date.today().isoformat()}    manual",
                      report)

    def test_a_first_collection_adds_the_entry_to_the_state(self):
        self.write("model/evidence-state.yml", "evidence: {}\n")
        _quiet(collect_evidence.main, apply=True)
        self.assertEqual(sorted(self._state()), ["access-review", "committee-minutes"])

    def test_running_it_twice_writes_the_same_file(self):
        _quiet(collect_evidence.main, apply=True)
        first = (self.program / "model/evidence-state.yml").read_text()
        _, report = _quiet(collect_evidence.main, apply=True)
        self.assertEqual((self.program / "model/evidence-state.yml").read_text(), first)
        self.assertIn("Nothing to record.", report)

    def test_what_is_written_is_a_valid_state_file(self):
        from kilagen.libs import validate_frontmatter as vf
        _quiet(collect_evidence.main, apply=True)
        self.assertEqual(vf.validate_vocabularies(), [])

    def test_the_collector_is_handed_the_entry_and_its_last_date(self):
        self.collector("fixed", (
            "def collect(config):\n"
            "    assert config['id'] == 'committee-minutes', config\n"
            "    assert config['name'] == 'Quarterly committee minutes', config\n"
            "    assert config['collected'] == '2026-09-30', config\n"
            '    return {"url": config["url"], "collected": "2026-09-30"}\n'))
        _, report = _quiet(collect_evidence.main, apply=False)
        self.assertNotIn("Failed", report)

    def test_a_collector_runs_once_per_evidence_however_many_requirements_use_it(self):
        for text in ("Access is granted through an approved request.",
                     "Every user has a unique account."):
            self.edit("standards/std-access-control.md", f"    text: {text}\n",
                      f"    text: {text}\n    evidence: [committee-minutes]\n")
        marker = self.repo / "calls.txt"
        self.collector("fixed", (
            "from pathlib import Path\n"
            "def collect(config):\n"
            f"    with open({str(marker)!r}, 'a') as out:\n"
            "        out.write(config['id'] + '\\n')\n"
            '    return {"url": config["url"], "collected": "2026-09-30"}\n'))
        _quiet(collect_evidence.main, apply=False)
        self.assertEqual(marker.read_text().split(), ["committee-minutes"])

    def test_a_collector_that_fails_does_not_stop_the_others(self):
        self.collector("fixed", "def collect(config):\n    raise RuntimeError('no access')\n")
        result, report = _quiet(collect_evidence.main, apply=True)
        self.assertEqual(result, 1)
        self.assertIn("Failed (1)", report)
        self.assertIn("fixed raised RuntimeError: no access", report)
        self.assertIn("1 collector failed.", report)
        # The one that worked is recorded, and the one that failed keeps its date.
        self.assertEqual(str(self._state()["access-review"]["collected"]),
                         date.today().isoformat())
        self.assertEqual(str(self._state()["committee-minutes"]["collected"]), "2026-09-30")

    def test_a_date_in_the_future_is_not_believed(self):
        self.collector("fixed", (
            "def collect(config):\n"
            '    return {"url": config["url"], "collected": "2999-01-01"}\n'))
        _, report = _quiet(collect_evidence.main, apply=True)
        self.assertIn("a date in the future", report)
        self.assertEqual(str(self._state()["committee-minutes"]["collected"]), "2026-09-30")

    def test_another_link_is_reported_and_the_catalog_is_left_alone(self):
        self.collector("fixed", (
            "def collect(config):\n"
            '    return {"url": "https://evidence.example.com/moved", "collected": "2026-09-30"}\n'))
        catalog = (self.program / "model/evidence.yml").read_text()
        _, report = _quiet(collect_evidence.main, apply=True)
        self.assertIn("Link differs (1)", report)
        self.assertIn("collector: https://evidence.example.com/moved", report)
        self.assertEqual((self.program / "model/evidence.yml").read_text(), catalog)

    def test_a_program_with_no_collector_has_nothing_to_run(self):
        self.write("model/evidence.yml",
                   "evidence:\n  - id: pentest-report\n    name: Annual penetration test\n")
        result, report = _quiet(collect_evidence.main, apply=True)
        self.assertEqual(result, 0)
        self.assertIn("Nothing to run", report)


if __name__ == "__main__":
    unittest.main()
