# A bracket as the layouts get it (bracket.channels.<channel>.bracket, and
# bracket.bracket for the main channel, see docs/layout-data.md).
from .BracketModel import *
from .BracketView import SourceText
from .Helpers.CompletedSetsHelper import Character
from .StateManager import StateManager


def RosterPath(key="local"):
    """Where a player list is in the state: "local" for the phases built in
    the bracket widget, a start.gg phase group's id for its entrants."""
    return f"bracket.rosters.{key}"


def TeamName(playerId, players=None):
    """A player slot's name, from the player list kept at players (the
    phases built in the bracket widget's by default)."""
    players = players or RosterPath()
    if playerId is None or playerId <= 0:
        return ""
    team = StateManager.Get(f"{players}.slot.{playerId}", {}) or {}
    if team.get("name"):
        return team.get("name")
    return " / ".join(
        [p.get("name", "") for p in (team.get("player") or {}).values() if p.get("name")]
    )


def PlayerExport(bracket, m, slot, teamName, projected=None, characters=False):
    """projected: the player projected into the slot while it's pending;
    characters: with the characters they played in the set"""
    player = m.players[slot]
    projected = projected if player == PENDING and projected and projected > 0 else None
    player = projected or player
    played = (m.characters or [[], []])[slot] if characters and m.override[slot] is None else []
    played = [c for c in map(Character, played or []) if c]
    return {
        "character": {i + 1: c for i, c in enumerate(played)},
        "id": player if player > 0 else None,
        "seed": bracket.SeedOf(player) if player > 0 and bracket.SeedOf(player) != 9999 else None,
        "name": teamName(player) if player > 0 else "",
        "bye": player == BYE,
        "pending": player == PENDING,
        # What the slot waits for, e.g. "Winner of C"
        "source": SourceText(bracket, m.sources[slot]) if player == PENDING else "",
        "manual": m.override[slot] is not None,
        "projected": projected is not None,
    }


def ExportBracket(
    bracket, name, limit=None, players=None, progressions=None, projected=False, characters=False
):
    """The bracket's export. limit: only its top N (elimination); players:
    where its player list is in the state; progressions: {place: where the
    player going on in that place goes}; projected: pending slots show who
    the seeding projects there, like start.gg's projected bracket."""

    players = players or RosterPath()
    # Projected players by match, then the real results back
    projection = {}
    if projected and not bracket.IsPool():
        bracket.Resolve(project=True)
        projection = {
            id: (list(m.players), m.projected, m.notNeeded, m.winnerSlot)
            for id, m in bracket.matches.items()
        }
        bracket.Resolve()

    def teamName(p):
        return TeamName(p, players)

    limit = limit if not bracket.IsPool() else None
    included = {
        m.id
        for m in bracket.matches.values()
        if not m.isBye and (limit is None or bracket.InTopN(m, limit))
    }

    sets = {}
    for m in bracket.matches.values():
        if m.id not in included:
            continue
        winner = None
        if m.winnerSlot is not None and m.finished:
            winner = m.winnerSlot
        elif m.IsDraw():
            winner = "draw"

        shown = projection.get(m.id, ([None, None], False, False, None))

        def Next(link):
            if link is None or link[0] not in included:
                return None
            return {"set": link[0], "slot": link[1]}

        sets[m.id] = {
            "id": m.id,
            "identifier": m.identifier,
            "side": m.side,
            "column": m.column,
            "row": m.row,
            "roundName": bracket.RoundName(m.side, m.column),
            "players": [
                PlayerExport(bracket, m, slot, teamName, shown[0][slot], characters)
                for slot in range(2)
            ],
            "score": list(m.score),
            "completed": bool(m.finished),
            # Undecided, its winner projected by seed
            "projected": shown[1],
            # Its projected winner's slot, 0 or 1
            "projectedWinner": shown[3] if shown[1] else None,
            # 0 or 1 for the slot that won, "draw" or None
            "winner": winner,
            "nextWin": Next(m.nextWin),
            "nextLose": Next(m.nextLose),
            "loserPlacement": bracket.LoserPlacementOf(m) if not bracket.IsPool() else None,
            "isGrandFinal": m.isGrandFinal,
            "isReset": m.isReset,
            "resetNeeded": not (m.notNeeded or shown[2]),
            "startggId": m.providerId,
        }

    # Where each set's winner goes on to, out of the phase
    for place, m in enumerate(bracket.ProgressionMatches(), 1):
        if m.id in sets:
            sets[m.id]["progressesTo"] = (progressions or {}).get(place) or ""

    sides = {}
    for side in SIDES:
        columns = []
        for column in bracket.Columns(side, includeHidden=side == SIDE_GRAND_FINAL):
            ids = [m.id for m in column if m.id in included]
            if not ids:
                continue
            columns.append(
                {
                    "key": Bracket.RoundKey(side, column[0].column),
                    "name": bracket.RoundName(side, column[0].column),
                    "sets": ids,
                }
            )
        if columns:
            sides[side] = columns

    data = {
        "type": bracket.type,
        "name": name,
        "fromStartgg": bracket.fromProvider,
        "progressionsOut": bracket.progressionsOut,
        "limitExportNumber": limit,
        "sides": sides,
        "sets": sets,
    }

    if bracket.IsPool():
        standings = bracket.GetStandings()
        data["standings"] = [dict(row, name=teamName(row["playerId"])) for row in standings]
        data["totalRounds"] = bracket.totalRounds
        data["byes"] = {
            Bracket.RoundKey(SIDE_POOL, int(r)): [{"id": p, "name": teamName(p)} for p in out]
            for r, out in bracket.byes.items()
        }
    else:
        results = []
        for i, player in enumerate(bracket.Results()):
            if player > 0:
                results.append({"order": i + 1, "id": player, "name": teamName(player)})
        data["results"] = results

    return data
