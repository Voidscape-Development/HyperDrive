"""The lifetime head-to-head of a scoreboard's two players, from their sets
against each other (score.N.recent_sets.sets, from team 1's side, most
recent first): what score.N.recent_sets.h2h holds."""


def HeadToHead(sets):
    """The record, None without sets. Pairs are [team 1, team 2]. Stats from
    games (game1, comebacks, reverse_sweeps, matchups, usage, stages) count
    only the sets with games reported; characters are as the sets have them
    ({"character": {"1": ...}}), most played first."""
    sets = [s for s in sets or [] if s.get("winner") in (0, 1)]
    if not sets:
        return None
    wins, games, game1, deciders, comebacks, sweeps = ([0, 0] for _ in range(6))
    chars, matchups, usage, stages = {}, {}, [{}, {}], {}
    for s in sets:
        won = s["winner"]
        wins[won] += 1
        score = [x if type(x) is int and x > 0 else 0 for x in s.get("score") or []]
        for side, count in enumerate(score[:2]):
            games[side] += count
        # Went the distance: 2-1, 3-2...
        if len(score) == 2 and max(score) >= 2 and min(score) == max(score) - 1:
            deciders[won] += 1
        for key in ("p1_char", "p2_char"):
            for char in ((s.get(key) or {}).get("character") or {}).values():
                chars.setdefault(char.get("codename"), char)

        played = s.get("games") or []
        if played:
            game1[played[0]["winner"]] += 1
            lost = sum(g["winner"] != won for g in played)
            comebacks[won] += played[0]["winner"] != won
            # Lost every game until match point down, then won them all
            lostFirst = next((i for i, g in enumerate(played) if g["winner"] == won), 0)
            sweeps[won] += lost >= 2 and lostFirst == lost and len(played) == 2 * lost + 1
        for g in played:
            if g.get("p1") and g.get("p2"):
                matchups.setdefault((g["p1"], g["p2"]), [0, 0])[g["winner"]] += 1
            for side in (0, 1):
                if g.get(f"p{side + 1}"):
                    use = usage[side].setdefault(g[f"p{side + 1}"], [0, 0])
                    use[0] += 1
                    use[1] += g["winner"] == side
            if g.get("stage"):
                stage = stages.setdefault(
                    g["stage"]["codename"], {"stage": g["stage"], "games": [0, 0]}
                )
                stage["games"][g["winner"]] += 1

    streak = next((i for i, s in enumerate(sets) if s["winner"] != sets[0]["winner"]), len(sets))
    times = [s["timestamp"] for s in sets if s.get("timestamp")]

    def char(codename):
        return {"character": {"1": chars.get(codename) or {"codename": codename, "name": codename}}}

    def mostPlayed(items, count):
        return sorted(items, key=lambda item: -count(item[1]))

    return {
        "sets": wins,
        "games": games,
        "streak": {"winner": sets[0]["winner"], "count": streak},
        "form": [s["winner"] for s in sets[:5]],
        "first_met": min(times, default=None),
        "last_met": max(times, default=None),
        "game1": game1,
        "deciders": deciders,
        "comebacks": comebacks,
        "reverse_sweeps": sweeps,
        "matchups": [
            {"p1": char(p1), "p2": char(p2), "games": won}
            for (p1, p2), won in mostPlayed(matchups.items(), sum)
        ],
        "usage": [
            [
                dict(char(c), games=n, won=w)
                for c, (n, w) in mostPlayed(side.items(), lambda u: u[0])
            ]
            for side in usage
        ],
        "stages": [st for _, st in mostPlayed(stages.items(), lambda st: sum(st["games"]))],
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
        s["games"] = [
            dict(g, winner=1 - g["winner"], p1=g.get("p2"), p2=g.get("p1")) for g in s["games"]
        ]
    return s
