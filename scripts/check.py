# /// script
# requires-python = ">=3.11"
# ///
"""Check the seasons saved by pull.py. Works offline from data/raw.

For every season: records and points rebuilt from each game must match the platform's
standings, starters must add up to its team score every finished week, and
every rostered player needs a known way he was acquired.
"""
import sys
from collections import Counter
from statistics import median

from espn import NOT_STARTING, compare_labels, load, merge_log, saved_seasons, week_points, weeks, who_had_whom
from house import add_house_rules, extras, house_rules
from league import Problem, settings


def close(a, b):
    return abs(a - b) <= 0.02


def add_median_games(league, mine, done):
    """Some Sleeper leagues also play the week's median score, for a second win or loss."""
    sched = league["settings"]["scheduleSettings"]
    for p in range(1, sched["matchupPeriodCount"] + 1):
        scores = {g[s]["teamId"]: g[s]["totalPoints"] for g in league["schedule"] if g["matchupPeriodId"] == p for s in ("home", "away")}
        if max(sched["matchupPeriods"][str(p)]) <= done and scores:
            middle = median(scores.values())
            for t, pts in scores.items():
                mine[t]["wins" if pts > middle else "losses" if pts < middle else "ties"] += 1


def chops(league, extra):
    """In a chopped league each week's lowest score goes home. Check the points, and note any week that went another way."""
    scores, problems, other = {}, [], 0
    for g in league["schedule"]:
        for w, pts in g["home"]["pointsByScoringPeriod"].items():
            scores.setdefault(int(w), {})[g["home"]["teamId"]] = g["home"]["totalPoints"]
    for w, week in scores.items():
        week = week.copy()
        for x in extra:
            if x["week"] == w:
                week[x["team"]] += x["points"]
        out = [t["id"] for t in league["teams"] if t["choppedWeek"] == w]
        lowest = sorted(week.values())[:len(out)]
        other += any(week[t] > max(lowest) + 0.02 for t in out)
    if other:
        print(f"  Note: in {other} weeks someone other than the lowest score went home, by the commissioner's choice or a scoring change.")
    recount = 0
    for t in league["teams"]:
        official, mine = t["record"]["overall"]["pointsFor"], sum(week.get(t["id"], 0) for week in scores.values())
        left_out = mine - scores.get(t["choppedWeek"], {}).get(t["id"], 0)  # Sleeper often forgets the week a team went out
        if not close(official, mine) and not close(official, left_out):
            if min(abs(official - left_out), abs(official - mine)) <= 0.05 * official:
                recount += 1
            else:
                problems.append(f"team {t['id']} points: weeks give {mine:.2f}, Sleeper standings say {official:.2f}")
    if recount:
        print(f"  Note: Sleeper has rescored games since its standings were set. {recount} point totals differ a little.")
    return problems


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
    if league.get("medianGame"):
        add_median_games(league, mine, done)
    source, problems, recount = league.get("platform", "ESPN"), [], []
    # Sleeper's standings keep each score as first counted, while its games pick up later scoring changes. So a season's
    # points can differ a little, and a close game can flip, as long as the league's total wins stay the same.
    total = {k: sum(t["record"]["overall"][k] - mine[t["id"]][k] for t in league["teams"]) for k in ("wins", "losses", "ties")}
    lenient = source == "Sleeper" and not any(total.values())
    for t in league["teams"]:
        official, r = t["record"]["overall"], mine[t["id"]]
        for k in ("wins", "losses", "ties", "pointsFor", "pointsAgainst"):
            if close(official[k], r[k]):
                continue
            text = f"team {t['id']} {k}: games give {r[k]:.2f}, {source} standings say {official[k]:.2f}"
            small = abs(official[k] - r[k]) <= (0.05 * official[k] if k.startswith("points") else 1)
            (recount if lenient and small else problems).append(text)
        if r["odd results"]:
            problems.append(f"team {t['id']}: {r['odd results']} result(s) don't match the scores")
    if any("points" in x for x in recount):
        flips = [x for x in recount if "points" not in x]
        print(f"  Note: Sleeper has rescored games since its standings were set. The site shows the standings. "
              f"{len(flips)} win, loss or tie counts differ, all by one.")
    else:
        problems += recount
    return problems


def check_season(season):
    league, latest = load(season, "league"), load(season, "latest")
    source = league.get("platform", "ESPN")
    last, done, _ = weeks(league)
    print(f"\n{season}: weeks 1 to {done} finished")
    extra = extras(season, league, done, house_rules(settings()))
    problems = chops(league, extra) if league.get("chopped") else standings(league, done)
    if extra:
        with_rules = load(season, "league")  # a second copy, so the checks here still see the platform's own scores
        used, left_out = add_house_rules(season, with_rules, done, house_rules(settings()))
        print(f"  House rules: {len(used)} extras, worth {sum(x['points'] for x in used):g} points. "
              f"{sum(g.get('changed', False) for g in with_rules['schedule'])} results changed, {len(left_out)} extras left out")
    print(f"  Standings: {f"all {len(league['teams'])} teams match" if not problems else 'see problems'}")

    log = merge_log(load(season, f"moves{w:02}") for w in range(0, last + 1))
    known, holder, found = who_had_whom(log, lambda w: load(season, f"roster{w:02}"), last)
    print(f"  Traded players {source}'s log left out, found by comparing rosters: {len(found)}")
    official = {}
    for g in league["schedule"]:
        for side in ("home", "away"):
            for w, pts in ((g.get(side) or {}).get("pointsByScoringPeriod") or {}).items():
                official[g[side]["teamId"], int(w)] = pts
    periods = league["settings"]["scheduleSettings"]["matchupPeriods"]
    playing = {(g[s]["teamId"], w) for g in league["schedule"] for s in ("home", "away") if g.get(s)
               for w in periods[str(g["matchupPeriodId"])] if w <= done}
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
            if (team["id"], week) not in playing:
                continue  # bye
            if score is None:
                problems.append(f"week {week} team {team['id']}: no official score")
            elif not close(total, score):
                problems.append(f"week {week} team {team['id']}: starters {total:.2f}, {source} {score:.2f}")
            else:
                lineups += 1
    print(f"  Lineups that add up to {source}'s score: {lineups} of {len(playing)}")
    print(f"  Starters with no points entry: {blanks}")
    print(f"  Acquired (player-weeks): {dict(how_count)}")
    agree, differ = compare_labels(latest, holder)
    print(f"  {source}'s own labels, newest rosters: {agree} agree, {len(differ)} differ")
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
    try:
        sys.exit(0 if all([check_season(s) for s in seasons]) else 1)
    except Problem as e:
        sys.exit(f"STOPPED: {e}")
