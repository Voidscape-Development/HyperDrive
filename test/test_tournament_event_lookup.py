# Checks TournamentEventLookup, which lets the set tournament dialog and the
# web server take a tournament link, short link or slug and list its events.
# Run from the repository root: python test/test_tournament_event_lookup.py
import os
import sys
import types

sys.path.insert(0, os.path.abspath("."))
# Import only the modules needed, not the whole application
for name, path in [
    ("src", "src"),
    ("src.Helpers", "src/Helpers"),
    ("src.TournamentDataProvider", "src/TournamentDataProvider"),
]:
    package = types.ModuleType(name)
    package.__path__ = [os.path.abspath(path)]
    sys.modules[name] = package

import src.TournamentDataProvider.TournamentEventLookup as lookup
from src.TournamentDataProvider.TournamentEventLookup import (
    ERROR_NO_EVENTS,
    ERROR_NOT_FOUND,
    FetchTournamentEvents,
    IsSameEvent,
    MapStartGGTournament,
    NormalizeEventURL,
    ParseTournamentInput,
    ParseTournamentLink,
    TournamentLookupError,
)


def Event(url):
    return {"kind": "event", "url": url}


def Tournament(provider, slug, short=False):
    return {"kind": "tournament", "provider": provider, "slug": slug, "short": short}


def TestEventLinks():
    for text, expected in [
        (
            "https://www.start.gg/tournament/genesis-x2/event/melee-singles",
            "https://www.start.gg/tournament/genesis-x2/event/melee-singles",
        ),
        (
            "https://www.start.gg/tournament/genesis-x2/events/melee-singles/overview",
            "https://www.start.gg/tournament/genesis-x2/event/melee-singles",
        ),
        (
            "https://www.start.gg/admin/tournament/genesis-x2/brackets/1229469",
            "https://www.start.gg/admin/tournament/genesis-x2/brackets/1229469",
        ),
        (
            "tournament/genesis-x2/event/melee-singles",
            "https://www.start.gg/tournament/genesis-x2/event/melee-singles",
        ),
    ]:
        assert ParseTournamentInput(text) == Event(expected), text


def TestTournamentLinks():
    for text, expected in [
        ("https://www.start.gg/tournament/genesis-x2", Tournament("startgg", "genesis-x2")),
        ("https://www.start.gg/tournament/genesis-x2/details", Tournament("startgg", "genesis-x2")),
        ("start.gg/tournament/genesis-x2/events?filter=1", Tournament("startgg", "genesis-x2")),
        (
            "https://www.start.gg/admin/tournament/genesis-x2/dashboard",
            Tournament("startgg", "genesis-x2"),
        ),
        ("https://start.gg/gx2", Tournament("startgg", "gx2", short=True)),
        ("start.gg/gx2/", Tournament("startgg", "gx2", short=True)),
        ("tournament/genesis-x2", Tournament("startgg", "genesis-x2")),
        ("  gx2  ", Tournament(None, "gx2")),
    ]:
        assert ParseTournamentInput(text) == expected, text


def TestInvalidInput():
    for text in [
        "",
        "   ",
        None,
        "https://parry.gg/my-tourney",
        "https://www.start.gg/user/abc123",
        "not a slug",
        "https://example.com/x",
    ]:
        assert ParseTournamentInput(text) is None, text


def TestTournamentLinkCutsEventLinks():
    for text, provider, slug, eventUrl in [
        (
            "https://www.start.gg/tournament/genesis-x2/events/melee-singles/overview",
            "startgg",
            "genesis-x2",
            "https://www.start.gg/tournament/genesis-x2/event/melee-singles",
        ),
        (
            "https://www.start.gg/admin/tournament/genesis-x2/brackets/1229469",
            "startgg",
            "genesis-x2",
            "https://www.start.gg/admin/tournament/genesis-x2/brackets/1229469",
        ),
        (
            "tournament/genesis-x2/event/melee-singles",
            "startgg",
            "genesis-x2",
            "https://www.start.gg/tournament/genesis-x2/event/melee-singles",
        ),
    ]:
        expected = dict(Tournament(provider, slug), eventUrl=eventUrl)
        assert ParseTournamentLink(text) == expected, text


def TestTournamentLinkKeepsTournaments():
    for text in [
        "https://www.start.gg/tournament/genesis-x2",
        "start.gg/gx2",
        "gx2",
    ]:
        assert ParseTournamentLink(text) == ParseTournamentInput(text), text
    for text in ["", None, "https://parry.gg/my-tourney", "https://example.com/x"]:
        assert ParseTournamentLink(text) is None, text


