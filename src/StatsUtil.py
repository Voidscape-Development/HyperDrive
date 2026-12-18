from datetime import datetime

import orjson
from loguru import logger
from qtpy.QtCore import *

from .Helpers.HeadToHead import HeadToHead
from .Helpers.SeedPerformance import PlacementRounds, SeedPerformanceRating
from .StateManager import StateManager
from .TournamentDataManager import TournamentDataManager


class StatsSignals(QObject):
    RecentSetsSignal = Signal()
    LastSetsP1Signal = Signal()
    LastSetsP2Signal = Signal()
    PlayerHistoryStandingsP1Signal = Signal()
    PlayerHistoryStandingsP2Signal = Signal()
    UpsetFactorCalculation = Signal()

    recent_sets_updated = Signal(object)
    last_sets_updated = Signal(object)
    history_sets_updated = Signal(object)


class StatsUtil:
    instance: "StatsUtil" = None

    def __init__(self, scoreboardNumber, scoreboard):
        self.signals: StatsSignals = StatsSignals()

        self.scoreboardNumber = scoreboardNumber
        self.scoreboard = scoreboard

        self.signals.PlayerHistoryStandingsP1Signal.connect(self.GetPlayerHistoryStandingsP1)
        self.signals.PlayerHistoryStandingsP2Signal.connect(self.GetPlayerHistoryStandingsP2)
        self.signals.LastSetsP1Signal.connect(self.GetLastSetsP1)
        self.signals.LastSetsP2Signal.connect(self.GetLastSetsP2)
        self.signals.RecentSetsSignal.connect(self.GetRecentSets)
        self.signals.UpsetFactorCalculation.connect(self.GetSetUpsetFactor)

        self.signals.history_sets_updated.connect(self.UpdateHistorySets)
        self.signals.last_sets_updated.connect(self.UpdateLastSets)
        self.signals.recent_sets_updated.connect(self.UpdateRecentSets)

    # =====================================================
    # RECENT SETS
    # =====================================================
    def GetRecentSets(self):
        updated = False
        # Only if 1 player on each side
        if (
            len(self.scoreboard.team1playerWidgets) == 1
            and TournamentDataManager.instance
            and TournamentDataManager.instance.provider
            and TournamentDataManager.instance.provider.SUPPORTS_STATS
        ):
            p1id = StateManager.Get(f"score.{self.scoreboardNumber}.team.1.player.1.id")
            p2id = StateManager.Get(f"score.{self.scoreboardNumber}.team.2.player.1.id")
            videogame = StateManager.Get("provider_videogame.id")

            if p1id and p2id and orjson.dumps(p1id) != orjson.dumps(p2id) and videogame:
                StateManager.Set(
                    f"score.{self.scoreboardNumber}.recent_sets", {"state": "loading", "sets": []}
                )
                TournamentDataManager.instance.GetRecentSets(
                    self.signals.recent_sets_updated, p1id, p2id, videogame
                )
                updated = True

        if not updated:
            StateManager.Set(
                f"score.{self.scoreboardNumber}.recent_sets", {"state": "done", "sets": []}
            )

    def UpdateRecentSets(self, data):
        lastUpdateTime = StateManager.Get(
            f"score.{self.scoreboardNumber}.recent_sets.request_time", 0
        )

        if data.get("request_time", 0) > lastUpdateTime:
            StateManager.Set(
                f"score.{self.scoreboardNumber}.recent_sets",
                {
                    "state": "done",
                    "sets": data.get("sets"),
                    "h2h": HeadToHead(data.get("sets")),
                    "request_time": data.get("request_time"),
                },
                replace=True,
            )

    # =====================================================
    # LAST SETS
    # =====================================================
    def GetLastSetsP1(self):
        # Only if 1 player on each side
        if len(self.scoreboard.team1playerWidgets) == 1 and TournamentDataManager.instance:
            p1id = StateManager.Get(f"score.{self.scoreboardNumber}.team.1.player.1.id")
            logger.info(f"Player 1 ID: {p1id}")
            if p1id:
                TournamentDataManager.instance.GetLastSets(
                    self.signals.last_sets_updated, p1id, "1"
                )
            else:
                StateManager.Set(f"score.{self.scoreboardNumber}.last_sets.1", {})

    def GetLastSetsP2(self):
        # Only if 1 player on each side
        if len(self.scoreboard.team1playerWidgets) == 1 and TournamentDataManager.instance:
            p2id = StateManager.Get(f"score.{self.scoreboardNumber}.team.2.player.1.id")
            logger.info(f"Player 2 ID: {p2id}")
            if p2id:
                TournamentDataManager.instance.GetLastSets(
                    self.signals.last_sets_updated, p2id, "2"
                )
            else:
                StateManager.Set(f"score.{self.scoreboardNumber}.last_sets.2", {})

    def UpdateLastSets(self, data):
        entries = data.get("last_sets", [])
        if not entries:
            return
        # Set as one dict, which can be sent whole (entries past the new ones
        # stay, as when they were set one by one)
        path = f"score.{self.scoreboardNumber}.last_sets.{data.get('playerNumber')}"
        current = StateManager.Get(path)
        sets = dict(current) if isinstance(current, dict) else {}
        for i, set in enumerate(entries, start=1):
            sets[str(i)] = StatsUtil.LastSetEntry(set)
        StateManager.Set(path, sets, replace=True)

    def LastSetEntry(set: dict) -> dict:
        """A set of a player's last sets, as in score.N.last_sets"""
        return {
            "phase_id": set.get("phase_id"),
            "phase_name": set.get("phase_name"),
            "round_name": set.get("round_name"),
            "player_score": set.get("player1_score"),
            "player_seed": set.get("player1_seed"),
            "player_team": set.get("player1_team"),
            "player_name": set.get("player1_name"),
            "player_char": set.get("player_char", {}),
            "oponent_score": set.get("player2_score"),
            "oponent_seed": set.get("player2_seed"),
            "oponent_team": set.get("player2_team"),
            "oponent_name": set.get("player2_name"),
            "oponent_char": set.get("oponent_char", {}),
        }

    # =====================================================
    # PLACEMENT HISTORY
    # =====================================================
    def GetPlayerHistoryStandingsP1(self):
        # Only if 1 player on each side
        if (
            len(self.scoreboard.team1playerWidgets) == 1
            and TournamentDataManager.instance
            and TournamentDataManager.instance.provider
            and TournamentDataManager.instance.provider.SUPPORTS_STATS
        ):
            p1id = StateManager.Get(f"score.{self.scoreboardNumber}.team.1.player.1.id")
            if p1id:
                TournamentDataManager.instance.GetPlayerHistoryStandings(
                    self.signals.history_sets_updated,
                    p1id,
                    "1",
                    StateManager.Get("provider_videogame.id"),
                )
            else:
                StateManager.Set(f"score.{self.scoreboardNumber}.history_sets.1", {})

    def GetPlayerHistoryStandingsP2(self):
        # Only if 1 player on each side
        if (
            len(self.scoreboard.team1playerWidgets) == 1
            and TournamentDataManager.instance
            and TournamentDataManager.instance.provider
            and TournamentDataManager.instance.provider.SUPPORTS_STATS
        ):
            p2id = StateManager.Get(f"score.{self.scoreboardNumber}.team.2.player.1.id")
            if p2id:
                TournamentDataManager.instance.GetPlayerHistoryStandings(
                    self.signals.history_sets_updated,
                    p2id,
                    "2",
                    StateManager.Get("provider_videogame.id"),
                )
            else:
                StateManager.Set(f"score.{self.scoreboardNumber}.history_sets.2", {})

    def UpdateHistorySets(self, data):
        entries = data.get("history_sets", [])
        if not entries:
            return
        # Set as one dict, which can be sent whole (entries past the new ones
        # stay, as when they were set one by one)
        path = f"score.{self.scoreboardNumber}.history_sets.{data.get('playerNumber')}"
        current = StateManager.Get(path)
        sets = dict(current) if isinstance(current, dict) else {}
        for i, set in enumerate(entries, start=1):
            sets[str(i)] = StatsUtil.HistorySetEntry(set)
        StateManager.Set(path, sets, replace=True)

    def HistorySetEntry(set: dict) -> dict:
        """A placement of a player's past events, as in score.N.history_sets"""
        return {
            "placement": set.get("placement"),
            "event_name": set.get("event_name"),
            "tournament_name": set.get("tournament_name"),
            "tournament_picture": set.get("tournament_picture"),
            "entrants": set.get("entrants"),
            "seed": set.get("seed"),
            "bracket_type": set.get("bracket_type"),
            # Placement rounds above (positive) or below the seed
            "spr": SeedPerformanceRating(
                set.get("bracket_type"), set.get("seed"), set.get("placement")
            ),
            "event_date_month": datetime.fromtimestamp(set.get("event_date")).strftime("%B"),
            "event_date_day": datetime.fromtimestamp(set.get("event_date")).strftime("%d"),
            "event_date_year": datetime.fromtimestamp(set.get("event_date")).strftime("%Y"),
        }

    # =====================================================
    # UPSET FACTOR
    # =====================================================
    def GetSetUpsetFactor(self):
        if len(self.scoreboard.team1playerWidgets) == 1:
            bracket_type = StateManager.Get("score.bracket_type", "DOUBLE_ELIMINATION")

            p1 = StateManager.Get(f"score.{self.scoreboardNumber}.team.1.player.1.seed")
            logger.info(f"Scoreboard {self.scoreboardNumber} - P1 Seed: " + str(p1))
            p2 = StateManager.Get(f"score.{self.scoreboardNumber}.team.2.player.1.seed")
            logger.info(f"Scoreboard {self.scoreboardNumber} - P2 Seed: " + str(p2))
            if p1 and p2:
                p1_upset = self.CalculatePlacementMath(bracket_type, int(p1))
                p2_upset = self.CalculatePlacementMath(bracket_type, int(p2))

                StateManager.Set(
                    f"score.{self.scoreboardNumber}.upset_factor", abs(p1_upset - p2_upset)
                )
        else:
            StateManager.Set("score.upset_factor", 0)

    # Placement rounds of a seed or placement, see Helpers.SeedPerformance
    def CalculatePlacementMath(self, bracket_type, x):
        return PlacementRounds(bracket_type, x)

    # =====================================================
    # HELPERS
    # =====================================================
    def _setWithDifferentKey(source, sKey, target, tKey):
        value = source.deep_get(sKey)
        if value:
            target.deep_set(tKey, value)
