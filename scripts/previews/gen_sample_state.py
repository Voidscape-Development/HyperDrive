"""Builds sample_state.json, the program state the layout previews are
rendered with, by running HyperDrive and filling it in with sample_players.json.

Usage, from the repository root, after download_assets.py:
    python scripts/previews/gen_sample_state.py

Use a clean checkout: HyperDrive starts from the program state and settings already
in out/ and user_data/. Needs a display (or QT_QPA_PLATFORM=offscreen). Run it
again when what HyperDrive sends to the layouts changes.
"""

import asyncio
import json
import os
import sys

import orjson

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
os.environ["QT_API"] = "pyside6"

from qasync import QEventLoop  # noqa: E402
from qtpy.QtCore import QTimer  # noqa: E402
from qtpy.QtWidgets import QLineEdit  # noqa: E402

import src  # noqa: E402
from src.BracketWidget import BracketWidget  # noqa: E402
from src.GameAssetManager import GameAssetManager  # noqa: E402
from src.Helpers import CompletedSetsHelper  # noqa: E402
from src.Helpers.DynamicExport import DynamicExport  # noqa: E402
from src.LowerThirdWidget import LowerThirdWidget  # noqa: E402
from src.PlayerListWidget import PlayerListWidget  # noqa: E402
from src.ScoreboardManager import ScoreboardManager  # noqa: E402
from src.StateManager import StateManager  # noqa: E402
from src.StreamQueueWidget import StreamQueueWidget  # noqa: E402
from src.TeamBattleWidget import TeamBattleWidget  # noqa: E402
from src.TournamentDataManager import TournamentDataManager  # noqa: E402
from src.WebServer import WebServer  # noqa: E402

sys.path.insert(0, HERE)
import sample_stream_queue  # noqa: E402

GAME = "ssbu"
OUT_FILE = os.path.join(HERE, "sample_state.json")

with open(os.path.join(HERE, "sample_players.json"), encoding="utf-8") as f:
    SAMPLE = json.load(f)
PLAYERS = SAMPLE["players"]


def player(index, **extra):
    """Sample player `index` (1-based), seeded by their position"""
    return {**PLAYERS[index - 1], "seed": index, **extra}


def write_custom_player_export():
    """The players' custom data files, read by HyperDrive as they're loaded"""
    for folder, files in SAMPLE["custom_player_export"].items():
        path = os.path.join(DynamicExport.BASE_DIR, folder)
        os.makedirs(path, exist_ok=True)
        for name, content in files.items():
            with open(os.path.join(path, name), "w", encoding="utf-8") as f:
                f.write(content)


def set_game():
    games = list(GameAssetManager.instance.games.keys())
    GameAssetManager.instance.LoadGameAssets(games.index(GAME) + 1, async_mode=False)


def set_tournament_info():
    TournamentDataManager.instance.signals.tournament_data_updated.emit(SAMPLE["tournament"])


def set_scoreboard():
    sb = SAMPLE["scoreboard"]
    scoreboard = ScoreboardManager.instance.GetScoreboard(1)
    for team, index in enumerate(sb["players"], start=1):
        scoreboard.signals.ChangeSetData.emit(
            {
                "team": team,
                "player": 1,
                "data": player(index),
            }
        )
    scoreboard.signals.ChangeSetData.emit(
        {
            "team1score": sb["score"][0],
            "team2score": sb["score"][1],
            "bestOf": sb["best_of"],
            "tournament_phase": sb["phase"],
            "round_name": sb["match"],
        }
    )


def set_games():
    """The stages and characters of the set's games so far (the games pop-ups)"""
    games = ScoreboardManager.instance.GetScoreboard(1).gameReport
    for i, game in enumerate(SAMPLE["scoreboard"]["games"]):
        games.report.SetStage(i, game["stage"])
        for team, characters in enumerate(game["characters"], start=1):
            games.report.SetCharacters(i, team, characters)
    games.Edited(fromScoreboard=True)


def set_stats():
    """What HyperDrive would fetch from start.gg for the players on the scoreboard"""
    stats = ScoreboardManager.instance.GetScoreboard(1).stats
    stats.UpdateRecentSets({"sets": SAMPLE["recent_sets"], "request_time": 1})
    for team, index in enumerate(SAMPLE["scoreboard"]["players"], start=1):
        p = PLAYERS[index - 1]
        stats.UpdateLastSets(
            {
                "playerNumber": str(team),
                "last_sets": [
                    {
                        "player1_name": p["gamerTag"],
                        "player1_team": p.get("prefix"),
                        "player1_seed": index,
                        **s,
                    }
                    for s in SAMPLE["last_sets"]
                ],
            }
        )
        stats.UpdateHistorySets({"playerNumber": str(team), "history_sets": SAMPLE["history_sets"]})


def set_commentary():
    for i, data in enumerate(SAMPLE["commentators"], start=1):
        WebServer.actions.set_commentary_data(i, data)


def set_lower_third(window):
    lowerThird = window.findChildren(LowerThirdWidget)[0]
    lowerThird.title.setText("Welcome to HyperDrive Open")
    lowerThird.subtitle.setText("Top 8 starts at 7 PM")
    lowerThird.seconds.setValue(0)
    lowerThird.Show()


