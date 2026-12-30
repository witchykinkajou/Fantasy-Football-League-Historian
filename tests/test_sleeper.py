# /// script
# requires-python = ">=3.11"
# ///
"""Serve a made-up league the way Sleeper would, and check that nothing changes on the way through.

uv run tests/test_sleeper.py
Each league goes to stats.json twice: straight from the demo, and as Sleeper answers read by sleeper.py.
"""
import copy
import json
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import house  # noqa: E402
import lineup  # noqa: E402
import offseason  # noqa: E402
from league import Problem  # noqa: E402
import sleeper  # noqa: E402
import values  # noqa: E402

LEAGUES = {"standard": ["--first", "2023"], "superflex": ["--first", "2024", "--teams", "12", "--shape", "superflex"],
           "defense, six in the playoffs": ["--first", "2024", "--teams", "12", "--shape", "defense", "--playoffs", "6"],
           "nine teams": ["--first", "2025", "--teams", "9"], "first season": ["--first", "2026", "--through", "5"],
           "playoffs just set": ["--first", "2025", "--through", "14"], "finished": ["--first", "2024", "--through", "99"],
           "plays the median": ["--first", "2025"], "keepers": ["--first", "2024"],
           "dynasty": ["--first", "2024"],
           "chopped": ["--first", "2024", "--teams", "16", "--chopped", "--through", "9"], "chopped, finished": ["--first", "2025", "--chopped", "--through", "99"]}
# Every league gets it
HOUSE = '[[house_rules]]\nposition = "QB"\nstat = "pass_touchdown"\npoints = 10\ncalled = "Bonus"\n'
SLOT = {n: s for s, n in sleeper.SLOTS.items()}
POSITION = {n: p for p, n in sleeper.POSITIONS.items()}
STAT = {str(n): s for s, n in sleeper.STATS.items()}


def rookie_values():
    """Grading by hand: three RBs and two WRs, a player nobody lists any more, and names spelled two ways."""
    data = {"source": "x", "url": "x", "date": "2026-01-01", "players": [
        {"name": "Old Hand", "pos": "RB", "one": 9000, "two": 9500}, {"name": "A.J. First", "pos": "RB", "one": 2000, "two": 1000},
        {"name": "Second Jr.", "pos": "RB", "one": 5000, "two": 6000}, {"name": "Catch One", "pos": "WR", "one": 4000, "two": 4000}]}
    drafted = [{"m": m, "p": p, "pos": pos, "d": d} for m, p, pos, d in (
        ("Ann", "AJ First", "RB", 1), ("Bo", "Catch One", "WR", 1), ("Ann", "Second", "RB", 2), ("Bo", "Gone", "RB", 3), ("Bo", "Lost", "WR", 2))]
    got = [(p["f"], p["now"], p["v"], p["g"]) for p in values.grade(drafted, values.Values(data, False))]
    want = [(2, 3, 2000, -3000), (1, 1, 4000, 0), (1, 2, 5000, 3000), (3, None, 0, 0), (2, None, 0, 0)]
    totals = {r["m"]: (r["n"], r["v"], r["g"]) for r in values.drafters(drafted)}
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["LEAGUE_DIR"] = tmp
        people = {str(i): {"full_name": f"Player {i}", "position": "WR"} for i in range(60)}
        def broken():
            raise OSError
        values.download(people, True, get=broken)
        nothing = values.saved({"QB": 1})
        values.download(people, True, get=lambda: {**{str(i): {"sf": 100 + i, "1qb": 200 - i} for i in range(60)}, "attribution": "x"})
        values.download(people, True, get=broken)  # the last ones stay
        one, two = values.saved({"QB": 1}), values.saved({"QB": 1, "SFLEX": 1})
        saved = nothing is None and one.of("", "WR", "0") == (200, 1) and two.of("", "WR", "0") == (100, 60) and two.of("Player 1", "WR", "99") == (0, None)
        del os.environ["LEAGUE_DIR"]
    good = saved and got == want and totals == {"Ann": (2, 7000, 0), "Bo": (3, 4000, 0)} and values.Values(data, True).of("AJ First", "RB") == (1000, 3)
    print(f"{'ok  ' if good else 'FAIL'} rookie draft values" + ("" if good else f"\n     {got} {totals}"))
    return not good


