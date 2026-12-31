# Checks the Lower Third tab: its list (adding, editing, deleting and
# reordering lower thirds), showing and hiding one in each position
# (lower_third.active), their durations, the playlist, its web and dashboard
# actions and the menu that inserts tokens.
# Run from the repository root: python test/test_lower_third.py
import os
import sys
import tempfile
import types

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.abspath("."))
# Import only the modules needed, not the whole application
package = types.ModuleType("src")
package.__path__ = [os.path.abspath("src")]
sys.modules["src"] = package

from qtpy.QtWidgets import QApplication, QToolButton

from src.SettingsManager import SettingsManager

SettingsManager.SaveSettings = lambda: None

from src.StateManager import StateManager

StateManager.Set = lambda key, value: StateManager.state.__setitem__(key, value)

import src.LowerThirdWidget as module
from src.LowerThirdWidget import LowerThirdWidget

app = QApplication.instance() or QApplication([])


def Up(position="left"):
    """The title of the lower third on screen in a position, or None"""
    card = StateManager.state[f"lower_third.active.{position}"]
    return card and card["title"]


def Widget(*cues):
    SettingsManager.Set("lower_third.presets", [dict(cue) for cue in cues])
    return LowerThirdWidget()


def Titles(widget):
    return [cue["title"] for cue in widget.cues]


def TestList():
    widget = Widget()
    assert widget.list.count() == 0 and not widget.hideBt.isEnabled()

    # Add: an empty row, to type in
    widget.Add()
    row = widget.Rows()[0]
    row.texts["title"].setText(" {p1} vs {p2} ")
    row.texts["title"].editingFinished.emit()
    row.texts["subtitle"].setText("{phase}")
    row.texts["subtitle"].editingFinished.emit()
    row.findChildren(module.QSpinBox)[0].setValue(12)
    row.findChildren(module.QComboBox)[0].setCurrentIndex(2)
    row.findChildren(module.QComboBox)[1].setCurrentIndex(1)
    row.findChildren(module.QCheckBox)[0].setChecked(True)
    row.findChildren(module.ColorButton)[0].setColor("#ff0000")
    saved = SettingsManager.Get("lower_third.presets")
    assert saved == [
        {
            "title": "{p1} vs {p2}",
            "subtitle": "{phase}",
            "seconds": 12,
            "position": "right",
            "style": "solid",
            "color": "#ff0000",
            "image": "",
            "loop": True,
            "id": widget.cues[0]["id"],
        }
    ], saved
    # Typing in a row keeps the row: it's where the focus is
    assert widget.Rows()[0] is row
    assert StateManager.state["lower_third.presets"][0]["name"] == "{p1} vs {p2} — {phase}"

    # Kept for the next time HyperDrive runs, with the same ids
    again = LowerThirdWidget()
    assert again.cues == widget.cues and again.list.count() == 1
    # Ones saved without every field get the rest
    old = Widget({"title": "Old", "subtitle": "", "seconds": 3})
    assert old.cues[0]["position"] == "left" and old.cues[0]["style"] == "default"
    assert len(old.cues[0]["id"]) == 8

    # Deleted with its button
    widget = Widget({"title": "A"}, {"title": "B"}, {"title": "C"})
    widget.Rows()[1].findChildren(QToolButton)[-1].click()
    assert Titles(widget) == ["A", "C"] and widget.list.count() == 2

    # Dragged: the list takes the rows' order
    widget = Widget({"title": "A"}, {"title": "B"}, {"title": "C"})
    widget.list.insertItem(0, widget.list.takeItem(2))
    app.processEvents()
    assert Titles(widget) == ["C", "A", "B"]
    assert [row.texts["title"].text() for row in widget.Rows()] == ["C", "A", "B"]
    assert [cue["title"] for cue in SettingsManager.Get("lower_third.presets")] == ["C", "A", "B"]


def TestShowAndHide():
    widget = Widget(
        {"title": "Left", "seconds": 5},
        {"title": "Right", "position": "right"},
        {"title": "Left 2"},
        {"title": ""},
    )
    left, right, left2, empty = widget.Rows()
    assert (Up("left"), Up("center"), Up("right")) == (None, None, None)

    # One in each position, each with its own time
    left.showBt.click()
    right.showBt.click()
    assert (Up("left"), Up("right")) == ("Left", "Right")
    assert left.showBt.isChecked() and left.showBt.text() == "Hide"
    assert widget.timers["left"].interval() == 5000 and not widget.timers["right"].isActive()
    assert "Left" in widget.status.text() and "Right" in widget.status.text()
    key = StateManager.state["lower_third.active.left"]["key"]

    # Another in the same position takes its place
    left2.showBt.click()
    assert Up("left") == "Left 2" and Up("right") == "Right"
    assert not left.showBt.isChecked() and left2.showBt.isChecked()
    assert not widget.timers["left"].isActive()
    assert StateManager.state["lower_third.active.left"]["key"] != key

    # Nothing to show
    empty.showBt.click()
    assert not empty.showBt.isChecked() and Up("left") == "Left 2"

    # Its button hides it
    left2.showBt.click()
    assert Up("left") is None and Up("right") == "Right" and left2.showBt.text() == "Show"

    # Time's up
    left.showBt.click()
    widget.timers["left"].timeout.emit()
    assert Up("left") is None and Up("right") == "Right"

    widget.hideBt.click()
    assert Up("right") is None and not widget.hideBt.isEnabled()
    assert "Nothing" in widget.status.text()


