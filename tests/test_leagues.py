# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow", "pillow-heif", "playwright==1.56.0"]
# ///
"""Make up leagues of many shapes, run each through every script, then open every page.

uv run tests/test_leagues.py
Needs a browser: uv run --with playwright==1.56.0 playwright install chromium, or set CHROMIUM to one you have.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LEAGUES = {
    "standard, ten teams": [],
    "first season, week 1 done": ["--first", "2026", "--through", "1"],
    "first season, finished": ["--first", "2026", "--through", "99"],
    "two seasons": ["--first", "2025"],
    "between seasons": ["--first", "2023", "--through", "99"],
    "four teams": ["--teams", "4", "--first", "2023"],
    "nine teams, weekly byes": ["--teams", "9", "--first", "2023"],
    "twenty teams, six in the playoffs": ["--teams", "20", "--first", "2024", "--playoffs", "6"],
    "superflex": ["--teams", "12", "--shape", "superflex", "--first", "2023"],
    "every page hidden, everything else set": ["--first", "2024"],
    "defensive players": ["--teams", "12", "--shape", "defense", "--first", "2023", "--playoffs", "6"],
}
SETTINGS = '[league]\nname = "Test </script> & League"\nplatform = "demo"\ntagline = "\\"Quotes\\" & <b>tags</b>"\n'
FULL = """commissioner = "Avery"
[last_place]
name = "Sacko"
rule = "none"
results = {2024 = "Blake"}
[[managers]]
team = 3
name = "Casey & Sam"
from = 2025
nicknames = ["Case"]
[[rivalries]]
managers = ["Avery", "Blake"]
called = "Ave"
story = "Bad trade."
[headlines]
champion = "{name} has the belt"
[pages]
press_box = true
hide = ["years", "all", "radar", "playoffs", "draft", "waivers", "luck", "rivals", "deals", "managers"]
[lore]
text = "Once upon a time."
punishments = {2024 = "Wore the hat"}
sections = [{title = "Draft night", text = "Somewhere"}]
"""
BROKEN = ["undefined", "NaN", "Infinity", "[object", "{{"]


def run(script, env, *args):
    r = subprocess.run([sys.executable, ROOT / "scripts" / script, *args], env=env, capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(f"{script} failed:\n{r.stdout[-1500:]}{r.stderr[-1500:]}")


def look(browser, dist, least):
    problems = []
    for width in (1300, 390):
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.on("pageerror", lambda e: problems.append(f"page error: {e.message}"))
        page.route("https://**", lambda r: r.abort())  # fonts aren't needed here
        page.goto((dist / "index.html").as_uri())
        page.set_default_timeout(5000)
        if problems:
            return problems
        tabs = page.eval_on_selector_all("#tabs a", "a => a.map(x => x.hash)")
        if len(tabs) < least:
            problems.append(f"only {len(tabs)} tabs")
        for tab in tabs:
            page.evaluate("h => { location.hash = h }", tab)
            page.wait_for_selector(f"#s-{tab[1:]}.on")
            for when in ("now", "all"):
                button = page.locator(f"main > section.on [data-when={when}]")
                if button.count():
                    button.first.click()
                text = page.inner_text("body")
                problems += [f"{tab} at {width} wide shows {b}" for b in BROKEN if b in text]
            if page.evaluate("document.documentElement.scrollWidth > innerWidth + 1"):
                problems.append(f"{tab} is wider than a {width} screen")
        page.close()
    return problems


def try_league(name, league, options):
    full = name.startswith("every page hidden")
    (league / "league.toml").write_text(SETTINGS + (FULL if full else ""))
    env = {**os.environ, "LEAGUE_DIR": str(league), "RAW_DIR": str(league / "raw"), "DIST_DIR": str(league / "dist")}
    try:
        run("demo.py", env, *options)
        for script in ("check.py", "stats.py", "build.py"):
            run(script, env)
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            return look(browser, league / "dist", 3 if full else 10)
    except (AssertionError, Error) as e:
        return [str(e)]


def main():
    failed = 0
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(os.cpu_count()) as pool:
        folders = [Path(tempfile.mkdtemp(dir=tmp)) for _ in LEAGUES]
        for name, problems in zip(LEAGUES, pool.map(try_league, LEAGUES, folders, LEAGUES.values())):
            failed += bool(problems)
            print(f"{'FAIL' if problems else 'ok  '} {name}")
            for x in dict.fromkeys(problems):
                print("     " + x)
    print(f"{len(LEAGUES) - failed} of {len(LEAGUES)} leagues passed")
    return failed


if __name__ == "__main__":
    sys.exit(bool(main()))