def pretend(raw, plays_median, keepers, dynasty):
    """{path: answer} for a demo league, written the way Sleeper writes it"""
    web, people, before = {}, {}, None
    for folder in sorted(raw.iterdir()):
        def load(name):
            return json.loads((folder / f"{name}.json").read_text())
        year, info = folder.name, load("league")
        lid, sched, status = f"L{year}", info["settings"]["scheduleSettings"], info["status"]
        regular, over = sched["matchupPeriodCount"], status["latestScoringPeriod"] > status["finalScoringPeriod"]
        done, last = status["latestScoringPeriod"] - 1, min(status["latestScoringPeriod"], status["finalScoringPeriod"])
        slots = info["settings"]["rosterSettings"]["lineupSlotCounts"]
        order = [s for s, n in slots.items() if s != "20" for _ in range(n)]
        records = {t["id"]: dict(t["record"]["overall"]) for t in info["teams"]}
        if info["chopped"]:  # Sleeper often leaves the week a team went out off its total
            for g in info["schedule"]:
                t = g["home"]["teamId"]
                if t % 2 and next(x["choppedWeek"] for x in info["teams"] if x["id"] == t) == g["matchupPeriodId"]:
                    records[t]["pointsFor"] = round(records[t]["pointsFor"] - g["home"]["totalPoints"], 2)
        if plays_median:
            for w in range(1, min(done, regular) + 1):
                pts = {g[s]["teamId"]: g[s]["totalPoints"] for g in info["schedule"] if g["matchupPeriodId"] == w for s in ("home", "away") if s in g and "away" in g}
                for t, p in pts.items():
                    records[t]["wins" if p > median(pts.values()) else "losses" if p < median(pts.values()) else "ties"] += 1
        league = {"league_id": lid, "season": year, "status": "complete" if over else "in_season", "previous_league_id": before or "0",
                  "roster_positions": [SLOT[int(s)] for s in order] + ["BN"] * slots["20"], "scoring_settings": {"made_up": 1, "pass_yd": 0},
                  "settings": {"playoff_week_start": regular + 1, "playoff_teams": sched["playoffTeamCount"], "playoff_round_type": 0,
                               "last_scored_leg": done, "league_average_match": int(plays_median), "type": 2 if dynasty else 0}}
        if info["chopped"]:  # no playoffs in the settings, and no brackets
            league["settings"] = {"type": 3, "last_scored_leg": done}
        web[f"/league/{lid}"] = league
        if before:
            for m in info["members"][:3]:
                web.setdefault(f"/user/{m['id']}/leagues/nfl/{year}", []).append(league)
        before = lid
        web[f"/league/{lid}/users"] = [{"user_id": m["id"], "display_name": m["firstName"], "avatar": f"face{m['id']}",
                                       "metadata": {"avatar": f"{sleeper.PICTURES}uploads/team{m['id']}.jpg"}} for m in info["members"]]
        web[f"/league/{lid}/rosters"] = [{"roster_id": t["id"], "owner_id": t["primaryOwner"], "settings": {
            "wins": r["wins"], "losses": r["losses"], "ties": r["ties"], "fpts": int(r["pointsFor"]), "fpts_decimal": round(r["pointsFor"] % 1 * 100),
            "eliminated": t["choppedWeek"], "fpts_against": int(r["pointsAgainst"]), "fpts_against_decimal": round(r["pointsAgainst"] % 1 * 100)}}
            for t in info["teams"] for r in [records[t["id"]]]]
        # Week 1 picks made by a keeper league aren't in its draft
        picks = info["draftDetail"]["picks"]
        web[f"/league/{lid}/drafts"] = [{"draft_id": f"D{year}", "start_time": 1, "settings": {"player_type": 0, "rounds": 4 if dynasty and int(year) > 2024 else 15}}]
        web[f"/draft/D{year}/picks"] = [{"pick_no": p["overallPickNumber"], "round": p["roundId"], "roster_id": p["teamId"], "player_id": str(p["playerId"])}
                                        for p in picks if not (keepers and p["roundId"] <= 2) and not (dynasty and int(year) > 2024 and p["roundId"] > 4)]
        for name, wanted in (("winners_bracket", ("WINNERS_BRACKET",)), ("losers_bracket", ("LOSERS_CONSOLATION_LADDER",))):
            games = [g for g in info["schedule"] if g["matchupPeriodId"] > regular and "away" in g and g["playoffTierType"] in wanted]
            web[f"/league/{lid}/{name}"] = [{"r": g["matchupPeriodId"] - regular, "m": i, "t1": g["home"]["teamId"], "t2": g["away"]["teamId"],
                                             "w": won, "l": lost, **({"p": 1} if name[0] == "w" and g["matchupPeriodId"] == status["finalScoringPeriod"] else {})}
                                            for i, g in enumerate(games) for won, lost in [{"HOME": (g["home"]["teamId"], g["away"]["teamId"]),
                                                "AWAY": (g["away"]["teamId"], g["home"]["teamId"])}.get(g["winner"], (None, None))]]
            byes = [g["home"]["teamId"] for g in info["schedule"] if g["matchupPeriodId"] == regular + 1 and "away" not in g and g["playoffTierType"] in wanted]
            web[f"/league/{lid}/{name}"] += [{"r": 2, "m": 90 + i, "t1": t, "t2": None, "w": None, "l": None} for i, t in enumerate(byes) if name[0] == "w"]
        for x in load("players")["players"]:
            pos = POSITION.get(x["player"]["defaultPositionId"], "LB")
            people[str(x["id"])] = {"full_name": x["player"]["fullName"].removesuffix(" D/ST"), "position": pos}
        for w in range(1, last + 1):
            matchup, line = {}, web.setdefault(f"/stats/nfl/regular/{year}/{w}", {})
            for n, g in enumerate(g for g in info["schedule"] if g["matchupPeriodId"] == w and "away" in g):
                matchup[g["home"]["teamId"]] = matchup[g["away"]["teamId"]] = n + 1
            if info["chopped"]:  # every team is matched with itself
                matchup = {t["id"]: t["id"] for t in info["teams"]}
            rows = []
            for t in load(f"roster{w:02}")["teams"]:
                left, starters, points = list(t["roster"]["entries"]), [], {}
                for e in left:
                    s = e["playerPoolEntry"]["player"]["stats"][0]
                    points[str(e["playerId"])] = s["appliedTotal"]
                    line[str(e["playerId"])] = {"made_up": s["appliedTotal"], **{STAT[k]: v for k, v in s["stats"].items() if k in STAT}}
                for slot in order:
                    e = next((e for e in left if e["lineupSlotId"] == int(slot)), None)
                    starters.append(str(e["playerId"]) if e else "0")
                    if e:
                        left.remove(e)
                rows.append({"roster_id": t["id"], "matchup_id": matchup.get(t["id"]), "points": round(sum(points.get(p, 0) for p in starters), 2),
                             "custom_points": None, "starters": starters, "players": list(points), "players_points": points})
            web[f"/league/{lid}/matchups/{w}"] = rows
            web[f"/league/{lid}/transactions/{w}"] = [{"transaction_id": m["id"], "type": {"TRADE_ACCEPT": "trade", "CHOPPED": "chopped"}.get(m["type"], "waiver"), "status": "complete",
                "status_updated": m["processDate"], "adds": {str(i["playerId"]): i["toTeamId"] for i in m["items"] if i["type"] != "DROP"} or None,
                "drops": {str(i["playerId"]): i["fromTeamId"] for i in m["items"] if i["type"] != "ADD"} or None}
                for m in load(f"moves{w:02}")["transactions"]] + [{"transaction_id": f"no{w}", "type": "waiver", "status": "failed", "adds": {"1": 1}}]
    web["/players/nfl"] = people
    return web


