from qtpy.QtCore import *
from qtpy.QtWidgets import *

from .SettingsManager import SettingsManager
from .StateManager import StateManager


class LowerThirdWidget(QDockWidget):
    """A title and subtitle that the lower_third layout shows (lower_third.active)
    until it's hidden, or for a number of seconds."""

    def __init__(self, *args):
        super().__init__(*args)
        self.setWindowTitle(QApplication.translate("app", "Lower Third"))
        self.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)

        contents = QWidget()
        form = QFormLayout(contents)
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
