# Display Controls: shows and hides layouts, by layout folder and by group,
# from the Display Controls window, the web server (e.g. a Stream Deck) and
# socket.io. Saved in the settings, so hidden layouts stay hidden after a
# restart. The layouts play their show animation when turned on and their
# hide animation when turned off (see layout/include/globals.js).

import os

from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .Helpers.DisplayControlsHelper import (
    ACTION_HIDE,
    ACTION_SHOW,
    ACTION_TOGGLE,
    KIND_FOLDER,
    KIND_GROUP,
    BuildState,
    LayoutFolders,
    MatchFolder,
    NormalizeAction,
    NormalizeGroupName,
    Resolve,
)
from .Settings.Controls import SearchField
from .SettingsManager import SettingsManager
from .StateManager import StateManager
from .Theme import STATUS_OK_COLOR, PartStyle, Theme, ThemedIcon

SETTINGS_KEY = "display_controls"
# Tiles in a row of the window at least, and the width each needs for another
# column to be added; a tile's padding at its sides and the gap between its
# eye and its name
# The window's section for the folders of added layout folders
SECTION_ADDED = "added"
TILE_PADDING = 8
TILE_GAP = 6


class DisplayControlsSignals(QObject):
    changed = Signal()


class DisplayControls:
    """What's shown, kept in the settings and in program_state's display."""

    instance: "DisplayControls" = None
    signals = DisplayControlsSignals()

    def __init__(self, layoutDir="./layout"):
        DisplayControls.instance = self
        self.layoutDir = layoutDir
        saved = SettingsManager.Get(SETTINGS_KEY, {}) or {}
        # Layout folders outside of layout/, added by the user
        self.addedDirs = [str(d) for d in saved.get("dirs") or []]
        self.FindFolders()
        self.folderValues = {
            str(k): v is not False for k, v in (saved.get("folders") or {}).items()
        }
        self.groupValues = {}
        for k, v in (saved.get("groups") or {}).items():
            name = NormalizeGroupName(k)
            if name:
                self.groupValues[name] = v is not False
        self.Export()

    # =====================================================
    # STATE
    # =====================================================
    def State(self):
        return BuildState(self.folders, self.folderValues, self.groupValues)

    def FindFolders(self):
        self.folders = LayoutFolders(self.layoutDir, *self.addedDirs)
        # Those only in the added folders: the window lists them apart
        self.addedFolders = set(self.folders) - set(LayoutFolders(self.layoutDir))

    def RefreshFolders(self):
        self.FindFolders()
        self.Export()

    def SetAddedDir(self, path, added=True):
        """Adds a layout folder outside of layout/ (or a folder of them), or
        takes it out. It stays where it is: its layouts are shown and hidden
        by their folder's name, like the others."""
        path = os.path.abspath(path)
        self.addedDirs = [d for d in self.addedDirs if d != path] + [path] * added
        self.FindFolders()
        self._Save()

    def _Save(self):
        # Only switched folders are saved: new layouts start out shown
        SettingsManager.Set(
            SETTINGS_KEY,
            {
                "folders": {k: v for k, v in self.folderValues.items() if v is False},
                "groups": self.groupValues,
                "dirs": self.addedDirs,
            },
        )
        self.Export()

    def Export(self):
        StateManager.Set("display", self.State())
        DisplayControls.signals.changed.emit()

    # =====================================================
    # SHOWING AND HIDING
    # =====================================================
    def Set(self, kind, name, action):
        """Shows, hides or toggles a folder or group. Returns its name and
        whether it's shown, or an error code."""
        action = NormalizeAction(action)
        if action is None:
            return {"error": "UNKNOWN_ACTION"}
        if kind == KIND_FOLDER:
            folder = MatchFolder(name, self.folders)
            if folder is None:
                return {"error": "NO_FOLDER"}
            shown = Resolve(action, self.folderValues.get(folder, True))
            self.folderValues[folder] = shown
            self._Save()
            return {"kind": kind, "name": folder, "shown": shown}
        if kind == KIND_GROUP:
            group = NormalizeGroupName(name)
            if not group:
                return {"error": "NO_GROUP"}
            # A group that isn't known yet is added: a Stream Deck can hide
            # it before a layout using it has been opened
            shown = Resolve(action, self.groupValues.get(group, True))
            self.groupValues[group] = shown
            self._Save()
            return {"kind": kind, "name": group, "shown": shown}
        return {"error": "UNKNOWN_KIND"}

    def Get(self, kind, name):
        if kind == KIND_FOLDER:
            folder = MatchFolder(name, self.folders)
            if folder is None:
                return {"error": "NO_FOLDER"}
            return {"kind": kind, "name": folder, "shown": self.folderValues.get(folder, True)}
        if kind == KIND_GROUP:
            group = NormalizeGroupName(name)
            if group not in self.groupValues:
                return {"error": "NO_GROUP"}
            return {"kind": kind, "name": group, "shown": self.groupValues[group]}
        return {"error": "UNKNOWN_KIND"}

    def AllShown(self):
        state = self.State()
        return all(state["folders"].values()) and all(state["groups"].values())

    def SetAll(self, action):
        """Shows or hides every folder and group. Toggle hides everything if
        everything is shown, otherwise shows everything."""
        action = NormalizeAction(action)
        if action is None:
            return {"error": "UNKNOWN_ACTION"}
        if action == ACTION_TOGGLE:
            action = ACTION_HIDE if self.AllShown() else ACTION_SHOW
        shown = action == ACTION_SHOW
        for folder in set(self.folders) | set(self.folderValues):
            self.folderValues[folder] = shown
        for group in self.groupValues:
            self.groupValues[group] = shown
        self._Save()
        return {"kind": "all", "shown": shown}

    # =====================================================
    # GROUPS
    # =====================================================
    def AddGroups(self, groups):
        """Adds the groups a layout uses (shown) if they aren't known yet."""
        added = False
        for name in groups or []:
            group = NormalizeGroupName(name)
            if group and group not in self.groupValues:
                self.groupValues[group] = True
                added = True
        if added:
            self._Save()

    def RemoveGroup(self, name):
        group = NormalizeGroupName(name)
        if group in self.groupValues:
            del self.groupValues[group]
            self._Save()


