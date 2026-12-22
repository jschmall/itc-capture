#!/usr/bin/env python3
"""Tests of check-changelog.py. Each test makes a small git repository in a temporary folder."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent / "check-changelog.py"
CAPTURE = 'import os\n\nKIT = "0.2.0"  # the version\nOUT = "/captures"\n'
UNRELEASED = "# Changelog\n\n## [Unreleased]\n\nThe first version.\n\n### Added\n- A thing.\n"
GOOD = """# Changelog

## [Unreleased]

## [0.2.0] - 2026-01-02

The second version.

### Added
- A thing.

### Fixed
- Another thing.

## [0.1.0] - 2026-01-01

The first version.

[Unreleased]: https://example.org/compare/v0.2.0...HEAD
"""


class CheckChangelog(unittest.TestCase):
    def run_check(self, changelog=GOOD, capture=CAPTURE, tags=("v0.1.0", "v0.2.0")):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            (root / "CHANGELOG.md").write_text(changelog, "utf-8")
            (root / "capture.py").write_text(capture, "utf-8")
            git = ["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@example.org",
                   "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]
            subprocess.run([*git, "init", "-q"], check=True)
            subprocess.run([*git, "add", "."], check=True)
            subprocess.run([*git, "commit", "-q", "-m", "x"], check=True)
            for t in tags:
                subprocess.run([*git, "tag", "-a", t, "-m", t], check=True)
            r = subprocess.run([sys.executable, str(SCRIPT), "--root", d], capture_output=True, text=True)
            return r.returncode, r.stderr

    def assert_fails(self, message, **kw):
        code, err = self.run_check(**kw)
        self.assertEqual(code, 1, err)
        self.assertIn(message, err)
        self.assertEqual(len(err.splitlines()), 1, err)

    def test_good(self):
        self.assertEqual(self.run_check(), (0, ""))

    def test_release_before_its_tag(self):
        self.assertEqual(self.run_check(tags=("v0.1.0",)), (0, ""))

    def test_other_tags_are_ignored(self):
        self.assertEqual(self.run_check(tags=("v0.1.0", "v0.2.0", "vendor-1", "test")), (0, ""))

    def test_tag_without_section(self):
        self.assert_fails("tag v0.1.5 has no section", tags=("v0.1.0", "v0.1.5", "v0.2.0"))

    def test_kit_is_newer(self):
        self.assert_fails("KIT in capture.py is 0.3.0, but the newest section is 0.2.0",
                          capture=CAPTURE.replace("0.2.0", "0.3.0"))

    def test_section_is_newer(self):
        self.assert_fails("KIT in capture.py is 0.2.0, but the newest section is 0.3.0",
                          changelog=GOOD.replace("## [0.2.0]", "## [0.3.0] - 2026-01-03\n\n## [0.2.0]"))

    def test_group_name(self):
        self.assert_fails('group "Docs" is not allowed', changelog=GOOD.replace("### Added", "### Docs"))

    def test_date_is_missing(self):
        self.assert_fails("version 0.1.0 has no date", changelog=GOOD.replace(" - 2026-01-01", ""))

    def test_date_is_not_valid(self):
        self.assert_fails("is not a date", changelog=GOOD.replace("2026-01-01", "2026-02-30"))

    def test_heading_without_brackets(self):
        self.assert_fails("is not \"[X.Y.Z] - YYYY-MM-DD\"",
                          changelog=GOOD + "\n## 0.0.9 - 2025-12-31\n")

    def test_two_sections(self):
        self.assert_fails("version 0.1.0 has two sections", changelog=GOOD + "\n## [0.1.0] - 2026-01-01\n")

    def test_unreleased_is_first(self):
        self.assert_fails("must come before all versions", changelog=GOOD + "\n## [Unreleased]\n")

    def test_before_the_first_version(self):
        self.assertEqual(self.run_check(changelog=UNRELEASED, tags=()), (0, ""))

    def test_first_version_before_its_tag(self):
        first = UNRELEASED.replace("## [Unreleased]", "## [Unreleased]\n\n## [0.2.0] - 2026-01-02")
        self.assertEqual(self.run_check(changelog=first, tags=()), (0, ""))

    def test_tag_but_only_unreleased(self):
        self.assert_fails("tag v0.2.0 has no section", changelog=UNRELEASED, tags=("v0.2.0",))

    def test_tags_are_not_fetched(self):
        self.assert_fails("no version tags", tags=())

    def test_kit_is_missing(self):
        self.assert_fails("capture.py has no KIT version", capture="OUT = 1\n")

    def test_kit_is_not_a_version(self):
        self.assert_fails('KIT in capture.py is "1", not X.Y.Z', changelog=UNRELEASED, tags=(),
                          capture=CAPTURE.replace("0.2.0", "1"))


if __name__ == "__main__":
    unittest.main()
