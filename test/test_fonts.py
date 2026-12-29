# Checks the fonts HyperDrive and the layouts can use (reading font files,
# a theme's font with a style, the layouts' @font-face rules, fonts sent
# with a theme) and the font picker.
# Run from the repository root: python test/test_fonts.py
import json
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.abspath("."))
# Import only the modules needed, not the whole application
package = types.ModuleType("src")
package.__path__ = [os.path.abspath("src")]
sys.modules["src"] = package

from src.SettingsManager import SettingsManager

SettingsManager.SaveSettings = lambda: None
SettingsManager.settings = {}

from qtpy.QtWidgets import QApplication

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
app = QApplication.instance() or QApplication(sys.argv)

import src.Fonts as FontsModule
from src.FontPicker import (
    ROLE_FAMILY,
    SOURCE_MISSING,
    FontButton,
    FontLabel,
    FontPickerWindow,
)
from src.Fonts import (
    SOURCE_BUNDLED,
    SOURCE_IMPORTED,
    Fonts,
    FormatFont,
    ParseFont,
    ReadFont,
)
from src.Theme import THEME_DARK, BuiltinTheme, ExportTheme, ImportTheme

DEFAULT = ("Layout Default", "")
BOLD = "layout/fonts/Saira/Saira_Condensed-Bold.ttf"


def UserFonts(folder):
    FontsModule.USER_DIR = folder
    Fonts.Refresh()


def TestReadFont():
    assert ReadFont(BOLD) == ("Saira Condensed", 700, False, False)
    family, weight, italic, _ = ReadFont("layout/fonts/Saira/Saira-BlackItalic.ttf")
    assert (family, weight, italic) == ("Saira", 900, True)
    # A variable font has a range of weights
    assert ReadFont("layout/fonts/Oswald.ttf")[1] == (200, 700)
    assert ReadFont("layout/fonts/Red Hat Mono/RedHatMono-Regular.ttf")[3] is True
    for path in ("README.md", "nothing.ttf"):
        try:
            ReadFont(path)
        except ValueError:
            continue
        raise AssertionError(f"{path} isn't a font")


def TestParseFont():
    for value, parsed in [
        ("", ("", 0, False)),
        (" Roboto ", ("Roboto", 0, False)),
        ("Saira Condensed:600", ("Saira Condensed", 600, False)),
        ("Saira Condensed:600i", ("Saira Condensed", 600, True)),
        ("Saira Condensed:i", ("Saira Condensed", 0, True)),
        (None, ("", 0, False)),
    ]:
        assert ParseFont(value) == parsed, value
        assert ParseFont(FormatFont(*parsed)) == parsed
    assert FormatFont("", 600, True) == ""


def TestFamilies():
    families = Fonts.Families()
    saira = families["Saira Condensed"]
    assert saira.source == SOURCE_BUNDLED and len(saira.faces) == 18
    assert saira.Weights() == list(range(100, 1000, 100)) and saira.HasItalic()
    assert families["Oswald"].Weights() == [200, 300, 400, 500, 600, 700]
    # HyperDrive's come first, and aren't listed again as the system's
    assert list(families)[0] == "Bungee"
    assert len({name.lower() for name in families}) == len(families)
    # The layouts' own names for them
    assert Fonts.Family("NotoSans") is families["Noto Sans"]
    assert Fonts.Family("Nothing Like It") is None
    # Qt gets the files of a family once something draws in it
    font = Fonts.QtFont("Saira Condensed:800i")
    assert font.family() == "Saira Condensed" and int(font.weight()) == 800 and font.italic()
    assert int(Fonts.QtFont("Saira Condensed:600", bold=True).weight()) == 900
    assert int(Fonts.QtFont("Saira Condensed", bold=True).weight()) == 700


def TestFaces():
    # Its files as they are
    faces = Fonts.Faces("Saira Condensed")
    assert len(faces) == 18
    assert {"family": "Saira Condensed", "weight": "700", "style": "normal", "src": BOLD} in faces
    assert Fonts.Faces("Oswald") == [
        {
            "family": "Oswald",
            "weight": "200 700",
            "style": "normal",
            "src": "layout/fonts/Oswald.ttf",
        }
    ]
    # main.css has the layouts' own, and a system font needs none
    assert Fonts.Faces("NotoSans") == [] and Fonts.Faces("") == []
    assert Fonts.Faces("Nothing Like It:600") == []

    # A picked weight is the layouts' normal, and the others move as far
    by = {(f["weight"], f["style"]): f for f in Fonts.Faces("Saira Condensed:600")}
    assert len(by) == 18
    assert by["400", "normal"]["src"].endswith("Saira_Condensed-SemiBold.ttf")
    assert by["700", "normal"]["src"].endswith("Saira_Condensed-Black.ttf")
    assert by["100", "normal"]["src"].endswith("Saira_Condensed-Light.ttf")
    assert by["400", "italic"]["src"].endswith("Saira_Condensed-SemiBoldItalic.ttf")
    # Italic: all of it
    by = {(f["weight"], f["style"]): f for f in Fonts.Faces("Saira Condensed:i")}
    assert by["700", "normal"]["src"].endswith("Saira_Condensed-BoldItalic.ttf")
    # A variable font, within the weights it has. No italics: none made up
    by = {(f["weight"], f["style"]): f for f in Fonts.Faces("Oswald:600i")}
    assert len(by) == 9
    assert by["400", "normal"]["variation"] == 600 and by["900", "normal"]["variation"] == 700


