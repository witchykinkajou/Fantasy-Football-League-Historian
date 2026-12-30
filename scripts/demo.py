# /// script
# requires-python = ">=3.11"
# ///
"""Make up a league in ESPN's format, so every script and page can be tried without a real one.

uv run scripts/demo.py                 writes data/raw for the demo league
Every person, player and score is invented. The same options always give the same league.
Tests use the options below for other league shapes. Set RAW_DIR to write somewhere else.
"""
import argparse
import json
import random
import shutil
from collections import Counter

from espn import RAW
from league import folder

MANAGERS = ["Avery", "Blake", "Casey", "Devon", "Emery", "Frankie", "Gray", "Harper", "Indigo", "Jules", "Kai", "Logan",
            "Marlo", "Nico", "Oakley", "Parker", "Quinn", "Reese", "Sage", "Tatum", "Umber", "Vesper"]
# Sleeper leagues show usernames, which run long and can't break between words
USERNAMES = ["gridirongoblin", "TouchdownTuna77", "wafflestomper9", "PuntyMcPuntface", "endzoneotter", "zz9", "blitzburgh2000", "MossyMittens",
             "hailmaryhank44", "fumblebee", "SirSacksalot12", "kickerstan", "thirdandlong88", "benchwarmer", "OvertimeOlive", "pigskinpirate1", "snapcount",
             "WaiverWireWanda", "redzoneraccoon", "faircatch", "twopointtoad", "MudBowlMarvin"]
FIRST = ["Bramble", "Clover", "Dashiell", "Ezekiah", "Fenwick", "Gulliver", "Huxley", "Ignatz", "Jethro", "Kipling",
         "Lazlo", "Montague", "Nimbus", "Octavio", "Percival", "Quill", "Rufus", "Socrates", "Thaddeus", "Ulric"]
LAST = ["Applewhistle", "Bogglesworth", "Crumbhorn", "Dunderfield", "Elderpants", "Fizzlewick", "Gravybottom",
        "Hornswoggle", "Inkspot", "Jellicoe", "Kettleburn", "Lumberjacket", "Mudgett", "Noodleman", "Oxbow", "Pumpernickel",
        "Quackenbush", "Rumblebuckle", "Snickerdoodle", "Thunderpenny"]
# Position: ESPN's number, how many exist for a 10-team league, lineup slots he can fill
POSITIONS = {"QB": (1, 32, (0, 7)), "RB": (2, 64, (2, 3, 23, 7)), "WR": (3, 80, (4, 3, 5, 23, 7)), "TE": (4, 32, (6, 5, 23, 7)),
             "K": (5, 32, (17,)), "D/ST": (16, 32, (16,)), "LB": (11, 40, (10, 15))}
SHAPES = {"standard": {0: 1, 2: 2, 4: 2, 6: 1, 23: 1, 16: 1, 17: 1, 20: 6},
          "superflex": {0: 1, 2: 2, 4: 3, 6: 1, 23: 1, 7: 1, 20: 7},
          "defense": {0: 1, 2: 2, 4: 2, 6: 1, 3: 1, 5: 1, 10: 2, 15: 1, 17: 1, 20: 6}}
SCORING = {3: 0.04, 4: 4, 24: 0.1, 25: 6, 42: 0.1, 43: 6, 53: 0.5}


def stat_line(rng, pos, skill):
    """One week of made-up numbers, keyed the way ESPN numbers its stats."""
    luck = max(0.05, rng.gauss(1, 0.38)) * skill
    if pos == "QB":
        att = max(8, round(rng.gauss(33, 5)))
        cmp = round(att * min(0.85, max(0.35, rng.gauss(0.60 + 0.06 * skill, 0.06))))
        return {0: att, 1: cmp, 3: round(cmp * 10.5 * luck), 4: round(1.7 * luck), 23: 4, 24: round(18 * luck)}
    if pos == "RB":
        car, rec = round(14 * luck), round(2.6 * luck)
        return {23: car, 24: round(car * rng.gauss(4.3, 0.7)), 25: int(rng.random() < 0.4 * luck), 53: rec, 42: rec * 8}
    if pos in ("WR", "TE"):
        rec = round((5.2 if pos == "WR" else 4) * luck)
        return {53: rec, 42: round(rec * rng.gauss(12.5 if pos == "WR" else 10.5, 2)), 43: int(rng.random() < 0.38 * luck)}
    return {}


