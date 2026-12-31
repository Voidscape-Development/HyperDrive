# Checks the Lower Third tab: showing and hiding a lower third
# (lower_third.active), hiding it by itself when its duration is up, its
# presets, the playlist, its web and dashboard actions and the menu that
# inserts tokens.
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

from qtpy.QtCore import Qt
from qtpy.QtWidgets import QApplication, QToolButton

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


def TestPresets():
    SettingsManager.Set("lower_third.presets", [])
    widget = LowerThirdWidget()
    # Nothing to save
    widget.SavePreset()
    assert widget.presets.count() == 0

    widget.title.setText("{p1} vs {p2}")
    widget.subtitle.setText("{phase}")
    widget.seconds.setValue(12)
    widget.SavePreset()
    # The same one isn't saved twice
    widget.SavePreset()
    widget.title.setText("Break")
    widget.subtitle.setText("")
    widget.seconds.setValue(0)
    widget.SavePreset()
    saved = SettingsManager.Get("lower_third.presets")
    assert saved == [
        {"title": "{p1} vs {p2}", "subtitle": "{phase}", "seconds": 12, "loop": True},
        {"title": "Break", "subtitle": "", "seconds": 0, "loop": True},
    ], saved
    assert [widget.presets.item(i).text() for i in range(2)] == ["{p1} vs {p2} — {phase}", "Break"]

    # Kept for the next time HyperDrive runs
    widget = LowerThirdWidget()
    assert widget.presets.count() == 2

    # Clicked: in the fields; double-clicked: shown too, tokens as typed
    # (the layout fills them in)
    widget.presets.itemClicked.emit(widget.presets.item(0))
    assert (widget.title.text(), widget.subtitle.text(), widget.seconds.value()) == (
        "{p1} vs {p2}",
        "{phase}",
        12,
    )
    widget.presets.itemDoubleClicked.emit(widget.presets.item(0))
    assert Active() == {"title": "{p1} vs {p2}", "subtitle": "{phase}"}
    widget.Hide()

    widget.presets.setCurrentRow(0)
    widget.DeletePreset()
    assert [p["title"] for p in SettingsManager.Get("lower_third.presets")] == ["Break"]
    assert widget.presets.count() == 1


def TestWebActions():
    from src.WebServerActions import WebServerActions

    SettingsManager.Set(
        "lower_third.presets",
        [
            {"title": "Break", "subtitle": "", "seconds": 0},
            {"title": "{p1} vs {p2}", "subtitle": "{phase}", "seconds": 12},
        ],
    )
    widget = LowerThirdWidget()
    actions = WebServerActions.__new__(WebServerActions)
    # Presets from before the playlist are in it
    named = [
        {"title": "Break", "subtitle": "", "seconds": 0, "loop": True, "name": "Break"},
        {
            "title": "{p1} vs {p2}",
            "subtitle": "{phase}",
            "seconds": 12,
            "loop": True,
            "name": "{p1} vs {p2} — {phase}",
        },
    ]
    assert actions.lower_third() == {"active": None, "playing": False, "presets": named}
    assert StateManager.state["lower_third.presets"] == named

    # A preset by number or by name, with its own duration
    shown = {"title": "{p1} vs {p2}", "subtitle": "{phase}"}
    assert actions.lower_third("show", "2")["active"] == shown == Active()
    assert widget.timer.interval() == 12000 and widget.hideBt.isEnabled()
    assert actions.lower_third("show", "break")["active"]["title"] == "Break"
    assert not widget.timer.isActive()
    assert actions.lower_third("show", "nope") == ("UNKNOWN_PRESET", 404)
    assert actions.lower_third("nope") == ("UNKNOWN_ACTION", 400)

    # toggle hides the one that's up, and shows another over it
    assert actions.lower_third("toggle", "Break")["active"] is None
    actions.lower_third("toggle", "Break")
    assert actions.lower_third("toggle", 2)["active"]["subtitle"] == "{phase}"
    # Without a preset or text it hides whatever is up
    assert actions.lower_third("toggle")["active"] is None

    # Text given, for the tab's duration unless it has its own
    widget.seconds.setValue(7)
    assert actions.lower_third("show", None, " Hello ", None)["active"] == {
        "title": "Hello",
        "subtitle": "",
    }
    assert widget.timer.interval() == 7000
    actions.lower_third("show", None, "Hello", "World", 0)
    assert Active()["subtitle"] == "World" and not widget.timer.isActive()
    assert actions.lower_third("hide")["active"] is None

    # What's typed, when there's any
    assert actions.lower_third("show") == ("NOTHING_TO_SHOW", 400)
    widget.title.setText("Typed")
    assert actions.lower_third("toggle")["active"]["title"] == "Typed"
    widget.Hide()


