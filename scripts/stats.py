# /// script
# requires-python = ">=3.11"
# ///
"""Turn data/raw into the league's stats.json, the only data the site uses. Works offline.

Run pull.py and check.py first.
"Per game" means per week a team had a game; a two-week playoff game is two weeks.
"""
import json
import shutil
import sys
from collections import Counter, defaultdict
from statistics import median

import elo
import offseason
import values
from espn import NOT_STARTING, RAW, load, merge_log, saved_seasons, week_points, weeks, who_had_whom
from house import add_house_rules, break_ties, earned, house_rules, in_force, points_spots, where_counted
from league import Problem, account, folder, name_teams, owner_of, settings
from lineup import left_on_bench

POSITION = {1: "QB", 2: "RB", 3: "WR", 4: "TE"}
# Skill radar: ESPN's stat numbers, and its lineup slots in the order they are shown
NFL_STATS = {"py": 3, "ptd": 4, "cmp": 1, "att": 0, "ry": 24, "rtd": 25, "car": 23, "cy": 42, "ctd": 43, "rec": 53}
SLOTS = {0: "QB", 1: "Team QB", 2: "RB", 4: "WR", 6: "TE", 3: "RB/WR", 5: "WR/TE", 23: "FLEX", 25: "Rookie", 7: "SFLEX",
         8: "DT", 9: "DE", 24: "EDGE", 11: "DL", 10: "LB", 12: "CB", 13: "S", 14: "DB", 15: "DP",
         16: "D/ST", 17: "K", 18: "P", 19: "HC"}

# Which of a Sleeper user's two pictures to try, in order
PICTURES = {"profile": ("profile", "team"), "team": ("team", "profile"), "none": ()}


def slot_name(number):
    return SLOTS.get(number, f"Slot {number}")


def lineup(league):
    """{slot name: how many start}, in display order"""
    counts = {int(k): n for k, n in league["settings"]["rosterSettings"]["lineupSlotCounts"].items()
              if n and int(k) not in NOT_STARTING}
    order = list(SLOTS)
    return {slot_name(k): counts[k] for k in sorted(counts, key=lambda k: order.index(k) if k in order else 99)}


def starter_tier(teams, slots):
    """How many players at each position count as starters across the league. A flex spot is mostly RB or WR."""
    n = slots.get
    flex = 0.4 * n("FLEX", 0) + 0.5 * n("RB/WR", 0)
    return {"QB": max(1, teams * (n("QB", 0) + n("SFLEX", 0) + n("Team QB", 0))),
            "RB": max(1, round(teams * (n("RB", 0) + flex))),
            "WR": max(1, round(teams * (n("WR", 0) + flex + 0.5 * n("WR/TE", 0)))),
            "TE": max(1, round(teams * (n("TE", 0) + 0.5 * n("WR/TE", 0))))}


def last_place(config, season, rows):
    """The loser for a finished season. A name typed in the settings beats the rule."""
    typed = config.get("results", {}).get(str(season))
    if typed:
        return typed
    if config.get("rule", "worst_record") != "worst_record":
        return None
    if any(r["cut"] for r in rows):  # a chopped league: the first one out
        return max((r for r in rows if r["fin"]), key=lambda r: r["fin"])["m"]
    return min(rows, key=lambda r: ((r["w"] + r["t"] / 2) / max(r["w"] + r["l"] + r["t"], 1), r["pf"]))["m"]


def r2(x):
    return round(x + 0.0, 2)


def roto_points(teams):
    """{team: total}, where last in a category gets 1 point, first gets one per team, and ties split."""
    def per(a, b):
        return lambda s: s[a] / s[b] if s[b] else 0
    cats = [lambda s, k=k: s[k] for k in ("py", "ptd", "ry", "rtd", "cy", "ctd", "rec")]
    cats += [per("cmp", "att"), per("ry", "car"), per("cy", "rec")]
    out = Counter()
    for cat in cats:
        vals = {t: cat(s) for t, s in teams.items()}
        for t, v in vals.items():
            out[t] += 1 + sum(1 if v > o else 0.5 if v == o else 0 for u, o in vals.items() if u != t)
    return out