def points(rng, pos, skill, line):
    if line:
        return round(sum(line.get(k, 0) * v for k, v in SCORING.items()), 2)
    return float(max(0, round(rng.gauss({"K": 8, "LB": 9}.get(pos, 7) * skill, 4))))


def stat(season, week, total, line):
    return {"seasonId": season, "scoringPeriodId": week, "statSourceId": 0, "statSplitTypeId": 1 if week else 0,
            "appliedTotal": total, "stats": {str(k): v for k, v in line.items()}}


class Season:
    def __init__(self, rng, year, owners, shape, regular, playoff_teams, through, skills, chopped=False):
        self.rng, self.year, self.owners, self.slots, self.skills = rng, year, owners, SHAPES[shape], skills
        self.teams = list(range(1, len(owners) + 1))
        self.regular, self.playoff_teams, self.through = regular, playoff_teams, through
        self.end = regular + (3 if playoff_teams > 4 else 2)
        self.chopped = dict.fromkeys(self.teams) if chopped else {}  # {team: the week it went out}
        if chopped:
            self.end = self.regular = min(17, len(owners) - 1)
            self.playoff_teams = 0
        self.log, self.moves, self.counts = [], Counter(), {t: Counter() for t in self.teams}
        self.roster, self.how, self.schedule, self.picks = {t: [] for t in self.teams}, {}, [], []
        self.players()

    def players(self):
        scale = max(1, len(self.teams) / 10)
        names = [f"{a} {b}" for a in FIRST for b in LAST]
        random.Random(7).shuffle(names)
        spare = (f"{a} {b} Jr." for a in FIRST for b in LAST)
        self.pool = {}
        for pos, (number, count, fits) in POSITIONS.items():
            if not any(s in self.slots for s in fits):
                continue
            for i in range(round(count * scale)):
                pid = number * 1000 + i + 1
                base = self.skills.setdefault(pid, max(0.25, 1.75 - 1.4 * (i / (count * scale)) ** 0.6))
                skill = min(1.9, max(0.15, base * self.rng.gauss(1, 0.3)))
                surprise = self.rng.random()
                if surprise < 0.12:  # hurt or washed up
                    skill *= 0.35
                elif surprise > 0.93 and base < 1:  # nobody saw it coming
                    skill = self.rng.uniform(1.1, 1.6)
                name = names.pop() if names else next(spare)
                weeks = {}
                for w in range(1, self.end + 1):
                    line = stat_line(self.rng, pos, skill)
                    weeks[w] = (points(self.rng, pos, skill, line), line)
                self.pool[pid] = {"name": name, "pos": pos, "number": number, "fits": fits, "hype": base, "skill": skill, "weeks": weeks}

    def note(self, kind, week, items):
        self.log.append({"id": f"{self.year}-{len(self.log)}", "type": kind, "status": "EXECUTED", "scoringPeriodId": week,
                         "processDate": len(self.log), "items": items})

    def wants(self, team):
        """Positions this team still has to fill to field a full lineup."""
        have, out = Counter(self.pool[p]["pos"] for p in self.roster[team]), []
        for slot, n in self.slots.items():
            pos = {0: "QB", 2: "RB", 4: "WR", 6: "TE", 16: "D/ST", 17: "K", 10: "LB"}.get(slot)
            if pos and have[pos] < n + (slot in (2, 4)) + (pos == "LB" and 15 in self.slots) + (pos == "QB" and 7 in self.slots):
                out.append(pos)
        return out

    def draft(self):
        free = sorted(self.pool, key=lambda p: -self.pool[p]["hype"] * self.rng.gauss(1, 0.08))
        # Kickers and defenses go late, and so do most quarterbacks
        late = {"K": 0.2, "D/ST": 0.25, "LB": 0.5, "QB": 0.75}
        free.sort(key=lambda p: -self.pool[p]["hype"] * late.get(self.pool[p]["pos"], 1))
        size, items = sum(self.slots.values()), []
        for r in range(1, size + 1):
            for t in self.teams if r % 2 else reversed(self.teams):
                need, left = self.wants(t), size - r + 1
                must = need if left <= len(need) + 3 else None
                kickers = {self.pool[p]["pos"] for p in self.roster[t]} & {"K", "D/ST"}
                p = next(p for p in free if (not must or self.pool[p]["pos"] in must) and self.pool[p]["pos"] not in kickers)
                free.remove(p)
                self.roster[t].append(p)
                self.how[p] = "DRAFT"
                self.picks.append({"overallPickNumber": len(self.picks) + 1, "roundId": r, "teamId": t, "playerId": p})
                items.append({"playerId": p, "type": "DRAFT", "fromTeamId": 0, "toTeamId": t})
        self.note("DRAFT", 0, items)

    def add_drop(self, week):
        held = {p for r in self.roster.values() for p in r}
        for t in self.teams:
            if self.chopped.get(t):
                continue
            if self.rng.random() > 0.25 + 0.05 * (self.owners[t - 1] % 8):
                continue
            seen = {p: x["skill"] * 0.8 + x["hype"] * 0.2 for p, x in self.pool.items()}
            drop = min(self.roster[t], key=lambda p: seen[p] + self.rng.random() * 0.3)
            free = [p for p in self.pool if p not in held and self.pool[p]["pos"] == self.pool[drop]["pos"]]
            add = max(free, key=lambda p: seen[p] + self.rng.random() * 0.5, default=None)
            if add is None:
                continue
            held.add(add)
            self.roster[t].remove(drop)
            self.roster[t].append(add)
            self.how[add] = "ADD"
            self.how.pop(drop)
            self.note("FREEAGENT", week, [{"playerId": drop, "type": "DROP", "fromTeamId": t, "toTeamId": 0},
                                          {"playerId": add, "type": "ADD", "fromTeamId": 0, "toTeamId": t}])
            self.counts[t].update(acquisitions=1, drops=1)

    def trade(self, week):
        a, b = self.rng.sample(self.teams, 2)
        pos = self.rng.choice(["RB", "WR"])
        x, y = (self.rng.choice([p for p in self.roster[t] if self.pool[p]["pos"] == pos]) for t in (a, b))
        for p, old, new in ((x, a, b), (y, b, a)):
            self.roster[old].remove(p)
            self.roster[new].append(p)
            self.how[p] = "TRADE"
            self.counts[new]["trades"] += 1
        self.note("TRADE_ACCEPT", week, [{"playerId": x, "type": "TRADE", "fromTeamId": a, "toTeamId": b},
                                         {"playerId": y, "type": "TRADE", "fromTeamId": b, "toTeamId": a}])

    def chop(self, week, score):
        """The lowest score goes home, and everyone on that team can be picked up."""
        out = min((t for t in self.teams if not self.chopped[t]), key=score.get)
        self.chopped[out] = week
        self.note("CHOPPED", week, [{"playerId": p, "type": "DROP", "fromTeamId": out, "toTeamId": 0} for p in self.roster[out]])
        for p in self.roster[out]:
            self.how.pop(p)
        self.roster[out] = []
        return out

    def lineup(self, team):
        """[(player, slot)], filling the pickiest slots first with the best player who fits."""
        left, out = sorted(self.roster[team], key=lambda p: -(self.pool[p]["skill"] + self.pool[p]["hype"])), []
        order = sorted((s for s in self.slots if s != 20), key=lambda s: sum(s in f for _, _, f in POSITIONS.values()))
        for slot in order:
            for _ in range(self.slots[slot]):
                p = next((p for p in left if slot in self.pool[p]["fits"]), None)
                if p:
                    left.remove(p)
                    out.append((p, slot))
        return out + [(p, 20) for p in left]

    def entry(self, p, slot, week):
        x = self.pool[p]
        pts, line = x["weeks"][min(max(week, 1), self.end)]
        return {"playerId": p, "lineupSlotId": slot, "acquisitionType": self.how[p], "playerPoolEntry": {"player": {
            "fullName": x["name"], "defaultPositionId": x["number"], "eligibleSlots": [*x["fits"], 20, 21], "stats": [stat(self.year, week, pts, line)]}}}

    def pairings(self, week):
        ts = self.teams + ([None] if len(self.teams) % 2 else [])
        n, turn = len(ts), (week - 1) % (len(ts) - 1)
        ring = ts[1:][turn:] + ts[1:][:turn]
        return list(zip([ts[0], *ring[:n // 2 - 1]], reversed(ring[n // 2 - 1:])))

    def play(self, save):
        self.draft()
        year, wins = self.year, {t: Counter() for t in self.teams}
        live = self.through < self.end
        last = self.through + 1 if live else self.end
        save("moves00", {"transactions": [m for m in self.log if m["scoringPeriodId"] == 0]})
        alive, seeds, rank, losers = [], [], {}, []
        for week in range(1, self.end + 1):
            if week <= last:
                if week > 1:
                    self.add_drop(week)
                    if self.rng.random() < 0.3 and week < self.regular and not self.chopped:
                        self.trade(week)
                lineups = {t: self.lineup(t) for t in self.teams}
                save(f"roster{week:02}", {"teams": [{"id": t, "roster": {"entries": [self.entry(p, s, week) for p, s in lineups[t]]}}
                                                    for t in self.teams]})
                save(f"moves{week:02}", {"transactions": [m for m in self.log if m["scoringPeriodId"] == week]})
            score = {t: round(sum(self.pool[p]["weeks"][week][0] for p, s in lineups[t] if s != 20), 2) for t in self.teams}
            if week == self.regular + 1:
                seeds = sorted(self.teams, key=lambda t: (-wins[t]["wins"], -wins[t]["pointsFor"]))
                alive = seeds[:self.playoff_teams]
                losers = seeds[self.playoff_teams:]
            if self.chopped:
                if week > last:
                    break
                done = week <= self.through
                for t in (t for t in self.teams if not self.chopped[t]):
                    self.schedule.append({"id": len(self.schedule), "matchupPeriodId": week, "home": self.side(t, week, score, done),
                                          "playoffTierType": "NONE", "winner": "UNDECIDED"})
                    wins[t]["pointsFor"] += score[t] if done else 0
                if done:
                    lineups[self.chop(week, score)] = []
                    # Rewritten because the chop is part of this week's moves
                    save(f"moves{week:02}", {"transactions": [m for m in self.log if m["scoringPeriodId"] == week]})
                continue
            if week <= self.regular:
                games = [(a, b, "NONE") for a, b in self.pairings(week)]
            elif week > self.through + 1 and live:
                break  # not known yet
            else:
                byes = 2 if len(alive) == 6 else 0
                games = [(t, None, "WINNERS_BRACKET") for t in alive[:byes]]
                playing = alive[byes:]
                games += [(playing[i], playing[-1 - i], "WINNERS_BRACKET") for i in range(len(playing) // 2)]
                rest = [t for t in seeds if t not in alive]
                games += [(rest[i], rest[i + 1] if i + 1 < len(rest) else None, "LOSERS_CONSOLATION_LADDER") for i in range(0, len(rest), 2)]
            through = []
            for a, b, tier in games:
                if a is None or b is None:
                    a, b = a or b, None
                    self.schedule.append({"id": len(self.schedule), "matchupPeriodId": week, "home": self.side(a, week, score), "playoffTierType": tier})
                    through.append(a)
                    continue
                done = week <= self.through
                won = ("HOME" if score[a] > score[b] else "AWAY" if score[b] > score[a] else "TIE" if tier == "NONE" else "HOME") if done else "UNDECIDED"
                self.schedule.append({"id": len(self.schedule), "matchupPeriodId": week, "home": self.side(a, week, score, done),
                                      "away": self.side(b, week, score, done), "winner": won, "playoffTierType": tier})
                if done and tier == "NONE":
                    for me, them, side in ((a, b, "HOME"), (b, a, "AWAY")):
                        wins[me]["wins" if won == side else "ties" if won == "TIE" else "losses"] += 1
                        wins[me]["pointsFor"] += score[me]
                        wins[me]["pointsAgainst"] += score[them]
                if done and tier == "WINNERS_BRACKET":
                    winner, loser = (a, b) if won == "HOME" else (b, a)
                    through.append(winner)
                    losers.insert(0, loser)
                    if week == self.end:
                        rank = {t: i + 1 for i, t in enumerate([winner, *losers])}
            if week > self.regular and week <= self.through:
                alive = [t for t in seeds if t in through and t in alive]
            if live and week == last:
                break
        seeds = seeds or sorted(self.teams, key=lambda t: (-wins[t]["wins"], -wins[t]["pointsFor"]))
        if self.chopped:
            seeds = sorted(self.teams, key=lambda t: (-(self.chopped[t] or 99), -wins[t]["pointsFor"]))
            rank = {t: i for i, t in enumerate(seeds, 1) if self.chopped[t] or not live}
        slots = {str(k): n for k, n in self.slots.items()}
        save("league", {
            "chopped": bool(self.chopped),
            "members": [{"id": f"{{demo-{o}}}", "displayName": MANAGERS[o], "firstName": MANAGERS[o], "lastName": "Demo"} for o in self.owners],
            "teams": [{"id": t, "name": f"Team {t}", "primaryOwner": f"{{demo-{self.owners[t - 1]}}}", "playoffSeed": seeds.index(t) + 1, "choppedWeek": self.chopped.get(t),
                       "rankCalculatedFinal": rank.get(t, 0), "transactionCounter": {k: self.counts[t][k] for k in ("acquisitions", "drops", "trades")},
                       "record": {"overall": {k: round(wins[t][k], 2) for k in ("wins", "losses", "ties", "pointsFor", "pointsAgainst")}}}
                      for t in self.teams],
            "status": {"latestScoringPeriod": last if live else self.end + 1, "finalScoringPeriod": self.end},
            "settings": {"rosterSettings": {"lineupSlotCounts": slots}, "scheduleSettings": {
                "matchupPeriodCount": self.regular, "playoffTeamCount": self.playoff_teams,
                "matchupPeriods": {str(w): [w] for w in range(1, self.end + 1)}}},
            "schedule": self.schedule, "draftDetail": {"picks": self.picks}})
        save("latest", {"teams": [{"id": t, "roster": {"entries": [self.entry(p, s, last) for p, s in lineups[t]]}} for t in self.teams]})
        save("players", {"players": [{"id": p, "player": {"fullName": x["name"], "defaultPositionId": x["number"], "stats": [
            stat(year, 0, round(sum(x["weeks"][w][0] for w in range(1, last + 1)), 2), {}), *([stat(year, last, x["weeks"][last][0], {})] if live else [])]}}
            for p, x in self.pool.items()]})

    def side(self, team, week, score, done=True):
        pts = score[team] if done else 0
        return {"teamId": team, "totalPoints": pts, "pointsByScoringPeriod": {str(week): pts} if done else {}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teams", type=int, default=10)
    ap.add_argument("--first", type=int, default=2020)
    ap.add_argument("--last", type=int, default=2026)
    ap.add_argument("--shape", choices=SHAPES, default="standard")
    ap.add_argument("--playoffs", type=int, choices=(4, 6), default=4)
    ap.add_argument("--chopped", type=int, nargs="*", metavar="YEAR", help="no games: the lowest score goes home each week. Every season unless years are given")
    ap.add_argument("--dynasty", action="store_true", help="everyone but the first season's draft is a four-round rookie draft")
    ap.add_argument("--through", type=int, default=15, help="last finished week of the newest season")
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--usernames", action="store_true", help="managers go by long usernames")
    o = ap.parse_args()
    if o.usernames:
        MANAGERS[:] = USERNAMES
    rng, skills = random.Random(o.seed), {}
    owners, spare = list(range(o.teams)), list(range(o.teams, len(MANAGERS)))
    shutil.rmtree(RAW, ignore_errors=True)
    for year in range(o.first, o.last + 1):
        if year > o.first:
            skills = {p: min(1.75, max(0.25, 0.7 + 0.75 * (s - 0.7) + rng.gauss(0, 0.15))) for p, s in skills.items()}
            if spare and (year - o.first) % 3 == 0:  # now and then someone quits and a new manager takes the team
                owners[rng.randrange(o.teams)] = spare.pop(0)
        out = RAW / str(year)
        out.mkdir(parents=True)
        season = Season(rng, year, list(owners), o.shape, 14, o.playoffs, o.through if year == o.last else 99, skills,
                        o.chopped is not None and (not o.chopped or year in o.chopped))
        def save(name, data):
            if o.dynasty and name == "league":
                data["dynasty"], picks = True, data["draftDetail"]["picks"]
                data["draftDetail"]["picks"] = [{**p, "rookieDraft": year > o.first} for p in picks if year == o.first or p["roundId"] <= 4]
            (out / f"{name}.json").write_text(json.dumps(data))
        season.play(save)
    if o.dynasty:  # a few players have no value left
        (folder() / "values.json").write_text(json.dumps({"source": "Made-up values", "url": "https://example.com", "date": "2026-12-29", "players": [
            {"name": x["name"], "pos": x["pos"], "one": round(x["skill"] * 4000), "two": round(x["skill"] * 5000)} for x in season.pool.values() if x["skill"] > 0.4]}))
    print(f"Made up {o.teams} teams, {o.first} to {o.last}, in {RAW}")


if __name__ == "__main__":
    main()