def TestPlaylist():
    SettingsManager.Set(
        "lower_third.presets",
        [
            {"title": "A", "subtitle": "", "seconds": 5, "loop": True},
            {"title": "B", "subtitle": "", "seconds": 0, "loop": False},
            {"title": "C", "subtitle": "", "seconds": 0, "loop": True},
        ],
    )
    widget = LowerThirdWidget()
    assert [widget.presets.item(i).checkState() == Qt.CheckState.Checked for i in range(3)] == [
        True,
        False,
        True,
    ]

    def Title():
        return Active() and Active()["title"]

    # The checked ones take turns: each for its duration, or the tab's
    widget.seconds.setValue(3)
    widget.playBt.click()
    assert widget.playing and StateManager.state["lower_third.playing"] is True
    assert (Title(), widget.timer.interval()) == ("A", 5000)
    widget.timer.timeout.emit()
    assert (Title(), widget.timer.interval()) == ("C", 3000)
    widget.timer.timeout.emit()
    assert Title() == "A"
    # Without a duration anywhere, a default one
    widget.seconds.setValue(0)
    widget.timer.timeout.emit()
    assert (Title(), widget.timer.interval()) == ("C", 8000)

    # Unchecking takes a preset out, checking puts it in
    widget.presets.item(0).setCheckState(Qt.CheckState.Unchecked)
    widget.presets.item(1).setCheckState(Qt.CheckState.Checked)
    assert [p["loop"] for p in SettingsManager.Get("lower_third.presets")] == [False, True, True]
    widget.timer.timeout.emit()
    assert Title() in ("B", "C") and widget.playing

    # Showing one by hand stops it, and that one hides when its time is up
    widget.title.setText("By hand")
    widget.seconds.setValue(4)
    widget.Show()
    assert not widget.playing and not widget.playBt.isChecked()
    assert StateManager.state["lower_third.playing"] is False
    widget.timer.timeout.emit()
    assert Active() is None

    # So does hiding
    widget.Play()
    widget.playBt.click()
    assert not widget.playing and Active() is None

    # From a link
    from src.WebServerActions import WebServerActions

    actions = WebServerActions.__new__(WebServerActions)
    assert actions.lower_third("playlist")["playing"] is True and Title() == "B"
    assert actions.lower_third("playlist-on")["active"]["title"] == "B"
    assert actions.lower_third("playlist")["playing"] is False and Active() is None
    # Stopping it when it isn't on leaves what's shown
    widget.Show()
    assert actions.lower_third("playlist-off")["active"]["title"] == "By hand"
    widget.Hide()

    # Nothing in it
    for row in range(3):
        widget.SetLoop(row, False)
    assert actions.lower_third("playlist-on") == ("NOTHING_TO_SHOW", 400)
    assert not widget.playing and not widget.playBt.isChecked()


def TestDashboard():
    from src.WebDashboard import DashboardActions

    SettingsManager.Set("lower_third.presets", [])
    widget = LowerThirdWidget()
    # Without its hop to the GUI thread: this is it
    dashboard = types.SimpleNamespace(
        lower_third_presets=lambda *args: DashboardActions.lower_third_presets.__wrapped__(
            None, *args
        )
    )
    card = {"title": "Break", "subtitle": "", "seconds": 0}
    assert dashboard.lower_third_presets("add", card)["presets"][0]["name"] == "Break"
    assert dashboard.lower_third_presets("add", card) == ("NOT_DONE", 400)
    assert dashboard.lower_third_presets("loop", 0, False)["presets"][0]["loop"] is False
    assert dashboard.lower_third_presets("loop", 3, False) == ("NOT_DONE", 400)
    assert dashboard.lower_third_presets("delete", 1) == ("NOT_DONE", 400)
    assert dashboard.lower_third_presets("delete", 0)["presets"] == []
    assert widget.presets.count() == 0


def TestTokenMenu():
    widget = LowerThirdWidget()
    menu = widget.findChild(QToolButton).menu()
    widget.title.setText("Winner: ")
    menu.actions()[0].trigger()
    assert widget.title.text() == "Winner: {p1}", widget.title.text()


for test in (
    TestShowAndHide,
    TestDuration,
    TestPresets,
    TestWebActions,
    TestPlaylist,
    TestDashboard,
    TestTokenMenu,
):
    test()
    print(f"{test.__name__} OK")
