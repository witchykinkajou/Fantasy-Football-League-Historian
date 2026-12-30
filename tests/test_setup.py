# /// script
# requires-python = ">=3.11"
# dependencies = ["requests"]
# ///
"""Fill in the setup form in different ways and check the settings file that comes out. Nothing goes online.

uv run tests/test_setup.py
"""
import os
import sys
import tempfile
import tomllib
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import espn  # noqa: E402
import pull  # noqa: E402
import setup  # noqa: E402
from league import Problem  # noqa: E402

FAILED = []


def check(what, good):
    print(f"{'ok  ' if good else 'FAIL'} {what}")
    if not good:
        FAILED.append(what)


def refuses(what, call):
    try:
        with redirect_stdout(StringIO()):
            call()
        check(what, False)
    except Problem:
        check(what, True)


def fill(file, find=lambda *a: ("Their Name", 2019), **answers):
    with redirect_stdout(StringIO()):
        setup.main(answers, file, find)
    return tomllib.loads(file.read_text(encoding="utf-8"))


def main():
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "league.toml"
        got = fill(file, PLATFORM="Sleeper", LEAGUE_ID=" https://sleeper.com/leagues/123456789012345678/matchup ")["league"]
        check("Sleeper address, name from Sleeper", got == {"name": "Their Name", "platform": "sleeper", "id": "123456789012345678"})

        odd = 'Bob\'s "Big" \\ League 🏆 = [x] #1'
        file.write_text(file.read_text() + '\n[colors]\nprimary = "#112233"\n\n[[managers]]\nteam = 3\nname = "Sam"\n')
        got = fill(file, PLATFORM="Sleeper", LEAGUE_ID="123456789012345678", LEAGUE_NAME=odd, SITE_URL="https://a.b.workers.dev")
        check("second run keeps the other settings", got["colors"] == {"primary": "#112233"} and got["managers"] == [{"team": 3, "name": "Sam"}])
        check("odd characters in the name, and a site address", got["league"]["name"] == odd and got["league"]["url"] == "https://a.b.workers.dev")
        check("an empty name keeps the one already there", fill(file, PLATFORM="Sleeper", LEAGUE_ID="123456789012345678")["league"]["name"] == odd)
        check("a different league gets its own name", fill(file, PLATFORM="Sleeper", LEAGUE_ID="99")["league"]["name"] == "Their Name")

        file.unlink()
        got = fill(file, PLATFORM="ESPN", LEAGUE_ID="https://fantasy.espn.com/football/league?leagueId=4242&seasonId=2025")["league"]
        check("ESPN address, first season from ESPN", (got["id"], got["first_season"]) == ("4242", 2019) and "last_season" not in got)
        check("first season typed in", fill(file, PLATFORM="ESPN", LEAGUE_ID="4242", FIRST_SEASON="2022")["league"]["first_season"] == 2022)
        example = (ROOT / "league" / "league.example.toml").read_text(encoding="utf-8")
        file.write_text(example, encoding="utf-8")
        got = fill(file, PLATFORM="Sleeper", LEAGUE_ID="55", LEAGUE_NAME="New")
        check("works on a copy of the example file", got["league"]["id"] == "55" and got["last_place"] == tomllib.loads(example)["last_place"])

        before = file.read_text()
        refuses("not a league ID", lambda: fill(file, PLATFORM="Sleeper", LEAGUE_ID="my league"))
        refuses("a season that isn't a year", lambda: fill(file, PLATFORM="ESPN", LEAGUE_ID="1", FIRST_SEASON="last year"))
        refuses("a site address with more in it", lambda: fill(file, PLATFORM="ESPN", LEAGUE_ID="1", SITE_URL='https://x.dev/"><b>'))
        check("a refused form changes nothing", file.read_text() == before)
        refuses("a league Sleeper doesn't have", lambda: setup.look_up("sleeper", "1", get=lambda path: None))

    # The Cloudflare project is named after the copy on GitHub, once
    with tempfile.TemporaryDirectory() as tmp:
        file, cloudflare, summary = (Path(tmp) / f for f in ("league.toml", "wrangler.jsonc", "summary.md"))
        original = (ROOT / "wrangler.jsonc").read_text(encoding="utf-8")

        def set_up(repository, again=False):
            if not again:
                file.unlink(missing_ok=True)
                cloudflare.write_text(original, encoding="utf-8")
            summary.unlink(missing_ok=True)
            with redirect_stdout(StringIO()):
                setup.main({"PLATFORM": "Sleeper", "LEAGUE_ID": "55", "GITHUB_REPOSITORY": repository, "GITHUB_STEP_SUMMARY": str(summary)},
                           file, lambda *a: ("L", None), cloudflare)
            return cloudflare.read_text(encoding="utf-8")
        check("the site is named after the copy, and nothing else changes",
              set_up("sam/sunday-legends") == original.replace('"name": "league-history"', '"name": "sunday-legends"') != original)
        check("the setup run says which name to use", "`sunday-legends`" in summary.read_text(encoding="utf-8"))
        check("running the form again keeps the site's name", '"name": "sunday-legends"' in set_up("sam/renamed", again=True))
        check("a name Cloudflare wouldn't take is cleaned up", '"name": "the-big-league-2"' in set_up("sam/The_Big.League--2-"))
        check("a very long name is cut to fit", f'"name": "{"a" * 63}"' in set_up("sam/" + "a" * 90))
        check("the usual name still works", set_up("sam/league-history") == original)
        file.unlink()
        cloudflare.write_text(original.replace("league-history", "my-pick", 1), encoding="utf-8")
        with redirect_stdout(StringIO()):
            setup.main({"PLATFORM": "Sleeper", "LEAGUE_ID": "55", "GITHUB_REPOSITORY": "sam/other"}, file, lambda *a: ("L", None), cloudflare)
        check("a name someone already picked stays", '"name": "my-pick"' in cloudflare.read_text(encoding="utf-8"))

    now, asked = espn.current_season(), []

    def ask(league_id, season, *rest):
        asked.append(season)
        if season == now:
            raise espn.Missing("not there")
        return {"seasonId": season, "settings": {"name": "E"}, "status": {"previousSeasons": [2015, 2017, 2020, 2021]}}
    check("ESPN league not renewed yet, and seasons before 2018 left out", setup.look_up("espn", "1", ask=ask) == ("E", 2020) and asked == [now, now - 1])

    # Downloading: a season that isn't there yet is skipped only when it's the newest one
    def fetch(league_id, season, cookies, views, week, name, only=None):
        if season in gone:
            raise espn.Missing("not there")
        saved.add(season)
        return {"status": {"latestScoringPeriod": 1, "finalScoringPeriod": 17}}
    pull.fetch, gone, saved = fetch, {now}, set()
    with redirect_stdout(StringIO()):
        pull.pull_espn({"id": 1, "first_season": now - 2}, [])
    check("newest season skipped until the league is renewed", saved == {now - 2, now - 1})
    gone = {now - 1}
    refuses("a missing season in the middle stops the download", lambda: pull.pull_espn({"id": 1, "first_season": now - 2}, []))

    os.environ.update(ESPN_S2="abc%2Bdef", SWID="1234-5678")
    check("cookies from GitHub's secrets", espn.load_cookies(Path("/nowhere/.env")) == {"espn_s2": "abc%2Bdef", "SWID": "{1234-5678}"})
    os.environ["SWID"] = ""
    refuses("only one of the two cookies", lambda: espn.load_cookies(Path("/nowhere/.env")))
    os.environ["ESPN_S2"] = ""
    check("no cookies is fine for a public league", espn.load_cookies(Path("/nowhere/.env")) is None)
    return bool(FAILED)


if __name__ == "__main__":
    sys.exit(main())
