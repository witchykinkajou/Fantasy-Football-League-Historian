# /// script
# requires-python = ">=3.11"
# ///
"""Grades a dynasty league's rookie drafts by what the players are worth today, against the others drafted with them.

The values come from RosterAudit, which works them out from real trades in Sleeper dynasty leagues. They're free to use
as long as the page links back: https://rosteraudit.com/developers/. The site does that wherever it shows them.
"""
import json
import re
from collections import Counter
from datetime import date

from league import folder
from sleeper import position

API = "https://rosteraudit.com/wp-json/ra/v1/rankings/values?format_key=sf_ppr"  # both one and two quarterbacks are in it
SOURCE = {"source": "RosterAudit.com", "url": "https://rosteraudit.com"}
POSITIONS = ("QB", "RB", "WR", "TE")


def simple(name):
    """The same player can be A.J. Brown Jr. on one site and AJ Brown on another. Only the letters count, without a Jr. or a III."""
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", name.lower()))


def file():
    """{"source", "url", "date", "players": [{"id", "name", "pos", "one", "two"}]}, for one and two quarterbacks.
    It's kept with the league's own files, so an update that can't get new values still has the last ones."""
    return folder() / "values.json"


def web():
    import requests
    r = requests.get(API, timeout=60, headers={"User-Agent": "FantasyFootballLeagueHistorian/1.0"})
    r.raise_for_status()
    return r.json()


def download(people, ids, get=web):
    """Saves today's values. people is Sleeper's list of NFL players. Without ids, players are matched by name instead."""
    try:
        listed = get()
        players = [{**({"id": i} if ids else {}), "name": p.get("full_name") or f"{p.get('first_name')} {p.get('last_name')}", "pos": position(p),
                    "one": round(v.get("1qb") or 0), "two": round(v.get("sf") or 0)}
                   for i, v in listed.items() if isinstance(v, dict) and (p := people.get(i)) and position(p) in POSITIONS]
    except (OSError, ValueError, TypeError, AttributeError) as e:  # what requests raises is one of the first two
        players, why = [], type(e).__name__
    else:
        why = "nobody was listed"
    if len(players) < 50:
        print(f"Note: no new dynasty values from {SOURCE['source']} ({why}). " + ("Using the last ones." if file().is_file() else "Rookie drafts go by points instead."))
        return
    file().write_text(json.dumps({**SOURCE, "date": date.today().isoformat(), "players": players}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"Dynasty values: saved {len(players)} players from {SOURCE['source']}")


class Values:
    def __init__(self, data, two_quarterbacks):
        self.source = {k: data[k] for k in ("source", "url", "date")}
        worth, count = "two" if two_quarterbacks else "one", Counter()
        self.ids, self.players, self.names = {}, {}, {}
        for p in sorted(data["players"], key=lambda p: -p[worth]):
            if p["pos"] in POSITIONS and p[worth] > 0:
                count[p["pos"]] += 1
                found = (p[worth], count[p["pos"]])
                self.ids[p.get("id")] = found
                self.players.setdefault((simple(p["name"]), p["pos"]), found)
                self.names.setdefault(simple(p["name"]), []).append(found)

    def of(self, name, pos, player_id=None):
        """(value, place at his position), or (0, None) for someone who isn't listed any more"""
        if None not in self.ids and self.ids:
            return self.ids.get(player_id, (0, None))
        same = self.names.get(simple(name), [])
        return self.players.get((simple(name), pos)) or (same[0] if len(same) == 1 else (0, None))


def saved(slots):
    """Today's values for a league with these lineup slots, or None when there aren't any"""
    if not file().is_file():
        return None
    return Values(json.loads(file().read_text(encoding="utf-8")), slots.get("SFLEX", 0) + slots.get("QB", 0) > 1)


def grade(drafted, values):
    """Adds to each pick of one year's draft, in the order they were made:
    v    his value today
    now  his place at his position today, among everyone
    f    the same, among the players drafted with him
    g    his value less that of the player who'd have been the even pick. The third RB taken is up against the
         third most valuable RB of the draft.
    """
    for p in drafted:
        p["v"], p["now"] = values.of(p["p"], p["pos"], p.pop("id", None))
    for p in drafted:
        worth = sorted((o["v"] for o in drafted if o["pos"] == p["pos"]), reverse=True)
        p["f"], p["g"] = 1 + sum(v > p["v"] for v in worth), p["v"] - worth[p["d"] - 1]
    return drafted


def drafters(picks):
    """Each manager's picks: how many, what they're worth today, and how far that is from even picks"""
    out = {}
    for p in picks:
        row = out.setdefault(p["m"], {"m": p["m"], "n": 0, "v": 0, "g": 0})
        row["n"], row["v"], row["g"] = row["n"] + 1, row["v"] + p["v"], row["g"] + p["g"]
    return sorted(out.values(), key=lambda r: -r["g"] / r["n"])
