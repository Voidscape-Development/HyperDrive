# Lets a tournament link (or a start.gg short link, or a bare slug) be used
# where an event link is expected: ParseTournamentInput works out what the
# text points to, and FetchTournamentEvents lists the tournament's events so
# one can be picked. Kept free of Qt so the set tournament dialog and the web
# server can share it.
import re

import requests
from loguru import logger

from .ProviderErrors import ProviderError
from .StartGGClient import GQL_URL, HEADERS, ReadQuery, StartGGClient

STARTGG_GQL_URL = GQL_URL
STARTGG_URL = "https://www.start.gg/"
STARTGG_HEADERS = HEADERS
REQUEST_TIMEOUT_SECS = 20

# Errors FetchTournamentEvents can raise, so callers can show their own text
ERROR_NOT_FOUND = "not_found"
ERROR_NO_EVENTS = "no_events"

# Event states, the same for every provider
STATE_UPCOMING = "upcoming"
STATE_ACTIVE = "active"
STATE_COMPLETED = "completed"

_STARTGG_EVENT = re.compile(r"(.*start\.gg/tournament/[^/?#]*/event[s]?/[^/?#]*)")
_STARTGG_ADMIN_EVENT = re.compile(r".*start\.gg/admin/tournament/[^/?#]+/brackets/[^/?#]+")
_STARTGG_TOURNAMENT = re.compile(r".*start\.gg/(?:admin/)?tournament/([^/?#]+)")
_STARTGG_SHORT = re.compile(r".*start\.gg/([^/?#]+)/?(?:[?#].*)?$")
_BARE_SLUG = re.compile(r"^[A-Za-z0-9_-]+$")
_BARE_EVENT_PATH = re.compile(r"^tournament/[^/?#]+/event[s]?/[^/?#]+$")
_BARE_TOURNAMENT_PATH = re.compile(r"^tournament/([^/?#]+)/?$")


class TournamentLookupError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


# =====================================================
# PARSING LINKS
# =====================================================
def NormalizeEventURL(url):
    # Turns any supported event URL into the form the providers load
    if "start.gg" in url:
        matches = _STARTGG_EVENT.match(url)
        if matches:
            url = matches.group(0)
            # Some URLs in startgg have eventS but the API doesn't work with that format
            url = url.replace("/events/", "/event/")
    return url


def ParseTournamentInput(text):
    """Works out what the pasted text points to.

    Returns one of:
      {"kind": "event", "url": ...} - an event that can be loaded directly
      {"kind": "tournament", "provider": "startgg"|None,
       "slug": ..., "short": bool} - pick one of its events first
      None - not something HyperDrive can load
    A None provider is a bare slug.
    """
    text = (text or "").strip()
    if not text:
        return None

    if "start.gg" in text:
        if _STARTGG_EVENT.match(text) or _STARTGG_ADMIN_EVENT.match(text):
            return {"kind": "event", "url": NormalizeEventURL(text)}
        matches = _STARTGG_TOURNAMENT.match(text)
        if matches:
            return {
                "kind": "tournament",
                "provider": "startgg",
                "slug": matches.group(1),
                "short": False,
            }
        matches = _STARTGG_SHORT.match(text)
        if matches and matches.group(1) not in ("tournament", "admin"):
            return {
                "kind": "tournament",
                "provider": "startgg",
                "slug": matches.group(1),
                "short": True,
            }
        return None

    # No site given: a bare slug or a start.gg path without the domain
    text = text.strip("/")
    if _BARE_EVENT_PATH.match(text):
        return {"kind": "event", "url": NormalizeEventURL(STARTGG_URL + text)}
    matches = _BARE_TOURNAMENT_PATH.match(text)
    if matches:
        return {
            "kind": "tournament",
            "provider": "startgg",
            "slug": matches.group(1),
            "short": False,
        }
    if _BARE_SLUG.match(text):
        return {"kind": "tournament", "provider": None, "slug": text, "short": False}
    return None


def ParseTournamentLink(text):
    """Like ParseTournamentInput, but always points to a tournament.

    An event link has its end cut off to get its tournament, and is kept as
    "eventUrl" so the event picker can select that event. Used by the set
    tournament dialog and the select event button, which always pick from
    the tournament's events. Returns None for text HyperDrive can't load.
    """
    parsed = ParseTournamentInput(text)
    if parsed is None or parsed["kind"] == "tournament":
        return parsed

    url = parsed["url"]
    return {
        "kind": "tournament",
        "provider": "startgg",
        "slug": _STARTGG_TOURNAMENT.match(url).group(1),
        "short": False,
        "eventUrl": url,
    }


