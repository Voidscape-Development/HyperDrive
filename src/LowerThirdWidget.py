from urllib.parse import quote

from qtpy.QtCore import *
from qtpy.QtWidgets import *

from .DisplayControls import DisplayURL
from .SettingsManager import SettingsManager
from .StateManager import StateManager

PRESETS_KEY = "lower_third.presets"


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
    presets. The layout fills in the tokens in them. Links, the Stream Deck
    and socket.io clients show and hide them through Run()."""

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
        self.timer.timeout.connect(self.Hide)

        self.showBt.clicked.connect(lambda: self.Show())
        self.hideBt.clicked.connect(self.Hide)
        self.title.returnPressed.connect(self.Show)
        self.subtitle.returnPressed.connect(self.Show)

        # The presets: click one to load it, double-click to show it
        presets = QVBoxLayout()
        columns.addLayout(presets, 1)
        self.presets = QListWidget()
        self.presets.itemClicked.connect(lambda item: self.Load(self.presets.row(item)))
        self.presets.itemDoubleClicked.connect(lambda item: self.Show())
        self.presets.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.presets.customContextMenuRequested.connect(self.LinksMenu)
        presets.addWidget(self.presets)
        saveBt = QPushButton(QApplication.translate("app", "Save as Preset"))
        saveBt.clicked.connect(self.SavePreset)
        deleteBt = QPushButton(QApplication.translate("app", "Delete Preset"))
        deleteBt.clicked.connect(self.DeletePreset)
        row = QHBoxLayout()
        row.addWidget(saveBt)
        row.addWidget(deleteBt)
        row.addStretch()
        presets.addLayout(row)
        self.SetPresets(SettingsManager.Get(PRESETS_KEY, []))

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
        """Shows a preset, or what's typed. False when it has no text."""
        card = card or self.Typed()
        if not (card["title"] or card["subtitle"]):
            return False
        self.active = {"title": card["title"], "subtitle": card["subtitle"]}
        StateManager.Set("lower_third.active", self.active)
        self.hideBt.setEnabled(True)
        self.timer.stop()
        if card["seconds"]:
            self.timer.start(card["seconds"] * 1000)
        return True

    def Hide(self):
        self.timer.stop()
        self.active = None
        StateManager.Set("lower_third.active", None)
        self.hideBt.setEnabled(False)

    # =====================================================
    # WEB ACTIONS
    # =====================================================
    def State(self):
        return {"active": self.active, "presets": self.Named()}

    def Run(self, action, preset=None, title=None, subtitle=None, seconds=None):
        """show, hide or toggle, for a web action. What: a preset (its
        number from 1, or its name), else the title and subtitle given (for
        seconds, or the duration set here), else what's typed. toggle hides
        it if it's the one on screen (any, without a preset or text) and
        shows it otherwise. Returns an error and its HTTP status, or None."""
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
        """Lists the presets ({"title", "subtitle", "seconds"}) and saves them"""
        self.presetList = presets
        self.presets.clear()
        self.presets.addItems([p["name"] for p in self.Named()])
        StateManager.Set("lower_third.presets", self.Named())
        if SettingsManager.Get(PRESETS_KEY, []) != presets:
            SettingsManager.Set(PRESETS_KEY, presets)

    def SavePreset(self):
        preset = self.Typed()
        if (preset["title"] or preset["subtitle"]) and preset not in self.presetList:
            self.SetPresets([*self.presetList, preset])

    def DeletePreset(self):
        row = self.presets.currentRow()
        if row >= 0:
            self.SetPresets(self.presetList[:row] + self.presetList[row + 1 :])

    def Load(self, row):
        preset = self.presetList[row]
        self.title.setText(preset["title"])
        self.subtitle.setText(preset["subtitle"])
        self.seconds.setValue(preset["seconds"])
