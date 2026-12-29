# /// script
# requires-python = ">=3.11"
# ///
"""Print the release notes for the version in version.txt, taken from CHANGELOG.md. Stops if the two don't match.

uv run scripts/release.py

GitHub runs this on every pull request, and again to write the release once a new version is on main.
"""
import re
import sys

from league import ROOT, Problem, version


def notes(changelog, number):
    """What CHANGELOG.md says about a version. It has to be the newest one there, under "Next" if that's used."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", number):
        raise Problem(f'"{number}" in scripts/version.txt isn\'t a version. Use three numbers, like 1.2.0.')
    parts = re.split(r"^## (.+)\n", changelog, flags=re.M)[1:]
    versions = [(name.strip(), text.strip()) for name, text in zip(parts[::2], parts[1::2]) if name.strip() != "Next"]
    if not versions or versions[0][0] != number:
        raise Problem(f"scripts/version.txt says {number}, but the newest version in CHANGELOG.md is {versions[0][0] if versions else 'missing'}.")
    if not versions[0][1]:
        raise Problem(f"CHANGELOG.md doesn't say what's in {number}.")
    # GitHub keeps every line break in a release, so put wrapped lines back together
    return re.sub(r"(?<=\S)\n(?: {2})?(?=[^\s\-#|>])", " ", versions[0][1])


if __name__ == "__main__":
    try:
        print(notes((ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), version()))
    except Problem as problem:
        sys.exit(f"STOPPED: {problem}")
