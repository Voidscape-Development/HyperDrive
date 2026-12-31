import os
import shutil
import uuid
from urllib.parse import quote

from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .ColorButton import ColorButton
from .DisplayControls import DisplayURL
from .SettingsManager import SettingsManager
from .StateManager import StateManager
from .Theme import LevelButton, ThemedIcon

PRESETS_KEY = "lower_third.presets"
# Where the pictures picked for lower thirds are copied, so layouts can load them
IMAGES_DIR = "./user_data/lower_third"
# One lower third can be on screen in each
POSITIONS = ("left", "center", "right")
STYLES = ("default", "solid", "minimal")
# What a lower third has, with what it is without it
FIELDS = {
    "title": "",
    "subtitle": "",
    "seconds": 0,
    "position": "left",
    "style": "default",
    "color": "",
    "image": "",
    "loop": False,
}
# For a lower third that stays until it's hidden, in the playlist
PLAYLIST_SECONDS = 8
# Width of the columns after the title and subtitle, which share the rest
WIDTHS = {"position": 90, "style": 90, "seconds": 110, "loop": 44, "show": 72}


def Tokens():
    """What the layout fills in the text with ({p1}...), as (name, token).
    layout/lower_third/index.js has what each one is."""
    return [
        (QApplication.translate("app", "Player 1"), "p1"),
        (QApplication.translate("app", "Player 2"), "p2"),
        (QApplication.translate("app", "Player 1's Score"), "score1"),
        (QApplication.translate("app", "Player 2's Score"), "score2"),
        (QApplication.translate("app", "Phase"), "phase"),
        (QApplication.translate("app", "Match"), "match"),
        (QApplication.translate("app", "Best Of"), "best_of"),
        (QApplication.translate("app", "Tournament"), "tournament"),
        (QApplication.translate("app", "Event"), "event"),
        (QApplication.translate("app", "Commentator 1"), "c1"),
        (QApplication.translate("app", "Commentator 2"), "c2"),
    ]


def Labels():
    """The names of the positions and styles, and of the columns"""
    tr = QApplication.translate
    return {
        "left": tr("app", "Left"),
        "center": tr("app", "Center"),
        "right": tr("app", "Right"),
        "default": tr("app", "Card"),
        "solid": tr("app", "Solid"),
        "minimal": tr("app", "Text Only"),
        "title": tr("app", "Title"),
        "subtitle": tr("app", "Subtitle"),
        "position": tr("app", "Position"),
        "style": tr("app", "Style"),
        "seconds": tr("app", "Duration"),
        "loop": tr("app", "Loop"),
    }


def Card(values):
    """A lower third from what a client or the settings gave: every field,
    of the right kind"""
    card = {key: type(default)(values.get(key) or default) for key, default in FIELDS.items()}
    card["title"], card["subtitle"] = card["title"].strip(), card["subtitle"].strip()
    card["seconds"] = max(card["seconds"], 0)
    if card["position"] not in POSITIONS:
        card["position"] = "left"
    if card["style"] not in STYLES:
        card["style"] = "default"
    if card["color"] and not card["color"].startswith("#"):
        card["color"] = "#" + card["color"]
    card["id"] = str(values.get("id") or uuid.uuid4().hex[:8])
    return card


def Name(card):
    return " — ".join(filter(None, (card["title"], card["subtitle"])))


