# /// script
# requires-python = ">=3.11"
# ///
"""Bring this copy up to the project's latest release. The weekly update runs it first.

Everything outside league/ is the project's, so it's replaced. These are never touched: your settings, stats and photos,
wrangler.jsonc, and .github/workflows, which GitHub doesn't let its own updates change. To stay on the version you
have, put auto_update = false under [league] in league.toml.

The changes are only staged. The update saves them together with the new stats, so if anything fails, nothing changes.
"""
import os
import subprocess
import sys

from league import ROOT, Problem, settings, version

PROJECT = "witchykinkajou/Fantasy-Football-League-Historian"
FROM = os.environ.get("PROJECT_URL") or f"https://github.com/{PROJECT}"
# This branch moves to each new version once it has passed every test
BRANCH = "release"
THEIRS = ["site", "scripts", "src", "migrations", "demo", "tests", "docs", "README.md", "CHANGELOG.md", "LICENSE", ".gitignore", ".env.example",
          "league/README.md", "league/league.example.toml"]
BY_HAND = ".github/workflows"
NOT_FOR_COPIES = [".github/workflows/test.yml"]  # only runs in the project itself


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise Problem(f"git {args[0]} said: {(r.stderr.strip().splitlines() or ['nothing'])[-1]}")
    return r.stdout


def files(version, *paths):
    return git("ls-tree", "-r", "--name-only", version, "--", *paths).splitlines()


def latest():
    """One line on what happened, for the person reading the update."""
    if settings().get("league", {}).get("auto_update", True) is False:
        return "Automatic updates are off in league.toml, so this copy stays on the version it has."
    if git("status", "--porcelain", "--untracked-files=no").strip():
        raise Problem("There are changes here that aren't saved in git, so nothing was replaced.")
    try:
        # The project is public. The empty setting keeps this copy's own GitHub login out of the request.
        git("-c", "http.https://github.com/.extraheader=", "fetch", "--quiet", "--depth", "1", FROM, BRANCH)
    except Problem as e:
        return f"⚠️ Couldn't get the latest version, so this update used the one already here. {e}"
    new = git("rev-parse", "FETCH_HEAD").strip()
    there = files(new, *THEIRS)
    if "scripts/update.py" not in there or "site/index.html" not in there:
        raise Problem("The latest version looks incomplete, so nothing was replaced.")
    gone = sorted(set(files("HEAD", *THEIRS)) - set(there))
    if gone:
        git("rm", "--quiet", "--", *gone)
    git("checkout", new, "--", *there)
    count = len(git("diff", "--cached", "--name-only").splitlines())
    note = f"✅ **Latest version:** {version()}, {f'updated {count} files' if count else 'already on it'}"
    late = [f for f in files(new, BY_HAND) if f not in NOT_FOR_COPIES and subprocess.run(["git", "diff", "--quiet", "HEAD", new, "--", f], cwd=ROOT).returncode]
    if late:
        note += "\n   - GitHub only lets you change these yourself. Copy the new text over the old: " + ", ".join(
            f"[{f}](https://github.com/{PROJECT}/blob/{BRANCH}/{f})" for f in late)
    return note


if __name__ == "__main__":
    try:
        line = latest()
    except Problem as problem:
        sys.exit(f"STOPPED: {problem}")
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(line + "\n\n")
