"""Reads a Sleeper league and saves it in the same shape as ESPN's data, so every other script just works.

Sleeper needs no login. A Sleeper league gets a new ID every season. Each season points back to the one
before, so one ID is enough to find the whole history, and newer seasons are found through the managers.
"""
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import cache

from league import Problem, account

API = "https://api.sleeper.app/v1"
PICTURES = "https://sleepercdn.com/"
BIGGEST = 10_000_000  # bytes
SLOTS = {"QB": 0, "RB": 2, "WR": 4, "TE": 6, "FLEX": 23, "SUPER_FLEX": 7, "REC_FLEX": 5, "WRRB_FLEX": 3, "K": 17,
         "DEF": 16, "DL": 11, "LB": 10, "DB": 14, "IDP_FLEX": 15}
NOT_LINEUP = {"BN", "IR", "TAXI"}
BENCH = 20
# Which of those slots each position can fill
FITS = {"QB": [0, 7], "RB": [2, 3, 23, 7], "WR": [4, 3, 5, 23, 7], "TE": [6, 5, 23, 7], "K": [17], "DEF": [16],
        "DL": [11, 15], "LB": [10, 15], "DB": [14, 15]}
POSITIONS = {"QB": 1, "RB": 2, "WR": 3, "TE": 4, "K": 5, "DEF": 16}
STATS = {"pass_yd": 3, "pass_td": 4, "pass_cmp": 1, "pass_att": 0, "rush_yd": 24, "rush_td": 25, "rush_att": 23,
         "rec_yd": 42, "rec_td": 43, "rec": 53, "idp_tkl_solo": 108}


@cache
def connection():
    import requests  # only needed for a real download
    return requests.Session()


def web(path):
    """Sleeper's answer, or None when it has nothing there."""
    import requests
    try:
        r = connection().get(API + path, timeout=60)
    except requests.RequestException as e:
        raise Problem(f"Could not reach Sleeper ({type(e).__name__}).") from None
    if r.status_code == 404:
        return None
    if r.status_code != 200:
        raise Problem(f"Sleeper answered HTTP {r.status_code}.")
    return r.json()


def picture(url):
    """An image from Sleeper, or None. Team pictures are links people can set, so only Sleeper's own site is trusted."""
    if not url.startswith(PICTURES):
        return None
    import requests
    try:
        with connection().get(url, timeout=30, stream=True, allow_redirects=False) as r:
            data = b""
            for part in r.iter_content(65536) if r.status_code == 200 else ():
                data += part
                if len(data) > BIGGEST:
                    return None
    except (requests.RequestException, OSError):
        return None
    return data or None


def save_pictures(raw, members, fetch):
    """Each person's profile and team picture, filed under a stand-in for their account"""
    folder, wanted = raw / "pictures", {}
    for m in members.values():
        profile = f"{PICTURES}avatars/{m['avatar']}" if m.get("avatar") else None
        for kind, url in (("profile", profile), ("team", m.get("teamAvatar"))):
            wanted[folder / f"{account(m['id'])}-{kind}"] = url
    folder.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        found = list(pool.map(lambda url: fetch(url) if url else None, wanted.values()))
    for (path, url), data in zip(wanted.items(), found):
        if data:
            path.write_bytes(data)
        elif not url:
            path.unlink(missing_ok=True)  # taken down since the last download
    print(f"Pictures: saved {sum(map(bool, found))} of {sum(map(bool, wanted.values()))}")


def weekly(get, path, weeks):
    """{week: answer}, asking for a few weeks at a time. Sleeper allows 1,000 requests a minute."""
    with ThreadPoolExecutor(6) as pool:
        return dict(zip(weeks, pool.map(lambda w: get(f"{path}/{w}"), weeks)))


