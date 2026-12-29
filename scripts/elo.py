"""Elo ratings: one number for how strong each manager is, moved by every week they play.

1500 is always the league's average, and someone 100 points higher is a 64% favorite. Each regular season week compares a
manager's score with everyone else's, and the game they actually played counts on top. Beating a high rating moves you more
than beating a low one. In the championship bracket only the game counts, and consolation games don't. A chopped week
has no games, so it's the comparison alone.

Before each season everyone moves back toward 1500: over half the way when rosters start over, less when players were kept.
The numbers below were tried against 20 real seasons of redraft, dynasty and chopped leagues. Each is close to the best for
calling who would outscore whom the next week.
"""
START = 1500
STEP = 36  # the most a week's comparison with the league can move a rating
GAME = 12  # and the most the game itself can
KEEP_NOBODY, KEEP_EVERYBODY = 0.4, 0.8  # how much of the distance from 1500 lasts into a new season, by who stayed on the roster


def odds(mine, theirs):
    return 1 / (1 + 10 ** ((theirs - mine) / 400))


def result(a, b):
    return 1 if a > b else 0 if a < b else 0.5


def lasting(kept, keep=(KEEP_NOBODY, KEEP_EVERYBODY)):
    return keep[0] + (keep[1] - keep[0]) * (kept or 0)


def rate(seasons, games, step=STEP, game=GAME, keep=(KEEP_NOBODY, KEEP_EVERYBODY), watch=None):
    """[{y, w, r: {manager: rating after that week}}], oldest first. Week 0 is where each season starts.

    seasons and games are the ones in stats.json. A season's "kept" is the share of players who stayed on the same roster
    since the season before. watch(season, week, ratings before it, scores, games) lets the tuning look on."""
    now, out = {}, []
    for s in seasons:
        lasts = lasting(s.get("kept"), keep)
        now = {m: START + (r - START) * lasts for m, r in now.items()}
        pts = s["weekly"]["pts"]
        off = sum(now.get(m, START) for m in pts) / len(pts) - START  # people come and go, and 1500 stays the average
        now.update({m: now.get(m, START) - off for m in pts})
        out.append({"y": s["y"], "w": 0, "r": {m: now[m] for m in pts}})
        mine = [g for g in games if g["y"] == s["y"] and g["k"] != "consolation"]
        for w in sorted({*s["weekly"]["w"], *(g["w"] for g in mine)}):
            i = s["weekly"]["w"].index(w) if w in s["weekly"]["w"] else None
            scores = {m: p[i] for m, p in pts.items() if p[i] is not None} if i is not None else {}
            played = [g for g in mine if g["w"] == w]
            if watch:
                watch(s, w, now, scores, played)
            moves = dict.fromkeys(pts, 0)
            for m, p in scores.items():
                others = [o for o in scores if o != m]
                moves[m] += step * sum(result(p, scores[o]) - odds(now[m], now[o]) for o in others) / max(len(others), 1)
            for g in played:
                a, b = g["a"], g["b"]
                by = (game if g["k"] == "regular" else step + game) * ((1 if g["win"] == a else 0 if g["win"] else 0.5) - odds(now[a], now[b]))
                moves[a] += by
                moves[b] -= by
            now = {m: r + moves.get(m, 0) for m, r in now.items()}
            out.append({"y": s["y"], "w": w, "r": {m: now[m] for m in pts}})
    return out


def saved(seasons, games):
    """{season: {w: [0, 1, ...], r: {manager: [ratings]}, last: share of the lead that carried over}}, the way the pages read it.
    Whole numbers, so changes add up on screen."""
    carried, out = {s["y"]: round(lasting(s.get("kept")), 2) for s in seasons}, {}
    for x in rate(seasons, games):
        s = out.setdefault(x["y"], {"w": [], "r": {m: [] for m in x["r"]}, "last": carried[x["y"]]})
        s["w"].append(x["w"])
        for m, r in x["r"].items():
            s["r"][m].append(round(r))
    return out


def kept(before, after):
    """The share of players who stayed with their manager between two seasons, from {manager: player ids}. None without anyone to compare."""
    shares = [len(before[m] & after[m]) / len(after[m]) for m in after if after[m] and before.get(m)]
    return round(sum(shares) / len(shares), 3) if shares else None