def season_totals(season, done):
    """{player id: (points, position, name)} for every NFL player, through the last finished week."""
    out = {}
    for x in load(season, "players")["players"]:
        unfinished = sum(s.get("appliedTotal", 0) for s in x["player"].get("stats", [])
                         if s["seasonId"] == season and s["scoringPeriodId"] > done
                         and (s["statSourceId"], s["statSplitTypeId"]) == (0, 1))
        for s in x["player"].get("stats", []):
            if (s["seasonId"], s["scoringPeriodId"], s["statSourceId"], s["statSplitTypeId"]) == (season, 0, 0, 0):
                out[x["id"]] = (r2(s.get("appliedTotal", 0) - unfinished), POSITION.get(x["player"]["defaultPositionId"]),
                                x["player"]["fullName"])
    return out


def name_pictures(leagues, names, choice):
    """Copies the pictures pull.py saved from Sleeper into photos/sleeper, with a list of whose is whose"""
    saved, out = RAW / "pictures", folder() / "photos" / "sleeper"
    if choice not in PICTURES:
        raise Problem(f'pictures should be one of: {", ".join(PICTURES)}.')
    if not saved.is_dir():
        return
    shutil.rmtree(out, ignore_errors=True)  # this folder only ever holds these copies
    owners = {names[y][t["id"]]: owner_of(t) for y in sorted(leagues) for t in leagues[y]["teams"]}
    index = {}
    for name, owner in owners.items():
        found = [p for k in PICTURES[choice] if owner and (p := saved / f"{account(owner)}-{k}").is_file()]
        if found:
            out.mkdir(parents=True, exist_ok=True)
            index[name] = found[0].name
            shutil.copy(found[0], out)
    if index:
        (out / "names.json").write_text(json.dumps(index, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main():
    config = settings()
    rules = house_rules(config)
    years = saved_seasons()
    if not years:
        raise Problem("No finished weeks found. Run pull.py first.")
    leagues = {y: load(y, "league") for y in years}
    names = name_teams(leagues, config.get("managers", []))
    name_pictures(leagues, names, config.get("league", {}).get("pictures", "profile"))
    tiers, slot_order = {}, {}
    warnings, seasons, games, rows, stints = [], [], [], [], defaultdict(float)
    stint_weeks, starts, trades, picks, radar, quarterbacks = Counter(), Counter(), [], [], [], set()
    # Sleeper says which leagues are dynasty leagues. For ESPN it's a setting.
    dynasty = config.get("league", {}).get("dynasty", bool(leagues[years[-1]].get("dynasty")))
    market = values.saved(lineup(leagues[years[-1]])) if dynasty else None
    held = {}  # {manager: player ids} at the end of the season before
    for season in years:
        league = load(season, "league")
        status, sched, slots = league["status"], league["settings"]["scheduleSettings"], lineup(league)
        last, done, live = weeks(league)
        tiers[season] = starter_tier(len(league["teams"]), slots)
        slot_order.update(slots)
        regular = sched["matchupPeriodCount"]
        log = merge_log(load(season, f"moves{w:02}") for w in range(0, last + 1))
        known, _, found = who_had_whom(log, lambda w: load(season, f"roster{w:02}"), last)
        name = names[season]

        # Games
        extra, left_out = add_house_rules(season, league, done, rules)
        if left_out:
            print(f"Note: {season} house rule points for {', '.join(x['player'] for x in left_out)} would turn around a playoff "
                  "game that was already played, so they don't count")
        ties = break_ties(config, league, done)
        wild = points_spots(config, league, done)  # after the house rule points, which count here too
        weekly, kind_of_week, final, adjusted, adjusted_regular = {}, {}, None, Counter(), Counter()
        for g in league["schedule"]:
            span = sched["matchupPeriods"][str(g["matchupPeriodId"])]
            tier = g.get("playoffTierType", "NONE")
            kind = "regular" if g["matchupPeriodId"] <= regular else "bracket" if tier == "WINNERS_BRACKET" else "consolation"
            if league.get("chopped") and g["home"]["pointsByScoringPeriod"]:
                weekly[g["home"]["teamId"], span[0]] = g["home"]["totalPoints"]
                kind_of_week[g["home"]["teamId"], span[0]] = kind
                if g["home"].get("adjustment"):
                    adjusted[g["home"]["teamId"]] += g["home"]["adjustment"]
                    adjusted_regular[g["home"]["teamId"]] += g["home"]["adjustment"]
            if "home" not in g or "away" not in g:
                continue  # bye, or a chopped league
            for side in ("home", "away"):
                for w in span:
                    if w <= done:
                        pts = g[side]["pointsByScoringPeriod"][str(w)]
                        if w == span[0] and g[side].get("adjustment"):  # commissioner's scoring change
                            pts += g[side]["adjustment"]
                            adjusted[g[side]["teamId"]] += g[side]["adjustment"]
                            if kind == "regular":
                                adjusted_regular[g[side]["teamId"]] += g[side]["adjustment"]
                            print(f"Note: {season} week {w}, {name[g[side]['teamId']]} adjusted by {g[side]['adjustment']}")
                        weekly[g[side]["teamId"], w] = pts
                        kind_of_week[g[side]["teamId"], w] = kind
            if kind == "bracket" and (final is None or g["matchupPeriodId"] >= final["matchupPeriodId"]):
                final = g
            if g.get("winner") not in ("HOME", "AWAY", "TIE") or max(span) > done:
                continue
            h, a = g["home"], g["away"]
            games.append({"y": season, "w": span[0], "k": kind, "a": name[h["teamId"]], "b": name[a["teamId"]],
                          "pa": r2(h["totalPoints"]), "pb": r2(a["totalPoints"]),
                          "win": {"HOME": name[h["teamId"]], "AWAY": name[a["teamId"]], "TIE": None}[g["winner"]],
                          **({"changed": True} if g.get("changed") else {})})

        for x in extra:  # already in the scores, but not in any lineup
            adjusted[x["team"]] += x["points"]
            if kind_of_week[x["team"], x["week"]] == "regular":
                adjusted_regular[x["team"]] += x["points"]

        def rosters(file):
            return {name[t["id"]]: {e["playerId"] for e in (t.get("roster") or {}).get("entries", [])} for t in load(season, file)["teams"]}
        upcoming = [g for g in league["schedule"] if live and "home" in g and "away" in g and g.get("winner") not in ("HOME", "AWAY", "TIE")
                    and min(sched["matchupPeriods"][str(g["matchupPeriodId"])]) > done
                    and (g["matchupPeriodId"] <= regular or g.get("playoffTierType") == "WINNERS_BRACKET")]
        soon = min((g["matchupPeriodId"] for g in upcoming), default=None)

        # Luck, regular season only
        expected, wins_available = Counter(), 0
        reg_weeks = [w for p in range(1, regular + 1) for w in sched["matchupPeriods"][str(p)] if w <= done]
        for w in reg_weeks:
            pts = {t: weekly[t, w] for t in name if (t, w) in weekly}  # a team can have a bye in an odd-sized league
            if len(pts) < 2 or league.get("chopped"):
                continue
            wins_available += len(pts) / 2
            if league.get("medianGame"):  # a second result each week against the median, which has no luck in it
                middle = median(pts.values())
                wins_available += sum(1 if p > middle else 0.5 if p == middle else 0 for p in pts.values())
                for t, p in pts.items():
                    expected[t] += 1 if p > middle else 0.5 if p == middle else 0
            for t in pts:
                others = [p for u, p in pts.items() if u != t]
                expected[t] += sum(1 if pts[t] > p else 0.5 if pts[t] == p else 0 for p in others) / len(others)

        # Lineup points by how the player was acquired
        credit = defaultdict(Counter)
        # Regular season only, so every team has the same number of weeks
        ruled, counted = in_force(season, rules), where_counted(league)
        slot_counts = {int(k): n for k, n in league["settings"]["rosterSettings"]["lineupSlotCounts"].items() if n and int(k) not in NOT_STARTING}
        bench = {}  # (team, week): points left on it
        nfl, slot_pts, slot_n, trend = {t: Counter() for t in name}, defaultdict(Counter), defaultdict(Counter), defaultdict(list)
        for w in range(1, done + 1):
            for team in load(season, f"roster{w:02}")["teams"]:
                t = team["id"]
                if (t, w) not in weekly:
                    continue
                entries = (team.get("roster") or {}).get("entries", [])
                if w in reg_weeks:
                    def worth(e, extra=ruled if (t, w) in counted else ()):
                        return (week_points(e, season, w) or 0) + sum(p for _, p in earned(season, w, e["playerPoolEntry"]["player"], extra))
                    bench[t, w] = left_on_bench(entries, worth, slot_counts)
                for e in entries:
                    if e["lineupSlotId"] in NOT_STARTING:
                        continue
                    pts, kind = week_points(e, season, w) or 0, known[w, t, e["playerId"]]
                    player = e["playerPoolEntry"]["player"]["fullName"]
                    credit[t][kind] += pts
                    if e["playerPoolEntry"]["player"]["defaultPositionId"] == 1:
                        quarterbacks.add((season, player))
                    if w in reg_weeks:
                        slot = slot_name(e["lineupSlotId"])
                        slot_order.setdefault(slot)
                        slot_pts[t][slot] += pts
                        slot_n[t][slot] += 1
                        for s in e["playerPoolEntry"]["player"].get("stats", []):
                            if (s["seasonId"], s["scoringPeriodId"], s["statSourceId"], s["statSplitTypeId"]) == (season, w, 0, 1):
                                for k, number in NFL_STATS.items():
                                    nfl[t][k] += s.get("stats", {}).get(str(number), 0)
                    stints[season, name[t], player, kind] += pts
                    stint_weeks[season, name[t], player, kind] += 1
                    starts[name[t], player] += 1

            if w in reg_weeks:
                for t, p in roto_points(nfl).items():
                    trend[t].append(p)
        for t in name:
            radar.append({"y": season, "m": name[t], "s": {k: round(nfl[t][k]) for k in NFL_STATS},
                          "p": {k: [r2(slot_pts[t][k]), slot_n[t][k]] for k in slot_pts[t]}, "tr": trend[t]})

        # Losses the best lineup would have won, or in a chopped league, the week it would have survived
        cost, chopped_in = Counter(), {t["id"]: t.get("choppedWeek") for t in league["teams"]}
        for g in league["schedule"]:
            span = sched["matchupPeriods"][str(g["matchupPeriodId"])]
            if g["matchupPeriodId"] <= regular and max(span) <= done and g.get("winner") in ("HOME", "AWAY") and "away" in g:
                won, lost = (g["home"], g["away"]) if g["winner"] == "HOME" else (g["away"], g["home"])
                cost[lost["teamId"]] += r2(lost["totalPoints"] + sum(bench.get((lost["teamId"], w), 0) for w in span)) > r2(won["totalPoints"])
        for t, w in chopped_in.items():
            stayed = [p for (u, x), p in weekly.items() if x == w and chopped_in[u] != w]
            if stayed and (t, w) in weekly:
                cost[t] += r2(weekly[t, w] + bench.get((t, w), 0)) > r2(min(stayed))

        # Trades: one per pair of teams per week
        swaps = {(w, p, a, b) for w, p, a, b in found}
        for m in log.values():
            if m.get("status") == "EXECUTED":
                swaps |= {(m["scoringPeriodId"], i["playerId"], i["fromTeamId"], i["toTeamId"])
                          for i in m.get("items", []) if i["type"] == "TRADE"}
        swaps = {s for s in swaps if s[2] and s[3]}  # both sides have to be known
        pairs = {(w, frozenset((a, b))) for w, _, a, b in swaps}
        # A player traded twice in one week looks like a third, one-way trade. Drop it.
        ways = {(w, a, b) for w, _, a, b in swaps}
        for w, pair in list(pairs):
            a, b = pair
            one_way = ((w, a, b) in ways) != ((w, b, a) in ways)
            if one_way and any({(w, frozenset((a, c))), (w, frozenset((b, c)))} <= pairs for c in name if c not in pair):
                pairs.discard((w, pair))
        trades += [{"y": season, "p": sorted(name[t] for t in pair)} for _, pair in sorted(pairs, key=lambda x: (x[0], sorted(x[1])))]
        count = Counter(t for _, pair in pairs for t in pair)
        for t in league["teams"]:
            # Sleeper has three-way trades, which show up here as more than one pair
            if league.get("platform") != "Sleeper" and count[t["id"]] != t["transactionCounter"]["trades"]:
                warnings.append(f"{season} {name[t['id']]}: {count[t['id']]} trades found, "
                                f"{league.get('platform', 'ESPN')} counts {t['transactionCounter']['trades']}")

        # Draft: place at his position when picked against place at the end
        totals = season_totals(season, done if live else 99)
        end, drafted = {}, Counter()
        for pos in POSITION.values():
            ranked = sorted((p for p in totals if totals[p][1] == pos), key=lambda p: -totals[p][0])
            place = {}
            for i, p in enumerate(ranked):  # tied players share the better place
                place.setdefault(totals[p][0], i + 1)
            end.update({p: place[totals[p][0]] for p in ranked})
        order = sorted(league.get("draftDetail", {}).get("picks", []), key=lambda p: p["overallPickNumber"])
        # A dynasty league's yearly draft is mostly rookies. Next to the whole NFL they'd nearly all look like busts,
        # so when a draft fills less than half the rosters, its players are ranked against each other instead.
        rookies = 0 < len(order) < sum(len(t["roster"]["entries"]) for t in load(season, "roster01")["teams"]) / 2
        if dynasty:  # the startup draft had the whole NFL in it, so only the rookie drafts since are graded
            order = [p for p in order if p.get("rookieDraft", rookies)]
            rookies = bool(order)
        if rookies:
            taken = [p["playerId"] for p in order if p["playerId"] in totals]
            end = {p: 1 + sum(totals[o][1] == totals[p][1] and totals[o][0] > totals[p][0] for o in taken) for p in taken}
        for pick in order:
            pts, pos, player = totals.get(pick["playerId"], (0, POSITION.get(pick.get("defaultPositionId")), pick.get("fullName")))
            if market is None and pick["playerId"] not in totals:
                continue
            if pos:
                drafted[pos] += 1
                picks.append({"y": season, "m": name[pick["teamId"]], "p": player, "pos": pos, "o": pick["overallPickNumber"],
                              "r": pick["roundId"], "d": drafted[pos], "f": end.get(pick["playerId"], 999) if pts or rookies else 999, "pts": r2(pts)})
                if market:
                    picks[-1]["id"] = pick["playerId"]  # grade() takes it back out
        if market:
            values.grade([p for p in picks if p["y"] == season], market)

        # One row per team
        champ = None
        if not live:
            if final and final["winner"] in ("HOME", "AWAY"):
                champ = name[final[final["winner"].lower()]["teamId"]]
            else:
                champ = next((name[t["id"]] for t in league["teams"] if t.get("rankCalculatedFinal") == 1), None)
        in_playoffs = sched["playoffTeamCount"]
        for t in league["teams"]:
            i = t["id"]
            rec, mine = t["record"]["overall"], {w: p for (u, w), p in weekly.items() if u == i}
            reg = [p for w, p in mine.items() if kind_of_week[i, w] == "regular"]
            post = [p for w, p in mine.items() if kind_of_week[i, w] != "regular"]
            for k in ("DRAFT", "ADD", "TRADE", None):
                credit[i][k] += 0
            if abs(sum(slot_pts[i].values()) + adjusted_regular[i] - sum(reg)) > 0.1:
                warnings.append(f"{season} {name[i]}: slot points do not add up to regular season points")
            if credit[i][None] or abs(sum(credit[i].values()) + adjusted[i] - sum(mine.values())) > 0.1:
                warnings.append(f"{season} {name[i]}: lineup credit does not add up to team points")
            rows.append({"y": season, "m": name[i], "seed": t["playoffSeed"], "cut": t.get("choppedWeek"),
                         "fin": t.get("rankCalculatedFinal") or None, "po": t["playoffSeed"] <= in_playoffs and not league.get("chopped"),
                         "w": rec["wins"], "l": rec["losses"], "t": rec["ties"], "pf": r2(sum(reg) if league.get("chopped") else rec["pointsFor"]),
                         "pa": r2(rec["pointsAgainst"]), "xw": r2(expected[i]), "rg": len(reg), "rp": r2(sum(reg)),
                         "pg": len(post), "pp": r2(sum(post)), "g": len(mine), "dr": r2(credit[i]["DRAFT"]),
                         "ad": r2(credit[i]["ADD"]), "tr": r2(credit[i]["TRADE"]),
                         "adds": t["transactionCounter"]["acquisitions"], "drops": t["transactionCounter"]["drops"],
                         "trades": t["transactionCounter"]["trades"], "cost": cost[i]})
        if abs(sum(expected.values()) - wins_available) > 0.01:
            warnings.append(f"{season}: expected wins do not add up")
        best = {t: sum(weekly[t, w] + (bench.get((t, w)) or 0) for w in reg_weeks if (t, w) in weekly) for t in name}
        order = offseason.draft_order(config, league, done, live, best) if season == years[-1] else None
        side = offseason.consolation(config, league, season, done, live, best)
        if side:
            typed = config["consolation"].get("results", {}).get(str(season))
            side = {**side, "winner": typed or name.get(side["winner"]), "seeds": [[name[t], v] for t, v in side["seeds"]],
                    "games": [{"w": sched["matchupPeriods"][str(g["matchupPeriodId"])][0], "a": name[g["home"]["teamId"]], "b": name[g["away"]["teamId"]],
                               "pa": r2(g["home"]["totalPoints"]), "pb": r2(g["away"]["totalPoints"]), "over": g["winner"] in ("HOME", "AWAY", "TIE"),
                               "win": name[g[g["winner"].lower()]["teamId"]] if g["winner"] in ("HOME", "AWAY") else None} for g in side["games"]]}
        final_teams = [name[final[s]["teamId"]] for s in ("home", "away")] if final else None
        decided = final and (champ or final["matchupPeriodId"] == max(map(int, sched["matchupPeriods"])))
        size = len(league["teams"])
        chop = None
        if league.get("chopped"):
            for n, r in enumerate(sorted(rows[-size:], key=lambda r: (-(r["cut"] or 99), r["seed"] if r["cut"] else -r["pf"])), 1):
                r["seed"] = n  # house rules can change who leads
            out_in = {t["id"]: t["choppedWeek"] for t in league["teams"]}
            chop = {"weeks": reg_weeks,
                    "scores": {name[t]: [r2(weekly[t, w]) if (t, w) in weekly else None for w in reg_weeks] for t in name},
                    "out": [{"w": w, "m": name[t], "p": r2(weekly.get((t, w), 0)),
                             # the lowest score that stayed in, which is what it took to survive
                             "safe": r2(min((p for (u, x), p in weekly.items() if x == w and out_in[u] != w), default=0))}
                            for t, w in sorted(out_in.items(), key=lambda x: (x[1] or 0, weekly.get(x, 0))) if w and w <= done]}
        seasons.append({"y": season, "live": live, "through": done, "regular": max(w for p in range(1, regular + 1) for w in sched["matchupPeriods"][str(p)]), "end": status["finalScoringPeriod"],
                        "size": size, "rookies": rookies, "valued": bool(market and rookies), "chop": chop,
                        "kept": elo.kept(held, rosters(f"roster{(reg_weeks or [1])[0]:02}")),
                        "next": {"w": sched["matchupPeriods"][str(soon)][0], "games": sorted(sorted(name[g[s]["teamId"]] for s in ("home", "away"))
                                                                                             for g in upcoming if g["matchupPeriodId"] == soon)} if soon else None,
                        # Regular season points week by week, and what the best lineup would have added
                        "weekly": {"w": reg_weeks, "pts": {name[t]: [r2(weekly[t, w]) if (t, w) in weekly else None for w in reg_weeks] for t in name},
                                   "left": {name[t]: [bench.get((t, w)) for w in reg_weeks] for t in name}},
                        # w is the game's first week, the way games are listed
                        "extra": [{"w": x["game"], "m": name[x["team"]], "p": x["player"], "pts": x["points"], "rule": x["rule"]} for x in extra], "teams": in_playoffs, "wild": wild, "ties": ties, "consol": side,
                        "draft": order and {"by": config["draft_order"].get("missed_playoffs", "record"),
                                            "picks": [{"m": name[p["team"]], "v": p["v"], "place": p["place"], "set": p["set"],
                                                       "to": name.get(league.get("tradedFirsts", {}).get(str(p["team"])))} for p in order]},
                        "champ": champ,
                        "toilet": None if live else last_place(config.get("last_place", {}), season, rows[-size:]),
                        "final": final_teams if decided else None})
        held = rosters(f"roster{done:02}")

    ratings = elo.saved(seasons, games)
    for s in seasons:
        s["elo"] = ratings[s["y"]]
    adds = sorted(((pts, *k[:3], stint_weeks[k]) for k, pts in stints.items() if k[3] == "ADD"), reverse=True)
    no_qb = [a for a in adds if (a[1], a[3]) not in quarterbacks]
    def pickups(found, n):
        return [{"y": y, "m": m, "p": p, "pts": r2(pts), "n": w} for pts, y, m, p, w in found[:n]]
    rookie_years = {s["y"] for s in seasons if s["rookies"]}
    steals = [p for p in picks if p["f"] < p["d"] and p["pts"] > 0 and (p["y"] in rookie_years or p["f"] <= tiers[p["y"]][p["pos"]])]
    busts = [p for p in picks if p["r"] <= 5 and p["f"] > p["d"]]
    done_years = {s["y"] for s in seasons if not s["live"]}
    graded = done_years
    def gap(p):
        return p["f"] - p["d"]
    if market:  # values are always today's, so there's no season to wait for
        steals, busts = [p for p in picks if p["f"] < p["d"] and p["g"] > 0], [p for p in picks if p["f"] > p["d"] and p["g"] < 0]
        graded = set(years)
        def gap(p):
            return -p["g"]
    order = sorted({r["m"] for r in rows}, key=str.lower)
    now = seasons[-1]["y"]
    # Each season's draft on its own
    yearly = {y: {"steals": sorted((p for p in steals if p["y"] == y), key=lambda p: (gap(p), -p["pts"]))[:6],
                  "busts": sorted((p for p in busts if p["y"] == y), key=lambda p: (-gap(p), p["o"]))[:6]} for y in years}
    out = {
        "now": {**yearly[now],
                "pickups": pickups([a for a in adds if a[1] == now], 10),
                "noqb": pickups([a for a in no_qb if a[1] == now], 10)},
        "seasons": seasons, "tier": tiers[now], "slots": [s for s in [*SLOTS.values(), *slot_order] if s in slot_order], "managers": order, "rows": rows, "games": games, "trades": trades, "radar": radar,
        "pickups": pickups(adds, 10), "noqb": pickups(no_qb, 10),
        "steals": sorted((p for p in steals if p["y"] in graded), key=gap)[:10],
        "busts": sorted((p for p in busts if p["y"] in graded), key=lambda p: -gap(p))[:10],
        "started": {m: [[p, n] for (who, p), n in starts.most_common() if who == m][:5] for m in order},
        "drafts": {m: {"steal": min((p for p in steals if p["m"] == m and p["y"] in graded), key=gap, default=None),
                       "bust": min((p for p in busts if p["m"] == m and p["y"] in graded), key=lambda p: -gap(p), default=None)}
                   for m in order},
        "dynasty": dynasty, "yearly": yearly,
        # Rookie drafts by value: every pick, newest draft first, and how each manager has done
        "rookie": {**market.source, "picks": sorted(picks, key=lambda p: (-p["y"], p["o"])),
                   "all": values.drafters(picks),
                   "years": {y: values.drafters([p for p in picks if p["y"] == y]) for y in years}} if market else None,
    }
    for w in warnings:
        print("WARNING: " + w)
    out["slots"] = list(dict.fromkeys(out["slots"]))
    path = folder() / "stats.json"
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Wrote {path}, {path.stat().st_size // 1024} KB, {len(games)} games, {len(warnings)} warnings")
    # For [[managers]] in league.toml. update.py shows this line at the top of the run on GitHub.
    print(f"TEAM NUMBERS {now}: " + ", ".join(f"{i} {name}" for i, name in sorted(names[now].items())))
    return bool(warnings)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Problem as e:
        sys.exit(f"STOPPED: {e}")
