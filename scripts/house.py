"""House rules: extra points a league gives by hand, because its platform can't score them.

The points go on top of the platform's scores, and results and records follow. Two things stay as the platform has them:
a score the commissioner already changed, so nothing counts twice, and an earlier playoff game the points would turn
around, because the team that moved on is the one that played the next round.

A league can also break ties by head-to-head and give its last playoff spots to the teams with the most points.
See break_ties and points_spots.
"""
from collections import Counter
from statistics import median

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


def sides(g):
    """The teams playing. A week off isn't a game, except in a chopped league, where nobody has an opponent."""
    return [g[s] for s in ("home", "away") if s in g]


def in_force(season, rules):
    return [r for r in rules if r.get("from", 0) <= season <= r.get("through", 9999)]


def where_counted(league):
    """{(team, week)} where house rules add points: weeks with a game and no score changed by hand"""
    periods = league["settings"]["scheduleSettings"]["matchupPeriods"]
    return {(side["teamId"], w) for g in league["schedule"] if len(sides(g)) == 2 or league.get("chopped")
               for side in sides(g) if not side.get("adjustment") for w in periods[str(g["matchupPeriodId"])]}


def earned(season, week, player, rules):
    """[(rule, points)] this player's stats are worth that week, on top of the platform's score"""
    line = next((s.get("stats", {}) for s in player.get("stats", []) if (s["seasonId"], s["scoringPeriodId"], s["statSourceId"], s["statSplitTypeId"])
                 == (season, week, 0, 1)), {})
    times = [(r, line.get(str(STATS[r["stat"]]), 0)) for r in rules if player["defaultPositionId"] == POSITIONS[r["position"]]]
    return [(r, round(n * r["points"], 2)) for r, n in times if n]


def extras(season, league, done, rules):
    """[{week, team, player, points, rule}] for every starter who earned one"""
    rules = in_force(season, rules)
    if not rules:
        return []
    counted, out = where_counted(league), []
    for week in range(1, done + 1):
        for team in load(season, f"roster{week:02}")["teams"]:
            if (team["id"], week) not in counted:
                continue
            for e in (team.get("roster") or {}).get("entries", []):
                player = e["playerPoolEntry"]["player"]
                if e["lineupSlotId"] in NOT_STARTING:
                    continue
                for r, points in earned(season, week, player, rules):
                    out.append({"week": week, "team": team["id"], "player": player["fullName"], "points": points,
                                "rule": r.get("called") or f"{r['position']} {r['stat'].replace('_', ' ')}"})
    return out


def leader(g):
    gap = round(g["home"]["totalPoints"] - g["away"]["totalPoints"], 2)
    return "HOME" if gap > 0 else "AWAY" if gap < 0 else "TIE"


def median_results(games):
    """{team: wins, losses or ties} against the week's middle score"""
    scores = {side["teamId"]: side["totalPoints"] for g in games for side in sides(g)}
    middle = median(scores.values())
    return {t: "wins" if p > middle else "losses" if p < middle else "ties" for t, p in scores.items()}


def add_house_rules(season, league, done, rules):
    """Work the extras into a loaded league: its scores, results, records and final places.

    Returns the extras that count and the ones left out. A game with a new result gets "changed"."""
    found, skipped = extras(season, league, done, rules), []
    if not found:
        return [], []
    sched, teams = league["settings"]["scheduleSettings"], {t["id"]: t for t in league["teams"]}
    regular, used = sched["matchupPeriodCount"], []
    rounds = [g["matchupPeriodId"] for g in league["schedule"] if g.get("playoffTierType") == "WINNERS_BRACKET"]
    live = league["status"]["latestScoringPeriod"] <= league["status"]["finalScoringPeriod"]
    last_round = max(map(int, sched["matchupPeriods"])) if live or not rounds else max(rounds)

    def record(team, key, by):
        overall = teams[team]["record"]["overall"]
        overall[key] = round(overall[key] + by, 2)

    by_period = {}
    for g in league["schedule"]:
        if len(sides(g)) == 2 or league.get("chopped"):
            by_period.setdefault(g["matchupPeriodId"], []).append(g)
    for period, games in by_period.items():
        span = sched["matchupPeriods"][str(period)]
        plays_median = league.get("medianGame") and period <= regular and max(span) <= done
        before = median_results(games) if plays_median else {}
        for g in games:
            mine = [x for x in found if x["week"] in span and x["team"] in {side["teamId"] for side in sides(g)}]
            if not mine:
                continue
            decided = g.get("winner") in ("HOME", "AWAY", "TIE") and "away" in g
            old, scored, plus = g.get("winner"), leader(g) if decided else None, Counter()
            for x in mine:
                plus[x["team"]] += x["points"]
            for side in sides(g):
                side["totalPoints"] = round(side["totalPoints"] + plus[side["teamId"]], 2)
            # A result that already went against the score was somebody's decision, so it stands
            new = leader(g) if decided and scored in (old, "TIE") else old
            if decided and period > regular and new != old and (period < last_round or new == "TIE"):
                for side in sides(g):
                    side["totalPoints"] = round(side["totalPoints"] - plus[side["teamId"]], 2)
                skipped += mine
                continue
            used += [{**x, "game": span[0]} for x in mine]
            for x in mine:
                side = next(side for side in sides(g) if side["teamId"] == x["team"])
                by_week = side["pointsByScoringPeriod"]
                by_week[str(x["week"])] = round(by_week.get(str(x["week"]), 0) + x["points"], 2)
            if not decided:
                continue
            h, a = g["home"]["teamId"], g["away"]["teamId"]
            if period <= regular:
                for me, them in ((h, a), (a, h)):
                    record(me, "pointsFor", plus[me])
                    record(me, "pointsAgainst", plus[them])
            if new != old:
                g["winner"], g["changed"] = new, True
                if period <= regular:
                    results = {"HOME": ("wins", "losses"), "AWAY": ("losses", "wins"), "TIE": ("ties", "ties")}
                    for result, by in ((old, -1), (new, 1)):
                        record(h, results[result][0], by)
                        record(a, results[result][1], by)
                else:  # the last game of the season, so the two trade places
                    won, lost = (h, a) if new == "HOME" else (a, h)
                    places = [teams[t].get("rankCalculatedFinal") for t in (won, lost)]
                    if all(places) and places[0] == places[1] + 1:
                        teams[won]["rankCalculatedFinal"], teams[lost]["rankCalculatedFinal"] = places[1], places[0]
        if plays_median:
            for t, result in median_results(games).items():
                record(t, before[t], -1)
                record(t, result, 1)

    # The platform doesn't know about these points, so until the playoffs are set, work out the order again.
    # A league with divisions keeps the platform's order, since division winners go first.
    if used and not league.get("chopped") and live and done < max(sched["matchupPeriods"][str(regular)]) \
            and len({t.get("divisionId") for t in teams.values()}) == 1:
        def standing(t):
            r = t["record"]["overall"]
            return -(r["wins"] + r["ties"] / 2) / max(r["wins"] + r["losses"] + r["ties"], 1), -r["pointsFor"], t["playoffSeed"]
        for n, t in enumerate(sorted(teams.values(), key=standing), 1):
            t["playoffSeed"] = n
    return sorted(used, key=lambda x: (x["week"], x["team"], x["player"], x["rule"])), skipped


