# /// script
# requires-python = ">=3.11"
# ///
"""Check the seasons saved by pull.py. Works offline from data/raw.

For every season: records and points rebuilt from each game must match ESPN's
standings, starters must add up to ESPN's team score every finished week, and
every rostered player needs a known way he was acquired.
"""
import sys
from collections import Counter

from espn import NOT_STARTING, compare_labels, load, merge_log, saved_seasons, week_points, weeks, who_had_whom


def close(a, b):
    return abs(a - b) <= 0.02


def standings(league, done):
    """Rebuild regular season records from games and compare. Returns problems."""
    last_regular = league["settings"]["scheduleSettings"]["matchupPeriodCount"]
    periods = league["settings"]["scheduleSettings"]["matchupPeriods"]
    unfinished = {int(p) for p, w in periods.items() if max(w) > done}
    mine = {t["id"]: Counter() for t in league["teams"]}
    for g in league["schedule"]:
        if g["matchupPeriodId"] > last_regular or "away" not in g or "home" not in g:
            continue
        if g.get("winner") not in ("HOME", "AWAY", "TIE"):
            if g["matchupPeriodId"] in unfinished:
                continue
            return [f"regular season game {g['id']} has no result"]
        for me, them, side in (("home", "away", "HOME"), ("away", "home", "AWAY")):
            r = mine[g[me]["teamId"]]
            r["wins" if g["winner"] == side else "ties" if g["winner"] == "TIE" else "losses"] += 1
            r["pointsFor"] += g[me]["totalPoints"]
            r["pointsAgainst"] += g[them]["totalPoints"]
            better = g[me]["totalPoints"] - g[them]["totalPoints"]
            if (g["winner"] == side and better < 0) or (g["winner"] == "TIE" and not close(better, 0)):
                r["odd results"] += 1
    problems = []
    for t in league["teams"]:
        espn, r = t["record"]["overall"], mine[t["id"]]
        for k in ("wins", "losses", "ties", "pointsFor", "pointsAgainst"):
            if not close(espn[k], r[k]):
                problems.append(f"team {t['id']} {k}: games give {r[k]:.2f}, ESPN standings say {espn[k]:.2f}")
        if r["odd results"]:
            problems.append(f"team {t['id']}: {r['odd results']} result(s) don't match the scores")
    return problems


def check_season(season):
    league, latest = load(season, "league"), load(season, "latest")
    last, done, _ = weeks(league)
    print(f"\n{season}: weeks 1 to {done} finished")
    problems = standings(league, done)
    print(f"  Standings: {f"all {len(league['teams'])} teams match" if not problems else 'see problems'}")

    log = merge_log(load(season, f"moves{w:02}") for w in range(0, last + 1))
    known, holder, found = who_had_whom(log, lambda w: load(season, f"roster{w:02}"), last)
    print(f"  Traded players ESPN's log left out, found by comparing rosters: {len(found)}")
    official = {}
    for g in league["schedule"]:
        for side in ("home", "away"):
            for w, pts in ((g.get(side) or {}).get("pointsByScoringPeriod") or {}).items():
                official[g[side]["teamId"], int(w)] = pts
    lineups, how_count, blanks = 0, Counter(), 0
    for week in range(1, done + 1):
        for team in load(season, f"roster{week:02}")["teams"]:
            total = 0
            for e in (team.get("roster") or {}).get("entries", []):
                got = known.get((week, team["id"], e["playerId"]))
                how_count[got or "UNKNOWN"] += 1
                if not got:
                    name = e["playerPoolEntry"]["player"].get("fullName")
                    problems.append(f"week {week} team {team['id']}: no record of how {name} was acquired")
                if e.get("lineupSlotId") not in NOT_STARTING:
                    pts = week_points(e, season, week)
                    blanks += pts is None
                    total += pts or 0
            score = official.get((team["id"], week))
            if score is None:
                problems.append(f"week {week} team {team['id']}: no official score")
            elif not close(total, score):
                problems.append(f"week {week} team {team['id']}: starters {total:.2f}, ESPN {score:.2f}")
            else:
                lineups += 1
    print(f"  Lineups that add up to ESPN's score: {lineups} of {done * len(league['teams'])}")
    print(f"  Starters with no points entry: {blanks}")
    print(f"  Acquired (player-weeks): {dict(how_count)}")
    agree, differ = compare_labels(latest, holder)
    print(f"  ESPN's own labels, newest rosters: {agree} agree, {len(differ)} differ")
    problems += differ
    for p in problems[:25]:
        print("  PROBLEM: " + p)
    if len(problems) > 25:
        print(f"  ... and {len(problems) - 25} more")
    print("  " + ("FAIL" if problems else "PASS"))
    return not problems


if __name__ == "__main__":
    seasons = saved_seasons()
    if not seasons:
        sys.exit("STOPPED: nothing to check yet. Run pull.py first.")
    sys.exit(0 if all([check_season(s) for s in seasons]) else 1)