class CueRow(QWidget):
    """A lower third of the list: its text and options, edited in place, and
    the button that shows and hides it."""

    def __init__(self, cue, owner: "LowerThirdWidget"):
        super().__init__()
        self.id = cue["id"]
        self.owner = owner
        labels = Labels()
        row = QHBoxLayout(self)
        row.setContentsMargins(2, 3, 2, 3)

        def Edit(key, value):
            owner.Edit(self.id, {key: value}, self)

        # Lets the mouse through to the list, which drags the row
        grip = QLabel()
        grip.setPixmap(ThemedIcon("assets/icons/grip.svg").pixmap(16, 16))
        grip.setToolTip(QApplication.translate("app", "Drag to Move"))
        grip.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(grip)

        # Saved when it's done being typed, so text half typed isn't shown
        self.texts = {}
        for key in ("title", "subtitle"):
            edit = self.texts[key] = QLineEdit(cue[key])
            edit.setPlaceholderText(labels[key])
            edit.editingFinished.connect(lambda key=key, edit=edit: Edit(key, edit.text().strip()))
            row.addWidget(edit, 1)

        self.imageBt = QToolButton()
        LevelButton(self.imageBt)
        self.imageBt.clicked.connect(self.PickImage)
        self.imageBt.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.imageBt.customContextMenuRequested.connect(lambda: Edit("image", ""))
        self.SetImage(cue["image"])
        row.addWidget(self.imageBt)

        for key, values in (("position", POSITIONS), ("style", STYLES)):
            combo = QComboBox()
            for value in values:
                combo.addItem(labels[value], value)
            combo.setCurrentIndex(values.index(cue[key]))
            combo.setToolTip(labels[key])
            combo.setFixedWidth(WIDTHS[key])
            combo.currentIndexChanged.connect(
                lambda _, key=key, combo=combo: Edit(key, combo.currentData())
            )
            row.addWidget(combo)

        color = ColorButton(color=None)
        LevelButton(color)
        color.setColor(cue["color"] or None)
        color.setToolTip(
            QApplication.translate("app", "Its color (right-click: the layout theme's accent)")
        )
        color.colorChanged.connect(lambda value: Edit("color", value or ""))
        row.addWidget(color)

        seconds = QSpinBox()
        seconds.setRange(0, 600)
        seconds.setSuffix(" s")
        seconds.setSpecialValueText(QApplication.translate("app", "Until hidden"))
        seconds.setValue(cue["seconds"])
        seconds.setToolTip(
            QApplication.translate("app", "How long it stays on screen (0: until it's hidden)")
        )
        seconds.setFixedWidth(WIDTHS["seconds"])
        seconds.valueChanged.connect(lambda value: Edit("seconds", value))
        row.addWidget(seconds)

        loop = QCheckBox()
        loop.setChecked(cue["loop"])
        loop.setToolTip(QApplication.translate("app", "In the playlist (Play Loop)"))
        loop.setFixedWidth(WIDTHS["loop"])
        loop.toggled.connect(lambda on: Edit("loop", on))
        row.addWidget(loop)

        self.showBt = QPushButton()
        self.showBt.setCheckable(True)
        self.showBt.setFixedWidth(WIDTHS["show"])
        self.showBt.clicked.connect(lambda: (owner.Toggle(owner.Find(self.id)), owner.Refresh()))
        row.addWidget(self.showBt)

        delete = QToolButton()
        delete.setIcon(ThemedIcon("assets/icons/cancel.svg"))
        delete.setToolTip(QApplication.translate("app", "Delete"))
        LevelButton(delete)
        delete.clicked.connect(lambda: owner.Delete(self.id))
        row.addWidget(delete)
        self.SetLive(False)

    def SetLive(self, live):
        self.showBt.setChecked(live)
        self.showBt.setText(
            QApplication.translate("app", "Hide") if live else QApplication.translate("app", "Show")
        )

    def SetImage(self, path):
        self.imageBt.setIcon(
            QIcon(path) if path and os.path.isfile(path) else ThemedIcon("assets/icons/upload.svg")
        )
        self.imageBt.setToolTip(
            QApplication.translate("app", "A picture on it: a logo, an avatar (right-click: none)")
        )

    def PickImage(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            QApplication.translate("app", "A Picture for the Lower Third"),
            "",
            QApplication.translate("app", "Images") + " (*.png *.jpg *.jpeg *.webp *.svg *.gif)",
        )
        if path:
            self.owner.Edit(self.id, {"image": self.owner.ImportImage(path)}, self)


