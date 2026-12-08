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


def Chars(*codenames):
    return {
        "character": {
            str(i): {"codename": c, "name": c.title()} for i, c in enumerate(codenames, 1)
        }
    }


def Set(winner, score, timestamp, games=(), p1=("mario",), p2=("link",)):
    return {
        "winner": winner,
        "score": score,
        "timestamp": timestamp,
        "p1_char": Chars(*p1),
        "p2_char": Chars(*p2),
        "games": [{"winner": w, "p1": a, "p2": b} for w, a, b in games],
    }


# Most recent first, the way the provider sends them
SETS = [
    Set(
        1,
        [1, 3],
        500,
        [(1, "mario", "link"), (0, "mario", "link"), (1, "mario", "link"), (1, "mario", "link")],
    ),
    Set(1, [0, 2], 400, [(1, "mario", "samus"), (1, "mario", "samus")], p2=("samus",)),
    Set(0, ["W", "L"], 300),  # No game score
    Set(0, [3, 2], 200, [(0, "mario", "link")]),
    {"winner": None, "score": [0, 0]},  # Not played
]


def TestHeadToHead():
    h2h = HeadToHead(SETS)
    assert h2h["sets"] == [2, 2], h2h["sets"]
    assert h2h["games"] == [4, 7], h2h["games"]
    assert h2h["streak"] == {"winner": 1, "count": 2}, h2h["streak"]
    assert (h2h["first_met"], h2h["last_met"]) == (200, 500)
    # Most games first, names from the sets' characters
    assert h2h["matchups"] == [
        {
            "p1": {"character": {"1": {"codename": "mario", "name": "Mario"}}},
            "p2": {"character": {"1": {"codename": "link", "name": "Link"}}},
            "games": [2, 3],
        },
        {
            "p1": {"character": {"1": {"codename": "mario", "name": "Mario"}}},
            "p2": {"character": {"1": {"codename": "samus", "name": "Samus"}}},
            "games": [0, 2],
        },
    ], h2h["matchups"]


def TestNoSets():
    assert HeadToHead([]) is None
    assert HeadToHead(None) is None
    assert HeadToHead([{"winner": None}]) is None


def TestMirror():
    # Mirrored, the same record from the other side
    mirrored = HeadToHead([MirrorSet(s) for s in SETS])
    h2h = HeadToHead(SETS)
    assert mirrored["sets"] == h2h["sets"][::-1]
    assert mirrored["games"] == h2h["games"][::-1]
    assert mirrored["streak"] == {"winner": 0, "count": 2}
    first = mirrored["matchups"][0]
    codename = lambda side: first[side]["character"]["1"]["codename"]  # noqa: E731
    assert (codename("p1"), codename("p2"), first["games"]) == (
        "link",
        "mario",
        [3, 2],
    )
    # And back
    assert [MirrorSet(MirrorSet(s)) for s in SETS] == SETS


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("Test")]
    for test in tests:
        test()
        print(f"{test.__name__}: OK")
