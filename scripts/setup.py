# /// script
# requires-python = ">=3.11"
# dependencies = ["requests"]
# ///
"""Fill in league/league.toml from the "Set up my league" form on GitHub.

The form's answers arrive as environment variables: PLATFORM, LEAGUE_ID, LEAGUE_NAME, FIRST_SEASON and SITE_URL.
On your own computer, copying league/league.example.toml does the same job. Running this again only changes
those answers, so anything else in the file stays.

The first time, it also names the site after this copy on GitHub, because Cloudflare needs the two names to match.
"""
import json
import os
import re
import sys
import tomllib

import sleeper
from espn import current_season, fetch, load_cookies
from league import ROOT, Problem

FILE = ROOT / "league" / "league.toml"
CLOUDFLARE = ROOT / "wrangler.jsonc"
DEFAULT_NAME = "league-history"
START = """# Your league's settings. Everything you can change is explained in league.example.toml.
# Saving a change here updates the site on its own.

[league]
"""


def find_id(text, platform):
    """The league's number, from the number itself or from any of the league's web addresses."""
    text = text.strip()
    found = re.search(r"leagueId=(\d+)", text) or re.search(r"leagues?/(\d+)", text) or re.fullmatch(r"(\d+)", text)
    if not found:
        where = "after leagueId=" if platform == "espn" else "after /leagues/"
        raise Problem(f"That doesn't look like a league ID. It's the number {where} in your league's web address.")
    return found[1]


def look_up(platform, league_id, get=sleeper.web, ask=fetch):
    """(the league's name, its first season) from the platform. Sleeper finds its own seasons."""
    if platform == "sleeper":
        league = get(f"/league/{league_id}")
        if not league:
            raise Problem(f"Sleeper has no league with the ID {league_id}. Check the number.")
        return league.get("name"), None
    cookies, now = load_cookies(ROOT / ".env"), current_season()
    try:
        league = ask(league_id, now, cookies, ["mSettings", "mStatus"], None, "league")
    except Problem:  # not renewed for this season yet
        league = ask(league_id, now - 1, cookies, ["mSettings", "mStatus"], None, "league")
    years = [y for y in league.get("status", {}).get("previousSeasons", []) if y >= 2018]
    return league.get("settings", {}).get("name"), min(years, default=league.get("seasonId", now))


def fill_in(text, answers):
    """Set each answer under [league], and leave every other line alone."""
    head, _, rest = text.partition("[league]\n")
    end = re.search(r"(?m)^\s*\[", rest)
    mine, after = (rest[:end.start()], rest[end.start():]) if end else (rest, "")
    for key, value in answers.items():
        line = f"{key} = {json.dumps(value, ensure_ascii=False)}"
        mine, changed = re.subn(rf"(?m)^{key}\s*=.*$", lambda m: line, mine)
        if not changed:
            mine = mine.rstrip("\n") + ("\n" if mine.strip() else "") + line + "\n" + ("\n" if after else "")
    return f"{head}[league]\n{mine}{after}"


def name_site(repository, file):
    """Name the Cloudflare project after this copy, unless someone already picked a name. Returns the name it has now."""
    text = file.read_text(encoding="utf-8")
    now = re.search(r'(?m)^(\s*"name":\s*")([^"]*)"', text)
    # Cloudflare takes lowercase letters, numbers and dashes, and the name has to fit in a web address
    wanted = re.sub(r"[^a-z0-9]+", "-", repository.rpartition("/")[2].lower())[:63].strip("-")
    if not now or not wanted or now[2] != DEFAULT_NAME:
        return now[2] if now else ""
    file.write_text(text[:now.start(2)] + wanted + text[now.end(2):], encoding="utf-8")
    return wanted


def main(env=os.environ, file=FILE, find=look_up, cloudflare=CLOUDFLARE):
    def answer(key):
        return (env.get(key) or "").strip()
    platform = answer("PLATFORM").lower()
    if platform not in ("espn", "sleeper"):
        raise Problem("Pick Sleeper or ESPN.")
    league_id, first, url = find_id(answer("LEAGUE_ID"), platform), answer("FIRST_SEASON"), answer("SITE_URL")
    if first and not re.fullmatch(r"20\d\d", first):
        raise Problem("The first season should be a year, like 2021.")
    if url and not re.fullmatch(r"https://[\w.-]+/?", url):
        raise Problem("The site address should look like https://league-history.your-name.workers.dev")
    first_time = not file.exists()
    text = START if first_time else file.read_text(encoding="utf-8")
    try:
        old = tomllib.loads(text).get("league", {}) if file.exists() else {}
    except tomllib.TOMLDecodeError as e:
        raise Problem(f"{file.name} has a typing mistake, so it was left alone: {e}") from None
    if file.exists() and "[league]\n" not in text:
        raise Problem(f"{file.name} has no [league] line on its own, so it was left alone.")
    theirs, began = find(platform, league_id)
    same = (old.get("platform"), str(old.get("id"))) == (platform, league_id)
    name = answer("LEAGUE_NAME") or (same and old.get("name")) or (theirs or "").strip()
    if not name:
        raise Problem("Type a name for your league.")
    answers = {"name": name, "platform": platform, "id": league_id}
    if first or (platform == "espn" and not (same and "first_season" in old)):
        answers["first_season"] = int(first or began)
    elif not same and "first_season" in old:
        answers["first_season"] = 0  # a different Sleeper league: get every season again
    if url:
        answers["url"] = url
    file.write_text(fill_in(text, answers), encoding="utf-8")
    tomllib.loads(file.read_text(encoding="utf-8"))
    print(f"Saved the settings for {name}")
    # Later runs leave the name alone, so a site that's already online keeps its address
    if first_time and answer("GITHUB_REPOSITORY"):
        site = name_site(answer("GITHUB_REPOSITORY"), cloudflare)
        if site and answer("GITHUB_STEP_SUMMARY"):
            with open(answer("GITHUB_STEP_SUMMARY"), "a", encoding="utf-8") as f:
                f.write(f"✅ **Project name for Cloudflare:** `{site}`\n\n")


if __name__ == "__main__":
    try:
        main()
    except Problem as problem:
        sys.exit(f"STOPPED: {problem}")
