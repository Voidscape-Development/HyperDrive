import traceback

from loguru import logger
from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from src.Helpers.AltTextHelper import (
    TEMPLATE_PLACEHOLDERS,
    add_alt_text_tooltip_to_button,
    default_templates,
    generate_alt_text,
    load_options,
    load_program_state,
    save_options,
)

from .DisplayOptions import DisplayOptionsButton
from .FlowLayout import FlowLayout
from .GameAssetManager import GameAssetManager
from .PlayerList import PlayerList
from .SettingsManager import SettingsManager
from .StateManager import StateManager
from .Theme import CountSpin, TextIcon, ThemedIcon
from .TournamentDataManager import TournamentDataManager


class PlayerListPageSignals(QObject):
    UpdateData = Signal(object)


class PlayerListPage(QWidget):
    """A list of slots of players and its options: a top 8, the groups of a
    pool, or any other list. Its data is exported under base."""

    def __init__(self, base="player_list", name=None, parent=None):
        super().__init__(parent)
        with StateManager.SaveBlock():
            self.SetupUi(base)
            if name:
                StateManager.Set(f"{base}.name", name)

    # =====================================================
    # SETUP
    # =====================================================
    def SetupUi(self, base):
        self.signals = PlayerListPageSignals()

        # The slots start as just their titles, so a top 8 fits on screen
        self.playerList = PlayerList(base=base, startCollapsed=True)

        self.setLayout(QVBoxLayout())

        # The options wrap, so they don't set the window's width
        options = FlowLayout(spacing=8)
        self.layout().addLayout(options)

        def Size(icon, name, changed):
            label, spin = CountSpin(icon, name, changed)
            options.addGroup(label, spin)
            return spin

        self.slotNumber = Size(
            "list", QApplication.translate("app", "Number of Slots"), self.playerList.SetSlotNumber
        )
        self.playerPerTeam = Size(
            "people",
            QApplication.translate("app", "Players per Slot"),
            self.playerList.SetPlayersPerTeam,
        )
        self.charNumber = Size(
            "gamepad",
            QApplication.translate("app", "Characters per Player"),
            self.playerList.SetCharactersPerPlayer,
        )

        self.loadFromStandingsBt = QPushButton(
            QApplication.translate("app", "Load Tournament Standings")
        )
        self.loadFromStandingsBt.setIcon(TextIcon("assets/icons/download.svg"))
        self.loadFromStandingsBt.clicked.connect(self.LoadFromStandingsClicked)

        self.generateAltTextButton = add_alt_text_tooltip_to_button(
            QPushButton(QApplication.translate("app", "Descriptive Text for Results"))
        )
        self.generateAltTextButton.clicked.connect(self.AltTextWindow)
        options.addGroup(self.loadFromStandingsBt, self.generateAltTextButton)

        self.collapseAllBt = QPushButton(QApplication.translate("app", "Collapse All"))
        self.collapseAllBt.setIcon(TextIcon("assets/icons/chevron_right.svg"))
        self.collapseAllBt.setToolTip(
            QApplication.translate("app", "Collapse every slot to its title")
        )
        self.collapseAllBt.clicked.connect(lambda: self.playerList.SetAllCollapsed(True))

        self.expandAllBt = QPushButton(QApplication.translate("app", "Expand All"))
        self.expandAllBt.setIcon(TextIcon("assets/icons/chevron_down.svg"))
        self.expandAllBt.setToolTip(QApplication.translate("app", "Show Every Slot's Players"))
        self.expandAllBt.clicked.connect(lambda: self.playerList.SetAllCollapsed(False))

        self.displayOptions = DisplayOptionsButton("player_list_display_options")
        self.displayOptions.changed.connect(
            lambda: self.playerList.SetHiddenElements(self.displayOptions.HiddenElements())
        )
        self.playerList.SetHiddenElements(self.displayOptions.HiddenElements())
        options.addGroup(self.collapseAllBt, self.expandAllBt, self.displayOptions)

        # The list's own options, above the player fields in the eye's menu
        menu = self.displayOptions.menu()
        menu.setToolTipsVisible(True)
        first = menu.insertSection(menu.actions()[0], QApplication.translate("app", "Players"))

        def Option(label, checked, changed, tooltip=""):
            action = QAction(label, menu)
            action.setCheckable(True)
            action.setChecked(checked)
            action.setToolTip(tooltip)
            action.toggled.connect(changed)
            menu.insertAction(first, action)
            return action

        self.showScoresCheckbox = Option(
            QApplication.translate("app", "Show Scores"), False, self.playerList.SetScoresVisible
        )
        self.startCollapsedCheckbox = Option(
            QApplication.translate("app", "Start Slots Collapsed"),
            self.playerList.StartCollapsed(),
            self.playerList.SetStartCollapsed,
            QApplication.translate(
                "app",
                "Slots start collapsed to their title when HyperDrive opens. Off: they open "
                "as you left them",
            ),
        )
        self.compactPlayersCheckbox = Option(
            QApplication.translate("app", "Compact Players"),
            self.playerList.CompactPlayers(),
            self.playerList.SetCompactPlayers,
            QApplication.translate(
                "app",
                "Folds every player's details away, keeping their tag, sponsor and characters",
            ),
        )

        self.layout().addWidget(self.playerList)

        self.playerPerTeam.setValue(1)
        self.charNumber.setValue(1)
        self.slotNumber.setValue(8)

        self.signals.UpdateData.connect(self.LoadFromStandings)

        GameAssetManager.instance.signals.onLoad.connect(self.SetDefaultsFromAssets)
        self.SetDefaultsFromAssets()

    def SetDefaultsFromAssets(self):
        if StateManager.Get("game.defaults"):
            players, characters = (
                StateManager.Get("game.defaults.players_per_team", 1),
                StateManager.Get("game.defaults.characters_per_player", 1),
            )
        else:
            players, characters = 1, 1

        # The spin boxes show the new sizes; the slots are resized a few at a
        # time, so loading a game doesn't freeze the window
        for spin, value in [(self.playerPerTeam, players), (self.charNumber, characters)]:
            spin.blockSignals(True)
            spin.setValue(value)
            spin.blockSignals(False)
        if (
            self.playerList.playersPerTeam != players
            or self.playerList.charactersPerPlayer != characters
        ):
            self.playerList.SetSizesGradually(players, characters)

    # =====================================================
    # STANDINGS
    # =====================================================
    def LoadFromStandingsClicked(self):
        if TournamentDataManager.instance.provider is None:
            return
        self.loadFromStandingsBt.setEnabled(False)
        self.loadFromStandingsBt.setText(QApplication.translate("app", "Loading standings..."))
        TournamentDataManager.instance.GetStandings(
            self.slotNumber.value(),
            self.signals.UpdateData,
            on_progress=self.StandingsProgress,
            on_finished=self.StandingsFinished,
        )

    def LoadFromStandings(self, data):
        if not data:
            return
        with StateManager.SaveBlock():
            # Keep the spin boxes in step with what the list is set to
            self.playerPerTeam.setValue(len(data[0].get("players") or []))
            self.slotNumber.setValue(len(data))
            # Provider lookups for missing details (e.g. mains) happen in the
            # background instead of one network request per player here on
            # the UI thread
            self.playerList.LoadFromStandings(data, enrichBlocking=False)

    def StandingsProgress(self, done, total):
        self.loadFromStandingsBt.setText(
            QApplication.translate("app", "Loading standings...") + f" {done}/{total}"
        )

    def StandingsFinished(self):
        self.loadFromStandingsBt.setEnabled(True)
        self.loadFromStandingsBt.setText(QApplication.translate("app", "Load Tournament Standings"))

    # =====================================================
    # ALT TEXT
    # =====================================================
    def AltTextWindow(self):
        options = load_options()
        try:
            data = load_program_state()
        except:
            logger.error(traceback.format_exc())
            data = {}
        # The results of this list
        data["player_list"] = StateManager.Get(self.playerList.base) or {}
        bracketLink = SettingsManager.Get("TOURNAMENT_URL", "") or ""

        messagebox = QDialog(self)
        messagebox.setWindowTitle(QApplication.translate("app", "Descriptive Text for Results"))
        messagebox.resize(1000, 650)
        messagebox.setLayout(QHBoxLayout())

        tabs = QTabWidget()
        messagebox.layout().addWidget(tabs, 2)

        right = QVBoxLayout()
        messagebox.layout().addLayout(right, 3)
        textbox = QPlainTextEdit()
        textbox.setReadOnly(True)
        right.addWidget(textbox)
        copyTextButton = QPushButton(QApplication.translate("app", "Copy Text"))
        copyTextButton.clicked.connect(
            lambda: QApplication.clipboard().setText(textbox.toPlainText())
        )
        right.addWidget(copyTextButton)

        def refresh():
            options["mode"] = "template" if tabs.currentIndex() == 1 else "simple"
            textbox.setPlainText(generate_alt_text(data, options, bracket_link=bracketLink))

        def textEdit(key, height=60):
            edit = QPlainTextEdit(options.get(key, ""))
            edit.setFixedHeight(height)

            def changed():
                options[key] = edit.toPlainText()
                refresh()

            edit.textChanged.connect(changed)
            return edit

        # Simple: pick what is shown
        simple = QWidget()
        simple.setLayout(QVBoxLayout())
        checkboxes = [
            ("show_date", QApplication.translate("app", "Date")),
            ("show_game", QApplication.translate("app", "Game")),
            ("show_bracket_link", QApplication.translate("app", "Bracket Link")),
            ("show_seed", QApplication.translate("app", "Seed")),
            ("show_country", QApplication.translate("app", "Country")),
            ("show_characters", QApplication.translate("app", "Characters")),
            ("show_variants", QApplication.translate("app", "Character Variants")),
            ("show_twitter", QApplication.translate("app", "Twitter")),
            ("show_pronoun", QApplication.translate("app", "Pronouns")),
            ("show_commentators", QApplication.translate("app", "Commentators")),
        ]
        grid = QGridLayout()
        simple.layout().addLayout(grid)
        for i, (key, label) in enumerate(checkboxes):
            checkbox = QCheckBox(label)
            checkbox.setChecked(bool(options.get(key)))
            checkbox.toggled.connect(
                lambda checked, key=key: [options.__setitem__(key, checked), refresh()]
            )
            grid.addWidget(checkbox, i // 2, i % 2)
        simple.layout().addWidget(QLabel(QApplication.translate("app", "Text at the Top")))
        simple.layout().addWidget(textEdit("header_text"))
        simple.layout().addWidget(QLabel(QApplication.translate("app", "Text at the Bottom")))
        simple.layout().addWidget(textEdit("footer_text"))
        simple.layout().addStretch()
        tabs.addTab(simple, QApplication.translate("app", "Simple"))

        # Template: write the text, with {placeholders}
        template = QWidget()
        template.setLayout(QVBoxLayout())
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(template)
        helpLabel = QLabel(
            QApplication.translate(
                "app",
                "{name} is replaced by the value. A part in [[ ]] is only shown when every value in it is filled in, for example [[ ({twitter})]].",
            )
        )
        helpLabel.setWordWrap(True)
        template.layout().addWidget(helpLabel)
        templateParts = [
            ("header", QApplication.translate("app", "Header")),
            ("entry", QApplication.translate("app", "Each Placement")),
            ("player", QApplication.translate("app", "Each Player")),
            ("footer", QApplication.translate("app", "Footer")),
        ]
        templateEdits = {}
        for part, label in templateParts:
            title = QLabel(f"<b>{label}</b>")
            template.layout().addWidget(title)
            placeholders = QLabel(" ".join("{" + p + "}" for p in TEMPLATE_PLACEHOLDERS[part]))
            placeholders.setWordWrap(True)
            placeholders.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            template.layout().addWidget(placeholders)
            templateEdits[part] = textEdit(
                f"template_{part}", 50 if part in ("entry", "player") else 90
            )
            template.layout().addWidget(templateEdits[part])

        def resetTemplates():
            for part, text in default_templates().items():
                templateEdits[part].setPlainText(text)

        resetButton = QPushButton(QApplication.translate("app", "Reset Templates"))
        resetButton.clicked.connect(resetTemplates)
        template.layout().addWidget(resetButton)
        template.layout().addStretch()
        tabs.addTab(scroll, QApplication.translate("app", "Template"))

        tabs.setCurrentIndex(1 if options.get("mode") == "template" else 0)
        tabs.currentChanged.connect(refresh)
        refresh()

        messagebox.exec()
        save_options(options)


class PlayerListWidget(QDockWidget):
    def __init__(self, *args):
        super().__init__(*args)
        self.setWindowTitle(QApplication.translate("app", "Player List"))
        self.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)
        self.setFloating(True)
        self.setWindowFlags(Qt.WindowType.Window)

        # The main list, and the lists added with +: groups, a second top 8...
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.RemoveList)
        self.tabs.tabBarDoubleClicked.connect(self.RenameList)
        add = QToolButton()
        add.setIcon(ThemedIcon("assets/icons/plus.svg"))
        add.setAutoRaise(True)
        add.setToolTip(QApplication.translate("app", "Add a List"))
        add.clicked.connect(self.AddList)
        self.tabs.setCornerWidget(add, Qt.Corner.TopRightCorner)
        self.setWidget(self.tabs)

        self.page = PlayerListPage()
        self.tabs.addTab(self.page, QApplication.translate("app", "Main"))
        # No close button, but its height: the bar is as tall with or without added lists
        bar = self.tabs.tabBar()
        spacer = QWidget()
        spacer.setFixedSize(
            0, bar.style().pixelMetric(QStyle.PixelMetric.PM_TabCloseIndicatorHeight, None, bar)
        )
        bar.setTabButton(0, QTabBar.ButtonPosition.LeftSide, None)
        bar.setTabButton(0, QTabBar.ButtonPosition.RightSide, spacer)
        for id, name in self.Lists().items():
            self.AddPage(id, name)

    # =====================================================
    # LISTS
    # =====================================================
    def Lists(self):
        """The added lists' names by id, kept in the settings."""
        lists = SettingsManager.Get("player_lists", None)
        return dict(lists) if isinstance(lists, dict) else {}

    def AddPage(self, id, name):
        page = PlayerListPage(base=f"player_lists.{id}", name=name)
        page.listId = id
        index = self.tabs.addTab(page, name)
        self.tabs.setTabToolTip(
            index,
            QApplication.translate("app", "Double-click to rename. In a layout's URL:")
            + f" ?list={id}",
        )
        return index

    def AddList(self):
        lists = self.Lists()
        id = str(max(map(int, lists), default=1) + 1)
        name = QApplication.translate("app", "List") + f" {id}"
        SettingsManager.Set("player_lists", {**lists, id: name})
        self.tabs.setCurrentIndex(self.AddPage(id, name))

    def RenameList(self, index):
        if index < 1:
            return
        page = self.tabs.widget(index)
        name, ok = QInputDialog.getText(
            self,
            QApplication.translate("app", "Rename List"),
            QApplication.translate("app", "Name"),
            text=self.tabs.tabText(index),
        )
        if ok and name.strip():
            self.tabs.setTabText(index, name.strip())
            SettingsManager.Set("player_lists", {**self.Lists(), page.listId: name.strip()})
            StateManager.Set(f"{page.playerList.base}.name", name.strip())

    def RemoveList(self, index):
        page = self.tabs.widget(index)
        answer = QMessageBox.question(
            self,
            QApplication.translate("app", "Remove List"),
            QApplication.translate("app", "Remove this list and its players?")
            + f"\n\n{self.tabs.tabText(index)}",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.tabs.removeTab(index)
        lists = self.Lists()
        lists.pop(page.listId, None)
        SettingsManager.Set("player_lists", lists)
        SettingsManager.Unset(page.playerList.foldsKey)
        StateManager.Unset(page.playerList.base)
        page.deleteLater()