def pictures(here, managers, env):
    """Everyone should get their own profile picture, or their team's when the settings ask for that."""
    out, copies = [], here / "photos" / "sleeper"
    for choice, word in (("profile", "avatars/face"), ("team", "uploads/team"), ("none", None)):
        if choice != "profile":
            (here / "league.toml").write_text(f'[league]\nname = "Test"\npictures = "{choice}"\n')
            script("stats.py", env)
        listed = json.loads((copies / "names.json").read_text()) if (copies / "names.json").exists() else {}
        found = {m: (copies / f).read_text() for m, f in listed.items()}
        if sorted(found) != (sorted(managers) if word else []) or not all(word in x for x in found.values()) or len(set(found.values())) != len(found):
            out.append(f"{choice} pictures went to the wrong managers: {found}")
    if sleeper.picture("https://example.com/avatars/x") or sleeper.picture("http://sleepercdn.com/avatars/x"):
        out.append("a picture came from somewhere other than Sleeper")
    return out


def script(name, env, *args):
    r = subprocess.run([sys.executable, ROOT / "scripts" / name, *args], env=env, capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(f"{name} failed:\n{r.stdout[-1500:]}{r.stderr[-1500:]}")


def compare(a, b, keepers, plays_median):
    out = []
    # Draft rankings differ because the fake only has numbers for rostered players. Places below 2nd have no single right answer.
    skip = {"dynasty", "yearly", "now", "steals", "busts", "drafts", "pickups", "noqb"}
    for x in (a, b):
        for r in x["rows"]:
            r["fin"] = r["fin"] if r["fin"] in (1, 2) else None
            # A median game changes records. A keeper carries last season's label, so credit can move between columns.
            for k in ("w", "l", "t", "xw", "seed") if plays_median else ("dr", "ad", "tr") if keepers else ():
                r.pop(k)
        x["trades"].sort(key=str)
        x["started"] = [[n for _, n in x["started"][m]] for m in x["managers"]]  # ties can come in any order
        x["games"].sort(key=lambda g: (g["y"], g["w"], *sorted((g["a"], g["b"]))))
        for g in x["games"]:
            if g["a"] > g["b"]:
                g.update(a=g["b"], b=g["a"], pa=g["pb"], pb=g["pa"])
        for s in x["seasons"]:
            s["rookies"] = None
            s["final"] = s["final"] and sorted(s["final"])
            if plays_median:
                s["toilet"] = None
    for k in a.keys() - skip:
        if a[k] != b[k]:
            pairs = list(zip(a[k], b[k])) if isinstance(a[k], list) else [(a[k], b[k])]
            out.append(f"{k} differs ({len(a[k])} and {len(b[k])}): " + str(next((p for p in pairs if p[0] != p[1]), ""))[:900])
    if not keepers and [(p["y"], p["m"], p["p"]) for p in a["pickups"]] != [(p["y"], p["m"], p["p"].removesuffix(" D/ST")) for p in b["pickups"]]:
        out.append("pickups differ: " + str([p for p in zip(a["pickups"], b["pickups"]) if p[0] != p[1]])[:900])
    return out


def house_rule_problems(season, raw, rows):
    """Every score has to be the platform's own plus 10 for each touchdown its quarterback threw."""
    chop, league = season["chop"], json.loads((raw / "league.json").read_text())
    names = {m["id"]: m["firstName"] for m in league["members"]}
    team = {t["id"]: names[t["primaryOwner"]] for t in league["teams"]}
    should, total = {}, {}
    for w in chop["weeks"]:
        for t in json.loads((raw / f"roster{w:02}.json").read_text())["teams"]:
            for e in t["roster"]["entries"]:
                player = e["playerPoolEntry"]["player"]
                if player["defaultPositionId"] == 1 and e["lineupSlotId"] != 20:
                    should[team[t["id"]], w] = should.get((team[t["id"]], w), 0) + 10 * player["stats"][0]["stats"].get("4", 0)
    for g in league["schedule"]:
        for w, pts in g["home"]["pointsByScoringPeriod"].items():
            m, w = team[g["home"]["teamId"]], int(w)
            total[m] = total.get(m, 0) + pts + should.get((m, w), 0)
            got = chop["scores"][m][chop["weeks"].index(w)]
            if abs(got - pts - should.get((m, w), 0)) > 0.01:
                return [f"house rule: {m} in week {w} of {season['y']} has {got}, not {pts} plus {should.get((m, w), 0)}"]
    if not season["extra"] or any(abs(r["pf"] - total[r["m"]]) > 0.02 for r in rows if r["y"] == season["y"]):
        return ["house rule: season points are wrong"]
    return []


def matchup_problems(season, raw, stats, plays_median):
    """The same for a league with games, worked out again from the raw scores: every result, record and title."""
    league, y, out = json.loads((raw / "league.json").read_text()), season["y"], []
    names = {m["id"]: m["firstName"] for m in league["members"]}
    team = {t["id"]: names[t["primaryOwner"]] for t in league["teams"]}
    bonus = {}
    for w in range(1, season["through"] + 1):
        for t in json.loads((raw / f"roster{w:02}.json").read_text())["teams"]:
            for e in t["roster"]["entries"]:
                player = e["playerPoolEntry"]["player"]
                if player["defaultPositionId"] == 1 and e["lineupSlotId"] != 20:
                    bonus[team[t["id"]], w] = bonus.get((team[t["id"]], w), 0) + 10 * player["stats"][0]["stats"].get("4", 0)
    games = {(g["w"], frozenset((g["a"], g["b"]))): g for g in stats["games"] if g["y"] == y}
    record, scores = {m: [0, 0, 0, 0, 0] for m in team.values()}, {}
    for g in league["schedule"]:
        w = g["matchupPeriodId"]
        if "away" not in g or w > season["through"]:
            continue
        a, b = team[g["home"]["teamId"]], team[g["away"]["teamId"]]
        plain = g["home"]["totalPoints"], g["away"]["totalPoints"]
        full = plain[0] + bonus.get((a, w), 0), plain[1] + bonus.get((b, w), 0)
        def winner(p):
            return a if p[0] - p[1] > 0.005 else b if p[1] - p[0] > 0.005 else None
        # Once a playoff game has sent someone on, the extra points can't undo it
        stands = w > season["regular"] and w < league["status"]["finalScoringPeriod"] and winner(full) != winner(plain)
        should, got = plain if stands else full, games.pop((w, frozenset((a, b))))
        shown = (got["pa"], got["pb"]) if got["a"] == a else (got["pb"], got["pa"])
        if got["win"] != winner(should) or max(abs(p - q) for p, q in zip(shown, should)) > 0.011:
            out.append(f"house rule: week {w} of {y} should be {a} {should[0]:.2f}, {b} {should[1]:.2f}, not {got}")
        if bool(got.get("changed")) != (winner(should) != winner(plain)):
            out.append(f"house rule: week {w} of {y} is marked wrong: {got}")
        if w <= season["regular"]:
            for m, p, q in ((a, *should), (b, *should[::-1])):
                record[m][0 if winner(should) == m else 2 if winner(should) is None else 1] += 1
                record[m][3] += p
                record[m][4] += q
                scores.setdefault(w, {})[m] = p
        elif w == league["status"]["finalScoringPeriod"] and g["playoffTierType"] == "WINNERS_BRACKET" and season["champ"] != winner(should):
            out.append(f"house rule: {winner(should)} won the {y} final, not {season['champ']}")
    if plays_median:
        for week in scores.values():
            for m, p in week.items():
                record[m][0 if p > median(week.values()) else 1 if p < median(week.values()) else 2] += 1
    for r in stats["rows"]:
        if r["y"] == y:
            if [r["w"], r["l"], r["t"]] != record[r["m"]][:3] or abs(r["pf"] - record[r["m"]][3]) > 0.1 or abs(r["pa"] - record[r["m"]][4]) > 0.1:
                out.append(f"house rule: {r['m']} in {y} should be {record[r['m']]}, not {r}")
            if season["champ"] and (r["fin"] == 1) != (r["m"] == season["champ"]):
                out.append(f"house rule: {r['m']} finished {r['fin']} in {y}, but {season['champ']} won it")
    if season["live"] and season["through"] < season["regular"]:
        order = [r["m"] for r in sorted((r for r in stats["rows"] if r["y"] == y), key=lambda r: r["seed"])]
        if order != sorted(order, key=lambda m: (-(record[m][0] + record[m][2] / 2), -round(record[m][3], 2))):
            out.append(f"house rule: the {y} standings are out of order: {order}")
    return out[:5] + ([f"house rule: {len(games)} games of {y} came from nowhere"] if games else [])


def special_cases():
    """The turns a made-up season rarely takes: one bonus of 100 for team 2, in games it lost."""
    def playoffs(period, tier="WINNERS_BRACKET", **more):
        side = lambda t, p: {"teamId": t, "totalPoints": p, "pointsByScoringPeriod": {str(period): p}}
        game = {"matchupPeriodId": period, "home": side(1, 100), "away": side(2, 90), "winner": "HOME", "playoffTierType": tier}
        game["away"] |= more
        return {"status": {"latestScoringPeriod": 4, "finalScoringPeriod": 3}, "schedule": [game, {**copy.deepcopy(game), "matchupPeriodId": 3, "home": side(3, 1), "away": side(4, 0)}],
                "settings": {"scheduleSettings": {"matchupPeriodCount": 1, "matchupPeriods": {"1": [1], "2": [2], "3": [3]}}},
                "teams": [{"id": t, "playoffSeed": t, "rankCalculatedFinal": t, "record": {"overall": {
                    "wins": int(t == 1), "losses": int(t == 2), "ties": 0, "pointsFor": 100, "pointsAgainst": 100}}} for t in (1, 2, 3, 4)]}
    player = {"fullName": "A", "defaultPositionId": 1}
    def roster(week):
        line = [{"seasonId": 2025, "scoringPeriodId": week, "statSourceId": 0, "statSplitTypeId": 1, "stats": {"108": 1}}]
        return {"teams": [{"id": 2, "roster": {"entries": [{"lineupSlotId": 0, "playerPoolEntry": {"player": {**player, "stats": line}}}]}}]}
    real, house.load = house.load, lambda season, name: roster(int(name[-2:]))
    out, rules = [], [{"position": "QB", "stat": "tackle", "points": 100}]
    try:
        for what, league, wins, points, places in (
                ("a regular season loss turns into a win", playoffs(1, "NONE"), "AWAY", 190, [1, 2]),
                ("an earlier playoff round stands", playoffs(2), "HOME", 90, [1, 2]),
                ("the final changes hands", playoffs(3), "AWAY", 190, [2, 1]),
                ("a score changed by hand is left alone", playoffs(1, "NONE", adjustment=5), "HOME", 90, [1, 2])):
            house.add_house_rules(2025, league, 3, rules)
            game = league["schedule"][0]
            got = game["winner"], game["away"]["totalPoints"], [t["rankCalculatedFinal"] for t in league["teams"][:2]]
            if got != (wins, points, places) or game["away"]["pointsByScoringPeriod"][str(game["matchupPeriodId"])] != points:
                out.append(f"{what}: got {got}")
            if [t["record"]["overall"]["wins"] for t in league["teams"][:2]] != ([0, 1] if what.startswith("a regular") else [1, 0]):
                out.append(f"{what}: the record is wrong")
    finally:
        house.load = real
    print(f"{'FAIL' if out else 'ok  '} house rules in special cases")
    for p in out:
        print("     " + p)
    return bool(out)


def wild_cards():
    """The last playoff spots can go to the most points. Teams 1 to 6 are seeded by record, and 5 has the most points."""
    points, out = {1: 90, 2: 80, 3: 70, 4: 60, 5: 100, 6: 95}, []
    for what, spots, done, more, right, count in (
            ("off", 0, 1, {}, [1, 2, 3, 4, 5, 6], 0),
            ("one spot", 1, 1, {}, [1, 2, 3, 5, 4, 6], 1),
            ("two spots", 2, 1, {}, [1, 2, 5, 6, 3, 4], 2),
            ("the regular season is over", 1, 2, {}, [1, 2, 3, 4, 5, 6], 0),
            ("a chopped league", 1, 1, {"chopped": True}, [1, 2, 3, 4, 5, 6], 0)):
        league = {"settings": {"scheduleSettings": {"matchupPeriodCount": 2, "matchupPeriods": {"1": [1], "2": [2], "3": [3]}, "playoffTeamCount": 4}},
                  "teams": [{"id": t, "playoffSeed": t, "record": {"overall": {"pointsFor": p}}} for t, p in points.items()], **more}
        got = house.points_spots({"playoffs": {"points_spots": spots}}, league, done), [t["id"] for t in sorted(league["teams"], key=lambda t: t["playoffSeed"])]
        if got != (count, right):
            out.append(f"{what}: got {got}")
    for wrong in (5, -1, "1", True):
        try:
            house.points_spots({"playoffs": {"points_spots": wrong}}, league | {"chopped": False}, 1)
            out.append(f"{wrong!r} was accepted")
        except Problem:
            pass
    print(f"{'FAIL' if out else 'ok  '} playoff spots by points")
    for p in out:
        print("     " + p)
    return bool(out)


def games_of(*results, period=1, tier="NONE", **more):
    return [{"matchupPeriodId": period, "playoffTierType": tier, "home": {"teamId": a}, "away": {"teamId": b}, "winner": w, **more} for a, b, w in results]


def league_rules():
    """The tiebreaker, the next draft and the consolation bracket, by hand."""
    def league(schedule, teams, field=6, **more):
        return {"platform": "Sleeper", "schedule": schedule, "settings": {"scheduleSettings": {"matchupPeriodCount": 2, "playoffTeamCount": field,
                "matchupPeriods": {str(w): [w] for w in range(1, 6)}}}, "teams": teams, **more}
    def team(n, wins, points, **more):
        return {"id": n, "playoffSeed": n, "record": {"overall": {"wins": wins, "losses": 10 - wins, "ties": 0, "pointsFor": points}}, **more}
    def seeds(x):
        return [t["id"] for t in sorted(x["teams"], key=lambda t: t["playoffSeed"])]
    out, on = [], {"standings": {"tiebreaker": "head_to_head"}}
    def same(what, got, want):
        if got != want:
            out.append(f"{what}: got {got}, not {want}")
    tied = lambda: [team(1, 7, 100), team(2, 7, 90), team(3, 5, 80), team(4, 5, 70)]
    x = league(games_of((2, 1, "HOME"), (3, 4, "TIE")), tied(), 2)
    same("two pairs", (house.break_ties(on, x, 1), seeds(x)), (True, [2, 1, 3, 4]))
    x = league(games_of((2, 1, "HOME")), tied(), 2)
    same("off", (house.break_ties({}, x, 1), seeds(x)), (False, [1, 2, 3, 4]))
    x = league(games_of((2, 1, "HOME")), tied(), 2, platform="ESPN")
    same("ESPN after the regular season", (house.break_ties(on, x, 2), seeds(x)), (False, [1, 2, 3, 4]))
    x = league(games_of((1, 2, "HOME"), (3, 1, "HOME"), (3, 2, "HOME")), [team(n, 7, 100 - n) for n in (1, 2, 3)] + [team(4, 2, 50)], 2)
    same("three tied", (house.break_ties(on, x, 1), seeds(x)), (True, [3, 1, 2, 4]))
    x = league(games_of((1, 2, "HOME"), (2, 3, "HOME"), (3, 1, "HOME")), [team(1, 7, 80), team(2, 7, 90), team(3, 7, 85), team(4, 2, 50)], 2)
    same("a circle goes to points", (house.break_ties(on, x, 1), seeds(x)), (True, [2, 3, 1, 4]))
    x = league(games_of((3, 2, "HOME"), (4, 3, "HOME")), [team(1, 7, 100), team(2, 5, 90), team(3, 5, 80, rankCalculatedFinal=3), team(4, 5, 70, rankCalculatedFinal=4)], 2)
    same("who made the playoffs stands", (house.break_ties(on, x, 2), seeds(x), [t["rankCalculatedFinal"] for t in x["teams"][2:]]), (True, [1, 2, 4, 3], [4, 3]))

    ten = lambda **more: [team(n, 11 - n, 100 - n, **{k: v.get(n) for k, v in more.items()}) for n in range(1, 11)]
    best, rule = {n: 200 for n in range(1, 7)} | {7: 120, 8: 150, 9: 110, 10: 130}, {"draft_order": {"missed_playoffs": "max_points", "fifth_place_game": "winner_first"}}
    def order(*a):
        return [p["team"] for p in offseason.draft_order(*a, best)]
    same("draft order in the season", order(rule, league([], ten()), 1, True), [9, 7, 10, 8, 5, 6, 4, 3, 2, 1])
    same("draft order by record", order({"draft_order": {}}, league([], ten()), 1, True), [10, 9, 8, 7, 6, 5, 4, 3, 2, 1])
    # 3 and 4 beat the top seeds in the semifinals, and 6 won the game for fifth
    semis = games_of((1, 4, "AWAY"), (2, 3, "AWAY"), period=4, tier="WINNERS_BRACKET")
    x = league(semis, ten(placeSettled={6: 5, 5: 6}))
    same("draft order before the final", [(p["team"], p["set"]) for p in offseason.draft_order(rule, x, 4, True, best)],
         [(9, True), (7, True), (10, True), (8, True), (6, True), (5, True), (2, False), (1, False), (4, False), (3, False)])
    x = league(semis, ten(rankCalculatedFinal={4: 1, 3: 2, 1: 3, 2: 4, 6: 5, 5: 6}))
    same("draft order once it's over", order(rule, x, 5, False), [9, 7, 10, 8, 6, 5, 2, 1, 3, 4])
    same("draft order off", offseason.draft_order({}, x, 5, False, best), None)

    def winner(x, live=True, done=4, config={}):
        got = offseason.consolation({"consolation": {"seeding": "max_points", **config}}, x, 2025, done, live, best)
        return got and (got["winner"], [t for t, _ in got["seeds"]])
    low = "LOSERS_CONSOLATION_LADDER"
    first = games_of((8, 7, "HOME"), period=3, tier=low, advanced=8) + games_of((10, 9, "HOME"), period=3, tier=low, advanced=10)
    last = games_of((8, 10, "AWAY"), period=4, tier=low, advanced=10, lastGame=True)
    same("consolation seeds", winner(league([], ten()), done=1), (None, [8, 10, 7, 9]))
    same("consolation semifinals", winner(league(first, ten()), done=3), (None, []))
    same("consolation winner", winner(league(first + last, ten())), (10, []))
    same("before it started", winner(league(first + last, ten()), config={"from": 2026}), None)
    toilet = [{**g, "advanced": g["away" if g["winner"] == "HOME" else "home"]["teamId"]} for g in first + last]
    same("a toilet bowl", winner(league(toilet, ten())), (None, []))
    same("ESPN's winner", winner(league(first, ten(rankCalculatedFinal={n: {8: 7, 7: 8}.get(n, n) for n in range(1, 11)}), platform="ESPN"), live=False), (8, []))
    for what, call in (("tiebreaker", lambda: house.break_ties({"standings": {"tiebreaker": "coin"}}, x, 1)),
                       ("missed_playoffs", lambda: offseason.draft_order({"draft_order": {"missed_playoffs": "luck"}}, x, 1, True, best))):
        try:
            call()
            out.append(f"a wrong {what} was accepted")
        except Problem:
            pass
    print(f"{'FAIL' if out else 'ok  '} tiebreaker, draft order and consolation bracket")
    for p in out:
        print("     " + p)
    return bool(out)


def best_lineups():
    """The quick way to the best lineup has to match trying every one."""
    def every(players, spots):
        if not spots:
            return 0, 0
        slot, rest = spots[0], spots[1:]
        tries = [every(players, rest)]
        for i, (pts, fits) in enumerate(players):
            if slot in fits:
                n, total = every(players[:i] + players[i + 1:], rest)
                tries.append((n + 1, total + pts))
        return max(tries)  # as many starters as possible, then the most points
    rng, wrong = random.Random(5), 0
    for _ in range(300):
        slots = {s: rng.randint(0, 2) for s in rng.sample((0, 2, 4, 6, 3, 5, 23, 7), 3)}
        players = [(rng.randint(-3, 30), set(lineup.FITS[rng.randint(1, 4)])) for _ in range(rng.randint(1, 6))]
        wrong += lineup.best_lineup(players, slots) != every(players, [s for s, n in slots.items() for _ in range(n)])[1]
    print(f"{'FAIL' if wrong else 'ok  '} best lineups" + (f"\n     {wrong} of 300 were not the best" if wrong else ""))
    return bool(wrong)


def main():
    failed = special_cases() + wild_cards() + league_rules() + best_lineups() + rookie_values()
    for name, options in LEAGUES.items():
        keepers, plays_median, results = name in ("keepers", "dynasty"), name == "plays the median", []
        with tempfile.TemporaryDirectory() as tmp:
            try:
                for kind in ("demo", "sleeper"):
                    here = Path(tmp) / kind
                    here.mkdir()
                    (here / "league.toml").write_text('[league]\nname = "Test"\n' + HOUSE)
                    env = {**os.environ, "LEAGUE_DIR": str(here), "RAW_DIR": str(here / "raw")}
                    if kind == "demo":
                        script("demo.py", env, *options)
                    else:
                        web = pretend(Path(tmp) / "demo" / "raw", plays_median, name == "keepers", name == "dynasty")
                        # Start from the oldest season, so both directions of the search are used
                        oldest = min(k for k in web if k.startswith("/league/") and k.count("/") == 2)
                        sleeper.download(oldest.split("/")[-1], here / "raw", get=web.get, fetch=lambda url: url.encode())
                    script("check.py", env)
                    script("stats.py", env)
                    results.append(json.loads((here / "stats.json").read_text()))
                whole = copy.deepcopy(results[1])  # comparing drops what can't match
                problems = compare(*results, keepers, plays_median) + pictures(Path(tmp) / "sleeper", results[1]["managers"], env)
                if name == "dynasty":
                    late = [p for p in results[1]["busts"] + results[1]["now"]["busts"] if p["y"] > 2024]
                    if not late or any(p["f"] > 40 for p in late):  # ranked among the 40 drafted, not the whole NFL
                        problems.append(f"rookie drafts are ranked wrong: {late}")
                    if not results[1]["dynasty"] or any(p["y"] == 2024 for p in results[1]["steals"] + results[1]["busts"]):
                        problems.append("the startup draft is graded")
                for s in results[1]["seasons"]:
                    folder = Path(tmp) / "demo" / "raw" / str(s["y"])
                    problems += house_rule_problems(s, folder, whole["rows"]) if s["chop"] else matchup_problems(s, folder, whole, plays_median)
            except AssertionError as e:
                problems = [str(e)]
        failed += bool(problems)
        print(f"{'FAIL' if problems else 'ok  '} {name}")
        for p in problems:
            print("     " + p)
    return failed


if __name__ == "__main__":
    sys.exit(bool(main()))
