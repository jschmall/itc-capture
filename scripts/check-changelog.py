#!/usr/bin/env python3
"""Check CHANGELOG.md against the version tags and KIT in capture.py. The rules are in CLAUDE.md, "Changelog".

    scripts/check-changelog.py            # this repository
    scripts/check-changelog.py --root DIR

It fails when a version tag has no section, when the newest section and KIT do not agree, when a group name is not
allowed, or when a version has no valid date. A newest section without a tag is correct: the tag comes last. Before the
first version there is only "Unreleased", and that is correct too.
It needs the git tags: in a shallow clone, run `git fetch --tags` first. Adapted from the script of fredhub.
"""
import argparse
import datetime
import pathlib
import re
import subprocess
import sys

GROUPS = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")
VERSION = r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?"
TAG = re.compile(rf"v({VERSION})")
SECTION = re.compile(rf"\[({VERSION})\](?: - (\S+))?")


def parse(text):
    """The versions of the changelog in file order, and the errors in its headings."""
    versions, errors = [], []
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("### "):
            group = line[4:].strip()
            if group not in GROUPS:
                errors.append(f"line {n}: group \"{group}\" is not allowed (use {', '.join(GROUPS)})")
        elif line.startswith("## "):
            title = line[3:].strip()
            if title in ("Unreleased", "[Unreleased]"):
                if versions:
                    errors.append(f"line {n}: \"Unreleased\" must come before all versions")
                continue
            m = SECTION.fullmatch(title)
            if not m:
                errors.append(f"line {n}: \"{title}\" is not \"[X.Y.Z] - YYYY-MM-DD\"")
                continue
            version, date = m.groups()
            if version in versions:
                errors.append(f"line {n}: version {version} has two sections")
            versions.append(version)
            if date is None:
                errors.append(f"line {n}: version {version} has no date")
            elif not valid_date(date):
                errors.append(f"line {n}: version {version}: \"{date}\" is not a date (YYYY-MM-DD)")
    return versions, errors


def valid_date(text):
    try:
        return datetime.date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def kit_version(text):
    """The value of KIT in capture.py, read as text: the script does not run."""
    m = re.search(r'^KIT = "([^"]*)"', text, re.M)
    return m[1] if m else None


def check(changelog, capture, tags):
    versions, errors = parse(changelog)
    tagged = [m[1] for t in tags if (m := TAG.fullmatch(t))]
    if len(versions) > 1 and not tagged:
        errors.append("this clone has no version tags: run `git fetch --tags`")
    errors += [f"tag v{v} has no section" for v in tagged if v not in versions]
    kit = kit_version(capture)
    if kit is None:
        errors.append("capture.py has no KIT version")
    elif not re.fullmatch(VERSION, kit):
        errors.append(f"KIT in capture.py is \"{kit}\", not X.Y.Z")
    elif versions and versions[0] != kit:
        errors.append(f"KIT in capture.py is {kit}, but the newest section is {versions[0]}")
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=pathlib.Path, default=pathlib.Path(__file__).resolve().parent.parent)
    root = ap.parse_args().root
    tags = subprocess.run(["git", "-C", str(root), "tag", "--list", "v*", "--sort=v:refname"],
                          check=True, capture_output=True, text=True).stdout.split()
    errors = check((root / "CHANGELOG.md").read_text("utf-8"), (root / "capture.py").read_text("utf-8"), tags)
    for e in errors:
        print(f"CHANGELOG: {e}", file=sys.stderr)
    if errors:
        return 1
    count = sum(bool(TAG.fullmatch(t)) for t in tags)
    print(f"CHANGELOG: correct, {count} version tags" if count else "CHANGELOG: correct, no version tag yet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
