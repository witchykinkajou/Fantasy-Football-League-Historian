# /// script
# requires-python = ">=3.11"
# dependencies = ["requests"]
# ///
"""Download seasons from ESPN or Sleeper into data/raw. Read only.

uv run scripts/pull.py            every season in the settings file
uv run scripts/pull.py 2026       just that season
"""
import sys

import sleeper
import values
from espn import RAW, Missing, current_season, fetch, load_cookies
from league import ROOT, Problem, settings


def pull_espn(league, only):
    cookies = load_cookies(ROOT / ".env")

    def get(season, *rest):
        return fetch(league["id"], season, cookies, *rest)
    last_season = league.get("last_season", current_season())
    for season in only or range(league["first_season"], last_season + 1):
        try:
            info = get(season, ["mTeam", "mSettings", "mStandings", "mMatchupScore", "mDraftDetail", "mStatus"], None, "league")
        except Missing:
            if only or "last_season" in league or season != last_season or season == league["first_season"]:
                raise
            print(f"{season}: skipped, the league hasn't been renewed yet")
            continue
        get(season, ["mRoster"], None, "latest")
        # Every NFL player's season total, to rank draft picks at their position.
        get(season, ["kona_player_info"], None, "players", {"players": {
            "limit": 1500, "sortAppliedStatTotal": {"sortAsc": False, "sortPriority": 1, "value": f"00{season}"}}})
        status = info["status"]
        last = min(status["latestScoringPeriod"], status["finalScoringPeriod"])
        get(season, ["mTransactions2"], 0, "moves00")
        for week in range(1, last + 1):
            get(season, ["mRoster"], week, f"roster{week:02}")
            get(season, ["mTransactions2"], week, f"moves{week:02}")
        print(f"{season}: saved weeks 1 to {last}")


def main():
    try:
        league, only = settings()["league"], [int(a) for a in sys.argv[1:]]
        if league.get("platform") not in ("espn", "sleeper") or not league.get("id"):
            raise Problem('Set platform to "espn" or "sleeper", and your league id, in league/league.toml first.')
        if league["platform"] == "espn":
            pull_espn(league, only)
            if league.get("dynasty"):
                values.download(sleeper.web("/players/nfl") or {}, ids=False)
        else:
            first, last = league.get("first_season", 0), league.get("last_season", 9999)
            people, dynasty = sleeper.download(league["id"], RAW, min(only, default=first), max(only, default=last))
            if league.get("dynasty", dynasty):
                values.download(people, ids=True)
    except KeyError as e:
        print(f"STOPPED: the settings file or the platform's answer is missing {e}")
        return 1
    except Problem as e:
        print(f"STOPPED: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
