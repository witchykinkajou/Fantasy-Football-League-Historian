# /// script
# requires-python = ">=3.11"
# ///
"""Serve a made-up league the way Sleeper would, and check that nothing changes on the way through.

uv run tests/test_sleeper.py
Each league goes to stats.json twice: straight from the demo, and as Sleeper answers read by sleeper.py.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sleeper  # noqa: E402

LEAGUES = {"standard": ["--first", "2023"], "superflex": ["--first", "2024", "--teams", "12", "--shape", "superflex"],
           "defense, six in the playoffs": ["--first", "2024", "--teams", "12", "--shape", "defense", "--playoffs", "6"],
           "nine teams": ["--first", "2025", "--teams", "9"], "first season": ["--first", "2026", "--through", "5"],
           "playoffs just set": ["--first", "2025", "--through", "14"], "finished": ["--first", "2024", "--through", "99"],
           "plays the median": ["--first", "2025"], "keepers": ["--first", "2024"],
           "dynasty": ["--first", "2024"],
           "chopped": ["--first", "2024", "--teams", "16", "--chopped", "--through", "9"], "chopped, finished": ["--first", "2025", "--chopped", "--through", "99"]}
# Only the chopped leagues use it
HOUSE = '[[house_rules]]\nposition = "QB"\nstat = "pass_touchdown"\npoints = 10\ncalled = "Bonus"\n'
SLOT = {n: s for s, n in sleeper.SLOTS.items()}
POSITION = {n: p for p, n in sleeper.POSITIONS.items()}
STAT = {str(n): s for s, n in sleeper.STATS.items()}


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
                               "last_scored_leg": done, "league_average_match": int(plays_median)}}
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
        web[f"/league/{lid}/drafts"] = [{"draft_id": f"D{year}", "start_time": 1}]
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
    skip = {"now", "steals", "busts", "drafts", "pickups", "noqb"}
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
    if not chop["extra"] or any(abs(r["pf"] - total[r["m"]]) > 0.02 for r in rows if r["y"] == season["y"]):
        return ["house rule: season points are wrong"]
    return []


def main():
    failed = 0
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
                problems = compare(*results, keepers, plays_median) + pictures(Path(tmp) / "sleeper", results[1]["managers"], env)
                if name == "dynasty":
                    late = [p for p in results[1]["busts"] + results[1]["now"]["busts"] if p["y"] > 2024]
                    if not late or any(p["f"] > 40 for p in late):  # ranked among the 40 drafted, not the whole NFL
                        problems.append(f"rookie drafts are ranked wrong: {late}")
                for s in results[1]["seasons"]:
                    if s["chop"]:
                        problems += house_rule_problems(s, Path(tmp) / "demo" / "raw" / str(s["y"]), results[1]["rows"])
            except AssertionError as e:
                problems = [str(e)]
        failed += bool(problems)
        print(f"{'FAIL' if problems else 'ok  '} {name}")
        for p in problems:
            print("     " + p)
    return failed


if __name__ == "__main__":
    sys.exit(bool(main()))