def DisplayURL(path):
    port = SettingsManager.Get("general.webserver_port", 5500)
    return f"http://127.0.0.1:{port}{QUrl.toPercentEncoding(path, b'/').data().decode()}"


class _TileButton(QToolButton):
    """A tile's eye and name, drawn here: the name's letters in the middle
    with the eye (a font's line isn't even around them), cut short with …
    when it doesn't fit, then whole in the tooltip"""

    def __init__(self, name):
        super().__init__()
        self.name = name
        self.setCheckable(True)
        self.setText(name)
        # As wide as the tile lets it be, whatever the name's length
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def Room(self):
        return self.width() - 2 * TILE_PADDING - self.iconSize().width() - TILE_GAP

    def Wanted(self):
        """The width its whole name fits in"""
        self.ensurePolished()
        return self.width() - self.Room() + self.fontMetrics().horizontalAdvance(self.name) + 1

    def resizeEvent(self, event):
        super().resizeEvent(event)
        fits = self.fontMetrics().horizontalAdvance(self.name) <= self.Room()
        self.setToolTip("" if fits else self.name)

    def paintEvent(self, event):
        painter = QPainter(self)
        size = self.iconSize()
        self.icon().paint(
            painter, QRect(QPoint(TILE_PADDING, round((self.height() - size.height()) / 2)), size)
        )
        colors = Theme.Colors()
        painter.setPen(colors["text" if self.isChecked() else "muted"])
        metrics = self.fontMetrics()
        painter.drawText(
            QPointF(
                TILE_PADDING + size.width() + TILE_GAP,
                # By the small letters, which folder names are made of
                round(self.height() / 2 + metrics.xHeight() / 2),
            ),
            metrics.elidedText(self.name, Qt.TextElideMode.ElideRight, max(0, self.Room())),
        )