def TestEditingTheOneOnScreen():
    widget = Widget({"title": "Before", "seconds": 5})
    row = widget.Rows()[0]
    row.showBt.click()
    key = StateManager.state["lower_third.active.left"]["key"]

    # Its text and look follow, without it being shown again
    row.texts["title"].setText("After")
    row.texts["title"].editingFinished.emit()
    row.findChildren(module.QComboBox)[1].setCurrentIndex(2)
    card = StateManager.state["lower_third.active.left"]
    assert (card["title"], card["style"], card["key"]) == ("After", "minimal", key)
    assert widget.timers["left"].isActive()

    # Moved to another position, it leaves
    row.findChildren(module.QComboBox)[0].setCurrentIndex(1)
    assert Up("left") is None and Up("center") is None


def TestImage():
    widget = Widget({"title": "Sponsor"})
    with tempfile.TemporaryDirectory() as folder:
        module.IMAGES_DIR = f"{folder}/lower_third"
        source = os.path.join(folder, "logo.png")
        with open(source, "wb") as file:
            file.write(b"png")
        path = widget.ImportImage(source)
        assert path.endswith("_logo.png") and os.path.isfile(path)
        widget.Edit(widget.cues[0]["id"], {"image": path}, widget.Rows()[0])
        assert widget.cues[0]["image"] == path
        # Right-click: none
        widget.Rows()[0].imageBt.customContextMenuRequested.emit(module.QPoint())
        assert widget.cues[0]["image"] == ""
    module.IMAGES_DIR = "./user_data/lower_third"


def TestPlaylist():
    widget = Widget(
        {"title": "A", "seconds": 5, "loop": True},
        {"title": "B"},
        {"title": "C", "loop": True, "position": "right"},
        {"title": "", "loop": True},
    )
    widget.playBt.click()
    assert widget.playing and StateManager.state["lower_third.playing"] is True
    assert (Up("left"), widget.timers["left"].interval()) == ("A", 5000)

    # The next one is in another position: the last one leaves. Without a
    # duration, a default one
    widget.timers["left"].timeout.emit()
    assert (Up("left"), Up("right")) == (None, "C")
    assert widget.timers["right"].interval() == 8000
    widget.timers["right"].timeout.emit()
    assert (Up("left"), Up("right")) == ("A", None)

    # One shown by hand elsewhere stays out of it
    widget.Rows()[1].findChildren(module.QComboBox)[0].setCurrentIndex(1)
    widget.Rows()[1].showBt.click()
    assert widget.playing and Up("center") == "B"
    widget.timers["left"].timeout.emit()
    assert (Up("center"), Up("right")) == ("B", "C") and widget.playing

    # One shown or hidden by hand where the playlist's is stops it
    widget.Show({**widget.cues[1], "position": "right"})
    assert not widget.playing and not widget.playBt.isChecked() and Up("right") == "B"
    assert StateManager.state["lower_third.playing"] is False
    widget.Hide()

    # Stopped: its lower third leaves, the others stay
    widget.Rows()[1].showBt.click()
    widget.playBt.click()
    widget.playBt.click()
    assert not widget.playing and (Up("left"), Up("center")) == (None, "B")
    widget.Hide()

    # The only one in it stays up rather than leave and come back
    widget.Edit(3, {"loop": False})
    widget.Play()
    key = StateManager.state["lower_third.active.left"]["key"]
    widget.timers["left"].timeout.emit()
    assert StateManager.state["lower_third.active.left"]["key"] == key
    assert widget.timers["left"].isActive()
    widget.Hide()

    # Nothing in it
    widget.Edit(1, {"loop": False})
    widget.playBt.click()
    assert not widget.playing and not widget.playBt.isChecked()


