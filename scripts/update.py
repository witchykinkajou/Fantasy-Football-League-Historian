# /// script
# requires-python = ">=3.11"
# ///
"""Do everything in order: download the league, check it, work out the stats and build the site.

uv run scripts/update.py

GitHub runs this after setup, after a change to league.toml, and every week in the season.
A difference from the platform's standings is worth a look, but it doesn't stop the update. Anything else that fails does.
"""
import os
import subprocess
import sys

from league import ROOT

STEPS = {"pull": "Download the league", "check": "Compare with the platform's standings", "stats": "Work out the stats", "build": "Build the site"}


def run(name):
    """(whether it finished, whether it found something worth a look, what it printed)"""
    r = subprocess.run(["uv", "run", str(ROOT / "scripts" / f"{name}.py")], capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    text = r.stdout + r.stderr
    stopped = r.returncode and (name in ("pull", "build") or "STOPPED:" in text or "Traceback" in text)
    return not stopped, bool(r.returncode), text


def main():
    notes, failed = [], False
    for name, title in STEPS.items():
        print(f"\n== {title}", flush=True)
        finished, look, text = run(name)
        print(text, flush=True)
        if not finished:
            why = next((line.partition("STOPPED:")[2].strip() for line in text.splitlines() if "STOPPED:" in line), "Something unexpected went wrong.")
            notes.append(f"❌ **{title}:** {why}")
            failed = True
            break
        found = [line.strip() for line in text.splitlines() if line.strip().startswith(("PROBLEM:", "WARNING:"))]
        notes.append(f"⚠️ **{title}:** finished, with {len(found) or 'some'} things to look at" if look else f"✅ **{title}**")
        notes += [f"   - {line.partition(':')[2].strip()}" for line in found[:10]]
        notes += [f"   - {line.replace('TEAM NUMBERS', 'Team numbers', 1)}" for line in text.splitlines() if line.startswith("TEAM NUMBERS")]
    notes.append("\nNothing on the site changed." if failed else "\nCloudflare puts this online a minute or two after it's saved, once your copy is connected.")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("\n".join(notes) + "\n")
    return failed


if __name__ == "__main__":
    sys.exit(main())
