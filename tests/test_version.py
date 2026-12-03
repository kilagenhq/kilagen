"""The version a build reports says whether it is a release.

A branch with entries under Unreleased in CHANGELOG.md is not the last
release, so it must not print that release's number: it carries the next
version with a development suffix (`0.2.0.dev0`). A release drops the suffix
and turns Unreleased into that version's heading, in the same commit.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.match(r"^(\d+(?:\.\d+)*)", version).group(1).split("."))


class VersionTests(unittest.TestCase):
    def setUp(self):
        # A regex, not tomllib: the package supports Python 3.10, which has none.
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.version = re.search(r'^version = "([^"]+)"', pyproject, re.M).group(1)
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        unreleased = re.search(r"^## \[Unreleased\]\n(.*?)(?=^## )", changelog, re.S | re.M)
        self.pending = bool(unreleased and re.search(r"^- ", unreleased.group(1), re.M))
        self.released = re.findall(r"^## \[?(\d+\.\d+\.\d+)\]? - ", changelog, re.M)

    def test_unreleased_entries_mean_a_development_version_ahead_of_the_last_release(self):
        last = self.released[0] if self.released else "0.0.0"
        if self.pending:
            self.assertRegex(self.version, r"\.dev\d+$",
                             "CHANGELOG has Unreleased entries, so the version must carry .devN")
            self.assertGreater(_numbers(self.version), _numbers(last))
        else:
            self.assertEqual(self.version, last,
                             "nothing is unreleased, so the version is the last release")

    def test_an_instance_written_by_a_development_build_is_not_newer_than_its_release(self):
        # update config refuses to run backwards; 0.2.0.dev0 must not read as
        # ahead of 0.2.0, or the release could not update what the branch wrote.
        from kilagen import cli
        self.assertEqual(cli._version_tuple("0.2.0.dev0"), (0, 2, 0))
        self.assertFalse(cli._version_tuple("0.2.0.dev0") > cli._version_tuple("0.2.0"))


if __name__ == "__main__":
    unittest.main()