def seasons(get, league_id):
    """Every season of the league that has kicked off, oldest first."""
    newest = get(f"/league/{league_id}")
    if not newest:
        raise Problem(f"Sleeper has no league with the ID {league_id}.")
    while True:
        later = None
        for user in (get(f"/league/{newest['league_id']}/users") or [])[:3]:
            theirs = get(f"/user/{user['user_id']}/leagues/nfl/{int(newest['season']) + 1}") or []
            later = later or next((x for x in theirs if x.get("previous_league_id") == newest["league_id"]), None)
        if not later:
            break
        newest = later
    out, league = [], newest
    while league:
        # A league nobody ever played in can still be marked complete
        if league["status"] in ("in_season", "post_season", "complete") and league["settings"].get("last_scored_leg"):
            out.append(league)
        before = league.get("previous_league_id")
        league = get(f"/league/{before}") if before and before != "0" else None
    return out[::-1]


def position(person):
    """Where someone plays. A two-way player can be listed on defense, but fantasy leagues use him on offense."""
    listed = [person.get("position"), *(person.get("fantasy_positions") or [])]
    return next((p for p in listed if p in POSITIONS), None)


def score(row):
    """A team's points for the week, with any change the commissioner made."""
    return row["custom_points"] if row.get("custom_points") is not None else row.get("points") or 0