class LowerThirdWidget(QDockWidget):
    """The lower thirds the lower_third layout shows: a list where each has
    its text, picture, position, style and duration, and is shown and hidden
    by its own button. One can be on screen in each position
    (lower_third.active.<position>), until it's hidden or its time is up. The
    layout fills in the tokens in the text. The playlist shows the ones in
    the loop one after the other. Links, the Stream Deck and socket.io
    clients go through Run(), and the web dashboard also edits the list."""

    instance: "LowerThirdWidget" = None

    def __init__(self, *args):
        super().__init__(*args)
        LowerThirdWidget.instance = self
        self.setWindowTitle(QApplication.translate("app", "Lower Third"))
        self.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)

        contents = QWidget()
        layout = QVBoxLayout(contents)
        self.setWidget(contents)

        # What's on screen, and what acts on all of them
        top = QHBoxLayout()
        layout.addLayout(top)
        self.status = QLabel()
        top.addWidget(self.status, 1)
        self.playBt = QPushButton(QApplication.translate("app", "Play Loop"))
        self.playBt.setCheckable(True)
        self.playBt.setToolTip(
            QApplication.translate(
                "app",
                "Shows the lower thirds with Loop checked one after the other, each for its "
                "duration, until it's stopped",
            )
        )
        self.playBt.clicked.connect(lambda on: self.Play() if on else self.StopPlaying())
        top.addWidget(self.playBt)
        self.hideBt = QPushButton(QApplication.translate("app", "Hide All"))
        self.hideBt.clicked.connect(lambda: self.Hide())
        top.addWidget(self.hideBt)

        # The columns' names, over the rows
        labels = Labels()
        header = QHBoxLayout()
        header.setContentsMargins(26, 0, 2, 0)
        layout.addLayout(header)
        side = QPushButton("X").sizeHint().height()
        for key, width in (
            ("title", 0),
            ("subtitle", 0),
            ("", side),
            ("position", WIDTHS["position"]),
            ("style", WIDTHS["style"]),
            ("", side),
            ("seconds", WIDTHS["seconds"]),
            ("loop", WIDTHS["loop"]),
            ("", WIDTHS["show"]),
            ("", side),
        ):
            label = QLabel(labels.get(key, ""))
            label.setEnabled(False)
            if width:
                label.setFixedWidth(width)
            header.addWidget(label, 0 if width else 1)

        # Dragged by their grip to reorder them
        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        # Once the drop is over. A list moves its rows or takes one out and
        # puts it back, depending on Qt's version
        self.building = False
        for signal in (self.list.model().rowsMoved, self.list.model().rowsInserted):
            signal.connect(lambda *_: self.building or QTimer.singleShot(0, self.Reordered))
        layout.addWidget(self.list, 1)

        bottom = QHBoxLayout()
        layout.addLayout(bottom)
        addBt = QPushButton(QApplication.translate("app", "Add"))
        addBt.setIcon(ThemedIcon("assets/icons/plus.svg"))
        addBt.clicked.connect(lambda: self.Add())
        bottom.addWidget(addBt)

        # Adds a token to the text being typed, or last typed in
        self.lastText = None
        QApplication.instance().focusChanged.connect(self.FocusChanged)
        tokenBt = QToolButton()
        tokenBt.setText("{ }")
        tokenBt.setToolTip(
            QApplication.translate(
                "app", "Insert a value that follows the scoreboard, e.g. Player 1's name"
            )
        )
        tokenBt.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        tokenBt.setPopupMode(QToolButton.InstantPopup)
        tokenBt.setMenu(QMenu(tokenBt))
        for name, token in Tokens():
            tokenBt.menu().addAction(f"{name}  {{{token}}}").triggered.connect(
                lambda _=False, token=token: self.InsertToken(token)
            )
        bottom.addWidget(tokenBt)
        bottom.addStretch()

        # Hides a position's when its time is up, or shows the playlist's
        # next. Here rather than in the layout, so every page showing it
        # hides together and one loaded later doesn't show it again
        self.timers = {}
        for position in POSITIONS:
            timer = self.timers[position] = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(lambda position=position: self.TimeUp(position))

        self.shown = 0
        self.playing = False
        # The position the playlist's lower third is in
        self.playPosition = None
        self.active = dict.fromkeys(POSITIONS)
        self.cues = [Card(p) for p in SettingsManager.Get(PRESETS_KEY, [])]
        self.Rebuild()
        self.Save()
        # None is left on screen from the last time HyperDrive ran
        StateManager.Set("lower_third.active", {})
        self.Hide()

    # =====================================================
    # THE LIST
    # =====================================================
    def Rows(self):
        return [self.list.itemWidget(self.list.item(i)) for i in range(self.list.count())]

    def Rebuild(self):
        self.lastText = None
        self.building = True
        self.list.clear()
        for cue in self.cues:
            row = CueRow(cue, self)
            item = QListWidgetItem(self.list)
            item.setData(Qt.ItemDataRole.UserRole, cue["id"])
            item.setSizeHint(row.sizeHint())
            self.list.setItemWidget(item, row)
        self.building = False
        self.Refresh()

    def Refresh(self):
        """What's on screen, in the rows' buttons and the status"""
        live = {card["id"] for card in self.active.values() if card}
        for row in self.Rows():
            row.SetLive(row.id in live)
        labels = Labels()
        shown = [f"{labels[p]}: {Name(c)}" for p, c in self.active.items() if c]
        self.status.setText(
            QApplication.translate("app", "On screen: {0}").format("  ·  ".join(shown))
            if shown
            else QApplication.translate("app", "Nothing on screen")
        )
        self.hideBt.setEnabled(bool(shown))
        self.playBt.setChecked(self.playing)

    def Named(self):
        """The list, each with its name: the title and subtitle"""
        return [{**cue, "name": Name(cue)} for cue in self.cues]

    def Save(self):
        StateManager.Set("lower_third.presets", self.Named())
        if SettingsManager.Get(PRESETS_KEY, []) != self.cues:
            SettingsManager.Set(PRESETS_KEY, [dict(cue) for cue in self.cues])

    def Find(self, preset):
        """One of the list by its id, its number (from 1) or its name,
        whatever the case"""
        preset = str(preset).strip()
        byId = next((cue for cue in self.cues if cue["id"] == preset), None)
        if byId or not (preset.isdigit() and 0 < int(preset) <= len(self.cues)):
            return byId or next(
                (cue for cue in self.cues if Name(cue).lower() == preset.lower()), None
            )
        return self.cues[int(preset) - 1]

    def Add(self, values=None):
        """Adds a lower third, and returns it"""
        cue = Card({**(values or {}), "id": None})
        self.cues.append(cue)
        self.Rebuild()
        self.Save()
        if values is None:
            self.Rows()[-1].texts["title"].setFocus()
        return cue

    def Edit(self, preset, changes, row=None):
        """Changes fields of one of the list. If it's on screen, that one
        follows, or leaves when its position changed. row is the row it was
        changed in, which already shows it. False without it."""
        cue = self.Find(preset)
        if cue is None:
            return False
        new = Card({**cue, **{k: v for k, v in changes.items() if k in FIELDS}})
        if new == cue:
            return True
        self.cues[self.cues.index(cue)] = new
        self.Save()
        for position, card in self.active.items():
            if card and card["id"] == new["id"]:
                if position == new["position"]:
                    self.SetActive(position, {**new, "key": card["key"]})
                else:
                    self.HidePosition(position)
        if row is None:
            self.Rebuild()
        elif "image" in changes:
            row.SetImage(new["image"])
        return True

    def Delete(self, preset):
        cue = self.Find(preset)
        if cue is None:
            return False
        self.cues.remove(cue)
        self.Rebuild()
        self.Save()
        return True

    def Reordered(self):
        """The rows were dragged: the list takes their order"""
        order = [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]
        if sorted(order) != sorted(cue["id"] for cue in self.cues):
            return
        self.cues.sort(key=lambda cue: order.index(cue["id"]))
        # A moved row loses its widget
        self.Rebuild()
        self.Save()

    def ImportImage(self, path):
        """Copies a picture where layouts can load it, and returns its path
        from HyperDrive's folder"""
        os.makedirs(IMAGES_DIR, exist_ok=True)
        name = f"{uuid.uuid4().hex[:8]}_{os.path.basename(path)}"
        shutil.copyfile(path, f"{IMAGES_DIR}/{name}")
        return f"{IMAGES_DIR.removeprefix('./')}/{name}"

    # =====================================================
    # TOKENS
    # =====================================================
    def FocusChanged(self, old, new):
        if isinstance(new, QLineEdit) and isinstance(new.parent(), CueRow):
            self.lastText = new

    def InsertToken(self, token):
        if self.lastText is not None:
            self.lastText.insert(f"{{{token}}}")
            self.lastText.editingFinished.emit()

    # =====================================================
    # SHOWING AND HIDING
    # =====================================================
    def SetActive(self, position, card):
        self.active[position] = card
        StateManager.Set(f"lower_third.active.{position}", card)
        self.Refresh()

    def Show(self, card):
        """Shows a lower third in its position, instead of the one there.
        By hand: the playlist stops if that's where its own is. False when
        it has no text."""
        if not (card["title"] or card["subtitle"]):
            return False
        if self.playing and card["position"] == self.playPosition:
            self.SetPlaying(False)
        self._Show(card)
        return True

    def _Show(self, card):
        # A new key each time, which the layout animates it in for: changes
        # to the one on screen keep theirs
        self.shown += 1
        position = card["position"]
        self.timers[position].stop()
        if card["seconds"]:
            self.timers[position].start(card["seconds"] * 1000)
        self.SetActive(position, {**card, "key": self.shown})

    def IsUp(self, card):
        active = self.active[card["position"]]
        return active is not None and active["id"] == card["id"]

    def Toggle(self, card):
        return self.HidePosition(card["position"]) if self.IsUp(card) else self.Show(card)

    def HidePosition(self, position):
        """Hides the lower third in a position, and stops the playlist if
        it's its own"""
        if self.playing and position == self.playPosition:
            self.SetPlaying(False)
        self.timers[position].stop()
        self.SetActive(position, None)
        return True

    def Hide(self):
        """Hides them all, and stops the playlist"""
        self.SetPlaying(False)
        for position in POSITIONS:
            self.HidePosition(position)

    def TimeUp(self, position):
        if self.playing and position == self.playPosition:
            self.Next()
        else:
            self.HidePosition(position)

    # =====================================================
    # PLAYLIST
    # =====================================================
    def SetPlaying(self, playing):
        self.playing = playing
        if not playing:
            self.playPosition = None
        StateManager.Set("lower_third.playing", playing)
        self.Refresh()

    def Play(self):
        """Starts the playlist from its first lower third. False without any."""
        self.SetPlaying(bool(self.Looped()))
        self.playIndex = -1
        if self.playing:
            self.Next()
        return self.playing

    def StopPlaying(self):
        """Stops the playlist and hides its lower third"""
        position = self.playPosition
        self.SetPlaying(False)
        if position:
            self.HidePosition(position)

    def Looped(self):
        """The playlist: the ones with Loop checked that have text"""
        return [cue for cue in self.cues if cue["loop"] and (cue["title"] or cue["subtitle"])]

    def Next(self):
        """Shows the playlist's next lower third in its position, for its
        duration or PLAYLIST_SECONDS, and hides the last one if it was in
        another"""
        looped = self.Looped()
        if not looped:
            return self.StopPlaying()
        self.playIndex = (self.playIndex + 1) % len(looped)
        cue = looped[self.playIndex]
        seconds = cue["seconds"] or PLAYLIST_SECONDS
        if len(looped) == 1 and self.IsUp(cue):
            # The only one stays, rather than leave and come back
            return self.timers[cue["position"]].start(seconds * 1000)
        last, self.playPosition = self.playPosition, cue["position"]
        if last and last != self.playPosition:
            self.timers[last].stop()
            self.SetActive(last, None)
        self._Show({**cue, "seconds": seconds})

    # =====================================================
    # WEB ACTIONS
    # =====================================================
    def State(self):
        return {"active": self.active, "playing": self.playing, "presets": self.Named()}

    def Run(self, action, preset=None, values=None):
        """show, hide or toggle, for a web action. What: one of the list
        (preset: its id, its number from 1 or its name), else the lower
        third in values, when it has text. toggle hides it if it's on
        screen and shows it otherwise. hide without either hides
        values["position"]'s, or all of them. playlist-on and playlist-off
        start and stop the playlist, and playlist does the one that applies.
        Returns an error and its HTTP status, or None."""
        values = {k: v for k, v in (values or {}).items() if v is not None}
        if action in ("playlist", "playlist-on", "playlist-off"):
            on = not self.playing if action == "playlist" else action == "playlist-on"
            if on == self.playing:
                return None
            if not on:
                return self.StopPlaying()
            return None if self.Play() else ("NOTHING_TO_SHOW", 400)
        if action not in ("show", "hide", "toggle"):
            return "UNKNOWN_ACTION", 400
        card = None
        if preset is not None:
            card = self.Find(preset)
            if card is None:
                return "UNKNOWN_PRESET", 404
        elif values.get("title") or values.get("subtitle"):
            # The same text is the same lower third, to toggle it
            card = Card(values)
            card["id"] = "text:" + Name(card)
        if card is None:
            if action == "show" or (action == "toggle" and not any(self.active.values())):
                return "NOTHING_TO_SHOW", 400
            if values.get("position") in POSITIONS:
                self.HidePosition(values["position"])
            else:
                self.Hide()
        elif action == "hide" or (action == "toggle" and self.IsUp(card)):
            if self.IsUp(card):
                self.HidePosition(card["position"])
        elif not self.Show(card):
            return "NOTHING_TO_SHOW", 400

    def contextMenuEvent(self, event):
        """A lower third's links, for a Stream Deck's Website action and the like"""
        item = self.list.itemAt(self.list.viewport().mapFromGlobal(event.globalPos()))
        menu = QMenu(self)

        def Copy(text, path, query=""):
            menu.addAction(text, lambda: QApplication.clipboard().setText(DisplayURL(path) + query))

        if item is not None:
            query = f"?preset={quote(item.data(Qt.ItemDataRole.UserRole))}"
            Copy(QApplication.translate("app", "Copy Toggle Link"), "/lower-third/toggle", query)
            Copy(QApplication.translate("app", "Copy Show Link"), "/lower-third/show", query)
            Copy(QApplication.translate("app", "Copy Hide Link"), "/lower-third/hide", query)
            menu.addSeparator()
        Copy(QApplication.translate("app", "Copy Hide All Link"), "/lower-third/hide")
        Copy(QApplication.translate("app", "Copy Play Loop Link"), "/lower-third/playlist")
        menu.exec(event.globalPos())