class DisplayTile(QFrame):
    """A layout folder or group: a button that shows or hides it, with an eye
    and its name (cut short with … and whole in the tooltip when it doesn't
    fit), and one with its links for a Stream Deck."""

    def __init__(self, kind, name):
        super().__init__()
        self.kind = kind
        self.name = name
        self.setObjectName("displayTile")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.toggle = _TileButton(name)
        self.toggle.clicked.connect(
            lambda shown: DisplayControls.instance.Set(
                kind, name, ACTION_SHOW if shown else ACTION_HIDE
            )
        )
        layout.addWidget(self.toggle, 1)

        self.links = QToolButton()
        self.links.setIcon(ThemedIcon("./assets/icons/link.svg"))
        self.links.setToolTip(QApplication.translate("app", "Links for a Stream Deck"))
        self.links.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.links.setMenu(LinksMenu(self.links, kind, name))
        layout.addWidget(self.links)

    def Wanted(self):
        return self.toggle.Wanted() + self.links.sizeHint().width()

    def SetShown(self, shown):
        self.toggle.setChecked(shown)
        self.toggle.setIcon(
            ThemedIcon("./assets/icons/eye.svg" if shown else "./assets/icons/eye_off.svg")
        )
        # The tile's own look follows (see the widget's style sheet)
        self.setProperty("shown", shown)
        self.style().unpolish(self)
        self.style().polish(self)


def LinksMenu(parent, kind=None, name=None):
    """The links that show, hide or toggle a folder or group (everything
    without one), and what else can be done with a group"""
    menu = QMenu(parent)
    base = f"/display/{kind}/{name}" if kind else "/display/all"
    for action, label in (
        (ACTION_TOGGLE, QApplication.translate("app", "Copy Toggle Link")),
        (ACTION_SHOW, QApplication.translate("app", "Copy Show Link")),
        (ACTION_HIDE, QApplication.translate("app", "Copy Hide Link")),
    ):
        menu.addAction(
            label,
            lambda url=DisplayURL(f"{base}/{action}"): QApplication.clipboard().setText(url),
        )
    if kind:
        menu.addAction(
            QApplication.translate("app", "Copy State Link"),
            lambda url=DisplayURL(base): QApplication.clipboard().setText(url),
        )
    if kind == KIND_GROUP:
        menu.addSeparator()
        menu.addAction(
            QApplication.translate("app", "Copy Layout URL Parameter"),
            lambda: QApplication.clipboard().setText(f"?display={name}"),
        )
        menu.addAction(
            QApplication.translate("app", "Remove Group"),
            lambda: DisplayControls.instance.RemoveGroup(name),
        )
    return menu


@PartStyle()
def _Style(colors, r):
    c = {k: v.name() for k, v in colors.items()}
    return f"""
        QWidget#displayControlsBody {{ background: transparent; }}
        QLabel#displayHeading, QLabel#displayStatus {{ color: {c["muted"]}; }}
        QFrame#displayTile {{ border: 1px solid {c["border"]}; border-radius: {r}px; }}
        QFrame#displayTile[shown="true"] {{
            border-color: {c["accent"]}; background: {c["accentSoft"]};
        }}
        QFrame#displayTile QToolButton {{
            border: none; background: transparent; padding: 5px 6px; color: {c["muted"]};
            text-align: left;
        }}
        QFrame#displayTile QToolButton:checked {{ color: {c["text"]}; }}
        QFrame#displayTile QToolButton::menu-indicator {{ image: none; }}
    """