def head_to_head(teams, league):
    """Teams with the same record, best first: by the games they played against each other, then points."""
    if len(teams) < 2:
        return teams
    ids, regular = {t["id"] for t in teams}, league["settings"]["scheduleSettings"]["matchupPeriodCount"]
    won, played = Counter(), Counter()
    for g in league["schedule"]:
        if g["matchupPeriodId"] <= regular and "away" in g and "home" in g and g.get("winner") in ("HOME", "AWAY", "TIE"):
            h, a = g["home"]["teamId"], g["away"]["teamId"]
            if {h, a} <= ids:
                played.update((h, a))
                won[h] += {"HOME": 1, "TIE": 0.5, "AWAY": 0}[g["winner"]]
                won[a] += {"HOME": 0, "TIE": 0.5, "AWAY": 1}[g["winner"]]
    groups = {}
    for t in teams:
        groups.setdefault(won[t["id"]] / played[t["id"]] if played[t["id"]] else 0.5, []).append(t)
    if len(groups) == 1:
        return sorted(teams, key=lambda t: (-t["record"]["overall"]["pointsFor"], t["playoffSeed"]))
    return [t for share in sorted(groups, reverse=True) for t in head_to_head(groups[share], league)]


def break_ties(config, league, done):
    """Seed teams with the same record by the league's own tiebreaker. Returns whether it did.

    ESPN's seeds are the real ones once the regular season is over. Sleeper doesn't share its seeds, only who made the
    playoffs, so there the tiebreaker also works on past seasons."""
    rule = config.get("standings", {}).get("tiebreaker")
    if rule not in (None, "head_to_head"):
        raise Problem('tiebreaker under [standings] can only be "head_to_head". Without it, your platform decides.')
    sched, teams = league["settings"]["scheduleSettings"], league["teams"]
    over, field = done >= max(sched["matchupPeriods"][str(sched["matchupPeriodCount"])]), sched.get("playoffTeamCount") or 0
    if not rule or league.get("chopped") or (over and league.get("platform") != "Sleeper") or len({t.get("divisionId") for t in teams}) > 1:
        return False
    tied = {}
    for t in teams:
        r = t["record"]["overall"]
        share = (r["wins"] + r["ties"] / 2) / max(r["wins"] + r["losses"] + r["ties"], 1)
        tied.setdefault((over and t["playoffSeed"] > field, -share), []).append(t)
    order = [t for key in sorted(tied) for t in head_to_head(tied[key], league)]
    # Teams outside the playoffs finish in the order of their seeds
    places = sorted(t["rankCalculatedFinal"] for t in order[field:] if t.get("rankCalculatedFinal"))
    for n, t in enumerate(order, 1):
        t["playoffSeed"] = n
        if over and n > field and len(places) == len(order) - field:
            t["rankCalculatedFinal"] = places[n - field - 1]
    return True


def points_spots(config, league, done):
    """Give the last playoff spots to the teams with the most points outside the ones above them.

    Returns how many spots that is. It's 0 once the regular season is over, because the platform's bracket has the teams
    that really played by then, and the commissioner can have changed it by hand."""
    spots = config.get("playoffs", {}).get("points_spots", 0)
    if type(spots) is not int or spots < 0:
        raise Problem("points_spots under [playoffs] has to be a whole number, like 1.")
    sched = league["settings"]["scheduleSettings"]
    field, last_week = sched.get("playoffTeamCount") or 0, max(sched["matchupPeriods"][str(sched["matchupPeriodCount"])])
    if not spots or not field or league.get("chopped") or done >= last_week:
        return 0
    if spots > field:
        raise Problem(f"points_spots under [playoffs] is {spots}, but only {field} teams make the playoffs.")
    order = sorted(league["teams"], key=lambda t: t["playoffSeed"])
    safe, rest = order[:field - spots], order[field - spots:]
    wild = sorted(rest, key=lambda t: -t["record"]["overall"]["pointsFor"])[:spots]
    for n, t in enumerate([*safe, *wild, *(t for t in rest if t not in wild)], 1):
        t["playoffSeed"] = n
    return spots
