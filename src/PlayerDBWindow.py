import traceback

from loguru import logger
from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .CharacterPicker import CharacterCombo, DisplayName, MainsOf, SkinCombo, _IconCache
from .GameAssetManager import GameAssetManager, LocaleKeys, Localized
from .Helpers import SocialsHelper
from .Helpers.CharacterIconHelper import PlaceholderPixmap
from .Helpers.CountryHelper import CountryHelper
from .Helpers.CustomPlayerCompleter import PlayerTagDelegate, TagHtml
from .Helpers.DictHelper import deep_clone
from .Helpers.LocaleHelper import LocaleHelper
from .Helpers.PronounHelper import PronounHelper
from .PlayerDB import PlayerDB
from .PlayerMediaTabs import (
    ASIDE_WIDTH,
    FIELD_WIDTH,
    FlagsTab,
    PlayerMediaTab,
    SponsorLogosTab,
    TeamLogosTab,
)
from .SeedManager import SeedManager
from .Settings.Controls import (
    Aside,
    Description,
    NavList,
    SearchField,
    SettingRow,
    SettingsGroup,
    SettingsPage,
    Sidebar,
)
from .SettingsManager import SettingsManager
from .SocialsWidget import SetPlatformIcon
from .Theme import LABEL_ICON_SIZE, TextIcon, Theme, ThemedIcon

TagRole = Qt.ItemDataRole.UserRole + 1
# A player's mains (en_names) in the Players list, and the player in the Seeds list
MainsRole = PlayerRole = Qt.ItemDataRole.UserRole + 2
SIDEBAR_WIDTH = 220
# Whether the player form lists the other socials
SOCIALS_SHOWN_KEY = "player_db.show_socials"


def _FindComboIndex(combo: QComboBox, match):
    """Index of the first item whose UserRole data matches, or 0 (the empty item)."""
    model = combo.model()
    if model is None:
        return 0
    for i in range(model.rowCount()):
        data = model.index(i, 0).data(Qt.ItemDataRole.UserRole)
        if data and match(data):
            return i
    return 0


def _SearchableCombo(model=None):
    combo = QComboBox()
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    combo.completer().setFilterMode(Qt.MatchFlag.MatchContains)
    combo.completer().setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    combo.completer().setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    if model is not None:
        combo.setModel(model)
    return combo


_gameModels = {}


def _GameModels(game):
    """The character model and each character's skin model of an installed
    game that isn't loaded. A skin is pictured by its icon as it is, or
    by other art of it: the loaded game's are cropped from its bigger art."""
    if game not in _gameModels:
        manager = GameAssetManager.instance
        gameObj = manager.games.get(game, {})
        characters = gameObj.get("character_to_codename", {})
        icons = manager.BuildStockIcons(gameObj, game, characters)
        skins = manager.FindSkins(gameObj, game, characters)[0]
        keys = LocaleKeys(LocaleHelper.programLocale)

        characterModel = QStandardItemModel()
        characterModel.appendRow(QStandardItem(""))
        skinModels = {}
        for name in sorted(characters, key=str.lower):
            display = Localized(characters[name].get("locale") or {}, keys, name)
            item = QStandardItem(name if display == name else f"{display} / {name}")
            item.setIcon(
                QIcon(icons[name][0]) if icons[name] else QIcon(PlaceholderPixmap(display, 32))
            )
            item.setData({"en_name": name, "display_name": display}, Qt.ItemDataRole.UserRole)
            characterModel.appendRow(item)

            skinModels[name] = QStandardItemModel()
            skinNames = characters[name].get("skin_name") or {}
            for skin in sorted(skins[name]):
                info = skinNames.get(str(skin)) or {}
                text = Localized(info.get("locale") or {}, keys, info.get("name") or str(skin))
                skinModels[name].appendRow(
                    QStandardItem(QIcon(icons[name].get(skin) or skins[name][skin]), text)
                )
        _gameModels[game] = (characterModel, skinModels)
    return _gameModels[game]