def TestIsSameEvent():
    assert IsSameEvent(
        "https://www.start.gg/tournament/x/event/singles",
        "https://www.start.gg/tournament/alias/event/Singles/",
    )
    assert IsSameEvent(
        "https://www.start.gg/tournament/x/event/singles",
        "https://www.start.gg/tournament/x/event/singles?tab=1",
    )
    assert not IsSameEvent(
        "https://www.start.gg/tournament/x/event/singles",
        "https://www.start.gg/tournament/x/event/doubles",
    )
    assert not IsSameEvent("https://www.start.gg/tournament/x/event/singles", None)


def TestNormalizeKeepsOtherURLs():
    url = "https://www.start.gg/admin/tournament/x/brackets/1"
    assert NormalizeEventURL(url) == url


def TestMapStartGG():
    result = MapStartGGTournament(
        {
            "name": "Genesis X2",
            "slug": "tournament/genesis-x2",
            "images": [{"url": None}, {"url": "https://images.start.gg/logo.png"}],
            "events": [
                {
                    "name": "Melee Singles",
                    "slug": "tournament/genesis-x2/event/melee-singles",
                    "numEntrants": 1000,
                    "startAt": 1739561400,
                    "state": "ACTIVE",
                    "isOnline": False,
                    "videogame": {
                        "id": 1,
                        "name": "Super Smash Bros. Melee",
                        "displayName": "Melee",
                    },
                },
                {
                    "name": "Side event",
                    "slug": "tournament/genesis-x2/event/side-event",
                    "numEntrants": None,
                    "state": "CREATED",
                    "isOnline": True,
                    "videogame": None,
                },
            ],
        }
    )
    assert result["provider"] == "startgg"
    assert result["tournamentUrl"] == "https://www.start.gg/tournament/genesis-x2"
    assert result["logo"] == "https://images.start.gg/logo.png"
    assert MapStartGGTournament({"name": "No icon"})["logo"] is None
    melee, side = result["events"]
    assert melee == {
        "name": "Melee Singles",
        "url": "https://www.start.gg/tournament/genesis-x2/event/melee-singles",
        "numEntrants": 1000,
        "game": "Melee",
        "gameId": 1,
        "startAt": 1739561400,
        "state": "active",
        "location": "offline",
    }
    assert side["numEntrants"] == 0 and side["game"] == "" and side["gameId"] is None
    assert side["state"] == "upcoming" and side["location"] == "online"


def WithFakeProviders(startgg=None, shortLinks=None):
    calls = []

    def fakeStartGG(slug):
        calls.append(("startgg", slug))
        return (startgg or {}).get(slug)

    def fakeShortLink(slug):
        calls.append(("short", slug))
        return (shortLinks or {}).get(slug)

    lookup._QueryStartGGTournament = fakeStartGG
    lookup._StartGGShortLinkSlug = fakeShortLink
    return calls


def StartGGTournament(name):
    return {
        "name": name,
        "slug": "tournament/" + name,
        "events": [{"name": "Singles", "slug": f"tournament/{name}/event/singles"}],
    }


def ExpectError(code, parsed):
    try:
        FetchTournamentEvents(parsed)
    except TournamentLookupError as e:
        assert e.code == code, e.code
        return
    raise AssertionError(f"Expected {code}")


def TestShortLinkPrefersRedirect():
    # "genesis" is the real slug of another tournament, so the redirect wins
    calls = WithFakeProviders(
        startgg={
            "genesis": StartGGTournament("genesis"),
            "genesis-9": StartGGTournament("genesis-9"),
        },
        shortLinks={"genesis": "genesis-9"},
    )
    result = FetchTournamentEvents(Tournament("startgg", "genesis", short=True))
    assert result["tournamentName"] == "genesis-9"
    assert calls == [("short", "genesis"), ("startgg", "genesis-9")]


def TestShortLinkFallsBackToAPI():
    calls = WithFakeProviders(startgg={"tbh11": StartGGTournament("the-big-house-11")})
    result = FetchTournamentEvents(Tournament("startgg", "tbh11", short=True))
    assert result["tournamentName"] == "the-big-house-11"
    assert calls == [("short", "tbh11"), ("startgg", "tbh11")]


def TestBareSlugTriesStartGG():
    calls = WithFakeProviders(startgg={"my-tourney": StartGGTournament("my-tourney")})
    assert FetchTournamentEvents(Tournament(None, "my-tourney"))["provider"] == "startgg"
    assert calls == [("startgg", "my-tourney")]
    ExpectError(ERROR_NOT_FOUND, Tournament(None, "nope"))


def TestErrors():
    WithFakeProviders()
    ExpectError(ERROR_NOT_FOUND, Tournament("startgg", "nope"))
    WithFakeProviders(
        startgg={"empty": {"name": "Empty", "slug": "tournament/empty", "events": None}}
    )
    ExpectError(ERROR_NO_EVENTS, Tournament("startgg", "empty"))


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("Test")]
    for test in tests:
        test()
        print(f"{test.__name__}: OK")
