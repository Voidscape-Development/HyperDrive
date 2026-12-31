# Checks the Lower Third tab: its list (adding, editing, deleting and
# reordering lower thirds), its channels, showing and hiding one in each
# channel (lower_third.active), their durations, the playlist, its web and
# dashboard actions and the menu that inserts tokens.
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
StateManager.Unset = lambda key: StateManager.state.pop(key, None)

import src.LowerThirdWidget as module
from src.LowerThirdWidget import LowerThirdWidget

app = QApplication.instance() or QApplication([])


def Up(channel="main"):
    """The title of the lower third on screen in a channel, or None"""
    card = StateManager.state[f"lower_third.active.{channel}"]
    return card and card["title"]


def Widget(*cues, channels=()):
    SettingsManager.Set("lower_third.presets", [dict(cue) for cue in cues])
    SettingsManager.Set("lower_third.channels", [{"name": name} for name in channels])
    return LowerThirdWidget()


def Titles(widget):
    return [cue["title"] for cue in widget.cues]


def Combo(row, index):
    """A row's channel (0), position (1) or style (2)"""
    return row.findChildren(module.QComboBox)[index]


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
    Combo(row, 1).setCurrentIndex(2)
    Combo(row, 2).setCurrentIndex(1)
    row.findChildren(module.QCheckBox)[0].setChecked(True)
    row.findChildren(module.ColorButton)[0].setColor("#ff0000")
    saved = SettingsManager.Get("lower_third.presets")
    assert saved == [
        {
            "title": "{p1} vs {p2}",
            "subtitle": "{phase}",
            "channel": "main",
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
    assert old.cues[0]["channel"] == "main" and len(old.cues[0]["id"]) == 8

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


def TestChannels():
    # main is always there, and first
    widget = Widget()
    assert [c["name"] for c in widget.channels] == ["main"]
    assert StateManager.state["lower_third.active.main"] is None
    assert widget.addBt.menu() is None

    # Kept in the settings, with what their lower thirds start with
    widget.SetChannels(
        [
            {"name": " Sponsors. ", "position": "right", "style": "solid", "seconds": 6},
            {"name": "main", "position": "center"},
            {"name": ""},
        ]
    )
    saved = SettingsManager.Get("lower_third.channels")
    assert saved == [
        {"name": "main", "position": "center", "style": "default", "color": "", "seconds": 0},
        {"name": "Sponsors", "position": "right", "style": "solid", "color": "", "seconds": 6},
    ], saved
    assert StateManager.state["lower_third.channels"] == saved
    assert StateManager.state["lower_third.active.Sponsors"] is None
    # There the next time HyperDrive runs
    assert LowerThirdWidget().channels == saved

    # Add: to a channel, from the button's menu
    assert [a.text() for a in widget.addBt.menu().actions()] == ["main", "Sponsors"]
    widget.addBt.menu().actions()[1].trigger()
    cue = widget.cues[0]
    assert (cue["channel"], cue["position"], cue["style"], cue["seconds"]) == (
        "Sponsors",
        "right",
        "solid",
        6,
    )
    assert widget.Add({"title": "Hi"})["position"] == "center"
    assert widget.Add({"title": "Hi", "channel": "nope", "position": "left"})["channel"] == "main"
    assert [Combo(widget.Rows()[0], 0).itemText(i) for i in range(2)] == ["main", "Sponsors"]

    # A channel that's gone: its lower thirds move to main, its own leaves
    widget.Edit(cue["id"], {"title": "Sponsor"})
    widget.Rows()[0].showBt.click()
    assert Up("Sponsors") == "Sponsor"
    widget.SetChannels([{"name": "main"}])
    assert "lower_third.active.Sponsors" not in StateManager.state
    assert widget.cues[0]["channel"] == "main" and "Sponsors" not in widget.active
    assert widget.addBt.menu() is None

    # The settings' page
    LowerThirdWidget.instance = widget
    editor = module.ChannelsEditor()
    editor.Add()
    editor.Add()
    assert [c["name"] for c in widget.channels] == ["main", "channel 2", "channel 3"]
    rows = [editor.rows.itemAt(i).widget() for i in range(3)]
    assert not rows[0].findChildren(module.QLineEdit)[0].isEnabled()
    name = rows[1].findChildren(module.QLineEdit)[0]
    name.setText("Sponsors")
    name.editingFinished.emit()
    rows[1].findChildren(module.QComboBox)[0].setCurrentIndex(2)
    assert widget.channels[1]["name"] == "Sponsors" and widget.channels[1]["position"] == "right"
    # Renamed: its lower thirds follow
    moved = widget.Add({"title": "Moved"}, "Sponsors")
    widget.SetChannels(
        [widget.channels[0], {**widget.channels[1], "name": "Ads"}, widget.channels[2]]
    )
    assert (
        widget.Find(moved["id"])["channel"] == "Ads" and widget.channels[1]["position"] == "right"
    )
    widget.SetChannels(
        [widget.channels[0], {**widget.channels[1], "name": "Sponsors"}, widget.channels[2]]
    )
    assert widget.Find(moved["id"])["channel"] == "Sponsors"
    # A name taken: the row shows what it is
    name = editor.rows.itemAt(2).widget().findChildren(module.QLineEdit)[0]
    name.setText("Sponsors")
    name.editingFinished.emit()
    assert [c["name"] for c in widget.channels] == ["main", "Sponsors"]
    assert editor.rows.count() == 2
    editor.rows.itemAt(1).widget().findChildren(QToolButton)[-1].click()
    assert [c["name"] for c in widget.channels] == ["main"]


def TestShowAndHide():
    widget = Widget(
        {"title": "Main", "seconds": 5},
        {"title": "Side", "channel": "side"},
        {"title": "Main 2", "position": "right"},
        {"title": ""},
        channels=["side"],
    )
    main, side, main2, empty = widget.Rows()
    assert (Up("main"), Up("side")) == (None, None)

    # One in each channel, each with its own time
    main.showBt.click()
    side.showBt.click()
    assert (Up("main"), Up("side")) == ("Main", "Side")
    assert main.showBt.isChecked() and main.showBt.text() == "Hide"
    assert widget.timers["main"].interval() == 5000 and not widget.timers["side"].isActive()
    assert "main: Main" in widget.status.text() and "side: Side" in widget.status.text()
    key = StateManager.state["lower_third.active.main"]["key"]

    # Another in the same channel takes its place, wherever it is on screen
    main2.showBt.click()
    assert Up("main") == "Main 2" and Up("side") == "Side"
    assert not main.showBt.isChecked() and main2.showBt.isChecked()
    assert not widget.timers["main"].isActive()
    assert StateManager.state["lower_third.active.main"]["key"] != key

    # Nothing to show
    empty.showBt.click()
    assert not empty.showBt.isChecked() and Up("main") == "Main 2"

    # Its button hides it
    main2.showBt.click()
    assert Up("main") is None and Up("side") == "Side" and main2.showBt.text() == "Show"

    # Time's up
    main.showBt.click()
    widget.timers["main"].timeout.emit()
    assert Up("main") is None and Up("side") == "Side"

    widget.hideBt.click()
    assert Up("side") is None and not widget.hideBt.isEnabled()
    assert "Nothing" in widget.status.text()


def TestEditingTheOneOnScreen():
    widget = Widget({"title": "Before", "seconds": 5}, channels=["side"])
    row = widget.Rows()[0]
    row.showBt.click()
    key = StateManager.state["lower_third.active.main"]["key"]

    # Its text, look and position follow, without it being shown again
    row.texts["title"].setText("After")
    row.texts["title"].editingFinished.emit()
    Combo(row, 2).setCurrentIndex(2)
    Combo(row, 1).setCurrentIndex(1)
    card = StateManager.state["lower_third.active.main"]
    assert (card["title"], card["style"], card["position"]) == ("After", "minimal", "center")
    assert card["key"] == key and widget.timers["main"].isActive()

    # Moved to another channel, it leaves
    Combo(row, 0).setCurrentIndex(1)
    assert widget.cues[0]["channel"] == "side"
    assert Up("main") is None and Up("side") is None


def TestImage():
    with tempfile.TemporaryDirectory() as folder:
        module.IMAGES_DIR = f"{folder}/lower_third"
        widget = Widget({"title": "Sponsor"}, {"title": "Other"})
        assert widget.Images() == [] and StateManager.state["lower_third.images"] == []
        source = os.path.join(folder, "logo.png")
        with open(source, "wb") as file:
            file.write(b"png")

        # Added to the library under its name
        path = widget.ImportImage(source)
        assert path == f"{module.IMAGES_DIR}/logo.png" and os.path.isfile(path)
        # The same again is the same one, another by that name is numbered
        assert widget.SaveImage("logo.png", b"png") == path
        other = widget.SaveImage("../logo.png", b"other")
        assert other == f"{module.IMAGES_DIR}/logo 2.png"
        with open(os.path.join(module.IMAGES_DIR, "notes.txt"), "w") as file:
            file.write("not a picture")
        assert widget.Images() == [other, path]
        assert StateManager.state["lower_third.images"] == [other, path]
        assert widget.State()["images"] == [other, path]

        # The grid: none, then the library's, the lower third's selected
        row = widget.Rows()[0]
        widget.Edit(row.id, {"image": other}, row)
        picker = module.PicturePicker(widget, other, lambda p: widget.Edit(row.id, {"image": p}))
        tiles = [picker.grid.item(i) for i in range(picker.grid.count())]
        assert [tile.text() for tile in tiles] == ["None", "logo 2.png", "logo.png"]
        assert picker.grid.currentItem() is tiles[1]
        picker.Pick(tiles[2])
        assert widget.cues[0]["image"] == path
        # To manage the library: no "None", and picking does nothing
        manage = module.PicturePicker(widget)
        assert manage.grid.count() == 2
        manage.Pick(manage.grid.item(1))
        assert widget.cues[0]["image"] == path

        # Right-click on the row's button: none
        widget.Rows()[0].imageBt.customContextMenuRequested.emit(module.QPoint())
        assert widget.cues[0]["image"] == ""

        # Removed from the library, and from the lower thirds that had it
        widget.Edit(widget.cues[0]["id"], {"image": path})
        widget.Edit(widget.cues[1]["id"], {"image": other})
        assert widget.DeleteImage(path) and not os.path.exists(path)
        assert [cue["image"] for cue in widget.cues] == ["", other]
        assert StateManager.state["lower_third.images"] == [other]
        # Only the library's
        assert not widget.DeleteImage(source) and os.path.isfile(source)
        assert not widget.DeleteImage(f"{module.IMAGES_DIR}/../logo.png")
    module.IMAGES_DIR = "./user_data/lower_third"


def TestPlaylist():
    widget = Widget(
        {"title": "A", "seconds": 5, "loop": True},
        {"title": "B"},
        {"title": "C", "loop": True, "channel": "side"},
        {"title": "", "loop": True},
        channels=["side", "third"],
    )
    widget.playBt.click()
    assert widget.playing and StateManager.state["lower_third.playing"] is True
    assert (Up("main"), widget.timers["main"].interval()) == ("A", 5000)

    # The next one is in another channel: the last one leaves. Without a
    # duration, a default one
    widget.timers["main"].timeout.emit()
    assert (Up("main"), Up("side")) == (None, "C")
    assert widget.timers["side"].interval() == 8000
    widget.timers["side"].timeout.emit()
    assert (Up("main"), Up("side")) == ("A", None)

    # One shown by hand in another channel stays out of it
    Combo(widget.Rows()[1], 0).setCurrentIndex(2)
    widget.Rows()[1].showBt.click()
    assert widget.playing and Up("third") == "B"
    widget.timers["main"].timeout.emit()
    assert (Up("third"), Up("side")) == ("B", "C") and widget.playing

    # One shown or hidden by hand where the playlist's is stops it
    widget.Show({**widget.cues[1], "channel": "side"})
    assert not widget.playing and not widget.playBt.isChecked() and Up("side") == "B"
    assert StateManager.state["lower_third.playing"] is False
    widget.Hide()

    # Stopped: its lower third leaves, the others stay
    widget.Rows()[1].showBt.click()
    widget.playBt.click()
    widget.playBt.click()
    assert not widget.playing and (Up("main"), Up("third")) == (None, "B")
    widget.Hide()

    # The only one in it stays up rather than leave and come back
    widget.Edit(3, {"loop": False})
    widget.Play()
    key = StateManager.state["lower_third.active.main"]["key"]
    widget.timers["main"].timeout.emit()
    assert StateManager.state["lower_third.active.main"]["key"] == key
    assert widget.timers["main"].isActive()
    widget.Hide()

    # Nothing in it
    widget.Edit(1, {"loop": False})
    widget.playBt.click()
    assert not widget.playing and not widget.playBt.isChecked()


def TestWebActions():
    from src.WebServerActions import WebServerActions

    widget = Widget(
        {"title": "Break", "channel": "side"},
        {"title": "{p1} vs {p2}", "subtitle": "{phase}", "seconds": 12, "loop": True},
        channels=["side"],
    )
    actions = WebServerActions.__new__(WebServerActions)
    state = actions.lower_third()
    assert state["active"] == {"main": None, "side": None}
    assert state["playing"] is False
    assert [c["name"] for c in state["channels"]] == ["main", "side"]
    assert [p["name"] for p in state["presets"]] == ["Break", "{p1} vs {p2} — {phase}"]
    ids = [p["id"] for p in state["presets"]]

    # One of the list by number, name or id, with its own duration
    assert actions.lower_third("show", "2")["active"]["main"]["id"] == ids[1]
    assert widget.timers["main"].interval() == 12000
    assert actions.lower_third("show", "break")["active"]["side"]["title"] == "Break"
    assert actions.lower_third("hide", ids[0])["active"]["side"] is None
    assert Up("main") == "{p1} vs {p2}"
    assert actions.lower_third("show", "nope") == ("UNKNOWN_PRESET", 404)
    assert actions.lower_third("nope") == ("UNKNOWN_ACTION", 400)

    # toggle hides the one that's up, and shows it otherwise
    assert actions.lower_third("toggle", ids[1])["active"]["main"] is None
    assert actions.lower_third("toggle", ids[1])["active"]["main"]["id"] == ids[1]
    assert widget.Rows()[1].showBt.isChecked()

    # Text given, with how it looks and its channel
    text = (" Hello ", None, 7, "right", "solid", "ff0000", None, "side")
    card = actions.lower_third("show", None, *text)["active"]["side"]
    assert (card["title"], card["style"], card["color"]) == ("Hello", "solid", "#ff0000")
    assert card["position"] == "right" and widget.timers["side"].interval() == 7000
    # The same text again toggles it
    assert actions.lower_third("toggle", None, *text)["active"]["side"] is None
    assert actions.lower_third("show", None, "Hello")["active"]["main"]["title"] == "Hello"
    # A channel that isn't there
    nowhere = ("Hello", None, None, None, None, None, None, "nope")
    assert actions.lower_third("show", None, *nowhere) == ("NOTHING_TO_SHOW", 400)

    # hide: a channel's, or all of them
    actions.lower_third("show", "Break")
    only = (None, None, None, None, None, None, None)
    assert actions.lower_third("hide", None, *only, "main")["active"]["main"] is None
    assert Up("side") == "Break"
    assert actions.lower_third("toggle")["active"]["side"] is None
    assert actions.lower_third("toggle") == ("NOTHING_TO_SHOW", 400)
    assert actions.lower_third("show") == ("NOTHING_TO_SHOW", 400)

    # The playlist
    assert actions.lower_third("playlist")["playing"] is True and Up("main") == "{p1} vs {p2}"
    assert actions.lower_third("playlist-on")["playing"] is True
    assert actions.lower_third("playlist")["playing"] is False and Up("main") is None
    actions.lower_third("show", "Break")
    assert actions.lower_third("playlist-off")["active"]["side"]["title"] == "Break"
    widget.Edit(2, {"loop": False})
    assert actions.lower_third("playlist-on") == ("NOTHING_TO_SHOW", 400)


def TestDashboard():
    from src.WebDashboard import DashboardActions

    widget = Widget(channels=["side"])

    # Without its hop to the GUI thread: this is it
    def Presets(*args):
        return DashboardActions.lower_third_presets.__wrapped__(None, *args)

    def Image(*args):
        return DashboardActions.lower_third_image.__wrapped__(None, *args)

    added = Presets("add", {"title": "Break", "channel": "side", "seconds": "5"})
    cue = added["presets"][0]
    assert (cue["name"], cue["channel"], cue["seconds"]) == ("Break", "side", 5)
    assert widget.list.count() == 1

    edited = Presets("edit", cue["id"], {"loop": True, "title": "Short break", "nope": 1})
    assert edited["presets"][0]["loop"] is True and edited["presets"][0]["id"] == cue["id"]
    # The row shows it
    assert widget.Rows()[0].texts["title"].text() == "Short break"
    assert Presets("edit", cue["id"], {"seconds": "soon"}) == ("BAD_VALUE", 400)
    assert Presets("edit", cue["id"], {"channel": "nope"})["presets"][0]["channel"] == "side"
    assert Presets("edit", "nope", {"loop": True}) == ("NOT_DONE", 404)

    # The library: a picture sent by the browser, kept under its own name only
    with tempfile.TemporaryDirectory() as folder:
        module.IMAGES_DIR = f"{folder}/lower_third"
        added = Image("../../logo.PNG", b"png")
        path = added["image"]
        assert path == f"{module.IMAGES_DIR}/logo.PNG" and added["images"] == [path]
        with open(path, "rb") as file:
            assert file.read() == b"png"
        assert Image("run.exe", b"x") == ("BAD_VALUE", 400)
        assert Image("empty.png", b"") == ("BAD_VALUE", 400)
        assert os.listdir(module.IMAGES_DIR) == ["logo.PNG"]
        # Picked for a lower third, then removed from the library
        assert Presets("edit", cue["id"], {"image": path})["presets"][0]["image"] == path
        assert Image("nope.png") == ("NOT_DONE", 404)
        assert Image("../lower_third/logo.PNG") == ("NOT_DONE", 404)
        removed = Image("logo.PNG")
        assert removed["images"] == [] and removed["presets"][0]["image"] == ""
        assert os.listdir(module.IMAGES_DIR) == []
    module.IMAGES_DIR = "./user_data/lower_third"

    # The channels
    def Channels(channels):
        return DashboardActions.lower_third_channels.__wrapped__(None, channels)

    state = Channels([*widget.channels, {"name": "alerts", "position": "right", "seconds": "4"}])
    assert [c["name"] for c in state["channels"]] == ["main", "side", "alerts"]
    assert state["channels"][2]["position"] == "right" and state["channels"][2]["seconds"] == 4
    assert SettingsManager.Get("lower_third.channels") == state["channels"]
    assert Channels([{"name": "x", "seconds": "soon"}]) == ("BAD_VALUE", 400)
    assert Channels(None) == ("BAD_VALUE", 400)
    assert Channels("nope") == ("BAD_VALUE", 400)
    assert len(widget.channels) == 3
    # Deleted: its lower third moves to main
    assert (
        Channels([c for c in widget.channels if c["name"] != "side"])["presets"][0]["channel"]
        == "main"
    )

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
    TestChannels,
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
