"""What a season decides for the teams that didn't win it: the order of the next draft, and the consolation bracket.

Both are off until the league's settings have a [draft_order] or [consolation] section.
"""
from league import Problem

BY = ("record", "points", "max_points")


def choice(section, key, known, name):
    value = section.get(key, known[0])
    if value not in known:
        raise Problem(f'{key} under [{name}] can be: {", ".join(known)}. It is "{value}".')
    return value


def field_of(league):
    """(teams in the playoffs, teams that missed them), best seed first"""
    order, field = sorted(league["teams"], key=lambda t: t["playoffSeed"]), league["settings"]["scheduleSettings"].get("playoffTeamCount") or 0
    return order[:field], order[field:]


def regular_over(league, done):
    sched = league["settings"]["scheduleSettings"]
    return done >= max(sched["matchupPeriods"][str(sched["matchupPeriodCount"])])


def value(team, by, best):
    """What decides the order, or None when it's the standings"""
    return {"record": None, "points": round(team["record"]["overall"]["pointsFor"], 2), "max_points": round(best[team["id"]], 2)}[by]


def draft_order(config, league, done, live, best):
    """[{team, points or place, whether it can still change}] for the next draft, first pick first. None when it's off.

    Teams that missed the playoffs go first. The rest go by where they finished, the champion last. Until that's known, the
    teams furthest along count as finishing higher, and then the better seeds. best is {team: points with its best lineups}."""
    if "draft_order" not in config:
        return None
    rules = config["draft_order"]
    by = choice(rules, "missed_playoffs", BY, "draft_order")
    fifth = choice(rules, "fifth_place_game", ("loser_first", "winner_first"), "draft_order")
    made, missed = field_of(league)
    if league.get("chopped") or not made:
        return None
    over = regular_over(league, done)
    first = missed[::-1] if by == "record" else sorted(missed, key=lambda t: value(t, by, best))
    place = {t["id"]: n for t in made if (n := t.get("placeSettled") if live else t.get("rankCalculatedFinal"))}
    settled, out = set(place), {}
    for g in league["schedule"]:
        if g.get("playoffTierType") == "WINNERS_BRACKET" and g.get("winner") in ("HOME", "AWAY") and "away" in g:
            out[g["away" if g["winner"] == "HOME" else "home"]["teamId"]] = g["matchupPeriodId"]
    left = [n for n in range(1, len(made) + 1) if n not in place.values()]
    waiting = sorted((t for t in made if t["id"] not in place), key=lambda t: (-out.get(t["id"], 99), t["playoffSeed"]))
    place |= {t["id"]: n for t, n in zip(waiting, left)}
    last = sorted(place, key=lambda t: -place[t])
    if fifth == "winner_first" and {5, 6} <= set(place.values()):
        a, b = (next(i for i, t in enumerate(last) if place[t] == n) for n in (5, 6))
        last[a], last[b] = last[b], last[a]
    return [{"team": t["id"], "v": value(t, by, best), "place": None, "set": over} for t in first] + \
           [{"team": t, "v": None, "place": place[t], "set": t in settled} for t in last]


def consolation(config, league, season, done, live, best):
    """The bracket for the teams that missed the playoffs: who'd be in it, its games and who won. None when it's off."""
    if "consolation" not in config:
        return None
    rules = config["consolation"]
    by = choice(rules, "seeding", BY, "consolation")
    _, missed = field_of(league)
    if league.get("chopped") or len(missed) < 2 or season < rules.get("from", 0):
        return None
    ids, regular = {t["id"] for t in missed}, league["settings"]["scheduleSettings"]["matchupPeriodCount"]
    games = [g for g in league["schedule"] if g["matchupPeriodId"] > regular and g.get("playoffTierType") == "LOSERS_CONSOLATION_LADDER"
             and "away" in g and {g["home"]["teamId"], g["away"]["teamId"]} <= ids]
    winner = None
    if league.get("platform") == "Sleeper":
        played = [(g, g[g["winner"].lower()]["teamId"]) for g in games if g["winner"] in ("HOME", "AWAY") and g.get("advanced")]
        # In a toilet bowl the losers move on, so nobody wins it
        if 2 * sum(g["advanced"] != won for g, won in played) <= len(played):
            winner = next((g["advanced"] for g, _ in played if g.get("lastGame")), None)
    elif not live and games:  # ESPN has no last game, but it ranks everyone once the season is over
        winner = min((t for t in missed if t.get("rankCalculatedFinal")), key=lambda t: t["rankCalculatedFinal"], default={}).get("id")
    seeds = missed if by == "record" else sorted(missed, key=lambda t: -value(t, by, best))
    return {"by": by, "prize": str(rules.get("prize", "")), "games": games, "winner": winner,
            "seeds": [] if regular_over(league, done) else [(t["id"], value(t, by, best)) for t in seeds]}
