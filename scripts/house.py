"""House rules: extra points a league gives by hand, because its platform can't score them.

They work in chopped leagues. In a league with matchups the platform keeps the wins and losses,
so an extra has to be entered there, and the site picks it up from the score.
"""
from espn import NOT_STARTING, load
from league import Problem

STATS = {"tackle": 108, "pass_attempt": 0, "completion": 1, "pass_yard": 3, "pass_touchdown": 4, "carry": 23, "rush_yard": 24,
         "rush_touchdown": 25, "catch": 53, "catch_yard": 42, "catch_touchdown": 43}
POSITIONS = {"QB": 1, "RB": 2, "WR": 3, "TE": 4, "K": 5}


def house_rules(config):
    rules = config.get("house_rules", [])
    for r in rules:
        for key, known in (("position", POSITIONS), ("stat", STATS)):
            if r.get(key) not in known:
                raise Problem(f'A house rule has {key} = "{r.get(key, "")}". It has to be one of: {", ".join(known)}.')
        if type(r.get("points")) not in (int, float):
            raise Problem("Each house rule needs points, as a number.")
    return rules


def extras(season, league, done, rules):
    """[{week, team, player, points, rule}] for every starter who earned one"""
    rules = [r for r in rules if r.get("from", 0) <= season <= r.get("through", 9999)]
    if not rules or not league.get("chopped"):
        return []
    # A score the commissioner already changed by hand is left alone, so nothing counts twice
    counted = {(g["home"]["teamId"], int(w)) for g in league["schedule"] if not g["home"].get("adjustment")
               for w in g["home"]["pointsByScoringPeriod"]}
    out = []
    for week in range(1, done + 1):
        for team in load(season, f"roster{week:02}")["teams"]:
            if (team["id"], week) not in counted:
                continue
            for e in team["roster"]["entries"]:
                player = e["playerPoolEntry"]["player"]
                if e["lineupSlotId"] in NOT_STARTING:
                    continue
                line = next((s.get("stats", {}) for s in player["stats"] if (s["seasonId"], s["scoringPeriodId"], s["statSourceId"], s["statSplitTypeId"])
                             == (season, week, 0, 1)), {})
                for r in rules:
                    times = line.get(str(STATS[r["stat"]]), 0) if player["defaultPositionId"] == POSITIONS[r["position"]] else 0
                    if times:
                        out.append({"week": week, "team": team["id"], "player": player["fullName"], "points": round(times * r["points"], 2),
                                    "rule": r.get("called") or f"{r['position']} {r['stat'].replace('_', ' ')}"})
    return out
