"""The best lineup a team could have started, knowing how everyone would score."""
from espn import NOT_STARTING

BENCH = 20
# Lineup slots by position number, for players who come without a list of their own
FITS = {1: (0, 1, 7), 2: (2, 3, 23, 7), 3: (4, 3, 5, 23, 7), 4: (6, 5, 23, 7), 5: (17,), 7: (18,), 16: (16,),
        9: (8, 11, 15), 10: (9, 11, 15), 11: (10, 15), 12: (12, 14, 15), 13: (13, 14, 15)}


def best_lineup(players, slots):
    """The most points these players could fill the slots with.

    players: [(points, the slots he can fill)], slots: {slot: how many start}.
    Goes from the best scorer down and keeps everyone who still fits, moving the others between slots when that makes room.
    With points that belong to the player and not the slot, that always finds the best lineup."""
    spots = [s for s, n in slots.items() for _ in range(n)]
    players = sorted(players, key=lambda p: -p[0])
    taken = {}  # spot: player

    def seat(i, seen):
        for n, slot in enumerate(spots):
            if slot in players[i][1] and n not in seen:
                seen.add(n)
                if n not in taken or seat(taken[n], seen):
                    taken[n] = i
                    return True
        return False
    return sum(pts for i, (pts, _) in enumerate(players) if len(taken) < len(spots) and seat(i, set()))


def left_on_bench(entries, points, slots):
    """How many more points the best lineup would have scored than the one that started.

    points(entry) is what a player scored, or would have as a starter. Injured reserve can't start, so it's left out."""
    started, players, used = 0, [], {}
    for e in entries:
        slot, player, pts = e["lineupSlotId"], e["playerPoolEntry"]["player"], points(e)
        if slot != BENCH and slot in NOT_STARTING:
            continue
        fits = set(player.get("eligibleSlots") or FITS.get(player.get("defaultPositionId"), ()))
        if slot != BENCH:  # wherever he started, he was allowed to
            started += pts
            fits.add(slot)
            used[slot] = used.get(slot, 0) + 1
        players.append((pts, fits - NOT_STARTING))
    slots = {s: max(slots.get(s, 0), used.get(s, 0)) for s in {*slots, *used}}
    return max(0, round(best_lineup(players, slots) - started, 2))
