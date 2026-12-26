import csv
import json
import os
import threading
import time
import traceback

import orjson
from loguru import logger
from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *
from sqlmodel import Session, select

from .GameAssetManager import GameAssetManager
from .Helpers import SocialsHelper
from .Helpers.CharacterIconHelper import PlaceholderPixmap
from .Helpers.DictHelper import deep_clone
from .Helpers.QtHelper import gui_thread_sync
from .PlayerDBModels import PLAYER_FIELDS, GetEngine, MakeTag, Player
from .SettingsManager import SettingsManager

# Where the players were saved before the SQLite database
LEGACY_JSON_PATH = "./user_data/local_players.json"
LEGACY_CSV_PATH = "./user_data/local_players.csv"

# Saved as JSON, the other fields as strings
JSON_FIELDS = {"mains", "socials"}


class PlayerDBSignals(QObject):
    db_updated = Signal()


class PlayerDB:
    signals = PlayerDBSignals()
    # {tag: player}. Players are added from worker threads (entrants,
    # mains, players looked up for a set) while the GUI thread reads them:
    # every access here holds `lock`. Never held while waiting for the GUI
    # thread (SetupModel) or while writing the database file.
    database = {}
    lock = threading.RLock()
    model: QStandardItemModel = None
    webServer = None
    modelLock = threading.Lock()
    # Character icons used by the model, built on demand. Reset when a game
    # is loaded, which replaces GameAssetManager's stockIcons.
    iconCache = {}
    iconCacheSource = None
    # The fields saved to the database, the others (id, avatar, seed...) are
    # only kept while the program runs
    fieldnames = PLAYER_FIELDS
    # Held from taking the copy to save until it's written, so an older
    # copy can't be written after a newer one. Taken before `lock`.
    saveLock = threading.RLock()

    # =====================================================
    # LOADING
    # =====================================================
    @staticmethod
    def LoadDB():
        try:
            players = PlayerDB.ReadDB()

            if not players:
                players = PlayerDB.MigrateLegacyFiles()

            with PlayerDB.lock:
                for tag, player in players.items():
                    if tag not in PlayerDB.database:
                        PlayerDB.database[tag] = player

            PlayerDB.SaveDB()
            PlayerDB.SetupModel()

        except Exception:
            logger.error(traceback.format_exc())

    @staticmethod
    def ReadDB():
        """The players saved in the database, as {tag: player dict}."""
        with Session(GetEngine()) as session:
            rows = session.exec(select(Player)).all()
        return {row.tag: PlayerDB.RowToDict(row) for row in rows}

    @staticmethod
    def RowToDict(row):
        # Unset fields are left out, like they were in the JSON file, so
        # player.get("mains", {}) still gets the default
        player = {
            field: getattr(row, field)
            for field in PlayerDB.fieldnames
            if getattr(row, field) is not None
        }
        # The admin page edits twitter on its own
        return SocialsHelper.Normalize(player)

    @staticmethod
    def ReloadDB():
        """Loads the players again after the database was edited elsewhere
        (the admin page). Fields that aren't saved are kept."""
        # Reading the database happens on the calling thread, so a web server
        # thread doesn't hold up the GUI with it
        try:
            saved = PlayerDB.ReadDB()
        except Exception:
            logger.error(traceback.format_exc())
            return
        PlayerDB.ApplyReloadedDB(saved)

    @staticmethod
    @gui_thread_sync
    def ApplyReloadedDB(saved):
        """Replaces the players in memory with the ones read by ReloadDB."""
        try:
            with PlayerDB.lock:
                for tag in list(PlayerDB.database.keys()):
                    if tag not in saved:
                        del PlayerDB.database[tag]
                for tag, player in saved.items():
                    entry = PlayerDB.database.get(tag)
                    if entry is None:
                        PlayerDB.database[tag] = player
                    else:
                        for field in PlayerDB.fieldnames:
                            entry.pop(field, None)
                        entry.update(player)
            PlayerDB.SetupModel()
        except Exception:
            logger.error(traceback.format_exc())

    # =====================================================
    # IMPORT AND EXPORT
    # =====================================================
    @staticmethod
    def MigrateLegacyFiles():
        """Imports local_players.json (or the older local_players.csv) into an
        empty database. The file is kept, renamed to .bak."""
        players = {}
        path = None

        if os.path.exists(LEGACY_JSON_PATH):
            path = LEGACY_JSON_PATH
            logger.info("Importing the player database from local_players.json")
            players = PlayerDB.ReadJSON(path)
        elif os.path.exists(LEGACY_CSV_PATH):
            path = LEGACY_CSV_PATH
            logger.info("Importing from the previous version of the player database")
            with open(path, encoding="utf-8") as csvfile:
                reader = csv.DictReader(csvfile, quotechar="'")
                for player in reader:
                    tag = MakeTag(player.get("prefix"), player.get("gamerTag"))
                    if tag not in players:
                        players[tag] = player
                        logger.info(f"Import player {tag} from old database")
                        try:
                            player["mains"] = json.loads(player.get("mains", "{}"))
                        except:
                            player["mains"] = {}
                            logger.error(f"No mains found for: {tag}")

        if path is None:
            return players

        PlayerDB.WriteDB(players)

        backup = path + ".bak"
        if os.path.exists(backup):
            backup = f"{path}.{int(time.time())}.bak"
        try:
            os.replace(path, backup)
            logger.info(f"Imported {len(players)} players, the old file is now {backup}")
        except Exception:
            logger.error(traceback.format_exc())

        return players

    @staticmethod
    def ReadJSON(path):
        """Players from a JSON file in the format of local_players.json."""
        with open(path, "rb") as jsonfile:
            player_list = orjson.loads(jsonfile.read())

        players = {}
        for player in player_list:
            if not isinstance(player, dict):
                continue
            tag = MakeTag(player.get("prefix"), player.get("gamerTag"))
            if tag and tag not in players:
                if isinstance(player.get("mains"), str):
                    try:
                        player["mains"] = json.loads(player["mains"])
                    except:
                        player["mains"] = {}
                        logger.error(f"No mains found for: {tag}")
                players[tag] = SocialsHelper.Normalize(player)
        return players

    @staticmethod
    def ImportJSON(path):
        """Adds the players of a local_players.json file. Returns how many."""
        players = list(PlayerDB.ReadJSON(path).values())
        PlayerDB.AddPlayers(players)
        return len(players)

    @staticmethod
    def ExportJSON(path):
        """Saves the players to a file in the format of local_players.json."""
        players = list(PlayerDB.Snapshot().values())
        player_list = [
            {k: v for k, v in player.items() if k in PlayerDB.fieldnames}
            for player in players
            if player is not None
        ]
        with open(path, "wb") as outfile:
            outfile.write(
                orjson.dumps(player_list, option=orjson.OPT_INDENT_2 | orjson.OPT_NON_STR_KEYS)
            )

    # =====================================================
    # EDITING PLAYERS
    # =====================================================
    @staticmethod
    def AddPlayers(players, overwrite=False):
        logger.info(f"Adding players to DB: {len(players)}")
        with PlayerDB.lock:
            for player in players:
                if player is not None:
                    PlayerDB._AddPlayer(player, overwrite)

        PlayerDB.SaveDB()
        PlayerDB.SetupModel()

    @staticmethod
    def _AddPlayer(player, overwrite):
        """Adds or merges one player. With PlayerDB.lock held."""
        # The same key every lookup and the saved rows use
        tag = PlayerDB.GetTag(player)
        if not tag.strip():
            logger.warning(f"Not adding a player without a tag: {player}")
            return

        SocialsHelper.Normalize(player)

        if not overwrite:
            if tag not in PlayerDB.database:
                incomingMains = player.get("mains") or {}
                for game in incomingMains:
                    for main in incomingMains[game]:
                        if len(main) == 1:
                            main.append(0)
                PlayerDB.database[tag] = player
            else:
                dbMains = deep_clone(PlayerDB.database[tag].get("mains") or {})
                if isinstance(dbMains, str):
                    dbMains = json.loads(dbMains)
                incomingMains = player.get("mains") or {}

                for game in incomingMains:
                    # Each game's own list: one shared by every game gave
                    # each game the mains of the ones before it too
                    newMains = []
                    for main in incomingMains[game]:
                        if len(main) == 1:
                            found = next(
                                (m for m in dbMains.get(game, []) if m[0] == main[0]), None
                            )
                            if found:
                                main.append(found[1])
                            else:
                                main.append(0)
                        newMains.append(main)
                    dbMains[game] = newMains

                # Merged platform by platform, so accounts typed in
                # by hand aren't lost when start.gg doesn't know them
                dbSocials = SocialsHelper.Get(PlayerDB.database[tag])
                incomingSocials = SocialsHelper.Get(player)

                if SettingsManager.Get("general.disable_overwrite", False):
                    PlayerDB.database[tag] = player | PlayerDB.database[tag]
                    socials = SocialsHelper.Merge(incomingSocials, dbSocials)
                else:
                    PlayerDB.database[tag].update(player)
                    socials = SocialsHelper.Merge(dbSocials, incomingSocials)
                PlayerDB.database[tag]["mains"] = dbMains
                if socials or "socials" in PlayerDB.database[tag]:
                    PlayerDB.database[tag]["socials"] = socials
                    PlayerDB.database[tag]["twitter"] = socials.get("twitter", "")
        else:
            if PlayerDB.database.get(tag) is not None and player.get("mains") is not None:
                try:
                    mains = PlayerDB.database[tag].get("mains", {})
                    mains.update(player.get("mains", {}))
                    player["mains"] = mains
                except:
                    logger.error(traceback.format_exc())
            PlayerDB.database[tag] = player

    @staticmethod
    def UpdatePlayer(oldTag, player):
        """Saves an edited player, which may have been renamed.

        oldTag is the tag the player was saved under, or None for a new
        player. Fields the editor doesn't know about (id, avatar, seed...)
        are kept. Returns the player's new tag, or None if the new tag is
        empty or already used by another player.
        """
        newTag = PlayerDB.GetTag(player)
        if not newTag:
            return None
        with PlayerDB.lock:
            if newTag != oldTag and newTag in PlayerDB.database:
                return None

            entry = deep_clone(PlayerDB.database.get(oldTag) or {}) if oldTag else {}
            entry.update(player)
            entry["prefix"] = (entry.get("prefix") or "").strip()
            entry["gamerTag"] = (entry.get("gamerTag") or "").strip()
            SocialsHelper.Normalize(entry)

            if oldTag is not None and oldTag != newTag:
                PlayerDB.database.pop(oldTag, None)
            PlayerDB.database[newTag] = entry

        PlayerDB.SaveDB()
        PlayerDB.SetupModel()
        return newTag

    @staticmethod
    def DeletePlayer(tag):
        with PlayerDB.lock:
            PlayerDB.database.pop(tag, None)

        PlayerDB.SaveDB()
        PlayerDB.SetupModel()

    @staticmethod
    def DeletePlayers(tags):
        with PlayerDB.lock:
            for tag in tags:
                PlayerDB.database.pop(tag, None)

        PlayerDB.SaveDB()
        PlayerDB.SetupModel()

    # =====================================================
    # LOOKUPS
    # =====================================================
    @staticmethod
    def GetTag(player):
        """The key a player is saved under: prefix + gamerTag, or just gamerTag."""
        return MakeTag(player.get("prefix"), player.get("gamerTag"))

    @staticmethod
    def GetPlayer(tag):
        """Returns a copy of the player saved under tag (prefix + gamerTag), or None."""
        with PlayerDB.lock:
            player = PlayerDB.database.get(tag)
            return deep_clone(player) if player is not None else None

    @staticmethod
    def HasPlayer(tag):
        with PlayerDB.lock:
            return tag in PlayerDB.database

    @staticmethod
    def Snapshot():
        """A copy of every player, {tag: player}, safe to go through while
        other threads add players"""
        with PlayerDB.lock:
            return deep_clone({tag: p for tag, p in PlayerDB.database.items() if p is not None})

    @staticmethod
    def GetPlayerFromTag(tag):
        with PlayerDB.lock:
            players = list(PlayerDB.database.values())
        for player_db in players:
            if player_db and tag.lower() == (player_db.get("gamerTag") or "").lower():
                return player_db
        return None

    # =====================================================
    # MODEL
    # =====================================================
    @staticmethod
    @gui_thread_sync
    def SetupModel():
        with PlayerDB.modelLock:
            PlayerDB.model = QStandardItemModel()

            cancelIcon = QIcon(
                QPixmap.fromImage(
                    QImage("./assets/icons/missing.svg").scaledToWidth(
                        32, Qt.TransformationMode.SmoothTransformation
                    )
                )
            )

            stockIcons = GameAssetManager.instance.stockIcons
            if PlayerDB.iconCacheSource is not stockIcons:
                PlayerDB.iconCache = {}
                PlayerDB.iconCacheSource = stockIcons

            def GetCharIcon(char, skin):
                # Only the icons players actually use get decoded and scaled
                key = (char, skin)
                icon = PlayerDB.iconCache.get(key)
                if icon is None:
                    # Misses aren't cached: stockIcons is filled in after
                    # being assigned, so a missing entry may appear later
                    icons = stockIcons.get(char, {})
                    # A skin without an icon shows the character's default one
                    path = icons.get(skin) or icons.get(0)
                    if path:
                        icon = QIcon(
                            QPixmap.fromImage(
                                QImage(path).scaledToWidth(
                                    32, Qt.TransformationMode.SmoothTransformation
                                )
                            )
                        )
                        PlayerDB.iconCache[key] = icon
                    elif char in stockIcons:
                        # No pack has an icon for the character: its initials
                        name = (GameAssetManager.instance.characters.get(char) or {}).get(
                            "display_name"
                        ) or char
                        icon = QIcon(PlaceholderPixmap(name, 32))
                        PlayerDB.iconCache[key] = icon
                return icon

            for tag, player, character in PlayerDB._ModelRows():
                try:
                    item = QStandardItem(tag)
                    item.setIcon(cancelIcon)

                    if character is not None:
                        icon = GetCharIcon(character[0], int(character[1]))
                        if icon is not None:
                            item.setIcon(icon)

                    item.setData(player, Qt.ItemDataRole.UserRole)

                    PlayerDB.model.appendRow(item)
                except:
                    logger.error(f"Error loading player from local DB: {player.get('gamerTag')}")
                    logger.error(traceback.format_exc())

            PlayerDB.signals.db_updated.emit()

    @staticmethod
    def _ModelRows():
        """What the model shows of each player: (the tag they're saved
        under, a copy of the player, their first main [character, skin,
        variant] in the game loaded or None). Taken with PlayerDB.lock held,
        so the model is built from a copy other threads can't change while
        it's gone through."""
        rows = []
        selectedGame = (GameAssetManager.instance.selectedGame or {}).get("codename")
        characters = GameAssetManager.instance.characters or {}
        with PlayerDB.lock:
            for tag, player in list(PlayerDB.database.items()):
                if player is None:
                    continue
                character = None
                try:
                    mains = player.get("mains")
                    if mains and type(mains) == dict and selectedGame in mains:
                        playerMains = mains[selectedGame]

                        if playerMains is not None and len(playerMains) > 0:
                            # Must be a list of size 2 [character, skin]
                            playerMains = [
                                main
                                for main in playerMains
                                if isinstance(main, list) and (len(main) == 2) or (len(main) == 3)
                            ]

                            # If the skin is invalid, default to 0
                            for main in playerMains:
                                while len(main) < 3:
                                    main.append("")
                                skin = 0
                                try:
                                    skin = int(main[1])
                                except:
                                    logger.error(
                                        f"Local DB error: Player {player.get('gamerTag')} has an invalid skin for character {main[0]}"
                                    )
                                    logger.error(traceback.format_exc())
                                main[1] = skin

                            if playerMains and playerMains[0][0] in characters:
                                character = list(playerMains[0])
                    rows.append((tag, deep_clone(player), character))
                except:
                    logger.error(f"Error loading player from local DB: {player.get('gamerTag')}")
                    logger.error(traceback.format_exc())
        return rows

    # =====================================================
    # SAVING
    # =====================================================
    @staticmethod
    def SaveDB():
        try:
            # The copy is taken and written under saveLock: two threads
            # saving at once write in the order they copied, so the one
            # with the older copy can't delete rows the newer one added
            with PlayerDB.saveLock:
                players = PlayerDB.Snapshot().values()
                PlayerDB.WriteDB({PlayerDB.GetTag(p): p for p in players})
        except Exception:
            logger.error(traceback.format_exc())

    @staticmethod
    def WriteDB(players):
        """Makes the database hold exactly players ({tag: player dict}), in a
        single transaction. Only rows that changed are written."""
        with PlayerDB.saveLock, Session(GetEngine()) as session:
            rows = {row.tag: row for row in session.exec(select(Player))}
            for tag, player in players.items():
                if not tag:
                    logger.warning(f"Not saving a player without a tag: {player}")
                    continue
                row = rows.pop(tag, None) or Player()
                for field in PlayerDB.fieldnames:
                    value = player.get(field)
                    if field in JSON_FIELDS and isinstance(value, str):
                        try:
                            value = json.loads(value)
                        except:
                            value = {}
                    elif field not in JSON_FIELDS and value is not None:
                        value = str(value)
                    if getattr(row, field) != value:
                        setattr(row, field, value)
                if row.gamerTag is None:
                    row.gamerTag = ""
                session.add(row)
            # Players no longer in the DB, renamed players' old tags included
            for row in rows.values():
                session.delete(row)
            session.commit()


GameAssetManager.instance.signals.onLoad.connect(PlayerDB.SetupModel)