def TestImportedFonts():
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as elsewhere:
        UserFonts(os.path.join(folder, "fonts"))
        # A font that isn't HyperDrive's: Saira Condensed, under another name
        with open(BOLD, "rb") as f:
            data = f.read()
        source = os.path.join(elsewhere, "Mine.ttf")
        with open(source, "wb") as f:
            f.write(
                data.replace(
                    "Saira Condensed".encode("utf-16-be"), "Mine Condensed!".encode("utf-16-be")
                )
            )
        assert Fonts.Import(source) == "Mine Condensed!"
        mine = Fonts.Family("Mine Condensed!")
        assert mine.source == SOURCE_IMPORTED
        assert Fonts.Faces("Mine Condensed!")[0]["src"].endswith("fonts/Mine.ttf")
        for path in ("README.md", os.path.join(elsewhere, "nothing.ttf")):
            try:
                Fonts.Import(path)
            except ValueError:
                continue
            raise AssertionError(f"{path} isn't a font")

        # It goes with a theme that uses it, and not with one that doesn't
        theme = {**BuiltinTheme(THEME_DARK), "name": "Mine", "font": "Mine Condensed!:700"}
        path = os.path.join(elsewhere, "theme.json")
        ExportTheme(theme, path)
        with open(path) as f:
            assert list(json.load(f)["fonts"]) == ["Mine.ttf"]
        ExportTheme({**theme, "font": "Saira Condensed"}, path + "2")
        with open(path + "2") as f:
            assert "fonts" not in json.load(f)

        Fonts.Remove(mine)
        assert Fonts.Family("Mine Condensed!") is None and not os.listdir(FontsModule.USER_DIR)
        assert ImportTheme(path)["font"] == "Mine Condensed!:700"
        assert Fonts.Family("Mine Condensed!").source == SOURCE_IMPORTED

        # Only fonts, and only into the fonts folder
        Fonts.Install({"../out.ttf": "AAAA", "bad.ttf": "not base64!", "x.exe": "AAAA", "n.ttf": 5})
        assert os.listdir(FontsModule.USER_DIR) == ["Mine.ttf"]
        assert not os.path.exists(os.path.join(folder, "out.ttf"))
    UserFonts("./user_data/fonts")


def TestPicker():
    assert FontLabel("", "Layout Default") == "Layout Default"
    assert FontLabel("NotoSans:600i", "") == "Noto Sans · SemiBold Italic"
    window = FontPickerWindow(None, "Saira Condensed:600i", DEFAULT, layouts=True)
    assert window.Selected().name == "Saira Condensed"
    assert window.details.Value() == "Saira Condensed:600i"
    # Another family keeps the style if it has it
    window.Rebuild("Saira")
    assert window.details.Value() == "Saira:600i"
    window.Rebuild("Bungee")
    assert window.details.Value() == "Bungee" and window.details.styleBox.isHidden()
    window.searchBar.setText("red hat")
    assert [
        window.model.item(row).data(ROLE_FAMILY).name for row in range(1, window.model.rowCount())
    ] == ["Red Hat Display", "Red Hat Mono"]
    window.monospaced.setChecked(True)
    assert window.Selected().name == "Red Hat Mono"
    window.details.SetWeight(700)
    window.Use()
    assert window.picked == "Red Hat Mono:700"

    # No font, and one that isn't here, which can't be picked again
    window = FontPickerWindow(None, "", DEFAULT)
    assert window.Selected().name == "" and window.details.Value() == ""
    window = FontPickerWindow(None, "Nothing Like It:600", DEFAULT, styles=False)
    assert window.Selected().source == SOURCE_MISSING
    window.Use()
    assert window.picked is None
    window.MoveSelection(1)
    assert window.Selected().name == "Bungee"

    button = FontButton(DEFAULT, layouts=True)
    button.SetValue("Nothing Like It")
    assert button.text() == "Nothing Like It" and button.toolTip() and not button.icon().isNull()
    button.SetValue("Saira Condensed:600")
    assert button.text() == "Saira Condensed · SemiBold" and button.icon().isNull()
    assert button.Value() == "Saira Condensed:600"


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("Test")]
    for test in tests:
        test()
        print(f"{test.__name__}: OK")
