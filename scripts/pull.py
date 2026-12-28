# /// script
# requires-python = ">=3.11"
# dependencies = ["requests"]
# ///
"""Download seasons from ESPN into data/raw. Read only.

uv run scripts/pull.py            every season in the settings file
uv run scripts/pull.py 2026       just that season
"""
import sys

from espn import fetch, load_cookies
from league import ROOT, Problem, settings


def main():
    try:
        league = settings()["league"]
        if league.get("platform") != "espn" or not league.get("id"):
            raise Problem('Set platform = "espn" and your league id in league/league.toml first.')
        seasons = [int(a) for a in sys.argv[1:]] or range(league["first_season"], league["last_season"] + 1)
        cookies = load_cookies(ROOT / ".env")

        def get(season, *rest):
            return fetch(league["id"], season, cookies, *rest)
        for season in seasons:
            info = get(season, ["mTeam", "mSettings", "mStandings", "mMatchupScore",
                                "mDraftDetail", "mStatus"], None, "league")
            get(season, ["mRoster"], None, "latest")
            # Every NFL player's season total, to rank draft picks at their position.
            get(season, ["kona_player_info"], None, "players", {"players": {
                "limit": 1500, "sortAppliedStatTotal": {"sortAsc": False, "sortPriority": 1,
                                                         "value": f"00{season}"}}})
            status = info["status"]
            last = min(status["latestScoringPeriod"], status["finalScoringPeriod"])
            get(season, ["mTransactions2"], 0, "moves00")
            for week in range(1, last + 1):
                get(season, ["mRoster"], week, f"roster{week:02}")
                get(season, ["mTransactions2"], week, f"moves{week:02}")
            print(f"{season}: saved weeks 1 to {last}")
    except KeyError as e:
        print(f"STOPPED: the settings file or ESPN's answer is missing {e}")
        return 1
    except Problem as e:
        print(f"STOPPED: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
