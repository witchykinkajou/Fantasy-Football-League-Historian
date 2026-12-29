# /// script
# requires-python = ">=3.11"
# ///
"""Update a made-up copy from a made-up project, and check that only the right files change. Nothing goes online.

uv run tests/test_latest.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FAILED = []


def check(what, good):
    print(f"{'ok  ' if good else 'FAIL'} {what}")
    if not good:
        FAILED.append(what)


def git(where, *args):
    return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args], cwd=where,
                          capture_output=True, text=True, check=True).stdout


def write(where, files):
    for name, text in files.items():
        (where / name).parent.mkdir(parents=True, exist_ok=True)
        (where / name).write_text(text, encoding="utf-8")


def save(where, what):
    git(where, "add", "-A")
    git(where, "commit", "-qm", what)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        project, home, copy, summary = tmp / "project", tmp / "home.git", tmp / "copy", tmp / "summary.md"
        tracked = git(ROOT, "ls-files", "-co", "--exclude-standard").splitlines()
        for name in tracked:
            if (ROOT / name).is_file():
                (project / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / name, project / name)
        write(project, {"site/old.js": "old"})
        git(project, "init", "-qb", "main")
        save(project, "Start")
        git(project, "branch", "release")

        # A copy made from the template has the same files and a history of its own
        shutil.copytree(project, copy, ignore=shutil.ignore_patterns(".git"))
        mine = {"league/league.toml": '[league]\nname = "Mine"\n', "league/stats.json": '{"mine": 1}', "league/photos/Sam.jpg": "me",
                "wrangler.jsonc": '{"name": "my-own"}'}
        write(copy, mine)
        git(copy, "init", "-qb", "main")
        save(copy, "Mine")
        subprocess.run(["git", "clone", "-q", "--bare", copy, home], check=True)
        git(copy, "remote", "add", "origin", str(home))
        git(copy, "fetch", "-q")
        git(copy, "branch", "-u", "origin/main")

        def update(url=project):
            summary.unlink(missing_ok=True)
            env = {**os.environ, "PROJECT_URL": str(url), "GITHUB_STEP_SUMMARY": str(summary)}
            env.pop("LEAGUE_DIR", None)
            r = subprocess.run([sys.executable, "scripts/latest.py"], cwd=copy, env=env, capture_output=True, text=True)
            return r.returncode, summary.read_text(encoding="utf-8") if summary.exists() else r.stderr

        code, text = update()
        check("a copy that's up to date stays the same", code == 0 and "already on it" in text and not git(copy, "status", "--porcelain"))

        write(project, {"site/index.html": "new page", "site/new.js": "new", "scripts/update.py": "new", "scripts/version.txt": "9.1.0", "CHANGELOG.md": "new", "wrangler.jsonc": "theirs", "league/README.md": "new",
                        "league/league.toml": "theirs", "league/photos/Sam.jpg": "theirs", ".github/workflows/update.yml": "new", ".github/workflows/test.yml": "new"})
        (project / "site" / "old.js").unlink()
        save(project, "Next")
        code, text = update()
        check("a change that hasn't been released is left alone", code == 0 and "already on it" in text)

        git(project, "branch", "-f", "release", "main")
        old_flow = (copy / ".github/workflows/update.yml").read_text()
        code, text = update()
        check("a new release comes in, and the update names it", code == 0 and "9.1.0, updated 7 files" in text
              and (copy / "site/index.html").read_text() == "new page" and (copy / "site/new.js").exists() and not (copy / "site/old.js").exists())
        check("settings, stats, photos and wrangler.jsonc stay", all((copy / f).read_text() == t for f, t in mine.items()))
        check("GitHub's own files stay, and the update says so", (copy / ".github/workflows/update.yml").read_text() == old_flow
              and "blob/release/.github/workflows/update.yml" in text and "test.yml" not in text)

        write(copy, {"league/stats.json": '{"mine": 2}'})
        shutil.copy(ROOT / "scripts/save.sh", copy / "scripts/save.sh")
        subprocess.run(["sh", "scripts/save.sh", "Update the league"], cwd=copy, check=True, capture_output=True)
        sent = git(home, "show", "--name-only", "--format=", "main").split()
        check("the new version is saved together with the stats", {"site/index.html", "site/old.js", "league/stats.json"} <= set(sent)
              and not any(f.startswith(".github") or f == "wrangler.jsonc" for f in sent))

        code, text = update(tmp / "nowhere")
        check("scores still update when the project can't be reached", code == 0 and "Couldn't get" in text and not git(copy, "status", "--porcelain"))

        write(copy, {"site/index.html": "half done"})
        code, text = update()
        check("unsaved changes are never replaced", code != 0 and (copy / "site/index.html").read_text() == "half done")

        write(copy, {"league/league.toml": '[league]\nname = "Mine"\nauto_update = false\n', "site/index.html": "my own page"})
        save(copy, "Own page")
        code, text = update()
        check("automatic updates can be turned off", code == 0 and "are off" in text and (copy / "site/index.html").read_text() == "my own page")
    return bool(FAILED)


if __name__ == "__main__":
    sys.exit(main())
