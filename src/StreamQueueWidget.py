# The Stream Queue widget: a tab per stream with the sets it will show next.
# The queues come from start.gg and can be edited here (sets moved, hidden,
# added from the event or typed in by hand, streams added by hand). Each
# stream can be linked to a scoreboard, which then gets the stream's next set
# once its set is over (see the "after a set" option).
import time
import traceback

from loguru import logger
from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .Scheduler import Scheduler
from .ScoreboardManager import ScoreboardManager
from .SetDurations import Durations
from .SettingsManager import SettingsManager
from .StartGGReporter import (
    KIND_ASSIGN_STATION,
    KIND_ASSIGN_STREAM,
    KIND_CALL,
    HasToken,
    IsReportableSetId,
    StartGGReporter,
)
from .StateManager import StateManager
from .StreamQueue import *
from .Theme import TextIcon, ThemedIcon
from .TournamentDataManager import TournamentDataManager

JOB_NAME = "stream_queue"
DEFAULT_INTERVAL_SECS = 15
MIN_INTERVAL_SECS = 5
# How long sets take is pulled again at most this often, with the queues
DURATIONS_INTERVAL_SECS = 120


def SetTitle(data):
    """ "Team A vs Team B" for a queue entry's set."""
    teams = (data or {}).get("team") or {}
    names = []
    for key in ("1", "2"):
        team = teams.get(key) or {}
        name = team.get("teamName")
        if not name:
            players = [
                p.get("mergedName") or p.get("name") or ""
                for p in (team.get("player") or {}).values()
            ]
            name = " / ".join(p for p in players if p)
        names.append(name or QApplication.translate("app", "TBD"))
    return QApplication.translate("app", "{0} vs {1}").format(*names)


def StateText(data):
    state = (data or {}).get("state")
    if state == 2:
        return QApplication.translate("app", "In Progress")
    if state == 6:
        return QApplication.translate("app", "Called")
    if state == STATE_COMPLETED:
        return QApplication.translate("app", "Finished")
    return ""


def EtaText(eta, minutes):
    if eta is None:
        return ""
    if minutes == 0:
        return QApplication.translate("app", "Now")
    return QApplication.translate("app", "~{0} min ({1})").format(
        minutes, time.strftime("%H:%M", time.localtime(eta))
    )


class AddStartggSetDialog(QDialog):
    """Picks a set of the event to add to a queue."""

    def __init__(self, parent, threadPool):
        super().__init__(parent)
        self.setWindowTitle(QApplication.translate("app", "Add a Set"))
        self.resize(700, 500)
        self.setLayout(QVBoxLayout())

        self.filter = QLineEdit()
        self.filter.setPlaceholderText(QApplication.translate("app", "Filter"))
        self.layout().addWidget(self.filter)

        self.model = QStandardItemModel(0, 4)
        self.model.setHorizontalHeaderLabels(
            [
                QApplication.translate("app", "Phase"),
                QApplication.translate("app", "Match"),
                QApplication.translate("app", "Players"),
                QApplication.translate("app", "Stream"),
            ]
        )
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.filter.textChanged.connect(self.proxy.setFilterFixedString)

        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(self.accept)
        self.layout().addWidget(self.table)

        self.status = QLabel(QApplication.translate("app", "Loading sets..."))
        self.layout().addWidget(self.status)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.layout().addWidget(buttons)

        provider = TournamentDataManager.instance.provider
        if provider is None:
            self.status.setText(QApplication.translate("app", "No tournament loaded"))
            return

        def fetch(progress_callback=None, cancel_event=None):
            return provider.GetMatches(
                getFinished=False, progress_callback=progress_callback, cancel_event=cancel_event
            )

        TournamentDataManager.instance.Run(fetch, self.SetsLoaded, self.SetsFailed)

    def SetsFailed(self, error):
        self.status.setText(QApplication.translate("app", "Couldn't load the sets"))
        self.status.setToolTip(str(error))

    def SetsLoaded(self, sets):
        try:
            for s in sets or []:
                if not s or s.get("id") is None:
                    continue
                players = QApplication.translate("app", "{0} vs {1}").format(
                    s.get("p1_name") or QApplication.translate("app", "TBD"),
                    s.get("p2_name") or QApplication.translate("app", "TBD"),
                )
                row = [
                    QStandardItem(s.get("tournament_phase") or ""),
                    QStandardItem(s.get("round_name") or ""),
                    QStandardItem(players),
                    QStandardItem(s.get("stream") or ""),
                ]
                row[0].setData(s.get("id"), Qt.ItemDataRole.UserRole)
                self.model.appendRow(row)
            self.status.setText(
                QApplication.translate("app", "{0} sets").format(self.model.rowCount())
            )
        except RuntimeError:
            # Closed before the sets came in
            pass

    def SelectedSetId(self):
        rows = self.table.selectionModel().selectedRows() if self.table.selectionModel() else []
        if not rows:
            return None
        return self.proxy.index(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)