def IsSameEvent(url, otherUrl):
    # Compares event slugs only, as a tournament can have more than one slug
    def EventSlug(u):
        return (u or "").split("?")[0].split("#")[0].rstrip("/").rsplit("/", 1)[-1].lower()

    return bool(url) and bool(otherUrl) and EventSlug(url) == EventSlug(otherUrl)


# =====================================================
# FETCHING EVENTS
# =====================================================
def FetchTournamentEvents(parsed):
    """Lists the events of a tournament ParseTournamentInput found.

    Returns {"provider", "tournamentName", "tournamentUrl", "logo" (its
    icon's URL, or None), "events": [...]},
    each event being {"name", "url", "numEntrants", "game", "gameId",
    "startAt", "state", "location"}. Raises TournamentLookupError.
    """
    slug = parsed.get("slug")
    result = _FetchStartGG(slug, short=parsed.get("short", False))

    if result is None:
        raise TournamentLookupError(ERROR_NOT_FOUND, f"Tournament '{slug}' was not found")
    if not result.get("events"):
        raise TournamentLookupError(
            ERROR_NO_EVENTS, f"Tournament '{result.get('tournamentName')}' has no events"
        )
    return result


# =====================================================
# START.GG
# =====================================================
def _StartGGShortLinkSlug(shortSlug):
    # A short link (start.gg/gx2) redirects to the tournament's page.
    # The API also takes some short slugs as a tournament slug, but not all
    # of them, and a short slug can be the real slug of another tournament.
    try:
        response = requests.get(
            STARTGG_URL + shortSlug,
            headers={"User-Agent": STARTGG_HEADERS["User-Agent"]},
            allow_redirects=False,
            timeout=REQUEST_TIMEOUT_SECS,
        )
        location = response.headers.get("Location", "")
        matches = re.search(r"/tournament/([^/?#]+)", location)
        if response.is_redirect and matches:
            return matches.group(1)
    except requests.exceptions.RequestException as e:
        logger.error(f"start.gg short link {shortSlug}: {e.__class__.__name__}: {e}")
    return None


def _QueryStartGGTournament(slug):
    # Through the client every start.gg request goes through: its session,
    # its rate limiter and its retries
    try:
        data = StartGGClient(timeoutSecs=REQUEST_TIMEOUT_SECS).Query(
            GQL_URL,
            requests.post,
            jsonParams={
                "operationName": "TournamentEventsQuery",
                "variables": {"slug": slug},
                "query": ReadQuery("TournamentEvents"),
            },
            # Someone is waiting for the event picker
            retries=2,
        )
    except ProviderError as e:
        logger.error(f"start.gg TournamentEventsQuery: {e.__class__.__name__}: {e}")
        return None
    return (data.get("data") or {}).get("tournament")


def _FetchStartGG(slug, short):
    tournament = None
    if short:
        realSlug = _StartGGShortLinkSlug(slug)
        if realSlug:
            tournament = _QueryStartGGTournament(realSlug)
    if tournament is None:
        tournament = _QueryStartGGTournament(slug)
    if tournament is None:
        return None
    return MapStartGGTournament(tournament)


_STARTGG_STATES = {
    "CREATED": STATE_UPCOMING,
    "ACTIVE": STATE_ACTIVE,
    "COMPLETED": STATE_COMPLETED,
}


def MapStartGGTournament(tournament):
    events = []
    for event in tournament.get("events") or []:
        videogame = event.get("videogame") or {}
        events.append(
            {
                "name": event.get("name", ""),
                "url": NormalizeEventURL(STARTGG_URL + event.get("slug", "")),
                "numEntrants": event.get("numEntrants") or 0,
                "game": videogame.get("displayName") or videogame.get("name") or "",
                "gameId": videogame.get("id"),
                "startAt": event.get("startAt"),
                "state": _STARTGG_STATES.get(event.get("state"), STATE_UPCOMING),
                "location": "online" if event.get("isOnline") else "offline",
            }
        )
    return {
        "provider": "startgg",
        "tournamentName": tournament.get("name", ""),
        "tournamentUrl": STARTGG_URL + (tournament.get("slug") or ""),
        "logo": next(
            (i["url"] for i in tournament.get("images") or [] if (i or {}).get("url")), None
        ),
        "events": events,
    }