class MainsDelegate(QStyledItemDelegate):
    """A player's mains as their characters' icons. Their names stay the
    item's text, for searching and sorting, and are shown when an icon isn't
    loaded."""

    def Icons(self, index):
        icons = [_IconCache.Get(name, None) for name in index.data(MainsRole) or []]
        return icons if all(icons) else []

    def sizeHint(self, option, index):
        count, size = len(self.Icons(index)), option.decorationSize.width()
        return QSize(count * (size + 2) + 8, size) if count else super().sizeHint(option, index)

    def paint(self, painter, option, index):
        icons = self.Icons(index)
        if not icons:
            return super().paint(painter, option, index)
        option = QStyleOptionViewItem(option)
        self.initStyleOption(option, index)
        option.text = ""
        style = option.widget.style() if option.widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, option.widget)
        size = option.decorationSize.width()
        rect = QRect(option.rect.left() + 4, option.rect.center().y() - size // 2, size, size)
        for icon in icons:
            icon.paint(painter, rect)
            rect.translate(size + 2, 0)


class MainRow(QWidget):
    """One of a player's mains: character, skin, and the variant is kept as
    is. Both dropdowns open the character grid."""

    removed = Signal(object)
    changed = Signal()

    def __init__(self, game, main=None, parent=None, mainsProvider=None):
        super().__init__(parent)
        self.setLayout(QHBoxLayout())
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.layout().setSpacing(6)

        manager = GameAssetManager.instance
        self.character = CharacterCombo()
        self.character.mainsProvider = mainsProvider
        if game == manager.selectedGame.get("codename"):
            characterModel, self.skinModels = manager.characterModel, manager.skinModels
        else:
            self.character.game = game
            characterModel, self.skinModels = _GameModels(game)
        self.character.setModel(characterModel)
        self.skin = SkinCombo(self.character)
        self.skin.setIconSize(QSize(24, 24))
        # As tall as the character's, also while it has no skins (and no icons)
        self.skin.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.character.setIconSize(QSize(24, 24))
        self.character.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.layout().addWidget(self.character, 3)
        self.layout().addWidget(self.skin, 2)

        removeBt = QPushButton()
        removeBt.setIcon(ThemedIcon("./assets/icons/cancel.svg"))
        removeBt.setToolTip(QApplication.translate("app", "Remove Character"))
        # As tall as the dropdowns, and narrow: the skin's gets the room
        removeBt.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        removeBt.setFixedWidth(26)
        removeBt.clicked.connect(lambda: self.removed.emit(self))
        self.layout().addWidget(removeBt)

        self.variant = ""

        self.character.currentIndexChanged.connect(self.LoadSkins)
        self.character.currentIndexChanged.connect(lambda _: self.changed.emit())
        self.skin.currentIndexChanged.connect(lambda _: self.changed.emit())

        if main:
            index = _FindComboIndex(self.character, lambda d: d.get("en_name") == main[0])
            self.character.setCurrentIndex(index)
            self.LoadSkins()
            try:
                skin = int(main[1]) if len(main) > 1 else 0
            except (TypeError, ValueError):
                skin = 0
            if 0 <= skin < self.skin.count():
                self.skin.setCurrentIndex(skin)
            if len(main) > 2 and main[2]:
                self.variant = main[2]
        else:
            self.LoadSkins()

    def LoadSkins(self, _=None):
        data = self.character.currentData()
        model = self.skinModels.get(data.get("en_name")) if data else None
        self.skin.setModel(model if model is not None else QStandardItemModel())
        self.skin.setCurrentIndex(0)

    def GetMain(self):
        data = self.character.currentData()
        if not data or not data.get("en_name"):
            return None
        return [data.get("en_name"), max(0, self.skin.currentIndex()), self.variant]


class PlayersTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.editingTag = None
        self.dirty = False
        self.loadingForm = False
        self.needsRefresh = True
        self.mainRows = {}
        # The form as it was loaded, to tell which fields changed
        self.loaded = {}
        # row -> the keys of the player it edits
        self.rows = {}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Player list
        page = SettingsPage(
            QApplication.translate("app", "Players"),
            QApplication.translate(
                "app", "Tags, names, socials and characters that fill in on the scoreboard."
            ),
        )
        layout.addWidget(page, 1)

        self.search = SearchField(QApplication.translate("app", "Search players..."))
        self.countLabel = Description("")
        self.countLabel.setWordWrap(False)
        filterRow = page.AddLayout(QHBoxLayout())
        filterRow.addWidget(self.search, 1)
        filterRow.addWidget(self.countLabel)

        self.model = QStandardItemModel()
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.proxy.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.proxy.setFilterKeyColumn(-1)
        self.search.textChanged.connect(self.proxy.setFilterFixedString)
        self.search.textChanged.connect(lambda _: self.UpdateCount())

        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setIconSize(QSize(24, 24))
        self.table.setWordWrap(False)
        self.table.setItemDelegateForColumn(0, PlayerTagDelegate(self.table))
        self.table.setItemDelegateForColumn(4, MainsDelegate(self.table))
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.selectionModel().selectionChanged.connect(self.SelectionChanged)
        page.AddWidget(self.table, 1)

        self.importBt = QPushButton(QApplication.translate("app", "Import JSON"))
        self.importBt.setToolTip(
            QApplication.translate("app", "Add the players of a local_players.json file")
        )
        self.importBt.clicked.connect(self.ImportJSON)
        page.AddAction(self.importBt)

        self.exportBt = QPushButton(QApplication.translate("app", "Export JSON"))
        self.exportBt.setToolTip(
            QApplication.translate("app", "Save the players to a local_players.json file")
        )
        self.exportBt.setIcon(TextIcon("./assets/icons/export.svg"))
        self.exportBt.clicked.connect(self.ExportJSON)
        page.AddAction(self.exportBt)

        self.newBt = QPushButton(QApplication.translate("app", "New Player"))
        self.newBt.setIcon(TextIcon("./assets/icons/add_user.svg"))
        self.newBt.clicked.connect(self.NewPlayer)
        page.AddAction(self.newBt, primary=True)

        # Player form
        aside, form, buttons = Aside(ASIDE_WIDTH)
        layout.addWidget(aside)

        self.formTitle = QLabel()
        font = self.formTitle.font()
        font.setPointSize(font.pointSize() + 3)
        font.setBold(True)
        self.formTitle.setFont(font)
        self.formTitle.setTextFormat(Qt.TextFormat.RichText)
        form.addWidget(self.formTitle)
        # What changed, or why it couldn't be saved
        self.formStatus = QLabel()
        self.formStatus.setWordWrap(True)
        form.addWidget(self.formStatus)

        def Field(group, title, control, *keys):
            control.setFixedWidth(FIELD_WIDTH)
            self.rows[group.AddRow(SettingRow(title, control, reset=False))] = keys
            return control

        group = SettingsGroup()
        form.addWidget(group)
        self.prefix = Field(group, QApplication.translate("app", "Sponsor"), QLineEdit(), "prefix")
        self.gamerTag = Field(group, QApplication.translate("app", "Tag"), QLineEdit(), "gamerTag")
        self.realName = Field(
            group, QApplication.translate("app", "Real Name"), QLineEdit(), "name"
        )
        self.pronoun = Field(
            group, QApplication.translate("app", "Pronouns"), QLineEdit(), "pronoun"
        )
        PronounHelper.SetupField(self.pronoun)
        self.country = Field(
            group, QApplication.translate("app", "Country"), _SearchableCombo(), "country_code"
        )
        self.country.setIconSize(QSize(24, 16))
        self.country.currentIndexChanged.connect(self.LoadStates)
        self.state = Field(
            group, QApplication.translate("app", "State"), _SearchableCombo(), "state_code"
        )
        self.state.setIconSize(QSize(24, 16))

        self.customText = Field(
            group, QApplication.translate("app", "Custom Text"), QPlainTextEdit(), "custom_textbox"
        )
        self.customText.setMaximumHeight(70)

        # The socials, a row each, under a header that folds them away
        self.socialsGroup = SettingsGroup()
        form.addWidget(self.socialsGroup)
        self.socialsToggle = QToolButton()
        self.socialsToggle.setObjectName("sectionToggle")
        self.socialsToggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.socialsToggle.setCheckable(True)
        bold = self.font()
        bold.setBold(True)
        self.socialsToggle.setFont(bold)
        self.socialsToggle.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.socialsGroup.layout.addWidget(self.socialsToggle)
        self.socialEdits = {}
        for platform in SocialsHelper.PLATFORM_KEYS:
            name = SocialsHelper.Label(platform)
            # Twitter is also a field of its own in the database
            key = "twitter" if platform == "twitter" else "social." + platform
            edit = self.socialEdits[platform] = Field(self.socialsGroup, name, QLineEdit(), key)
            icon = QLabel()
            row = edit.parentWidget()
            # As odd or even as the name is tall: both are centred on the row's
            # middle, like the field, instead of half a pixel off it
            size = LABEL_ICON_SIZE + (row.label.sizeHint().height() - LABEL_ICON_SIZE) % 2
            if SetPlatformIcon(icon, platform, size):
                icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
                row.titleLine.insertWidget(0, icon, 0, Qt.AlignmentFlag.AlignVCenter)
                row.titleLine.setAlignment(row.label, Qt.AlignmentFlag.AlignVCenter)
        self.twitter = self.socialEdits["twitter"]
        # The player's socials on platforms without a row, kept as they are
        self.otherSocials = {}
        self.socialsToggle.toggled.connect(self.ShowSocials)
        self.socialsToggle.clicked.connect(lambda on: SettingsManager.Set(SOCIALS_SHOWN_KEY, on))
        self.socialsToggle.setChecked(SettingsManager.Get(SOCIALS_SHOWN_KEY, True))
        self.ShowSocials(self.socialsToggle.isChecked())

        # The characters of each installed game, built by LoadMains
        self.mainsWidget = QWidget()
        form.addWidget(self.mainsWidget)
        form.addStretch()

        self.deleteBt = QPushButton(QApplication.translate("app", "Delete"))
        self.deleteBt.setIcon(TextIcon("./assets/icons/cancel.svg"))
        self.deleteBt.setEnabled(False)
        self.deleteBt.clicked.connect(self.DeleteSelected)
        buttons.addWidget(self.deleteBt)
        buttons.addStretch()
        self.revertBt = QPushButton(QApplication.translate("app", "Revert"))
        self.revertBt.setIcon(TextIcon("./assets/icons/undo.svg"))
        self.revertBt.clicked.connect(self.Revert)
        buttons.addWidget(self.revertBt)
        self.saveBt = QPushButton(QApplication.translate("app", "Save"))
        self.saveBt.setIcon(TextIcon("./assets/icons/save.svg"))
        self.saveBt.setObjectName("primaryButton")
        self.saveBt.setDefault(True)
        self.saveBt.clicked.connect(self.Save)
        buttons.addWidget(self.saveBt)

        edits = [self.prefix, self.gamerTag, self.realName, self.pronoun]
        for edit in edits + list(self.socialEdits.values()):
            edit.textEdited.connect(lambda _: self.SetDirty())
        for combo in [self.country, self.state]:
            combo.currentIndexChanged.connect(lambda _: self.SetDirty())
        self.customText.textChanged.connect(self.SetDirty)

        PlayerDB.signals.db_updated.connect(self.DBUpdated)
        GameAssetManager.instance.signals.onLoad.connect(self.GameChanged)
        GameAssetManager.instance.signals.onLoadAssets.connect(self.GameChanged)
        CountryHelper.signals.countriesUpdated.connect(self.SetupCombos)

        self.SetupCombos()
        self.LoadForm(None)

    # =====================================================
    # PLAYER LIST
    # =====================================================
    # List
    def DBUpdated(self):
        if self.isVisible():
            self.RefreshList()
        else:
            self.needsRefresh = True

    def showEvent(self, event):
        super().showEvent(event)
        if self.needsRefresh:
            self.RefreshList()

    def RefreshList(self):
        self.needsRefresh = False
        selected = self.SelectedTags()
        scroll = self.table.verticalScrollBar().value()

        self.model.clear()
        self.model.setHorizontalHeaderLabels(
            [
                QApplication.translate("app", "Player"),
                QApplication.translate("app", "Real Name"),
                QApplication.translate("app", "Pronouns"),
                QApplication.translate("app", "Country"),
                QApplication.translate("app", "Characters"),
                QApplication.translate("app", "Socials"),
            ]
        )

        # The DB model is only rebuilt on the GUI thread, so it can be read
        # without its lock (which is held while db_updated is emitted)
        dbModel = PlayerDB.model
        if dbModel is not None:
            for row in range(dbModel.rowCount()):
                dbItem = dbModel.item(row)
                player = dbItem.data(Qt.ItemDataRole.UserRole) or {}
                # The text is the key the player is saved under
                tag = dbItem.text()

                tagItem = QStandardItem(tag)
                tagItem.setData(player, Qt.ItemDataRole.UserRole)
                country = player.get("country_code") or ""
                if player.get("state_code"):
                    country += " / " + str(player.get("state_code"))
                socials = SocialsHelper.Get(player)
                socialsItem = QStandardItem(", ".join(socials.values()))
                socialsItem.setToolTip(
                    "\n".join(f"{SocialsHelper.Label(p)}: {h}" for p, h in socials.items())
                )
                mains = MainsOf(player)
                mainsItem = QStandardItem(", ".join(map(DisplayName, mains)))
                mainsItem.setData(mains, MainsRole)
                mainsItem.setToolTip(mainsItem.text())
                items = [
                    tagItem,
                    QStandardItem(player.get("name") or ""),
                    QStandardItem(player.get("pronoun") or ""),
                    QStandardItem(country),
                    mainsItem,
                    socialsItem,
                ]
                for item in items:
                    item.setData(tag, TagRole)
                self.model.appendRow(items)

        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(0, max(160, min(self.table.columnWidth(0), 260)))
        # The pronouns and handles are in the form: here they're only searched
        self.table.setColumnHidden(2, True)
        self.table.setColumnHidden(5, True)
        self.UpdateCount()

        if (
            self.editingTag is not None
            and self.editingTag not in PlayerDB.database
            and not self.dirty
        ):
            # Deleted from somewhere else
            self.LoadForm(None)

        self.SelectTags(selected)
        self.table.verticalScrollBar().setValue(scroll)

    def UpdateCount(self):
        total = self.model.rowCount()
        shown = self.proxy.rowCount()
        if shown == total:
            self.countLabel.setText(QApplication.translate("app", "{0} players").format(total))
        else:
            self.countLabel.setText(
                QApplication.translate("app", "{0} of {1} players").format(shown, total)
            )

    def SelectedTags(self):
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        return [r.data(TagRole) for r in rows]

    def SelectTags(self, tags):
        selection = QItemSelection()
        tags = set(tags)
        for row in range(self.proxy.rowCount()):
            index = self.proxy.index(row, 0)
            if index.data(TagRole) in tags:
                selection.select(index, self.proxy.index(row, self.proxy.columnCount() - 1))
        self.table.selectionModel().blockSignals(True)
        self.table.selectionModel().select(
            selection, QItemSelectionModel.SelectionFlag.ClearAndSelect
        )
        self.table.selectionModel().blockSignals(False)

    def SelectionChanged(self, *_):
        tags = self.SelectedTags()
        self.deleteBt.setEnabled(len(tags) > 0)
        if len(tags) != 1 or tags[0] == self.editingTag:
            return
        if not self.ConfirmDiscard():
            self.SelectTags([self.editingTag] if self.editingTag else [])
            return
        self.LoadForm(tags[0])

    # =====================================================
    # ADDING AND DELETING
    # =====================================================
    def NewPlayer(self):
        if not self.ConfirmDiscard():
            return
        self.table.clearSelection()
        self.LoadForm(None)
        self.gamerTag.setFocus()

    def DeleteSelected(self):
        tags = self.SelectedTags()
        if not tags:
            return
        if len(tags) == 1:
            text = QApplication.translate("app", "Delete {0} from the player database?").format(
                tags[0]
            )
        else:
            text = QApplication.translate(
                "app", "Delete {0} players from the player database?"
            ).format(len(tags))
        answer = QMessageBox.question(self, QApplication.translate("app", "Delete Players"), text)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.editingTag in tags:
            self.dirty = False
            self.LoadForm(None)
        PlayerDB.DeletePlayers(tags)

    # =====================================================
    # IMPORT AND EXPORT
    # =====================================================
    def ImportJSON(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            QApplication.translate("app", "Import JSON"),
            "./user_data",
            "JSON (*.json *.json.bak);;" + QApplication.translate("app", "All Files") + " (*)",
        )
        if not path:
            return
        try:
            count = PlayerDB.ImportJSON(path)
            QMessageBox.information(
                self,
                QApplication.translate("app", "Import JSON"),
                QApplication.translate("app", "Imported {0} players.").format(count),
            )
        except Exception as e:
            logger.error(traceback.format_exc())
            QMessageBox.warning(self, QApplication.translate("app", "Import JSON"), str(e))

    def ExportJSON(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            QApplication.translate("app", "Export JSON"),
            "./user_data/local_players_export.json",
            "JSON (*.json)",
        )
        if not path:
            return
        try:
            PlayerDB.ExportJSON(path)
        except Exception as e:
            logger.error(traceback.format_exc())
            QMessageBox.warning(self, QApplication.translate("app", "Export JSON"), str(e))

    # =====================================================
    # FORM
    # =====================================================
    # Form
    def SetupCombos(self):
        self.loadingForm = True
        try:
            if CountryHelper.countryModel is not None:
                self.country.setModel(CountryHelper.countryModel)
        finally:
            self.loadingForm = False

    def LoadStates(self, _=None):
        stateModel = QStandardItemModel()
        noState = QStandardItem()
        noState.setData({}, Qt.ItemDataRole.UserRole)
        stateModel.appendRow(noState)

        countryData = self.country.currentData(Qt.ItemDataRole.UserRole) or {}
        states = (
            CountryHelper.GetStates(countryData.get("code")) if countryData.get("code") else None
        )
        for code, state in (states or {}).items():
            item = QStandardItem(f"{state.get('name')} ({code})")
            if state.get("asset"):
                item.setIcon(QIcon(state.get("asset")))
            item.setData(state, Qt.ItemDataRole.UserRole)
            stateModel.appendRow(item)

        self.state.setModel(stateModel)
        self.state.setCurrentIndex(0)

    def GameChanged(self):
        _gameModels.clear()
        # Character models were replaced; reload the mains being edited
        if not self.dirty:
            self.LoadForm(self.editingTag)
        self.DBUpdated()

    def LoadMains(self, player):
        """A section for each installed game, the loaded one first, with
        the player's characters in it"""
        manager = GameAssetManager.instance
        loaded = manager.selectedGame.get("codename")
        mains = player.get("mains")
        mains = mains if isinstance(mains, dict) else {}

        old = self.mainsWidget
        self.mainsWidget = QWidget()
        self.mainsWidget.setLayout(QVBoxLayout())
        self.mainsWidget.layout().setContentsMargins(0, 0, 0, 0)
        old.parentWidget().layout().replaceWidget(old, self.mainsWidget)
        old.deleteLater()

        self.mainRows = {}
        # A game's alternate versions have its characters: only the loaded one
        games = [
            g
            for g, info in manager.games.items()
            if info.get("character_to_codename") and (g == loaded or "base_game_dir" not in info)
        ]
        for game in sorted(games, key=lambda g: (g != loaded, str(manager.games[g].get("name")))):
            self.mainRows[game] = []
            group = SettingsGroup(
                QApplication.translate("app", "Characters ({0})").format(
                    manager.games[game].get("name") or game
                )
            )
            addBt = QPushButton(QApplication.translate("app", "Add Character"))
            addBt.setIcon(TextIcon("./assets/icons/add_user.svg"))
            self.mainsWidget.layout().addWidget(group)
            group.titleLabel.setWordWrap(True)
            group.header.setStretch(0, 1)
            box = QVBoxLayout()
            box.setContentsMargins(12, 6, 12, 10)
            box.setSpacing(10)
            group.layout.addLayout(box)
            rows = QVBoxLayout()
            rows.setSpacing(6)
            box.addLayout(rows)
            box.addWidget(addBt, 0, Qt.AlignmentFlag.AlignLeft)
            addBt.clicked.connect(
                lambda _=False, game=game, rows=rows: [self.AddMainRow(game, rows), self.SetDirty()]
            )
            for main in mains.get(game) or []:
                if isinstance(main, list) and len(main) > 0:
                    self.AddMainRow(game, rows, main)
        if not games:
            self.mainsWidget.layout().addWidget(
                Description(
                    QApplication.translate("app", "Install a game to edit the player's characters")
                )
            )

    def AddMainRow(self, game, layout, main=None):
        row = MainRow(
            game,
            main,
            mainsProvider=lambda: MainsOf(
                PlayerDB.GetPlayer(self.editingTag) if self.editingTag else None, game
            ),
        )
        row.removed.connect(lambda row: self.RemoveMainRow(game, row))
        row.changed.connect(self.SetDirty)
        self.mainRows[game].append(row)
        layout.addWidget(row)

    def RemoveMainRow(self, game, row):
        if row in self.mainRows[game]:
            self.mainRows[game].remove(row)
            row.deleteLater()
            self.SetDirty()

    def LoadForm(self, tag):
        self.loadingForm = True
        try:
            player = PlayerDB.GetPlayer(tag) if tag else None
            if player is None:
                tag = None
                player = {}
            self.editingTag = tag

            self.prefix.setText(player.get("prefix") or "")
            self.gamerTag.setText(player.get("gamerTag") or "")
            self.realName.setText(player.get("name") or "")
            self.pronoun.setText(player.get("pronoun") or "")
            socials = SocialsHelper.Get(player)
            for platform, edit in self.socialEdits.items():
                edit.setText(socials.get(platform, ""))
            self.otherSocials = {
                p: h for p, h in socials.items() if p not in SocialsHelper.PLATFORM_KEYS
            }
            self.customText.setPlainText(
                "\n".join((player.get("custom_textbox") or "").split("\\n"))
            )

            countryCode = player.get("country_code")
            self.country.setCurrentIndex(
                _FindComboIndex(
                    self.country, lambda d: countryCode and d.get("code") == countryCode
                )
            )
            self.LoadStates()
            stateCode = player.get("state_code")
            self.state.setCurrentIndex(
                _FindComboIndex(
                    self.state,
                    lambda d: stateCode and stateCode in (d.get("code"), d.get("original_code")),
                )
            )

            self.LoadMains(player)
        except Exception:
            logger.error(traceback.format_exc())
        finally:
            self.loadingForm = False
            self.dirty = False
            self.loaded = self.GetFormData()
            self.UpdateButtons()

    def GetFormData(self):
        countryData = self.country.currentData(Qt.ItemDataRole.UserRole) or {}
        stateData = self.state.currentData(Qt.ItemDataRole.UserRole) or {}

        data = {
            "prefix": self.prefix.text().strip(),
            "gamerTag": self.gamerTag.text().strip(),
            "name": self.realName.text().strip(),
            "pronoun": self.pronoun.text().strip(),
            "twitter": self.twitter.text().strip(),
            "socials": SocialsHelper.Clean(
                {
                    **self.otherSocials,
                    **{p: edit.text() for p, edit in self.socialEdits.items()},
                }
            ),
            "custom_textbox": "\\n".join(self.customText.toPlainText().splitlines()),
            "country_code": countryData.get("code") or "",
            "state_code": stateData.get("code") or "",
        }

        # Mains of games that aren't installed are kept
        old = PlayerDB.GetPlayer(self.editingTag) if self.editingTag else None
        mains = (old or {}).get("mains")
        mains = deep_clone(mains) if isinstance(mains, dict) else {}
        for game, rows in self.mainRows.items():
            entries = [m for m in (row.GetMain() for row in rows) if m]
            if entries or game in mains:
                mains[game] = entries
        if mains:
            data["mains"] = mains

        return data

    # =====================================================
    # SAVING
    # =====================================================
    def SetDirty(self):
        if self.loadingForm:
            return
        self.dirty = True
        self.UpdateButtons()

    def UpdateButtons(self):
        self.saveBt.setEnabled(self.dirty or self.editingTag is None)
        self.revertBt.setEnabled(self.dirty)
        player = PlayerDB.database.get(self.editingTag) or {}
        self.formTitle.setText(
            TagHtml(player.get("prefix"), player.get("gamerTag") or self.editingTag)
            if self.editingTag
            else QApplication.translate("app", "New Player")
        )
        data, loaded = (
            # A field for each social, as in the form (Twitter has its own)
            {
                **{k: v for k, v in d.items() if k != "socials"},
                **{"social." + p: h for p, h in d.get("socials", {}).items() if p != "twitter"},
            }
            for d in (self.GetFormData() if self.dirty else self.loaded, self.loaded)
        )
        changed = {k for k in data.keys() | loaded.keys() if data.get(k) != loaded.get(k)}
        filled = sum(bool(edit.text().strip()) for edit in self.socialEdits.values())
        self.socialsToggle.setText(QApplication.translate("app", "Socials ({0})").format(filled))
        for row, keys in self.rows.items():
            row.SetChanged(not changed.isdisjoint(keys))
        if len(changed) == 1:
            self.ShowStatus(QApplication.translate("app", "1 field changed"), "accentText")
        elif changed:
            self.ShowStatus(
                QApplication.translate("app", "{0} fields changed").format(len(changed)),
                "accentText",
            )
        else:
            self.ShowStatus("", "muted")

    def ShowSocials(self, shown):
        # The app's own chevron, level with the header's capitals: Qt's arrow
        # is at the middle of the line whatever the font
        chevron = "chevron_down" if shown else "chevron_right"
        self.socialsToggle.setIcon(TextIcon(f"./assets/icons/{chevron}.svg"))
        for line, row in self.socialsGroup.entries:
            row.setVisible(shown)
            if line:
                line.setVisible(shown)

    def ShowStatus(self, text, color):
        self.formStatus.setText(text)
        self.formStatus.setStyleSheet(f"color: {Theme.Colors()[color].name()}")
        self.formStatus.setVisible(bool(text))

    def ConfirmDiscard(self):
        if not self.dirty:
            return True
        answer = QMessageBox.question(
            self,
            QApplication.translate("app", "Unsaved Changes"),
            QApplication.translate("app", "Discard the changes made to this player?"),
        )
        return answer == QMessageBox.StandardButton.Yes

    def Revert(self):
        self.dirty = False
        self.LoadForm(self.editingTag)

    def Save(self):
        data = self.GetFormData()
        if not data["gamerTag"]:
            self.ShowStatus(QApplication.translate("app", "The player needs a tag."), "danger")
            return

        oldTag = self.editingTag
        newTag = PlayerDB.UpdatePlayer(oldTag, data)
        if newTag is None:
            self.ShowStatus(
                QApplication.translate("app", "There is already a player called {0}.").format(
                    PlayerDB.GetTag(data)
                ),
                "danger",
            )
            return

        if oldTag is not None:
            SeedManager.RenamePlayer(oldTag, newTag)
        PronounHelper.Add(data["pronoun"])

        self.dirty = False
        self.LoadForm(newTag)
        self.SelectTags([newTag])
        selected = self.table.selectionModel().selectedRows()
        if selected:
            self.table.scrollTo(selected[0])


class SeedsTab(SettingsPage):
    # Of the list, and of each of its seed columns
    TABLE_WIDTH = 620
    SEED_COLUMN_WIDTH = 140
    COLUMN_PLAYER = 0
    COLUMN_IMPORTED = 1
    COLUMN_SEED = 2

    def __init__(self, parent=None):
        super().__init__(
            QApplication.translate("app", "Seeds"),
            QApplication.translate(
                "app",
                "Seeds come with the entrants when an event is loaded. Seeds set here replace them on the scoreboards, and are kept until a different event is loaded. With no event loaded, players can be seeded by hand.",
            ),
            parent,
        )

        self.needsRefresh = True
        self.refreshing = False
        self.refreshTimer = QTimer(self)
        self.refreshTimer.setSingleShot(True)
        self.refreshTimer.setInterval(0)
        self.refreshTimer.timeout.connect(self.RefreshList)

        # The list with its filters on the left: three short columns, not
        # across the whole window. Seeding by hand on the right
        columns = self.AddLayout(QHBoxLayout(), 1)
        columns.setSpacing(16)
        listBox = QWidget()
        listBox.setMaximumWidth(self.TABLE_WIDTH)
        left = QVBoxLayout(listBox)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(12)
        columns.addWidget(listBox, 1)
        right = QVBoxLayout()
        right.setSpacing(12)
        columns.addLayout(right, 1)

        filterRow = QHBoxLayout()
        left.addLayout(filterRow)
        self.search = SearchField(QApplication.translate("app", "Search players..."))
        filterRow.addWidget(self.search, 1)
        self.onlySeeded = QCheckBox(QApplication.translate("app", "Only Seeded Players"))
        self.onlySeeded.setChecked(True)
        self.onlySeeded.toggled.connect(lambda _: self.RefreshList())
        filterRow.addWidget(self.onlySeeded)

        # Seed a player that may not be in the list yet
        group = SettingsGroup(QApplication.translate("app", "Seed a Player by Hand"))
        group.setMaximumWidth(self.TABLE_WIDTH)
        right.addWidget(group)
        addBox = QVBoxLayout()
        addBox.setContentsMargins(12, 6, 12, 10)
        addBox.setSpacing(8)
        group.layout.addLayout(addBox)
        addBox.addWidget(
            Description(QApplication.translate("app", "Also someone who isn't in the list yet"))
        )
        self.addTag = QLineEdit()
        self.addTag.setPlaceholderText(QApplication.translate("app", "Player tag"))
        self.tagCompleter = QCompleter()
        self.tagCompleter.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.tagCompleter.setFilterMode(Qt.MatchFlag.MatchContains)
        self.addTag.setCompleter(self.tagCompleter)
        addBox.addWidget(self.addTag)
        addRow = QHBoxLayout()
        addBox.addLayout(addRow)
        self.addSeed = QSpinBox()
        self.addSeed.setRange(1, 100000)
        self.addSeed.setPrefix(QApplication.translate("app", "Seed") + " ")
        addRow.addWidget(self.addSeed, 1)
        self.addBt = QPushButton(QApplication.translate("app", "Set Seed"))
        self.addBt.setIcon(TextIcon("./assets/icons/list.svg"))
        self.addBt.clicked.connect(self.AddSeed)
        self.addTag.returnPressed.connect(self.AddSeed)
        addRow.addWidget(self.addBt)
        self.countLabel = Description("")
        right.addWidget(self.countLabel)
        right.addStretch()

        self.model = QStandardItemModel()
        self.model.itemChanged.connect(self.ItemChanged)
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.proxy.setFilterKeyColumn(self.COLUMN_PLAYER)
        self.proxy.setSortRole(Qt.ItemDataRole.UserRole)
        self.search.textChanged.connect(self.proxy.setFilterFixedString)

        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(self.COLUMN_SEED, Qt.SortOrder.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.DoubleClicked
            | QAbstractItemView.EditTrigger.EditKeyPressed
            | QAbstractItemView.EditTrigger.AnyKeyPressed
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setItemDelegateForColumn(
            self.COLUMN_PLAYER, PlayerTagDelegate(self.table, PlayerRole)
        )
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        left.addWidget(self.table, 1)

        self.resetBt = QPushButton(QApplication.translate("app", "Use Imported Seed"))
        self.resetBt.setIcon(TextIcon("./assets/icons/undo.svg"))
        self.resetBt.setToolTip(
            QApplication.translate("app", "Drop the seeds set by hand for the selected players")
        )
        self.resetBt.clicked.connect(self.ResetSelected)
        self.AddAction(self.resetBt)

        self.clearBt = QPushButton(QApplication.translate("app", "Clear Seeds Set by Hand"))
        self.clearBt.setIcon(TextIcon("./assets/icons/cancel.svg"))
        self.clearBt.clicked.connect(self.ClearAll)
        self.AddAction(self.clearBt)

        PlayerDB.signals.db_updated.connect(self.Changed)
        SeedManager.signals.seed_changed.connect(lambda _: self.Changed())

    # =====================================================
    # SEED LIST
    # =====================================================
    def Changed(self):
        if self.isVisible():
            self.refreshTimer.start()
        else:
            self.needsRefresh = True

    def showEvent(self, event):
        super().showEvent(event)
        if self.needsRefresh:
            self.RefreshList()

    def RefreshList(self):
        self.needsRefresh = False
        self.refreshing = True
        try:
            scroll = self.table.verticalScrollBar().value()
            self.model.clear()
            self.model.setHorizontalHeaderLabels(
                [
                    QApplication.translate("app", "Player"),
                    QApplication.translate("app", "Imported Seed"),
                    QApplication.translate("app", "Seed"),
                ]
            )

            tags = list(PlayerDB.database.keys())
            known = set(tags)
            tags += [t for t in SeedManager.overrides.keys() if t not in known]

            seededCount = 0
            for tag in tags:
                imported = SeedManager.GetImportedSeed(tag)
                override = SeedManager.GetOverride(tag)
                seed = override if override is not None else imported
                if seed:
                    seededCount += 1
                elif self.onlySeeded.isChecked():
                    continue

                playerItem = QStandardItem(tag)
                playerItem.setEditable(False)
                playerItem.setData(tag.lower(), Qt.ItemDataRole.UserRole)
                playerItem.setData(PlayerDB.database.get(tag), PlayerRole)
                if tag not in known:
                    playerItem.setToolTip(
                        QApplication.translate("app", "Not in the Player Database")
                    )
                    playerItem.setForeground(QBrush(QColor("#9e9e9e")))

                importedItem = QStandardItem(str(imported) if imported else "")
                importedItem.setEditable(False)
                importedItem.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                importedItem.setData(imported or 10**9, Qt.ItemDataRole.UserRole)

                seedItem = QStandardItem()
                seedItem.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                seedItem.setData(seed or 0, Qt.ItemDataRole.EditRole)
                # Unseeded players sort last
                seedItem.setData(seed or 10**9, Qt.ItemDataRole.UserRole)
                seedItem.setData(tag, TagRole)
                if override is not None:
                    font = seedItem.font()
                    font.setBold(True)
                    seedItem.setFont(font)
                    seedItem.setForeground(Theme.Colors()["accentText"])
                    seedItem.setToolTip(QApplication.translate("app", "Set by Hand"))

                self.model.appendRow([playerItem, importedItem, seedItem])

            # The player takes the room the seeds leave
            header = self.table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
            header.setSectionResizeMode(self.COLUMN_PLAYER, QHeaderView.ResizeMode.Stretch)
            for column in (self.COLUMN_IMPORTED, self.COLUMN_SEED):
                self.table.setColumnWidth(column, self.SEED_COLUMN_WIDTH)
            self.table.verticalScrollBar().setValue(scroll)

            self.countLabel.setText(
                QApplication.translate("app", "{0} seeded players, {1} set by hand").format(
                    seededCount, len(SeedManager.overrides)
                )
            )

            self.tagCompleter.setModel(
                QStringListModel(sorted(known, key=str.lower), self.tagCompleter)
            )
        finally:
            self.refreshing = False

    def SelectedTags(self):
        return [
            self.proxy.index(r.row(), self.COLUMN_SEED).data(TagRole)
            for r in self.table.selectionModel().selectedRows()
        ]

    # =====================================================
    # EDITING SEEDS
    # =====================================================
    def ItemChanged(self, item: QStandardItem):
        if self.refreshing or item.column() != self.COLUMN_SEED:
            return
        tag = item.data(TagRole)
        try:
            seed = int(item.data(Qt.ItemDataRole.EditRole) or 0)
        except (TypeError, ValueError):
            seed = 0
        current = SeedManager.GetSeed(tag)
        if seed == (current or 0):
            return
        SeedManager.SetSeed(tag, seed)

    def AddSeed(self):
        tag = self.addTag.text().strip()
        if not tag:
            return
        SeedManager.SetSeed(tag, self.addSeed.value())
        self.addTag.clear()
        self.addSeed.setValue(self.addSeed.value() + 1)
        self.addTag.setFocus()

    def ResetSelected(self):
        for tag in self.SelectedTags():
            SeedManager.ResetSeed(tag)

    def ClearAll(self):
        if not SeedManager.overrides:
            return
        answer = QMessageBox.question(
            self,
            QApplication.translate("app", "Clear Seeds"),
            QApplication.translate("app", "Drop all {0} seeds set by hand?").format(
                len(SeedManager.overrides)
            ),
        )
        if answer == QMessageBox.StandardButton.Yes:
            SeedManager.ClearAll()


class PlayerDBWindow(QDialog):
    instance: "PlayerDBWindow" = None

    def __init__(self, parent=None):
        super().__init__(parent)
        PlayerDBWindow.instance = self
        self.setWindowTitle(QApplication.translate("app", "Players & Media"))
        self.setWindowFlags(Qt.WindowType.Window)
        self.resize(1280, 760)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        sidebar, side = Sidebar(SIDEBAR_WIDTH)
        layout.addWidget(sidebar)
        self.nav = NavList()
        side.addWidget(self.nav)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        # The pages' items in the sidebar, in order: see Open
        self.pages = []

        def Page(page, icon, title):
            self.stack.addWidget(page)
            self.pages.append(self.nav.AddItem(title, page, ThemedIcon(icon)))
            return page

        self.nav.AddHeading(QApplication.translate("app", "People"))
        self.playersTab = Page(
            PlayersTab(), "./assets/icons/people.svg", QApplication.translate("app", "Players")
        )
        self.seedsTab = Page(
            SeedsTab(), "./assets/icons/list.svg", QApplication.translate("app", "Seeds")
        )
        self.mediaTab = Page(
            PlayerMediaTab(),
            "./assets/icons/person.svg",
            QApplication.translate("app", "Player Media"),
        )
        self.nav.AddHeading(QApplication.translate("app", "Images"))
        self.sponsorLogosTab = Page(
            SponsorLogosTab(),
            "./assets/icons/eye.svg",
            QApplication.translate("app", "Sponsor Logos"),
        )
        self.teamLogosTab = Page(
            TeamLogosTab(), "./assets/icons/people.svg", QApplication.translate("app", "Team Logos")
        )
        Page(FlagsTab(), "./assets/icons/flag.svg", QApplication.translate("app", "Custom Flags"))
        self.nav.currentItemChanged.connect(
            lambda item, _=None: (
                item and self.stack.setCurrentWidget(item.data(Qt.ItemDataRole.UserRole))
            )
        )
        self.nav.setCurrentItem(self.pages[0])
        # Only a page's main button stands out, and Enter in a field clicks none
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)

    def Open(self, page=0):
        """page: 0 the players, 1 the seeds, 2 the player media, then the images"""
        self.nav.setCurrentItem(self.pages[page])
        self.show()
        self.raise_()
        self.activateWindow()

    def OpenMedia(self, team: str, name: str):
        """Opens the Player media tab on a person, e.g. from their Media button"""
        self.Open(2)
        self.mediaTab.SetPerson(team, name)

    def reject(self):
        # Escape goes through closeEvent too, to ask about unsaved changes
        self.close()

    def closeEvent(self, event):
        if not self.playersTab.ConfirmDiscard() or not self.mediaTab.ConfirmDiscard():
            event.ignore()
            return
        self.playersTab.Revert()
        # Opened again, the media start with nobody picked
        self.mediaTab.SetPerson("", "")
        # Not QDialog's closeEvent: it calls reject(), which is closing already, and stays open
        event.accept()