class StreamQueueTab(QWidget):
    def __init__(self, owner: "StreamQueueWidget", name):
        super().__init__()
        self.owner = owner
        self.name = name
        self.setLayout(QVBoxLayout())

        top = QHBoxLayout()
        self.layout().addLayout(top)
        top.addWidget(QLabel(QApplication.translate("app", "Scoreboard")))
        self.scoreboardSelect = QComboBox()
        self.scoreboardSelect.setToolTip(
            QApplication.translate(
                "app",
                'The scoreboard showing this stream\'s sets. It gets the next set of the queue once its set is over, depending on the "after a set" option.',
            )
        )
        self.scoreboardSelect.currentIndexChanged.connect(self.ScoreboardChanged)
        top.addWidget(self.scoreboardSelect)
        self.btLoadNext = QPushButton(QApplication.translate("app", "Load Next Set"))
        self.btLoadNext.setIcon(TextIcon("./assets/icons/list.svg"))
        self.btLoadNext.clicked.connect(lambda: self.owner.LoadNext(self.name))
        top.addWidget(self.btLoadNext)
        top.addStretch()

        self.tree = QTreeWidget()
        self.tree.setColumnCount(6)
        self.tree.setHeaderLabels(
            [
                "#",
                QApplication.translate("app", "Match"),
                QApplication.translate("app", "Players"),
                QApplication.translate("app", "Station"),
                QApplication.translate("app", "Status"),
                QApplication.translate("app", "Starts"),
            ]
        )
        self.tree.headerItem().setToolTip(
            5,
            QApplication.translate(
                "app",
                "When the set should start, with sets taking as long as the event's last sets did",
            ),
        )
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.tree.setDragEnabled(True)
        self.tree.setAcceptDrops(True)
        self.tree.setDropIndicatorShown(True)
        self.tree.model().rowsMoved.connect(self.RowsMoved)
        self.tree.header().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.tree.itemDoubleClicked.connect(lambda item, _c: self.LoadSelected())
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.ContextMenu)
        self.layout().addWidget(self.tree)

        buttons = QHBoxLayout()
        self.layout().addLayout(buttons)
        self.btLoad = QPushButton(QApplication.translate("app", "Load into Scoreboard"))
        self.btLoad.clicked.connect(self.LoadSelected)
        buttons.addWidget(self.btLoad)
        btUp = QPushButton("▲")
        btUp.setToolTip(QApplication.translate("app", "Move Up"))
        btUp.clicked.connect(lambda: self.MoveSelected(-1))
        buttons.addWidget(btUp)
        btDown = QPushButton("▼")
        btDown.setToolTip(QApplication.translate("app", "Move Down"))
        btDown.clicked.connect(lambda: self.MoveSelected(1))
        buttons.addWidget(btDown)
        btRemove = QPushButton(QApplication.translate("app", "Remove"))
        btRemove.setToolTip(
            QApplication.translate(
                "app", "Takes the set out of this queue. Start.GG's queue isn't changed."
            )
        )
        btRemove.clicked.connect(self.RemoveSelected)
        buttons.addWidget(btRemove)
        buttons.addStretch()
        btAdd = QPushButton(QApplication.translate("app", "Add set..."))
        btAdd.clicked.connect(self.AddStartggSet)
        buttons.addWidget(btAdd)
        btCustom = QPushButton(QApplication.translate("app", "Add custom..."))
        btCustom.setToolTip(
            QApplication.translate("app", "A set that isn't on Start.GG, e.g. an exhibition")
        )
        btCustom.clicked.connect(self.AddCustomSet)
        buttons.addWidget(btCustom)
        btReset = QPushButton(QApplication.translate("app", "Reset"))
        btReset.setToolTip(
            QApplication.translate("app", "Back to Start.GG's queue, undoing the changes made here")
        )
        btReset.clicked.connect(self.Reset)
        buttons.addWidget(btReset)

        self.updating = False

    # =====================================================
    # SELECTION
    # =====================================================
    def Config(self):
        return self.owner.model.GetStream(self.name)

    def SelectedKey(self):
        item = self.tree.currentItem()
        return item.data(0, Qt.ItemDataRole.UserRole) if item else None

    def SelectedSetId(self):
        """start.gg id of the selected set, or None for a set typed in by hand."""
        key = self.SelectedKey()
        entry = next((e for e in self.owner.model.Queue(self.name) if e["key"] == key), None)
        if entry is None or entry.get("source") == SOURCE_CUSTOM:
            return None
        return (entry.get("set") or {}).get("id")

    # =====================================================
    # REFRESHING
    # =====================================================
    def Refresh(self):
        config = self.Config()
        if config is None:
            return
        self.updating = True
        try:
            # Scoreboards
            self.scoreboardSelect.blockSignals(True)
            self.scoreboardSelect.clear()
            self.scoreboardSelect.addItem(QApplication.translate("app", "None"), None)
            for n in ScoreboardManager.instance.GetScoreboardNumbers():
                self.scoreboardSelect.addItem(ScoreboardManager.instance.GetTabName(n), n)
            self.scoreboardSelect.setCurrentIndex(
                max(0, self.scoreboardSelect.findData(config.scoreboard))
            )
            self.scoreboardSelect.blockSignals(False)
            self.btLoadNext.setEnabled(config.scoreboard is not None)

            selected = self.SelectedKey()
            onStream = self.owner.OnStream().get(self.name)
            self.tree.clear()
            etas = self.owner.model.Estimates(self.name, onStream, self.owner.durations)
            for i, entry in enumerate(self.owner.model.Queue(self.name)):
                data = entry.get("set") or {}
                item = QTreeWidgetItem(
                    [
                        str(i + 1),
                        " - ".join(x for x in (data.get("phase"), data.get("match")) if x),
                        SetTitle(data),
                        str(data.get("station"))
                        if data.get("station") not in (None, -1, "")
                        else "",
                        StateText(data),
                        EtaText(*etas[i]),
                    ]
                )
                item.setData(0, Qt.ItemDataRole.UserRole, entry["key"])
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled)
                if entry["source"] != SOURCE_STARTGG:
                    item.setToolTip(
                        2, QApplication.translate("app", "Added here, not in Start.GG's queue")
                    )
                    font = item.font(2)
                    font.setItalic(True)
                    item.setFont(2, font)
                if onStream is not None and entry["key"] == SetKey(onStream):
                    item.setText(4, QApplication.translate("app", "On Stream"))
                    font = item.font(4)
                    font.setBold(True)
                    for c in range(6):
                        item.setFont(c, font)
                self.tree.addTopLevelItem(item)
                if entry["key"] == selected:
                    self.tree.setCurrentItem(item)
            for c in (0, 1, 3, 4, 5):
                self.tree.resizeColumnToContents(c)
        finally:
            self.updating = False

    def ScoreboardChanged(self):
        config = self.Config()
        if config is None or self.updating:
            return
        number = self.scoreboardSelect.currentData()
        # A scoreboard shows one stream
        for other in self.owner.model.streams:
            if other is not config and number is not None and str(other.scoreboard) == str(number):
                other.scoreboard = None
        config.scoreboard = number
        self.owner.Changed()

    # =====================================================
    # EDITING THE QUEUE
    # =====================================================
    def RowsMoved(self, *args):
        if self.updating:
            return
        keys = [
            self.tree.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole)
            for i in range(self.tree.topLevelItemCount())
        ]
        config = self.Config()
        if config is not None:
            config.order = keys
            QTimer.singleShot(0, self.owner.Changed)

    def MoveSelected(self, offset):
        key = self.SelectedKey()
        if key:
            self.owner.model.Move(self.name, key, offset)
            self.owner.Changed()

    def RemoveSelected(self):
        key = self.SelectedKey()
        if key:
            self.owner.model.Remove(self.name, key)
            self.owner.Changed()

    def Reset(self):
        if (
            QMessageBox.question(
                self,
                QApplication.translate("app", "Reset Queue"),
                QApplication.translate("app", "Undo the changes made to {0}'s queue?").format(
                    self.name
                ),
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.owner.model.ResetOrder(self.name)
            self.owner.Changed()

    def AddStartggSet(self):
        dialog = AddStartggSetDialog(self, self.owner.threadPool)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            setId = dialog.SelectedSetId()
            if setId is not None:
                self.owner.model.AddStartggSet(self.name, setId)
                self.owner.Changed()
                # Get its players and round
                self.owner.Refresh()

    def AddCustomSet(self):
        dialog = QDialog(self)
        dialog.setWindowTitle(QApplication.translate("app", "Add Custom Set"))
        form = QFormLayout()
        dialog.setLayout(form)
        team1 = QLineEdit()
        team2 = QLineEdit()
        match = QLineEdit()
        form.addRow(QApplication.translate("app", "Player/Team 1"), team1)
        form.addRow(QApplication.translate("app", "Player/Team 2"), team2)
        form.addRow(QApplication.translate("app", "Match"), match)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted and (
            team1.text().strip() or team2.text().strip()
        ):
            self.owner.model.AddCustomSet(
                self.name, team1.text().strip(), team2.text().strip(), match=match.text().strip()
            )
            self.owner.Changed()

    # =====================================================
    # LOADING SETS
    # =====================================================
    def LoadSelected(self):
        key = self.SelectedKey()
        entry = next((e for e in self.owner.model.Queue(self.name) if e["key"] == key), None)
        if entry is None:
            return
        config = self.Config()
        number = config.scoreboard if config else None
        if number is None:
            numbers = ScoreboardManager.instance.GetScoreboardNumbers()
            if len(numbers) == 1:
                number = numbers[0]
            else:
                names = [ScoreboardManager.instance.GetTabName(n) for n in numbers]
                name, ok = QInputDialog.getItem(
                    self,
                    QApplication.translate("app", "Load into Scoreboard"),
                    QApplication.translate("app", "Scoreboard"),
                    names,
                    0,
                    False,
                )
                if not ok:
                    return
                number = numbers[names.index(name)]
        self.owner.LoadEntry(entry, number)

    # =====================================================
    # CONTEXT MENU
    # =====================================================
    def ContextMenu(self, pos):
        item = self.tree.itemAt(pos)
        if item is None:
            return
        self.tree.setCurrentItem(item)
        menu = QMenu(self)
        menu.addAction(QApplication.translate("app", "Load into Scoreboard"), self.LoadSelected)
        menu.addAction(
            QApplication.translate("app", "Move to the Top"),
            lambda: [
                self.owner.model.MoveTo(self.name, self.SelectedKey(), 0),
                self.owner.Changed(),
            ],
        )
        menu.addAction(QApplication.translate("app", "Remove"), self.RemoveSelected)
        self.AddStartggActions(menu)
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def AddStartggActions(self, menu):
        """Calling the set, or assigning it to this stream or a station, on
        start.gg (with the API token of Settings > API Keys)."""
        setId = self.SelectedSetId()
        provider = TournamentDataManager.instance.provider
        if setId is None or provider is None or not provider.SUPPORTS_SET_ACTIONS:
            return
        menu.addSeparator()
        startgg = menu.addMenu(QApplication.translate("app", "On Start.GG"))
        if not IsReportableSetId(setId):
            startgg.setEnabled(False)
            startgg.setToolTip(
                QApplication.translate("app", "Its bracket hasn't started on Start.GG yet")
            )
            return

        startgg.addAction(
            QApplication.translate("app", "Call the Set"),
            lambda: self.owner.RunStartggAction(KIND_CALL, setId),
        )
        stream = self.owner.StartggStream(self.name)
        action = startgg.addAction(
            QApplication.translate("app", "Assign to {0}").format(self.name),
            lambda: self.owner.RunStartggAction(
                KIND_ASSIGN_STREAM, setId, {"streamId": str(stream["id"])}
            ),
        )
        if stream is None:
            action.setEnabled(False)
            action.setToolTip(
                QApplication.translate("app", "Start.GG has no stream named {0}").format(self.name)
            )
        stations = startgg.addMenu(QApplication.translate("app", "Assign to Station"))
        for station in self.owner.streamsStations.get("stations") or []:
            label = QApplication.translate("app", "Station {0}").format(station.get("number"))
            if station.get("stream"):
                label += f" ({station['stream']})"
            stations.addAction(
                label,
                lambda station=station: self.owner.RunStartggAction(
                    KIND_ASSIGN_STATION, setId, {"stationId": str(station["id"])}
                ),
            )
        if stations.isEmpty():
            stations.setEnabled(False)
        startgg.addSeparator()
        startgg.addAction(
            QApplication.translate("app", "Update the Streams and Stations"),
            self.owner.LoadStreamsStations,
        )


class StreamQueueWidget(QDockWidget):
    instance: "StreamQueueWidget" = None

    def __init__(self, *args):
        super().__init__(*args)
        StreamQueueWidget.instance = self
        self.setWindowTitle(QApplication.translate("app", "Stream Queue"))
        self.setFloating(True)
        self.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)

        self.threadPool = QThreadPool()
        self.model = StreamQueueModel.FromDict(SettingsManager.Get("stream_queue", {}))
        self.tabs: dict[str, StreamQueueTab] = {}
        # How long the event's sets take (SetDurations.Durations), for when
        # each set should start
        self.durations = {}
        self.durationsUpdated = 0
        # start.gg's streams and stations, with their ids
        self.streamsStations = {}
        # Why the last update failed, None when it worked. The queues shown
        # are then the last ones that loaded.
        self.lastError = None

        contents = QWidget()
        contents.setLayout(QVBoxLayout())
        self.setWidget(contents)

        top = QHBoxLayout()
        contents.layout().addLayout(top)
        self.btRefresh = QPushButton()
        self.btRefresh.setIcon(ThemedIcon("./assets/icons/undo.svg"))
        self.btRefresh.setToolTip(QApplication.translate("app", "Update the Queues Now"))
        self.btRefresh.clicked.connect(self.Refresh)
        top.addWidget(self.btRefresh)
        self.autoRefresh = QCheckBox(QApplication.translate("app", "Update Every"))
        self.autoRefresh.setChecked(SettingsManager.Get("stream_queue_options.auto_refresh", True))
        self.autoRefresh.toggled.connect(self.AutoRefreshChanged)
        top.addWidget(self.autoRefresh)
        self.interval = QSpinBox()
        self.interval.setRange(MIN_INTERVAL_SECS, 600)
        self.interval.setSuffix(QApplication.translate("app", " s"))
        self.interval.setValue(
            SettingsManager.Get("stream_queue_options.interval", DEFAULT_INTERVAL_SECS)
        )
        self.interval.valueChanged.connect(self.IntervalChanged)
        top.addWidget(self.interval)
        self.statusLabel = QLabel()
        top.addWidget(self.statusLabel)
        top.addStretch()

        top.addWidget(QLabel(QApplication.translate("app", "After a Set")))
        self.afterSet = QComboBox()
        self.afterSet.addItem(QApplication.translate("app", "Do Nothing"), AFTER_SET_NOTHING)
        self.afterSet.addItem(
            QApplication.translate("app", "Ask to Load the Next Set"), AFTER_SET_ASK
        )
        self.afterSet.addItem(
            QApplication.translate("app", "Load the Next Set"), AFTER_SET_LOAD_NEXT
        )
        self.afterSet.setToolTip(
            QApplication.translate(
                "app",
                "What happens when the set on a stream's scoreboard is over (reported, or finished on Start.GG)",
            )
        )
        self.afterSet.setCurrentIndex(max(0, self.afterSet.findData(self.model.afterSet)))
        self.afterSet.currentIndexChanged.connect(self.AfterSetChanged)
        top.addWidget(self.afterSet)

        self.btOptions = QToolButton()
        self.btOptions.setIcon(ThemedIcon("./assets/icons/settings.svg"))
        self.btOptions.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self)
        self.autoAddAction = menu.addAction(
            QApplication.translate("app", "Add Start.GG's Streams Automatically")
        )
        self.autoAddAction.setCheckable(True)
        self.autoAddAction.setChecked(self.model.autoAddStreams)
        self.autoAddAction.toggled.connect(self.AutoAddChanged)
        menu.addAction(QApplication.translate("app", "Add stream..."), self.AddStream)
        self.btOptions.setMenu(menu)
        top.addWidget(self.btOptions)

        self.tabWidget = QTabWidget()
        self.tabWidget.setTabsClosable(True)
        self.tabWidget.setMovable(True)
        self.tabWidget.tabCloseRequested.connect(self.CloseTab)
        self.tabWidget.tabBar().tabMoved.connect(self.TabMoved)
        btAdd = QToolButton()
        btAdd.setText("+")
        btAdd.setToolTip(QApplication.translate("app", "Add a Stream by Hand"))
        btAdd.clicked.connect(self.AddStream)
        self.tabWidget.setCornerWidget(btAdd, Qt.Corner.TopRightCorner)
        contents.layout().addWidget(self.tabWidget)

        self.emptyLabel = QLabel(
            QApplication.translate(
                "app",
                "No streams yet. Streams in Start.GG's stream queue show up here, or add one with +.",
            )
        )
        self.emptyLabel.setWordWrap(True)
        self.emptyLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        contents.layout().addWidget(self.emptyLabel)

        Scheduler.instance.Register(
            JOB_NAME, self.RunRefresh, self.interval.value() * 1000, MIN_INTERVAL_SECS * 1000
        )
        Scheduler.instance.signals.tick.connect(self.UpdateStatus)
        Scheduler.instance.signals.job_state_changed.connect(
            lambda name: self.UpdateStatus() if name == JOB_NAME else None
        )

        TournamentDataManager.instance.signals.tournament_changed.connect(self.TournamentChanged)
        ScoreboardManager.instance.signals.ScoreboardAdded.connect(self.ScoreboardsChanged)
        ScoreboardManager.instance.signals.ScoreboardRemoved.connect(self.ScoreboardRemoved)
        ScoreboardManager.instance.signals.TabNamesChanged.connect(self.UpdateTabs)
        for n in ScoreboardManager.instance.GetScoreboardNumbers():
            self.ScoreboardsChanged(n)

        self.UpdateTabs()
        self.Export()

    # =====================================================
    # SETTINGS
    # =====================================================
    # Updating from start.gg
    def TournamentChanged(self):
        self.durations = {}
        self.durationsUpdated = 0
        self.streamsStations = {}
        self.lastError = None
        self.LoadStreamsStations()
        provider = TournamentDataManager.instance.provider
        if provider is not None and self.autoRefresh.isChecked():
            Scheduler.instance.Start(JOB_NAME, run_now=True)
        else:
            Scheduler.instance.Stop(JOB_NAME)
        self.UpdateStatus()

    def AutoRefreshChanged(self, checked):
        SettingsManager.Set("stream_queue_options.auto_refresh", checked)
        self.TournamentChanged()

    def IntervalChanged(self, value):
        SettingsManager.Set("stream_queue_options.interval", value)
        Scheduler.instance.SetInterval(JOB_NAME, value * 1000)

    def AutoAddChanged(self, checked):
        self.model.autoAddStreams = checked
        if checked:
            self.model.SetProviderQueues(self.model.providerQueues)
        self.Changed()

    def AfterSetChanged(self):
        self.model.afterSet = self.afterSet.currentData()
        self.Changed()

    # =====================================================
    # REFRESHING
    # =====================================================
    def Refresh(self):
        if TournamentDataManager.instance.provider is None:
            return
        Scheduler.instance.TriggerNow(JOB_NAME)

    def RunRefresh(self, done):
        provider = TournamentDataManager.instance.provider
        if provider is None:
            done()
            return
        addedIds = self.model.AddedSetIds()
        fetchDurations = time.time() - self.durationsUpdated >= DURATIONS_INTERVAL_SECS

        def Fetch(progress_callback=None, cancel_event=None):
            result = {"queues": provider.GetStreamQueue(), "added": {}}
            if fetchDurations:
                try:
                    result["durations"] = provider.GetSetDurations()
                except Exception:
                    logger.error(traceback.format_exc())
            for setId in addedIds:
                try:
                    data = provider.GetFutureMatch(setId)
                    if data:
                        result["added"][str(setId)] = data
                except Exception:
                    logger.error(traceback.format_exc())
            return result

        # Through the manager: the answer is dropped if another tournament
        # was loaded meanwhile, or if a later update was started
        TournamentDataManager.instance.Run(
            Fetch,
            lambda result: self.Fetched(result, provider),
            self.FetchFailed,
            key="stream_queue",
            on_finished=done,
        )

    def FetchFailed(self, error):
        """The queues couldn't be fetched: the ones shown are kept, as they
        were when they were last updated. An empty answer would have removed
        every set from them."""
        self.lastError = str(error) or error.__class__.__name__
        logger.error(f"Stream queue not updated: {self.lastError}")
        self.UpdateStatus()
        self.Export()

    def Fetched(self, result, provider):
        # Another tournament was loaded meanwhile
        if provider is not TournamentDataManager.instance.provider:
            return
        self.lastError = None
        try:
            self.model.SetProviderQueues((result or {}).get("queues") or {})
            self.model.SetAddedSetData((result or {}).get("added") or {})
            if (result or {}).get("durations") is not None:
                self.durations = Durations(result["durations"])
                self.durationsUpdated = time.time()
        except Exception:
            logger.error(traceback.format_exc())
        self.Changed(save=False)

    def UpdateStatus(self):
        parts = []
        if self.model.lastUpdated:
            ago = int(time.time() - self.model.lastUpdated)
            parts.append(QApplication.translate("app", "Updated {0}s ago").format(ago))
        if self.lastError:
            parts.append(QApplication.translate("app", "Couldn't update"))
        self.statusLabel.setToolTip(self.lastError or "")
        if JOB_NAME in Scheduler.instance.jobs and Scheduler.instance.IsRunning(JOB_NAME):
            parts.append(QApplication.translate("app", "Updating..."))
        self.statusLabel.setText(" · ".join(parts))

    # =====================================================
    # START.GG STREAMS AND STATIONS
    # =====================================================
    # start.gg's streams and stations
    def LoadStreamsStations(self):
        provider = TournamentDataManager.instance.provider
        if provider is None:
            return
        TournamentDataManager.instance.Run(
            provider.GetStreamsAndStations,
            lambda result: self.StreamsStationsLoaded(result, provider),
            key="streams_stations",
        )

    def StreamsStationsLoaded(self, result, provider):
        if provider is TournamentDataManager.instance.provider:
            self.streamsStations = result or {}

    def StartggStream(self, name):
        lname = str(name or "").lower()
        return next(
            (
                s
                for s in self.streamsStations.get("streams") or []
                if str(s.get("name") or "").lower() == lname
            ),
            None,
        )

    def RunStartggAction(self, kind, setId, variables=None):
        if not HasToken():
            QMessageBox.warning(
                self,
                QApplication.translate("app", "Start.GG"),
                QApplication.translate(
                    "app",
                    "Set a Start.GG API token in Settings > API Keys first, from an account that's an admin of the tournament.",
                ),
            )
            return

        def Done(ok, message):
            if ok:
                # start.gg's queues changed
                self.Refresh()
            else:
                QMessageBox.warning(
                    self,
                    QApplication.translate("app", "Start.GG"),
                    QApplication.translate("app", "Start.GG refused it: {0}").format(message),
                )

        StartGGReporter.instance.RunAction(kind, setId, variables, Done)

    # =====================================================
    # TABS
    # =====================================================
    # Tabs
    def UpdateTabs(self):
        names = [s.name for s in self.model.streams]
        # Remove tabs of streams that are gone
        for name in list(self.tabs):
            if name not in names:
                tab = self.tabs.pop(name)
                index = self.tabWidget.indexOf(tab)
                if index >= 0:
                    self.tabWidget.removeTab(index)
                tab.deleteLater()
        for i, name in enumerate(names):
            tab = self.tabs.get(name)
            if tab is None:
                tab = StreamQueueTab(self, name)
                self.tabs[name] = tab
                self.tabWidget.insertTab(i, tab, name)
            elif self.tabWidget.indexOf(tab) != i:
                self.tabWidget.tabBar().blockSignals(True)
                self.tabWidget.tabBar().moveTab(self.tabWidget.indexOf(tab), i)
                self.tabWidget.tabBar().blockSignals(False)
            config = self.model.GetStream(name)
            label = name
            if config.scoreboard is not None:
                label = f"{name} → {ScoreboardManager.instance.GetTabName(config.scoreboard)}"
            self.tabWidget.setTabText(self.tabWidget.indexOf(tab), label)
            tab.Refresh()
        self.tabWidget.setVisible(bool(names))
        self.emptyLabel.setVisible(not names)
        self.UpdateStatus()

    def TabMoved(self, frm, to):
        order = [self.tabWidget.widget(i).name for i in range(self.tabWidget.count())]
        self.model.streams.sort(key=lambda s: order.index(s.name) if s.name in order else 999)
        self.Changed()

    def CloseTab(self, index):
        tab = self.tabWidget.widget(index)
        if tab is None:
            return
        if (
            QMessageBox.question(
                self,
                QApplication.translate("app", "Remove Stream"),
                QApplication.translate(
                    "app", "Remove {0}? Start.GG's streams can be added back with +."
                ).format(tab.name),
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.model.RemoveStream(tab.name)
        self.Changed()

    def AddStream(self):
        name, ok = QInputDialog.getText(
            self,
            QApplication.translate("app", "Add Stream"),
            QApplication.translate(
                "app",
                "Stream name (e.g. the Twitch channel). A stream in Start.GG's stream queue gets its queue.",
            ),
        )
        if ok and name.strip():
            self.model.AddStream(name.strip())
            self.Changed()
            self.tabWidget.setCurrentWidget(self.tabs.get(self.model.GetStream(name.strip()).name))

    # =====================================================
    # SCOREBOARDS
    # =====================================================
    # Scoreboards
    def ScoreboardsChanged(self, number=None):
        if number is not None:
            scoreboard = ScoreboardManager.instance.GetScoreboard(number)
            if scoreboard is not None and hasattr(scoreboard.signals, "SetFinished"):
                scoreboard.signals.SetFinished.connect(
                    lambda setId, number=number: self.ScoreboardSetFinished(number, setId)
                )
            if scoreboard is not None:
                scoreboard.signals.NewSetLoaded.connect(lambda: QTimer.singleShot(0, self.Export))
        self.UpdateTabs()

    def ScoreboardRemoved(self, number):
        for config in self.model.streams:
            if config.scoreboard is not None and str(config.scoreboard) == str(number):
                config.scoreboard = None
        self.Changed()

    def OnStream(self):
        """Set id on each linked stream's scoreboard."""
        result = {}
        for config in self.model.streams:
            if config.scoreboard is not None:
                setId = StateManager.Get(f"score.{config.scoreboard}.set_id")
                if setId is not None:
                    result[config.name] = setId
        return result

    def LoadEntry(self, entry, number):
        scoreboard = ScoreboardManager.instance.GetScoreboard(number)
        if scoreboard is None:
            return
        data = entry.get("set") or {}
        if data.get("id") is not None and entry.get("source") != SOURCE_CUSTOM:
            scoreboard.signals.NewSetSelected.emit({"id": data.get("id"), "auto_update": "set"})
        else:
            # Typed in by hand: only the names
            scoreboard.StopAutoUpdate(clear_variables=True)
            scoreboard.CommandClearAll()
            scoreboard.ClearScore()
            for t, key in enumerate(("1", "2")):
                team = (data.get("team") or {}).get(key) or {}
                for p, player in enumerate((team.get("player") or {}).values()):
                    scoreboard.signals.ChangeSetData.emit(
                        {
                            "team": t + 1,
                            "player": p + 1,
                            "data": {"gamerTag": player.get("name") or ""},
                        }
                    )
            if data.get("match"):
                scoreboard.signals.ChangeSetData.emit({"round_name": data.get("match")})
        QTimer.singleShot(0, self.Export)

    def LoadNext(self, name, ask=False):
        config = self.model.GetStream(name)
        if config is None or config.scoreboard is None:
            return
        current = StateManager.Get(f"score.{config.scoreboard}.set_id")
        entry = self.model.NextEntry(name, current)
        if entry is None:
            return
        if ask:
            answer = QMessageBox.question(
                self,
                QApplication.translate("app", "Next Set"),
                QApplication.translate("app", "Load {0} into {1}?").format(
                    SetTitle(entry.get("set")),
                    ScoreboardManager.instance.GetTabName(config.scoreboard),
                ),
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.LoadEntry(entry, config.scoreboard)

    def ScoreboardSetFinished(self, number, setId):
        """The set on a scoreboard is over (reported here or on start.gg)."""
        self.model.SetFinished(setId)
        config = self.model.StreamOfScoreboard(number)
        self.Changed()
        if config is None:
            return
        if self.model.afterSet == AFTER_SET_LOAD_NEXT:
            self.LoadNext(config.name)
        elif self.model.afterSet == AFTER_SET_ASK:
            # Not from inside the signal that reported it
            QTimer.singleShot(0, lambda: self.LoadNext(config.name, ask=True))

    # =====================================================
    # EXPORTS
    # =====================================================
    # Saving and exporting
    def Changed(self, save=True):
        if save:
            SettingsManager.Set("stream_queue", self.model.ToDict())
        self.UpdateTabs()
        self.Export()

    def Export(self):
        try:
            data = self.model.Export(self.OnStream(), self.durations)
            data["currentStream"] = SettingsManager.Get("twitch_username")
            # The last update failed: the queues are the last ones loaded
            data["stale"] = bool(self.lastError)
            StateManager.Set("stream_queue", data, replace=True)
        except Exception:
            logger.error(traceback.format_exc())