class DisplayControlsWidget(QDockWidget):
    # Tiles in a row, for the width it has
    columns = 1

    def __init__(self, *args):
        super().__init__(*args)
        self.setWindowTitle(QApplication.translate("app", "Display Controls"))
        self.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)

        contents = QWidget()
        contents.setObjectName("displayControls")
        layout = QVBoxLayout(contents)
        self.setWidget(contents)

        # How much is shown, and everything at once
        top = QHBoxLayout()
        top.setSpacing(6)
        layout.addLayout(top)
        self.dot = QLabel()
        self.dot.setFixedSize(8, 8)
        top.addWidget(self.dot)
        self.summary = QLabel()
        font = self.summary.font()
        font.setBold(True)
        self.summary.setFont(font)
        top.addWidget(self.summary, 1)
        self.btShowAll = QPushButton(QApplication.translate("app", "Show All"))
        self.btShowAll.clicked.connect(lambda: DisplayControls.instance.SetAll(ACTION_SHOW))
        top.addWidget(self.btShowAll)
        self.btHideAll = QPushButton(QApplication.translate("app", "Hide All"))
        self.btHideAll.clicked.connect(lambda: DisplayControls.instance.SetAll(ACTION_HIDE))
        top.addWidget(self.btHideAll)
        self.btRefresh = QPushButton()
        self.btRefresh.setIcon(ThemedIcon("./assets/icons/refresh.svg"))
        self.btRefresh.setToolTip(QApplication.translate("app", "Look for New Layout Folders"))
        self.btRefresh.clicked.connect(lambda: DisplayControls.instance.RefreshFolders())
        top.addWidget(self.btRefresh)
        self.btImport = QPushButton()
        self.btImport.setIcon(ThemedIcon("./assets/icons/plus.svg"))
        self.btImport.setToolTip(
            QApplication.translate("app", "Layout Folders Outside of HyperDrive's layout Folder")
        )
        self.btImport.setMenu(QMenu(self.btImport))
        self.btImport.menu().aboutToShow.connect(self.BuildImportMenu)
        top.addWidget(self.btImport)

        self.filter = SearchField(QApplication.translate("app", "Filter layouts and groups"))
        self.filter.textChanged.connect(self.ApplyFilter)
        layout.addWidget(self.filter)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(scroll, 1)
        body = QWidget()
        body.setObjectName("displayControlsBody")
        scroll.setWidget(body)
        # Right click outside a tile: the links for everything
        body.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        body.customContextMenuRequested.connect(
            lambda pos: LinksMenu(body).exec(body.mapToGlobal(pos))
        )
        sections = QVBoxLayout(body)
        sections.setContentsMargins(0, 0, 0, 0)
        sections.setSpacing(6)

        # {kind: (heading, grid, {name: tile})}
        self.sections = {}
        for kind, title, tip in (
            (
                KIND_GROUP,
                QApplication.translate("app", "Groups"),
                QApplication.translate(
                    "app",
                    "Layouts with ?display=<group> in their URL are also hidden with their group",
                ),
            ),
            (
                SECTION_ADDED,
                QApplication.translate("app", "Added Layouts"),
                QApplication.translate("app", "From the layout folders added with +"),
            ),
            (KIND_FOLDER, QApplication.translate("app", "Layouts"), ""),
        ):
            row = QHBoxLayout()
            sections.addLayout(row)
            heading = QLabel()
            heading.setObjectName("displayHeading")
            heading.setToolTip(tip)
            row.addWidget(heading, 1)
            if kind == KIND_GROUP:
                self.btAddGroup = QToolButton()
                self.btAddGroup.setText(QApplication.translate("app", "Group"))
                self.btAddGroup.setIcon(ThemedIcon("./assets/icons/plus.svg"))
                self.btAddGroup.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
                self.btAddGroup.setToolTip(QApplication.translate("app", "Add Group"))
                self.btAddGroup.clicked.connect(self.StartGroup)
                row.addWidget(self.btAddGroup)
                self.groupName = QLineEdit()
                self.groupName.setPlaceholderText(QApplication.translate("app", "New group"))
                self.groupName.returnPressed.connect(self.AddGroup)
                self.groupName.editingFinished.connect(self.groupName.hide)
                self.groupName.hide()
                sections.addWidget(self.groupName)
            grid = QGridLayout()
            grid.setSpacing(6)
            sections.addLayout(grid)
            sections.addSpacing(6)
            self.sections[kind] = (heading, title, grid, {})
        sections.addStretch()

        self.status = QLabel(
            QApplication.translate("app", "Hidden layouts stay hidden after a restart.")
        )
        self.status.setObjectName("displayStatus")
        layout.addWidget(self.status)

        DisplayControls.signals.changed.connect(self.Update)
        self.Update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.Columns() != self.columns:
            self.ApplyFilter()

    def TileWidth(self):
        """As wide as the longest name needs, so that every one can be read"""
        tiles = [tile for *_, tiles in self.sections.values() for tile in tiles.values()]
        return max((tile.Wanted() for tile in tiles), default=1)

    def Columns(self):
        spacing = self.sections[KIND_FOLDER][2].spacing()
        return max(1, (self.widget().width() + spacing) // (self.TileWidth() + spacing))

    def showEvent(self, event):
        # The theme may have changed while this was closed
        self.Update()
        super().showEvent(event)

    # =====================================================
    # TILES
    # =====================================================
    def Update(self):
        controls = DisplayControls.instance
        if controls is None:
            return
        state = controls.State()
        added = {f: v for f, v in state["folders"].items() if f in controls.addedFolders}
        own = {f: v for f, v in state["folders"].items() if f not in added}
        for kind, values in (
            (KIND_GROUP, state["groups"]),
            (SECTION_ADDED, added),
            (KIND_FOLDER, own),
        ):
            heading, title, _grid, tiles = self.sections[kind]
            heading.setText(f"{title.upper()}  {len(values)}")
            heading.setVisible(kind != SECTION_ADDED or bool(values))
            for name in list(tiles):
                if name not in values:
                    tiles.pop(name).deleteLater()
            for name, shown in values.items():
                if name not in tiles:
                    tiles[name] = DisplayTile(
                        KIND_GROUP if kind == KIND_GROUP else KIND_FOLDER, name
                    )
                tiles[name].SetShown(shown)
        values = list(state["groups"].values()) + list(state["folders"].values())
        shown = sum(values)
        self.summary.setText(
            QApplication.translate("app", "Everything shown")
            if shown == len(values)
            else QApplication.translate("app", "{0} of {1} shown").format(shown, len(values))
        )
        colors = Theme.Colors()
        color = (
            STATUS_OK_COLOR
            if shown == len(values)
            else colors["accent" if shown else "muted"].name()
        )
        self.dot.setStyleSheet(f"background: {color}; border-radius: 4px;")
        self.ApplyFilter()

    def ApplyFilter(self):
        """Lays out the tiles the filter leaves, by name"""
        text = self.filter.text().strip().lower()
        self.columns = self.Columns()
        width = min(self.TileWidth(), self.widget().width())
        for _heading, _title, grid, tiles in self.sections.values():
            while grid.count():
                grid.takeAt(0)
            # Columns as wide as the longest name, and what's left after them
            for column in range(max(self.columns, grid.columnCount()) + 1):
                grid.setColumnMinimumWidth(column, width if column < self.columns else 0)
                grid.setColumnStretch(column, int(column == self.columns))
            index = 0
            for name in sorted(tiles, key=str.lower):
                tiles[name].setVisible(text in name.lower())
                if text in name.lower():
                    grid.addWidget(tiles[name], index // self.columns, index % self.columns)
                    index += 1

    def BuildImportMenu(self):
        menu = self.btImport.menu()
        menu.clear()
        menu.addAction(QApplication.translate("app", "Add a Layout Folder..."), self.ImportFolder)
        if DisplayControls.instance.addedDirs:
            menu.addSeparator()
        for path in DisplayControls.instance.addedDirs:
            menu.addAction(
                QApplication.translate("app", "Remove {0}").format(path),
                lambda path=path: DisplayControls.instance.SetAddedDir(path, False),
            )

    def ImportFolder(self, source=None):
        """Adds a layout folder picked by the user, where it is"""
        title = QApplication.translate("app", "Add a Layout Folder")
        source = source or QFileDialog.getExistingDirectory(self, title)
        if not source:
            return
        if not LayoutFolders("", source):
            QMessageBox.warning(
                self,
                title,
                QApplication.translate("app", "That folder has no layout page (.html) in it."),
            )
            return
        DisplayControls.instance.SetAddedDir(source)

    # =====================================================
    # GROUPS
    # =====================================================
    def StartGroup(self):
        self.groupName.show()
        self.groupName.setFocus()

    def AddGroup(self):
        name = NormalizeGroupName(self.groupName.text())
        if name:
            DisplayControls.instance.AddGroups([name])
        self.groupName.clear()
        self.groupName.hide()
