# Checks the Lower Third tab: showing and hiding a lower third
# (lower_third.active), and hiding it by itself when its duration is up.
# Run from the repository root: python test/test_lower_third.py
import os
import sys
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.abspath("."))
# Import only the modules needed, not the whole application
package = types.ModuleType("src")
package.__path__ = [os.path.abspath("src")]
sys.modules["src"] = package

from qtpy.QtWidgets import QApplication

from src.SettingsManager import SettingsManager

SettingsManager.SaveSettings = lambda: None

from src.StateManager import StateManager

StateManager.Set = lambda key, value: StateManager.state.__setitem__(key, value)

from src.LowerThirdWidget import LowerThirdWidget

app = QApplication.instance() or QApplication([])


def Active():
    return StateManager.state["lower_third.active"]


def TestShowAndHide():
    widget = LowerThirdWidget()
    assert Active() is None and not widget.hideBt.isEnabled()

    # Nothing to show
    widget.title.setText("  ")
    widget.Show()
    assert Active() is None

    widget.title.setText(" Up next ")
    widget.subtitle.setText("Grand Finals")
    widget.seconds.setValue(0)
    widget.Show()
    assert Active() == {"title": "Up next", "subtitle": "Grand Finals"}
    assert widget.hideBt.isEnabled() and not widget.timer.isActive()

    widget.Hide()
    assert Active() is None and not widget.hideBt.isEnabled()


def TestDuration():
    widget = LowerThirdWidget()
    widget.title.setText("Break")
    widget.seconds.setValue(5)
    assert SettingsManager.Get("lower_third.seconds") == 5
    widget.Show()
    assert widget.timer.isActive() and widget.timer.interval() == 5000

    # Time's up
    widget.timer.timeout.emit()
    assert Active() is None and not widget.timer.isActive()

    # Hidden by hand first: the timer doesn't hide the next one early
    widget.Show()
    widget.Hide()
    assert not widget.timer.isActive()


for test in (TestShowAndHide, TestDuration):
    test()
    print(f"{test.__name__} OK")