def set_player_list(window):
    standings = [{"players": [player(i)]} for i in range(1, 9)]
    playerList = window.findChildren(PlayerListWidget)[0]
    playerList.LoadFromStandings(standings)


def set_team_battle():
    """A 4 on 4 Stock Pool crew battle, part way through"""
    sb = SAMPLE["team_battle"]
    widget = TeamBattleWidget.instance
    widget.playerNumber.setValue(len(sb["teams"][0]["players"]))
    widget.SetBattleValue(sb["stocks"])
    for team, data in enumerate(sb["teams"], start=1):
        teamName = widget.TeamColumn(team).findChild(QLineEdit, "teamName")
        teamName.setText(data["name"])
        teamName.editingFinished.emit()
        for pw, index in zip(widget.Players(team), data["players"]):
            pw.SetData(player(index))
    widget.phaseCombo.setCurrentText(sb["phase"])
    widget.PhaseExport()
    widget.matchCombo.setCurrentText(sb["match"])
    widget.MatchExport()
    # Each team starts with their first player; take the stocks in order
    for team in sb["stocks_taken_by"]:
        widget.TeamScored(team)


def set_completed_sets():
    """What HyperDrive would pull with Pull Latest Completed Sets"""

    def team(indexes):
        return {
            i: {
                "sponsor": PLAYERS[index - 1].get("prefix"),
                "gamertag": PLAYERS[index - 1]["gamerTag"],
                "country_code": PLAYERS[index - 1].get("country_code"),
                "state_code": PLAYERS[index - 1].get("state_code"),
                "character_keys": [m[0] for m in PLAYERS[index - 1]["mains"].get(GAME, [])],
            }
            for i, index in enumerate(indexes, start=1)
        }

    sets = []
    for s in SAMPLE["completed_sets"]:
        names = s.get("team_names", ["", ""])
        seeds = s.get("seeds", [s["winner"][0], s["loser"][0]])
        sets.append(
            {
                "phase_id": s.get("phase_id", ""),
                "phase_name": s["phase"],
                "round_name": s["round"],
                "winner_score": s["score"][0],
                "winner_seed": seeds[0],
                "winner_team": team(s["winner"]),
                "winner_team_name": names[0],
                "loser_score": s["score"][1],
                "loser_seed": seeds[1],
                "loser_team": team(s["loser"]),
                "loser_team_name": names[1],
                "bracket_type": "DOUBLE_ELIMINATION",
            }
        )
    CompletedSetsHelper.Finish(sets)
    StateManager.Set("completed_sets", {i: s for i, s in enumerate(sets, start=1)})


def set_stream_queue():
    """start.gg's stream queues, with when each set should start"""

    def location(p):
        return CompletedSetsHelper.Location(
            p.get("prefix"), p["gamerTag"], p.get("country_code"), p.get("state_code")
        )

    widget = StreamQueueWidget.instance
    sample_stream_queue.LoadStreamQueue(widget.model, PLAYERS, location)
    widget.durations = sample_stream_queue.SetDurations(PLAYERS)
    widget.Changed(save=False)


def set_bracket():
    widget = BracketWidget.instance
    widget.playerList.LoadFromStandings(
        [{"players": [player(i)]} for i in range(1, len(PLAYERS) + 1)], enrichBlocking=False
    )
    phase = widget.NewPhase(name="Top 16")
    bracket = phase.bracket

    # The better seed wins every set, but for a few upsets, until the grand
    # final, which is left to be played
    upsets = {6, 11}
    changed = True
    while changed:
        changed = False
        for m in bracket.order:
            p1, p2 = m.players
            if m.finished or m.isBye or m.isGrandFinal or p1 <= 0 or p2 <= 0:
                continue
            winner = 0 if p1 < p2 else 1
            if (p1 + p2) in upsets:
                winner = 1 - winner
            m.score = [3, 1] if winner == 0 else [2, 3]
            m.finished = True
            bracket.Resolve()
            changed = True
    widget.BracketEdited()


def main():
    write_custom_player_export()
    loop = QEventLoop(src.App)
    asyncio.set_event_loop(loop)
    window = src.Window(loop)

    steps = [
        set_game,
        set_tournament_info,
        set_scoreboard,
        set_games,
        set_stats,
        set_commentary,
        lambda: set_lower_third(window),
        lambda: set_player_list(window),
        set_team_battle,
        set_bracket,
        set_completed_sets,
        set_stream_queue,
    ]

    def run(i=0):
        if i < len(steps):
            steps[i]()
            QTimer.singleShot(1500, lambda: run(i + 1))
            return

        with open(OUT_FILE, "wb") as f:
            f.write(
                orjson.dumps(
                    StateManager.state,
                    option=orjson.OPT_INDENT_2 | orjson.OPT_SORT_KEYS | orjson.OPT_NON_STR_KEYS,
                )
            )
            f.write(b"\n")
        print(f"Wrote {OUT_FILE}")
        os._exit(0)

    # Give the program time to start
    QTimer.singleShot(8000, run)

    with loop:
        loop.run_forever()


if __name__ == "__main__":
    main()
