# /// script
# requires-python = ">=3.11"
# ///
"""Check the Elo ratings on small leagues worked out by hand.

uv run tests/test_elo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import elo


def season(y, scores, **more):
    """scores: {manager: [points or None by week]}"""
    return {"y": y, "weekly": {"w": list(range(1, 1 + len(next(iter(scores.values()))))), "pts": scores}, **more}


def game(y, w, a, b, win, k="regular"):
    return {"y": y, "w": w, "k": k, "a": a, "b": b, "win": win}


def last(*args):
    return elo.rate(*args)[-1]["r"]


def close(a, b):
    return abs(a - b) < 1e-6


def main():
    checks = {}
    one = season(1, {"A": [120], "B": [100], "C": [90], "D": [80]})
    r = last([one], [game(1, 1, "A", "B", "A"), game(1, 1, "C", "D", "C")])
    checks["from level, the top score and a win is worth half of each step"] = close(r["A"], 1500 + elo.STEP / 2 + elo.GAME / 2)
    checks["a loss with the second best score still gains"] = r["B"] == 1500 + elo.STEP / 6 - elo.GAME / 2 and close(sum(r.values()), 6000)
    checks["100 points is a 64% favorite"] = round(elo.odds(1600, 1500), 2) == 0.64

    # The same win is worth more over a strong manager than a weak one
    rise = season(1, {"Strong": [9] * 8, "Weak": [1] * 8, "X": [5] * 8, "Y": [5] * 8})
    gain = {}
    for over in ("Strong", "Weak"):
        weeks = elo.rate([rise], [game(1, 9, "X", over, "X", "bracket")])
        gain[over] = weeks[-1]["r"]["X"] - weeks[-2]["r"]["X"]
    checks["beating a strong manager is worth more"] = gain["Strong"] > gain["Weak"] > 0
    checks["consolation games don't count"] = last([rise], []) == last([rise], [game(1, 9, "X", "Strong", "X", "consolation")])

    # Ratings carry over by how much of the rosters did
    def start(kept):
        weeks = elo.rate([rise, season(2, {m: [5] for m in rise["weekly"]["pts"]}, kept=kept)], [])
        return next(x["r"]["Strong"] for x in weeks if x["y"] == 2) - 1500
    lead = last([rise], [])["Strong"] - 1500
    checks["redraft keeps less than dynasty"] = close(start(0), lead * elo.KEEP_NOBODY) and close(start(1), lead * elo.KEEP_EVERYBODY) and start(None) == start(0)
    newcomer = elo.rate([rise, season(2, {"Strong": [5], "X": [5], "New": [5]})], [])
    checks["1500 stays the average when people come and go"] = all(close(sum(x["r"].values()) / len(x["r"]), 1500) for x in newcomer)

    chopped = elo.rate([season(1, {"A": [9, 9, 9], "B": [8, 8, 1], "C": [7, 1, None], "D": [1, None, None]})], [])
    checks["a chopped team stops moving"] = chopped[1]["r"]["D"] == chopped[3]["r"]["D"] and chopped[3]["r"]["A"] > chopped[2]["r"]["A"]
    checks["kept players"] = elo.kept({"A": {1, 2}, "B": {3, 4}}, {"A": {1, 5}, "B": {3, 4}, "New": {2}}) == 0.75 and elo.kept({}, {"A": {1}}) is None

    for name, ok in checks.items():
        print(f"{'ok  ' if ok else 'FAIL'} {name}")
    return not all(checks.values())


if __name__ == "__main__":
    sys.exit(main())
