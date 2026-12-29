"""Reads the league's settings file.

A league's own files live in league/. Until league/league.toml exists, the demo league in demo/ is used.
Set LEAGUE_DIR to use another folder.
"""
import hashlib
import os
import tomllib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENDS = (0, 9999)


class Problem(Exception):
    """A failure that is safe to print."""


def folder():
    if os.environ.get("LEAGUE_DIR"):
        return Path(os.environ["LEAGUE_DIR"]).resolve()
    return ROOT / "league" if (ROOT / "league" / "league.toml").exists() else ROOT / "demo"


def version():
    """The project's version, like 1.2.0. CHANGELOG.md says what's in it."""
    return (ROOT / "scripts" / "version.txt").read_text(encoding="utf-8").strip()


def settings():
    path = folder() / "league.toml"
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise Problem(f"There is no {path.name} in {path.parent}.") from None
    except tomllib.TOMLDecodeError as e:
        raise Problem(f"{path.name} has a typing mistake: {e}") from None


def account(owner):
    """A short stand-in for a platform account ID, so the real one is never saved in the settings."""
    return hashlib.sha256(owner.strip("{}").lower().encode()).hexdigest()[:10]


def owner_of(team):
    return team.get("primaryOwner") or next(iter(team.get("owners") or []), None)


def name_teams(leagues, managers):
    """{season: {team id: manager name}} for every season.

    A [[managers]] entry wins, matched by account or by team number, for the seasons it covers.
    Everyone else gets their first name from the platform, plus a last initial if two people share it.
    """
    people = {}
    for season in sorted(leagues):
        for m in leagues[season].get("members", []):
            people[m["id"]] = m
    firsts = {i: (m.get("firstName") or m.get("displayName") or "").strip() for i, m in people.items()}
    owners = {owner_of(t) for g in leagues.values() for t in g["teams"]} - {None}
    shared = Counter(firsts.get(o, "").lower() for o in owners)

    def detected(team):
        owner = owner_of(team)
        first = firsts.get(owner)
        if not first:
            return team.get("name") or f"Team {team['id']}"
        last = (people[owner].get("lastName") or "").strip()
        return f"{first} {last[0]}" if shared[first.lower()] > 1 and last else first

    def pick(team, season):
        owner = owner_of(team)
        for m in managers:
            start, end = m.get("from", ENDS[0]), m.get("through", ENDS[1])
            mine = m["team"] == team["id"] if "team" in m else owner and m.get("account") == account(owner)
            if mine and start <= season <= end:
                return m["name"]
        return detected(team)

    out = {}
    for season, league in leagues.items():
        out[season] = {t["id"]: pick(t, season) for t in league["teams"]}
        twice = [n for n, count in Counter(out[season].values()).items() if count > 1]
        if twice:
            raise Problem(f"{season}: two teams are both named {twice[0]}. Give each its own name under [[managers]].")
    return out
