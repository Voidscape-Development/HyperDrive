from qtpy.QtCore import *
from qtpy.QtWidgets import *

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
    presets. The layout fills in the tokens in them."""

    def __init__(self, *args):
        super().__init__(*args)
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

        self.showBt.clicked.connect(self.Show)
        self.hideBt.clicked.connect(self.Hide)
        self.title.returnPressed.connect(self.Show)
        self.subtitle.returnPressed.connect(self.Show)

        # The presets: click one to load it, double-click to show it
        presets = QVBoxLayout()
        columns.addLayout(presets, 1)
        self.presets = QListWidget()
        self.presets.itemClicked.connect(lambda item: self.Load(self.presets.row(item)))
        self.presets.itemDoubleClicked.connect(lambda item: self.Show())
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

    def Show(self):
        title, subtitle = self.title.text().strip(), self.subtitle.text().strip()
        if not (title or subtitle):
            return
        StateManager.Set("lower_third.active", {"title": title, "subtitle": subtitle})
        self.hideBt.setEnabled(True)
        self.timer.stop()
        if self.seconds.value():
            self.timer.start(self.seconds.value() * 1000)

    def Hide(self):
        self.timer.stop()
        StateManager.Set("lower_third.active", None)
        self.hideBt.setEnabled(False)

    # =====================================================
    # PRESETS
    # =====================================================
    def SetPresets(self, presets):
        """Lists the presets ({"title", "subtitle", "seconds"}) and saves them"""
        self.presetList = presets
        self.presets.clear()
        self.presets.addItems(
            [" — ".join(filter(None, (p["title"], p["subtitle"]))) for p in presets]
        )
        if SettingsManager.Get(PRESETS_KEY, []) != presets:
            SettingsManager.Set(PRESETS_KEY, presets)

    def SavePreset(self):
        preset = {
            "title": self.title.text().strip(),
            "subtitle": self.subtitle.text().strip(),
            "seconds": self.seconds.value(),
        }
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
