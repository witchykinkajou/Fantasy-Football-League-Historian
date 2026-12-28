"""Shared ESPN reading code. Read only.

Cookies come from .env, go only to ESPN, and are never printed.
Raw replies are saved in data/raw, which git ignores.
"""
import json
import os
from datetime import date
from pathlib import Path

from league import ROOT, Problem

ESPN = "https://lm-api-reads.fantasy.espn.com/apis/v3/games/ffl"
RAW = Path(os.environ.get("RAW_DIR") or ROOT / "data" / "raw")
NOT_STARTING = {20, 21}  # bench, injured reserve


class Missing(Problem):
    """ESPN has nothing there, such as a season the league hasn't been renewed for."""


def current_season():
    """The NFL season a date belongs to. New leagues open in the summer, and a season runs into January."""
    today = date.today()
    return today.year if today.month >= 8 else today.year - 1


def load_cookies(path):
    """From .env, or from GitHub's secrets. None when there are neither, which is fine for a public league."""
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else [
        f"{k}={os.environ[k]}" for k in ("ESPN_S2", "SWID") if os.environ.get(k)]
    if not lines:
        return None
    found = {}
    for line in lines:
        name, eq, value = line.partition("=")
        if eq and not name.strip().startswith("#"):
            found[name.strip().lower()] = value.strip().strip("\"'\u201c\u201d\u2018\u2019")
    s2, swid = found.get("espn_s2", ""), found.get("swid", "")
    missing = [n for n, v in (("espn_s2", s2), ("SWID", swid)) if not v]
    if missing:
        raise Problem(f"Nothing is filled in for {' and '.join(missing)}. A private league needs both, in .env or in your copy's GitHub secrets.")
    for name, value in (("espn_s2", s2), ("SWID", swid)):
        if not value.isascii() or any(c.isspace() or c == ";" for c in value):
            raise Problem(f"{name} has a space or odd character in it. Copy it again.")
    return {"espn_s2": s2, "SWID": "{" + swid.strip("{}") + "}"}


def fetch(league_id, season, cookies, views, week, save_as, only=None):
    import requests  # only needed here, so the offline scripts run without it
    url = f"{ESPN}/seasons/{season}/segments/0/leagues/{league_id}"
    params = {"view": views}
    headers = {"x-fantasy-filter": json.dumps(only)} if only else None
    if week is not None:
        params["scoringPeriodId"] = week
    try:
        # No redirects, so the cookies can't be forwarded to another site.
        r = requests.get(url, params=params, cookies=cookies, headers=headers, timeout=30, allow_redirects=False)
    except requests.RequestException as e:
        raise Problem(f"Could not reach ESPN ({type(e).__name__}).") from None
    if r.status_code in (401, 403):
        raise Problem(f"ESPN refused access (HTTP {r.status_code}). If the league is private, its espn_s2 and "
                      "SWID are missing, wrong or expired, or this account can't see that season.")
    if r.status_code == 404:
        raise Missing(f"ESPN has no league {league_id} in {season}.")
    if r.status_code != 200:
        raise Problem(f"ESPN answered HTTP {r.status_code}.")
    try:
        data = r.json()
    except ValueError:
        raise Problem("ESPN's answer was not data.") from None
    path = RAW / str(season) / f"{save_as}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


def saved_seasons():
    """Every downloaded season that has at least one finished week."""
    years = sorted(int(p.name) for p in RAW.iterdir() if p.name.isdigit()) if RAW.is_dir() else []
    return [y for y in years if weeks(load(y, "league"))[1] > 0]


def weeks(league):
    """(last week with data, last finished week, whether the season is still going)"""
    status = league["status"]
    live = status["latestScoringPeriod"] <= status["finalScoringPeriod"]
    last = min(status["latestScoringPeriod"], status["finalScoringPeriod"])
    return last, last - 1 if live else last, live


def load(season, name):
    return json.loads((RAW / str(season) / f"{name}.json").read_text())


def merge_log(weeks):
    return {move["id"]: move for data in weeks for move in data.get("transactions", [])}


def who_had_whom(log, rosters, last_week):
    """How each team got each player it had, week by week.

    ESPN leaves this blank on past weeks, so replay its draft, add, drop and trade
    log and compare with each week's rosters. ESPN's log often omits the players in
    a finished trade. When a player turns up on a new team with no add on record,
    and the log shows an accepted trade that week or the week before, it is a trade.
    Anything else unexplained stays None.

    rosters(week) returns that week's data. Returns ({(week, team, player): kind},
    {player: (team, kind)} after last_week, [(week, player, from, to)] found this way).
    """
    by_week = {}
    for m in log.values():
        by_week.setdefault(max(m.get("scoringPeriodId") or 0, 1), []).append(m)
    trade_weeks = {w for w, moves in by_week.items() if any(m["type"] == "TRADE_ACCEPT" for m in moves)}
    holder, known, found = {}, {}, []
    for week in range(1, last_week + 1):
        held = {}  # (team, player): kind, for everyone who had him at any point this week
        for player, (team, kind) in holder.items():
            held[team, player] = kind
        moves = [m for m in by_week.get(week, []) if m.get("status") == "EXECUTED"]
        for m in sorted(moves, key=lambda m: m.get("processDate") or m.get("proposedDate") or 0):
            # Drops first: one move can drop a player and add another.
            items = sorted(m.get("items", []), key=lambda i: i["type"] != "DROP")
            for i in items:
                p, to = i["playerId"], i["toTeamId"]
                if i["type"] == "DROP" and holder.get(p, (None,))[0] == i["fromTeamId"]:
                    del holder[p]
                elif i["type"] in ("DRAFT", "ADD", "TRADE"):
                    holder[p] = (to, i["type"])
                    held[to, p] = i["type"]
                elif i["type"] == "KEPT":  # held over from last season, with last season's label
                    holder[p] = (to, i["how"])
                    held[to, p] = i["how"]
        for team in rosters(week).get("teams", []):
            t = team["id"]
            for e in (team.get("roster") or {}).get("entries", []):
                p = e["playerId"]
                if (t, p) not in held and trade_weeks & {week, week - 1}:
                    found.append((week, p, holder.get(p, (None,))[0], t))
                    holder[p] = (t, "TRADE")
                    held[t, p] = "TRADE"
                known[week, t, p] = held.get((t, p))
    return known, holder, found


def compare_labels(latest, holder):
    """Compare our answer with ESPN's own label on the newest rosters."""
    agree, differ = 0, []
    for team in latest.get("teams", []):
        for e in (team.get("roster") or {}).get("entries", []):
            theirs = e.get("acquisitionType")
            now = holder.get(e["playerId"])
            ours = now[1] if now and now[0] == team["id"] else None
            if not theirs:  # Sleeper doesn't label them
                continue
            if theirs == ours:
                agree += 1
            else:
                name = e["playerPoolEntry"]["player"].get("fullName", "unnamed player")
                differ.append(f"team {team['id']} {name}: ESPN says {theirs}, the log says {ours}")
    return agree, differ


def week_points(entry, season, week):
    for s in entry["playerPoolEntry"]["player"].get("stats", []):
        if (s.get("seasonId"), s.get("scoringPeriodId"), s.get("statSourceId"),
                s.get("statSplitTypeId")) == (season, week, 0, 1):
            return s.get("appliedTotal")
    return None