def TestWebActions():
    from src.WebServerActions import WebServerActions

    widget = Widget(
        {"title": "Break", "position": "center"},
        {"title": "{p1} vs {p2}", "subtitle": "{phase}", "seconds": 12, "loop": True},
    )
    actions = WebServerActions.__new__(WebServerActions)
    state = actions.lower_third()
    assert state["active"] == {"left": None, "center": None, "right": None}
    assert state["playing"] is False
    assert [p["name"] for p in state["presets"]] == ["Break", "{p1} vs {p2} — {phase}"]
    ids = [p["id"] for p in state["presets"]]

    # One of the list by number, name or id, with its own duration
    assert actions.lower_third("show", "2")["active"]["left"]["id"] == ids[1]
    assert widget.timers["left"].interval() == 12000
    assert actions.lower_third("show", "break")["active"]["center"]["title"] == "Break"
    assert actions.lower_third("hide", ids[0])["active"]["center"] is None
    assert Up("left") == "{p1} vs {p2}"
    assert actions.lower_third("show", "nope") == ("UNKNOWN_PRESET", 404)
    assert actions.lower_third("nope") == ("UNKNOWN_ACTION", 400)

    # toggle hides the one that's up, and shows it otherwise
    assert actions.lower_third("toggle", ids[1])["active"]["left"] is None
    assert actions.lower_third("toggle", ids[1])["active"]["left"]["id"] == ids[1]
    assert widget.Rows()[1].showBt.isChecked()

    # Text given, with how it looks
    shown = actions.lower_third("show", None, " Hello ", None, 7, "right", "solid", "ff0000")
    card = shown["active"]["right"]
    assert (card["title"], card["style"], card["color"]) == ("Hello", "solid", "#ff0000")
    assert widget.timers["right"].interval() == 7000
    # The same text again toggles it
    assert actions.lower_third("toggle", None, "Hello", None, 7, "right")["active"]["right"] is None
    assert (
        actions.lower_third("show", None, "Hello", None, None, "nowhere")["active"]["left"]["title"]
        == "Hello"
    )

    # hide: a position's, or all of them
    actions.lower_third("show", "Break")
    assert actions.lower_third("hide", None, None, None, None, "left")["active"]["left"] is None
    assert Up("center") == "Break"
    assert actions.lower_third("toggle")["active"]["center"] is None
    assert actions.lower_third("toggle") == ("NOTHING_TO_SHOW", 400)
    assert actions.lower_third("show") == ("NOTHING_TO_SHOW", 400)

    # The playlist
    assert actions.lower_third("playlist")["playing"] is True and Up("left") == "{p1} vs {p2}"
    assert actions.lower_third("playlist-on")["playing"] is True
    assert actions.lower_third("playlist")["playing"] is False and Up("left") is None
    actions.lower_third("show", "Break")
    assert actions.lower_third("playlist-off")["active"]["center"]["title"] == "Break"
    widget.Edit(2, {"loop": False})
    assert actions.lower_third("playlist-on") == ("NOTHING_TO_SHOW", 400)


def TestDashboard():
    from src.WebDashboard import DashboardActions

    widget = Widget()

    # Without its hop to the GUI thread: this is it
    def Presets(*args):
        return DashboardActions.lower_third_presets.__wrapped__(None, *args)

    added = Presets("add", {"title": "Break", "position": "center", "seconds": "5"})
    cue = added["presets"][0]
    assert (cue["name"], cue["position"], cue["seconds"]) == ("Break", "center", 5)
    assert widget.list.count() == 1

    edited = Presets("edit", cue["id"], {"loop": True, "title": "Short break", "nope": 1})
    assert edited["presets"][0]["loop"] is True and edited["presets"][0]["id"] == cue["id"]
    # The row shows it
    assert widget.Rows()[0].texts["title"].text() == "Short break"
    assert Presets("edit", cue["id"], {"seconds": "soon"}) == ("BAD_VALUE", 400)
    assert Presets("edit", "nope", {"loop": True}) == ("NOT_DONE", 404)
    assert Presets("delete", "nope") == ("NOT_DONE", 404)
    assert Presets("delete", "1")["presets"] == [] and widget.list.count() == 0


def TestTokenMenu():
    widget = Widget({"title": "Winner: "}, {"title": "Other"})
    menu = next(b for b in widget.findChildren(QToolButton) if b.text() == "{ }").menu()
    # Where the text is being typed
    widget.FocusChanged(None, widget.Rows()[0].texts["title"])
    menu.actions()[0].trigger()
    assert widget.cues[0]["title"] == "Winner:{p1}", widget.cues[0]
    assert widget.cues[1]["title"] == "Other"


for test in (
    TestList,
    TestShowAndHide,
    TestEditingTheOneOnScreen,
    TestImage,
    TestPlaylist,
    TestWebActions,
    TestDashboard,
    TestTokenMenu,
):
    test()
    print(f"{test.__name__} OK")
