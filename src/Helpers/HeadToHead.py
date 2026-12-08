"""The lifetime head-to-head of a scoreboard's two players, from their sets
against each other (score.N.recent_sets.sets, from team 1's side, most
recent first): what score.N.recent_sets.h2h holds."""


def HeadToHead(sets):
    """{sets, games, streak, first_met, last_met, matchups}, None without
    sets. Pairs are [team 1, team 2]; games counts only sets with a game
    score; matchups are by games, most played first, each character as the
    sets have it."""
    sets = [s for s in sets or [] if s.get("winner") in (0, 1)]
    if not sets:
        return None
    wins, games, chars, matchups = [0, 0], [0, 0], {}, {}
    for s in sets:
        wins[s["winner"]] += 1
        for side, score in enumerate(s.get("score") or []):
            if type(score) is int and score > 0:
                games[side] += score
        for key in ("p1_char", "p2_char"):
            for char in ((s.get(key) or {}).get("character") or {}).values():
                chars.setdefault(char.get("codename"), char)
        for game in s.get("games") or []:
            matchups.setdefault((game["p1"], game["p2"]), [0, 0])[game["winner"]] += 1

    streak = next((i for i, s in enumerate(sets) if s["winner"] != sets[0]["winner"]), len(sets))
    times = [s["timestamp"] for s in sets if s.get("timestamp")]

    # As the sets' p1_char: {"character": {"1": name, codename, assets...}}
    def char(codename):
        return {"character": {"1": chars.get(codename) or {"codename": codename, "name": codename}}}

    return {
        "sets": wins,
        "games": games,
        "streak": {"winner": sets[0]["winner"], "count": streak},
        "first_met": min(times, default=None),
        "last_met": max(times, default=None),
        "matchups": [
            {"p1": char(p1), "p2": char(p2), "games": won}
            for (p1, p2), won in sorted(matchups.items(), key=lambda m: -sum(m[1]))
        ],
    }


def MirrorSet(s):
    """A head-to-head set from the other side, for when the teams swap"""
    s = dict(s)
    if isinstance(s.get("score"), list):
        s["score"] = list(reversed(s["score"]))
    if s.get("winner") in (0, 1):
        s["winner"] = 1 - s["winner"]
    if "p1_char" in s or "p2_char" in s:
        s["p1_char"], s["p2_char"] = s.get("p2_char"), s.get("p1_char")
    if s.get("games"):
        s["games"] = [{"winner": 1 - g["winner"], "p1": g["p2"], "p2": g["p1"]} for g in s["games"]]
    return s
