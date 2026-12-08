# Checks the lifetime head-to-head (score.N.recent_sets.h2h) computed from two
# players' sets, and the sets mirrored when the teams swap.
# Run from the repository root: python test/test_head_to_head.py
import os
import sys
import types

sys.path.insert(0, os.path.abspath("."))
# Import only the modules needed, not the whole application
package = types.ModuleType("src")
package.__path__ = [os.path.abspath("src")]
sys.modules["src"] = package

from src.Helpers.HeadToHead import HeadToHead, MirrorSet


def Char(codename):
    return {"character": {"1": {"codename": codename, "name": codename.title()}}}


def Stage(codename):
    return {"codename": codename, "name": codename.upper()} if codename else None


def Set(winner, score, timestamp, p1, p2, winners=(), stages=()):
    """A set where p1 and p2 played every game; winners and stages by game"""
    stages = list(stages) or [None] * len(winners)
    return {
        "winner": winner,
        "score": score,
        "timestamp": timestamp,
        "p1_char": Char(p1),
        "p2_char": Char(p2),
        "games": [
            {"winner": w, "p1": p1, "p2": p2, "stage": Stage(st)} for w, st in zip(winners, stages)
        ],
    }


# Most recent first, the way the provider sends them
SETS = [
    # Team 1's reverse sweep
    Set(0, [3, 2], 600, "mario", "link", [1, 1, 0, 0, 0], ["bf", "sv", "bf", "ps2", "bf"]),
    Set(1, [1, 3], 500, "mario", "link", [1, 0, 1, 1], ["fd"] * 4),
    Set(1, [0, 2], 400, "mario", "samus", [1, 1]),
    Set(0, ["W", "L"], 300, "mario", "link"),  # No game score, no games
    # Team 1's comeback, not a reverse sweep
    Set(0, [2, 1], 200, "pikachu", "link", [1, 0, 0]),
    {"winner": None, "score": [0, 0]},  # Not played
]


def Codenames(entries, *keys):
    return [tuple(e[k]["character"]["1"]["codename"] for k in keys) for e in entries]


def TestRecord():
    h2h = HeadToHead(SETS)
    assert h2h["sets"] == [3, 2], h2h["sets"]
    assert h2h["games"] == [6, 8], h2h["games"]
    assert h2h["streak"] == {"winner": 0, "count": 1}, h2h["streak"]
    assert h2h["form"] == [0, 1, 1, 0, 0], h2h["form"]
    assert (h2h["first_met"], h2h["last_met"]) == (200, 600)


def TestClutch():
    h2h = HeadToHead(SETS)
    assert h2h["game1"] == [0, 4], h2h["game1"]
    assert h2h["deciders"] == [2, 0], h2h["deciders"]
    assert h2h["comebacks"] == [2, 0], h2h["comebacks"]
    assert h2h["reverse_sweeps"] == [1, 0], h2h["reverse_sweeps"]


def TestCharacters():
    h2h = HeadToHead(SETS)
    # Most games first
    pairs = Codenames(h2h["matchups"], "p1", "p2")
    assert pairs == [("mario", "link"), ("pikachu", "link"), ("mario", "samus")], pairs
    assert [m["games"] for m in h2h["matchups"]] == [[4, 5], [2, 1], [0, 2]]
    assert h2h["matchups"][0]["p1"]["character"]["1"]["name"] == "Mario"
    usage = [
        [(u["character"]["1"]["codename"], u["games"], u["won"]) for u in side]
        for side in h2h["usage"]
    ]
    assert usage == [[("mario", 11, 4), ("pikachu", 3, 2)], [("link", 12, 6), ("samus", 2, 2)]], (
        usage
    )


def TestStages():
    stages = [(st["stage"]["codename"], st["games"]) for st in HeadToHead(SETS)["stages"]]
    assert stages == [("fd", [1, 3]), ("bf", [2, 1]), ("sv", [0, 1]), ("ps2", [1, 0])], stages
    assert HeadToHead(SETS)["stages"][0]["stage"]["name"] == "FD"


def TestNoSets():
    assert HeadToHead([]) is None
    assert HeadToHead(None) is None
    assert HeadToHead([{"winner": None}]) is None


def TestMirror():
    # Mirrored, the same record from the other side
    mirrored = HeadToHead([MirrorSet(s) for s in SETS])
    h2h = HeadToHead(SETS)
    for key in ("sets", "games", "game1", "deciders", "comebacks", "reverse_sweeps"):
        assert mirrored[key] == h2h[key][::-1], key
    assert mirrored["form"] == [1 - w for w in h2h["form"]]
    assert mirrored["usage"] == h2h["usage"][::-1]
    assert Codenames(mirrored["matchups"], "p1", "p2")[0] == ("link", "mario")
    assert mirrored["stages"][0]["games"] == [3, 1]
    # And back
    assert [MirrorSet(MirrorSet(s)) for s in SETS] == SETS


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("Test")]
    for test in tests:
        test()
        print(f"{test.__name__}: OK")