class Season:
    def __init__(self, get, league, people, before):
        self.get, self.league, self.people, self.before = get, league, people, before
        self.id, self.year, s = league["league_id"], int(league["season"]), league["settings"]
        self.rosters = get(f"/league/{self.id}/rosters") or []
        self.teams = {r["roster_id"] for r in self.rosters}
        self.counted = any((r.get("settings") or {}).get("fpts") for r in self.rosters)
        self.bracket = get(f"/league/{self.id}/winners_bracket") or []
        self.losers = get(f"/league/{self.id}/losers_bracket") or []
        playoffs, size = s.get("playoff_week_start") or 0, s.get("playoff_teams") or 0
        rounds = []
        if playoffs and size:
            count = max([(size - 1).bit_length(), *(g["r"] for g in self.bracket)])
            style, week = s.get("playoff_round_type") or 0, playoffs
            for r in range(1, count + 1):
                long = 2 if style == 2 or (style == 1 and r == count) else 1
                rounds.append(list(range(week, week + long)))
                week += long
        self.end = rounds[-1][-1] if rounds else s.get("last_scored_leg") or 17
        self.done = self.end if league["status"] == "complete" else min(s.get("last_scored_leg") or 0, self.end)
        self.last = min(self.done + 1, self.end)
        self.weeks = {w: {m["roster_id"]: m for m in rows or []}
                      for w, rows in weekly(get, f"/league/{self.id}/matchups", range(1, self.last + 1)).items()}
        # A league can start partway through the NFL season. Go by the first scores, because start_week can be wrong.
        start = next((w for w, rows in self.weeks.items() if any(m.get("matchup_id") and m.get("points") for m in rows.values())), 99)
        spans = [[w] for w in range(start, playoffs if rounds else self.end + 1)]
        self.regular, self.periods = len(spans), dict(enumerate(spans + rounds, 1))
        self.dynasty = s.get("type") == 2
        self.chopped = {}
        if s.get("type") == 3:
            self.set_chops(start)
        self.stats = {w: x or {} for w, x in weekly(get, f"/stats/nfl/regular/{self.year}", range(1, self.done + 1)).items()}

    def set_chops(self, start):
        """A chopped league has no games. The lowest score goes home each week, until one team is left."""
        # A team thrown out before the first scores counts as gone in the first week
        self.chopped = {r["roster_id"]: max(w, start) if (w := (r.get("settings") or {}).get("eliminated")) else None for r in self.rosters}
        gone = [w for w in self.chopped.values() if w]
        if self.league["status"] == "complete":
            # Sleeper keeps handing out scores after the winner is known
            self.end = self.done = max(gone) if len(gone) == len(self.rosters) - 1 else self.done
        else:
            self.end = max(self.done, min(17, start + len(self.rosters) - 2))
        self.last = min(self.done + 1, self.end)
        self.weeks = {w: rows for w, rows in self.weeks.items() if w <= self.last}
        for w in range(len(self.weeks) + 1, self.last + 1):
            self.weeks[w] = {m["roster_id"]: m for m in self.get(f"/league/{self.id}/matchups/{w}") or []}
        self.periods = {i: [w] for i, w in enumerate(range(start, self.end + 1), 1)}
        self.regular = len(self.periods)

    def player(self, pid):
        p = self.people.get(pid) or {}
        name = p.get("full_name") or " ".join(x for x in (p.get("first_name"), p.get("last_name")) if x) or f"Player {pid}"
        return {"fullName": f"{name} D/ST" if p.get("position") == "DEF" else name,
                "defaultPositionId": POSITIONS.get(position(p), 99),
                "eligibleSlots": sorted({s for x in p.get("fantasy_positions") or [p.get("position")] for s in FITS.get(x, ())})}

    def numbers(self, pid, week):
        line = self.stats.get(week, {}).get(pid) or {}
        return {str(n): line[k] for k, n in STATS.items() if line.get(k)}

    def roster_file(self, week):
        slots = [p for p in self.league["roster_positions"] if p not in NOT_LINEUP]
        teams = []
        for r in self.rosters:
            row = self.weeks.get(week, {}).get(r["roster_id"]) or {}
            starters, points = row.get("starters") or [], dict(row.get("players_points") or {})
            for pid, pts in zip(starters, row.get("starters_points") or []):
                points.setdefault(pid, pts)
            slot_of = {pid: SLOTS.get(s, 100 + i) for i, (pid, s) in enumerate(zip(starters, slots)) if pid and pid != "0"}
            entries = []
            for pid in dict.fromkeys([*slot_of, *(row.get("players") or [])]):
                stat = [{"seasonId": self.year, "scoringPeriodId": week, "statSourceId": 0, "statSplitTypeId": 1,
                         "appliedTotal": points[pid], "stats": self.numbers(pid, week)}] if pid in points else []
                entries.append({"playerId": pid, "lineupSlotId": slot_of.get(pid, BENCH),
                                "playerPoolEntry": {"player": {**self.player(pid), "stats": stat}}})
            teams.append({"id": r["roster_id"], "roster": {"entries": entries}})
        return {"teams": teams}

    def side(self, team, span):
        rows = {w: self.weeks.get(w, {}).get(team) or {} for w in span if w <= self.done}
        side = {"teamId": team, "totalPoints": round(sum(score(x) for x in rows.values()), 2),
                "pointsByScoringPeriod": {str(w): x.get("points") or 0 for w, x in rows.items()}}
        changed = round(sum(score(x) - (x.get("points") or 0) for x in rows.values()), 2)
        return {**side, "adjustment": changed} if changed else side

    def game(self, period, a, b, tier="NONE", winner=None):
        span = self.periods[period]
        home, away = self.side(a, span), self.side(b, span)
        gap = home["totalPoints"] - away["totalPoints"]
        won = "HOME" if winner == a or (winner is None and gap > 0) else "AWAY" if winner == b or gap < 0 else "TIE"
        return {"id": f"{period}-{a}-{b}", "matchupPeriodId": period, "home": home, "away": away, "playoffTierType": tier,
                "winner": won if max(span) <= self.done else "UNDECIDED"}

    def schedule(self):
        if self.chopped:  # one entry a week for each team still in it
            return [{"id": f"{p}-{t}", "matchupPeriodId": p, "home": self.side(t, span), "playoffTierType": "NONE", "winner": "UNDECIDED"}
                    for p, span in self.periods.items() for t, out in self.chopped.items() if not out or out >= span[0]]
        games = []
        for period in range(1, self.regular + 1):
            pairs = {}
            for team, row in self.weeks.get(self.periods[period][0], {}).items():
                if row.get("matchup_id") is not None:
                    pairs.setdefault(row["matchup_id"], []).append(team)
            games += [self.game(period, *pair) for pair in pairs.values() if len(pair) == 2]
        for bracket, main in ((self.bracket, True), (self.losers, False)):
            for g in bracket:
                period = self.regular + g["r"]
                if not isinstance(g.get("t1"), int) or not isinstance(g.get("t2"), int) or period not in self.periods:
                    continue
                title_path = main and g.get("p") in (None, 1)
                tier = "WINNERS_BRACKET" if title_path else "WINNERS_CONSOLATION_LADDER" if main else "LOSERS_CONSOLATION_LADDER"
                # In a toilet bowl the "winner" can be the team that lost, so only trust the score there
                games.append(self.game(period, g["t1"], g["t2"], tier, g.get("w") if main else None))
                if not main:
                    games[-1] |= {"advanced": g.get("w"), "lastGame": g.get("p") == 1}
        return games

    def picks(self):
        owners = {r["owner_id"]: r["roster_id"] for r in self.rosters if r.get("owner_id")}
        out, spots = [], len(self.league["roster_positions"])
        for d in sorted(self.get(f"/league/{self.id}/drafts") or [], key=lambda d: d.get("start_time") or 0):
            rules = d.get("settings") or {}
            # Sleeper's player_type: 0 anyone, 1 rookies only, 2 veterans only. Some rookie drafts are open to anyone, but they're short.
            kind = rules.get("player_type") or 0
            rookies = self.dynasty and (kind == 1 or (kind == 0 and (rules.get("rounds") or 99) < spots / 2))
            for p in sorted(self.get(f"/draft/{d['draft_id']}/picks") or [], key=lambda p: p["pick_no"]):
                team = p.get("roster_id") or owners.get(p.get("picked_by"))
                if team and int(team) in self.teams and p.get("player_id"):
                    out.append({"overallPickNumber": len(out) + 1, "roundId": p["round"], "teamId": int(team), "playerId": p["player_id"],
                                **({"rookieDraft": rookies, **self.player(p["player_id"])} if self.dynasty else {})})
        return out

    def moves(self, picks):
        """{week: [moves]}, week 0 being the draft and anyone kept from last season"""
        weeks = {0: [{"id": "draft", "type": "DRAFT", "status": "EXECUTED", "scoringPeriodId": 0, "processDate": 1, "items": [
            {"playerId": p["playerId"], "type": "DRAFT", "fromTeamId": 0, "toTeamId": p["teamId"]} for p in picks]}]}
        seen = {p["playerId"] for p in picks}
        for w, log in weekly(self.get, f"/league/{self.id}/transactions", range(1, self.last + 1)).items():
            weeks[w] = []
            for t in log or []:
                if t.get("status") != "complete":
                    continue
                # Teams that have since left the league can still be in its log
                adds, drops = ({p: n for p, n in (t.get(k) or {}).items() if n in self.teams} for k in ("adds", "drops"))
                trade = t["type"] == "trade"
                items = [{"playerId": p, "type": "TRADE" if trade else "ADD", "fromTeamId": drops.get(p, 0) if trade else 0, "toTeamId": to}
                         for p, to in adds.items()]
                items += [{"playerId": p, "type": "DROP", "fromTeamId": team, "toTeamId": 0}
                          for p, team in drops.items() if not (trade and p in adds)]
                weeks[w].append({"id": t["transaction_id"], "type": "TRADE_ACCEPT" if trade else "CHOPPED" if t["type"] == "chopped" else "FREEAGENT", "status": "EXECUTED",
                                 "scoringPeriodId": w, "processDate": t.get("status_updated") or t.get("created") or 0, "items": items})
            first = {}  # each player's first move this week
            for m in sorted(weeks[w], key=lambda m: m["processDate"]):
                for i in m["items"]:
                    first.setdefault(i["playerId"], i["type"])
            # On a roster with no move behind him this season: kept from last season, so last season's label still holds
            kept = [{"playerId": p, "type": "KEPT", "how": self.before.get((self.owner(team), p), "DRAFT"), "fromTeamId": 0, "toTeamId": team}
                    for team, row in self.weeks.get(w, {}).items() for p in row.get("players") or []
                    if p not in seen and first.get(p, "DROP") == "DROP"]
            seen |= {i["playerId"] for m in weeks[w] for i in m["items"]} | {i["playerId"] for i in kept}
            if kept:
                weeks[w].append({"id": f"kept-{w}", "type": "KEPT", "status": "EXECUTED", "scoringPeriodId": w, "processDate": 0, "items": kept})
        # Sleeper now and then files a pickup a week late. Anyone still unexplained was picked up.
        known, _, _ = self.replay(weeks)
        for (w, team, p), how in known.items():
            if how is None:
                weeks[w].append({"id": f"late-{w}-{p}", "type": "KEPT", "status": "EXECUTED", "scoringPeriodId": w, "processDate": 0,
                                 "items": [{"playerId": p, "type": "KEPT", "how": "ADD", "fromTeamId": 0, "toTeamId": team}]})
        return weeks

    def replay(self, moves):
        from espn import merge_log, who_had_whom
        return who_had_whom(merge_log({"transactions": m} for m in moves.values()), self.roster_file, self.last)

    def owner(self, team):
        return next((r.get("owner_id") for r in self.rosters if r["roster_id"] == team), None) or team

    def record(self, r):
        s = r.get("settings") or {}
        if self.chopped:
            s = {k: s.get(k) or 0 for k in ("fpts", "fpts_decimal")}
        return {"wins": s.get("wins", 0), "losses": s.get("losses", 0), "ties": s.get("ties", 0),
                "pointsFor": s.get("fpts", 0) + s.get("fpts_decimal", 0) / 100,
                "pointsAgainst": s.get("fpts_against", 0) + s.get("fpts_against_decimal", 0) / 100}

    def order(self):
        """(seeds, final places). Playoff teams first, by record, then points."""
        records = {r["roster_id"]: self.record(r) for r in self.rosters}
        if self.chopped:  # whoever lasted longest, then the better score in the week they went out
            def lasted(t):
                out = self.chopped[t]
                return -(out or 99), -score(self.weeks.get(out, {}).get(t) or {}), -records[t]["pointsFor"]
            seeds = sorted(records, key=lasted)
            left = sum(not out for out in self.chopped.values())
            return seeds, {t: n for n, t in enumerate(seeds, 1) if self.chopped[t] or (left == 1 and self.league["status"] == "complete")}
        def strength(t):
            return -(records[t]["wins"] + records[t]["ties"] / 2), -records[t]["pointsFor"]
        # A slot filled by an earlier game carries t1_from or t2_from, so the rest are the teams that qualified
        made = {g[t] for g in self.bracket for t in ("t1", "t2") if isinstance(g.get(t), int)}
        seeds = sorted(records, key=lambda t: (t not in made, *strength(t)))
        if self.league["status"] != "complete":
            return seeds, {}
        place, out = {}, {}
        for g in self.bracket:
            if g.get("p") and g.get("w") and g.get("l"):
                place[g["w"]], place[g["l"]] = g["p"], g["p"] + 1
            elif g.get("l"):
                out[g["l"]] = max(out.get(g["l"], 0), g["r"])
        for t in sorted((t for t in seeds if t not in place), key=lambda t: (-out.get(t, 0), seeds.index(t))):
            place[t] = next(n for n in range(1, len(seeds) + 1) if n not in place.values())
        return seeds, place

    def settled(self):
        """{team: final place} for the places already played for"""
        out = {}
        for g in self.bracket:
            if g.get("p") and g.get("w") and g.get("l") and max(self.periods.get(self.regular + g["r"], [99])) <= self.done:
                out[g["w"]], out[g["l"]] = g["p"], g["p"] + 1
        return out

    def save(self, save):
        users, picks = self.get(f"/league/{self.id}/users") or [], self.picks()
        moves, (seeds, place), settled = self.moves(picks), self.order(), self.settled()
        count = {r["roster_id"]: Counter() for r in self.rosters}
        for m in (m for w, ms in moves.items() if w for m in ms):
            for i in m["items"] if m["type"] != "CHOPPED" else []:
                if i["type"] == "ADD" and i["toTeamId"] in count:
                    count[i["toTeamId"]]["acquisitions"] += 1
                elif i["type"] == "DROP" and i["fromTeamId"] in count:
                    count[i["fromTeamId"]]["drops"] += 1
            if m["type"] == "TRADE_ACCEPT":
                for t in {t for i in m["items"] for t in (i["fromTeamId"], i["toTeamId"])} & set(count):
                    count[t]["trades"] += 1
        slots = Counter(str(SLOTS.get(s, BENCH)) for s in self.league["roster_positions"] if s not in NOT_LINEUP)
        save("league", {
            "platform": "Sleeper", "medianGame": bool(self.league["settings"].get("league_average_match")),
            "chopped": bool(self.chopped), "dynasty": self.dynasty,
            "members": [{"id": u["user_id"], "firstName": u.get("display_name")} for u in users],
            "teams": [{"id": r["roster_id"], "name": f"Team {r['roster_id']}", "primaryOwner": r.get("owner_id"),
                       "playoffSeed": seeds.index(r["roster_id"]) + 1, "rankCalculatedFinal": place.get(r["roster_id"], 0), "placeSettled": settled.get(r["roster_id"]),
                       "transactionCounter": {k: count[r["roster_id"]][k] for k in ("acquisitions", "drops", "trades")},
                       "choppedWeek": self.chopped.get(r["roster_id"]), "record": {"overall": self.record(r)}} for r in self.rosters],
            "status": {"latestScoringPeriod": self.done + 1, "finalScoringPeriod": self.end},
            "settings": {"rosterSettings": {"lineupSlotCounts": slots}, "scheduleSettings": {
                "matchupPeriodCount": self.regular, "matchupPeriods": {str(p): span for p, span in self.periods.items()},
                "playoffTeamCount": self.league["settings"].get("playoff_teams") or 0}},
            "schedule": self.schedule(), "draftDetail": {"picks": picks},
            # First-round picks of the next draft that have changed hands
            "tradedFirsts": {str(p["roster_id"]): p["owner_id"] for p in self.get(f"/league/{self.id}/traded_picks") or []
                             if str(p["season"]) == str(self.year + 1) and p["round"] == 1 and p["owner_id"] != p["roster_id"]}})
        for w in range(1, self.last + 1):
            save(f"roster{w:02}", self.roster_file(w))
        for w, m in moves.items():
            save(f"moves{w:02}", {"transactions": m})
        save("latest", self.roster_file(self.last))

        # Every NFL player's points under this league's scoring, to rank draft picks at their position
        scoring, totals = self.league.get("scoring_settings") or {}, Counter()
        for week in self.stats.values():
            for pid, line in week.items():
                totals[pid] += sum(line[k] * worth for k, worth in scoring.items() if worth and line.get(k))
        save("players", {"players": [{"id": p, "player": {**self.player(p), "stats": [
            {"seasonId": self.year, "scoringPeriodId": 0, "statSourceId": 0, "statSplitTypeId": 0, "appliedTotal": round(pts, 2)}]}}
            for p, pts in totals.items()]})
        self.members = {u["user_id"]: {"id": u["user_id"], "avatar": u.get("avatar"), "teamAvatar": (u.get("metadata") or {}).get("avatar")} for u in users}
        return moves

    def labels(self, holders):
        """How each manager got the players still held at the end, for next season's keepers"""
        return {(self.owner(team), p): kind for p, (team, kind) in holders.items()}


def download(league_id, raw, first=0, last=9999, get=web, fetch=picture):
    found = seasons(get, league_id)
    if not found:
        raise Problem("That Sleeper league hasn't played a game yet.")
    people, before, members = get("/players/nfl") or {}, {}, {}
    for league in found:
        if not first <= int(league["season"]) <= last:
            continue
        season = Season(get, league, people, before)
        if season.done < 1 or not season.regular or not season.counted:
            print(f"{season.year}: skipped, no regular season games were played")
            continue
        out = raw / str(season.year)
        out.mkdir(parents=True, exist_ok=True)
        moves = season.save(lambda name, data: (out / f"{name}.json").write_text(json.dumps(data)))
        _, holders, _ = season.replay(moves)
        before = season.labels(holders)
        members |= season.members
        print(f"{season.year}: saved weeks 1 to {season.last}")
    save_pictures(raw, members, fetch)
    return people, found[-1]["settings"].get("type") == 2
