from urllib.parse import quote

from qtpy.QtCore import *
from qtpy.QtWidgets import *

from .DisplayControls import DisplayURL
from .SettingsManager import SettingsManager
from .StateManager import StateManager

PRESETS_KEY = "lower_third.presets"
# For a preset that stays until it's hidden, in the playlist, when the tab's
# duration is that too
PLAYLIST_SECONDS = 8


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


class LowerThirdWidget(QDockWidget):
    """A title and subtitle that the lower_third layout shows (lower_third.active)
    until it's hidden, or for a number of seconds, and the ones saved as
    presets. The layout fills in the tokens in them. The playlist shows the
    presets in the loop one after the other, until something else is shown
    or hidden. Links, the Stream Deck and socket.io clients go through Run(),
    and the web dashboard also saves and deletes presets."""

    instance: "LowerThirdWidget" = None

    def __init__(self, *args):
        super().__init__(*args)
        LowerThirdWidget.instance = self
        self.setWindowTitle(QApplication.translate("app", "Lower Third"))
        self.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)

        contents = QWidget()
        columns = QHBoxLayout(contents)
        form = QFormLayout()
        columns.addLayout(form, 1)
        self.setWidget(contents)

        self.title = QLineEdit()
        self.subtitle = QLineEdit()
        form.addRow(QApplication.translate("app", "Title"), self.title)
        form.addRow(QApplication.translate("app", "Subtitle"), self.subtitle)

        self.seconds = QSpinBox()
        self.seconds.setRange(0, 600)
        self.seconds.setSuffix(" s")
        self.seconds.setSpecialValueText(QApplication.translate("app", "Until hidden"))
        self.seconds.setToolTip(
            QApplication.translate("app", "How long it stays on screen (0: until it's hidden)")
        )
        self.seconds.setValue(SettingsManager.Get("lower_third.seconds", 8))
        self.seconds.valueChanged.connect(lambda v: SettingsManager.Set("lower_third.seconds", v))

        self.showBt = QPushButton(QApplication.translate("app", "Show"))
        self.hideBt = QPushButton(QApplication.translate("app", "Hide"))
        row = QHBoxLayout()
        row.addWidget(self.seconds)
        row.addWidget(self.showBt)
        row.addWidget(self.hideBt)

        # Adds a token to the field being typed in (the title otherwise)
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
                lambda _=False, token=token: (
                    self.subtitle if self.subtitle.hasFocus() else self.title
                ).insert(f"{{{token}}}")
            )
        row.addWidget(tokenBt)
        row.addStretch()
        form.addRow(QApplication.translate("app", "Duration"), row)

        # Hides it when its time is up. Here rather than in the layout, so
        # every page showing it hides together and one loaded later doesn't
        # show it again
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(lambda: self.Next() if self.playing else self.Hide())

        self.showBt.clicked.connect(lambda: self.Show())
        self.hideBt.clicked.connect(self.Hide)
        self.title.returnPressed.connect(self.Show)
        self.subtitle.returnPressed.connect(self.Show)

        # The presets: click one to load it, double-click to show it. The
        # checked ones are in the playlist
        presets = QVBoxLayout()
        columns.addLayout(presets, 1)
        self.presets = QListWidget()
        self.presets.itemClicked.connect(lambda item: self.Load(self.presets.row(item)))
        self.presets.itemDoubleClicked.connect(lambda item: self.Show())
        self.presets.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.presets.customContextMenuRequested.connect(self.LinksMenu)
        self.presets.itemChanged.connect(
            lambda item: self.SetLoop(
                self.presets.row(item), item.checkState() == Qt.CheckState.Checked
            )
        )
        presets.addWidget(self.presets)
        saveBt = QPushButton(QApplication.translate("app", "Save as Preset"))
        saveBt.clicked.connect(lambda: self.SavePreset())
        deleteBt = QPushButton(QApplication.translate("app", "Delete Preset"))
        deleteBt.clicked.connect(lambda: self.DeletePreset())
        self.playBt = QPushButton(QApplication.translate("app", "Play Presets"))
        self.playBt.setCheckable(True)
        self.playBt.setToolTip(
            QApplication.translate(
                "app",
                "Shows the checked presets one after the other, each for its duration, "
                "until one is shown or hidden by hand",
            )
        )
        self.playBt.clicked.connect(lambda on: self.Play() if on else self.Hide())
        row = QHBoxLayout()
        row.addWidget(saveBt)
        row.addWidget(deleteBt)
        row.addWidget(self.playBt)
        row.addStretch()
        presets.addLayout(row)
        self.SetPresets(
            [{**p, "loop": p.get("loop", True)} for p in SettingsManager.Get(PRESETS_KEY, [])]
        )

        # None is left on screen from the last time HyperDrive ran
        self.Hide()

    def Typed(self):
        """What's in the fields, as a preset"""
        return {
            "title": self.title.text().strip(),
            "subtitle": self.subtitle.text().strip(),
            "seconds": self.seconds.value(),
        }

    def Show(self, card=None):
        """Shows a preset, or what's typed, instead of the playlist. False
        when it has no text."""
        card = card or self.Typed()
        if not (card["title"] or card["subtitle"]):
            return False
        self.SetPlaying(False)
        self._Show(card)
        return True

    def _Show(self, card):
        self.active = {"title": card["title"], "subtitle": card["subtitle"]}
        StateManager.Set("lower_third.active", self.active)
        self.hideBt.setEnabled(True)
        self.timer.stop()
        if card["seconds"]:
            self.timer.start(card["seconds"] * 1000)

    def Hide(self):
        """Hides the one on screen, and stops the playlist"""
        self.SetPlaying(False)
        self.timer.stop()
        self.active = None
        StateManager.Set("lower_third.active", None)
        self.hideBt.setEnabled(False)

    # =====================================================
    # PLAYLIST
    # =====================================================
    def SetPlaying(self, playing):
        self.playing = playing
        self.playBt.setChecked(playing)
        StateManager.Set("lower_third.playing", playing)

    def Play(self):
        """Starts the playlist from its first preset. False without any."""
        self.SetPlaying(any(p["loop"] for p in self.presetList))
        self.position = -1
        if self.playing:
            self.Next()
        return self.playing

    def Next(self):
        """Shows the playlist's next preset, for its duration, the tab's
        when it has none, or PLAYLIST_SECONDS"""
        looped = [p for p in self.presetList if p["loop"]]
        if not looped:
            return self.Hide()
        self.position = (self.position + 1) % len(looped)
        card = looped[self.position]
        seconds = card["seconds"] or self.seconds.value() or PLAYLIST_SECONDS
        self._Show({**card, "seconds": seconds})

    # =====================================================
    # WEB ACTIONS
    # =====================================================
    def State(self):
        return {"active": self.active, "playing": self.playing, "presets": self.Named()}

    def Run(self, action, preset=None, title=None, subtitle=None, seconds=None):
        """show, hide or toggle, for a web action. What: a preset (its
        number from 1, or its name), else the title and subtitle given (for
        seconds, or the duration set here), else what's typed. toggle hides
        it if it's the one on screen (any, without a preset or text) and
        shows it otherwise. playlist-on and playlist-off start and stop the
        playlist, and playlist does the one that applies. Returns an error
        and its HTTP status, or None."""
        if action in ("playlist", "playlist-on", "playlist-off"):
            on = not self.playing if action == "playlist" else action == "playlist-on"
            if on == self.playing:
                return None
            if not on:
                return self.Hide()
            return None if self.Play() else ("NOTHING_TO_SHOW", 400)
        card = None
        if preset is not None:
            card = self.Find(preset)
            if card is None:
                return "UNKNOWN_PRESET", 404
        elif title or subtitle:
            card = {
                "title": str(title or "").strip(),
                "subtitle": str(subtitle or "").strip(),
                "seconds": self.seconds.value() if seconds is None else max(seconds, 0),
            }
        up = self.active is not None and (
            card is None or self.active == {"title": card["title"], "subtitle": card["subtitle"]}
        )
        if action == "hide" or (action == "toggle" and up):
            self.Hide()
        elif action not in ("show", "toggle"):
            return "UNKNOWN_ACTION", 400
        elif not self.Show(card):
            return "NOTHING_TO_SHOW", 400

    def Find(self, preset):
        """A preset by its number (from 1) or its name, whatever the case"""
        preset = str(preset).strip()
        if preset.isdigit() and 0 < int(preset) <= len(self.presetList):
            return self.presetList[int(preset) - 1]
        return next((p for p in self.Named() if p["name"].lower() == preset.lower()), None)

    def LinksMenu(self, pos):
        """A preset's links, for a Stream Deck's Website action and the like"""
        row = self.presets.row(self.presets.itemAt(pos))
        if row < 0:
            return
        menu = QMenu(self)
        for action, text in (
            ("toggle", QApplication.translate("app", "Copy Toggle Link")),
            ("show", QApplication.translate("app", "Copy Show Link")),
        ):
            url = (
                f"{DisplayURL(f'/lower-third/{action}')}?preset={quote(self.Named()[row]['name'])}"
            )
            menu.addAction(text, lambda url=url: QApplication.clipboard().setText(url))
        menu.addAction(
            QApplication.translate("app", "Copy Hide Link"),
            lambda: QApplication.clipboard().setText(DisplayURL("/lower-third/hide")),
        )
        menu.exec(self.presets.mapToGlobal(pos))

    # =====================================================
    # PRESETS
    # =====================================================
    def Named(self):
        """The presets with their name: the title and subtitle"""
        return [
            {**p, "name": " — ".join(filter(None, (p["title"], p["subtitle"])))}
            for p in self.presetList
        ]

    def SetPresets(self, presets):
        """Lists the presets ({"title", "subtitle", "seconds", "loop"}) and
        saves them"""
        self.presetList = presets
        self.presets.blockSignals(True)
        self.presets.clear()
        for preset in self.Named():
            item = QListWidgetItem(preset["name"], self.presets)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if preset["loop"] else Qt.CheckState.Unchecked)
            item.setToolTip(QApplication.translate("app", "Checked: in the playlist"))
        self.presets.blockSignals(False)
        StateManager.Set("lower_third.presets", self.Named())
        if SettingsManager.Get(PRESETS_KEY, []) != presets:
            SettingsManager.Set(PRESETS_KEY, presets)

    def SavePreset(self, card=None):
        """Saves what's typed, or the title, subtitle and seconds given, as
        a preset. False when it has no text or is already one."""
        card = card or self.Typed()
        same = [p for p in self.presetList if all(p[k] == card[k] for k in card)]
        if same or not (card["title"] or card["subtitle"]):
            return False
        self.SetPresets([*self.presetList, {**card, "loop": True}])
        return True

    def DeletePreset(self, row=None):
        """Deletes the selected preset, or the one at row. False without one."""
        row = self.presets.currentRow() if row is None else row
        if not 0 <= row < len(self.presetList):
            return False
        self.SetPresets(self.presetList[:row] + self.presetList[row + 1 :])
        return True

    def SetLoop(self, row, loop):
        """Puts the preset at row in the playlist, or takes it out"""
        if not 0 <= row < len(self.presetList):
            return False
        presets = list(self.presetList)
        presets[row] = {**presets[row], "loop": bool(loop)}
        self.SetPresets(presets)
        return True

    def Load(self, row):
        preset = self.presetList[row]
        self.title.setText(preset["title"])
        self.subtitle.setText(preset["subtitle"])
        self.seconds.setValue(preset["seconds"])
