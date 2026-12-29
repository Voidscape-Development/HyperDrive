# Checks the layout theme model: checking themes, the CSS exported for the
# layouts, saving, importing and exporting themes, and the theme in use.
# Run from the repository root: python test/test_layout_themes.py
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

from src.StateManager import StateManager

StateManager.Set = lambda key, value: StateManager.state.__setitem__(key, value)

from src.LayoutOptions.LayoutThemes import (
    _BUILTIN_VALUES,
    APPLY_COLORS_FIELDS,
    BUILTIN_PREFIX,
    DEFAULT_THEME,
    BuiltinThemeNames,
    CssVariables,
    DefaultValues,
    ExportLayoutTheme,
    Fill,
    ImportLayoutTheme,
    LayoutThemes,
    LayoutThemeSchema,
    NormalizeLayoutTheme,
    StateExport,
    ValuesFromBase,
)


def ExpectInvalid(data):
    try:
        NormalizeLayoutTheme(data)
    except ValueError:
        return
    raise AssertionError(f"{data} should not be a layout theme")


def TestSchema():
    keys = set()
    for section in LayoutThemeSchema():
        for field in section.fields:
            key = (section.key, field.key)
            assert key not in keys, key
            keys.add(key)
            # Every default is valid for its own field
            assert (
                NormalizeLayoutTheme({"values": DefaultValues()})["values"][section.key][field.key]
                == field.default
            ), key
        # A group's fields are together, so its heading shows once
        groups = [f.group for f in section.fields if f.group]
        runs = [g for i, g in enumerate(groups) if i == 0 or groups[i - 1] != g]
        assert len(runs) == len(set(runs)), (section.key, runs)
        # A field enabled by a checkbox: one of its section's
        types = {f.key: f.type for f in section.fields}
        for field in section.fields:
            if field.enabled_by:
                assert types.get(field.enabled_by) == "checkbox", (section.key, field.key)
    # No two fields share a CSS custom property ("bracket"'s focus_* and "bracket_focus"'s)
    names = [f"--{s}-{f}".replace("_", "-") for s, f in keys]
    assert len(names) == len(set(names)), [n for n in names if names.count(n) > 1]
    # Each focus mode has its glow, its own color switch and its color
    bracket = {f.key for s in LayoutThemeSchema() if s.key == "bracket" for f in s.fields}
    for mode in ("sets", "rounds", "side", "player", "follow", "tour"):
        for key in ("focus_glow_{}", "focus_glow_custom_{}", "focus_glow_color_{}"):
            assert key.format(mode) in bracket, key.format(mode)
    print("TestSchema: OK")


def TestNormalize():
    ExpectInvalid(None)
    ExpectInvalid([])
    ExpectInvalid({"values": "nope"})

    # Empty theme: all defaults
    assert NormalizeLayoutTheme({}, "x") == {"name": "x", "values": DefaultValues()}

    theme = NormalizeLayoutTheme(
        {
            "name": " Mine ",
            "values": {
                "general": {
                    "primary_color": "#FF0000",
                    "text_color": "not a color",
                    "border_radius": "12",
                    "font_family": "  Roboto ",
                    "background": "#00ff00",
                    "unknown_field": 1,
                },
                "chip": {
                    "pronouns_display": "yes",
                    "seed_display": False,
                    "background": {"color": "#80112233", "gradient": True, "direction": "sideways"},
                },
                "bracket": {"score_background": 5},
                "not_a_section": {"a": 1},
            },
        }
    )
    values = theme["values"]
    assert theme["name"] == "Mine"
    assert values["general"]["primary_color"] == "#ff0000"
    assert values["general"]["text_color"] == "#ffffff"
    assert values["general"]["border_radius"] == 12
    assert values["general"]["font_family"] == "Roboto"
    # A plain color for a fill
    assert values["general"]["background"] == Fill("#00ff00")
    assert "unknown_field" not in values["general"]
    assert "not_a_section" not in values
    assert values["chip"]["pronouns_display"] is True
    assert values["chip"]["seed_display"] is False
    # Alpha is kept; missing and bad parts come from the default
    assert values["chip"]["background"] == {
        "color": "#80112233",
        "color2": "#121212",
        "gradient": True,
        "direction": "to right",
        "position": 50,
    }
    assert values["bracket"]["score_background"] == DefaultValues()["bracket"]["score_background"]

    # Out of range numbers are clamped
    assert (
        NormalizeLayoutTheme({"values": {"general": {"border_radius": 1000}}})["values"]["general"][
            "border_radius"
        ]
        == 64
    )
    assert (
        NormalizeLayoutTheme({"values": {"general": {"border_radius": True}}})["values"]["general"][
            "border_radius"
        ]
        == 0
    )
    print("TestNormalize: OK")


def TestCss():
    theme = NormalizeLayoutTheme(
        {
            "name": "t",
            "values": {
                "general": {"font_family": 'Bad"Font', "border_radius": 4},
                "chip": {
                    "text_color": "#80ff0000",
                    "background": {
                        "color": "#000000",
                        "color2": "#ffffff",
                        "gradient": True,
                        "direction": "to bottom",
                    },
                },
            },
        }
    )
    css = CssVariables(theme)
    assert css["--general-primary-color"] == "#ffb800"
    assert css["--general-border-radius"] == "4px"
    assert css["--general-font-family"] == '"BadFont"'
    assert css["--chip-text-color"] == "rgba(255, 0, 0, 0.502)"
    assert css["--chip-background"] == "linear-gradient(to bottom, #000000, #ffffff)"

    # Where the colors meet: a color hint, none for an even blend
    def Gradient(position):
        fill = Fill("#000000", "#ffffff", True, "to right", position)
        theme = NormalizeLayoutTheme({"name": "x", "values": {"chip": {"background": fill}}})
        return theme["values"]["chip"]["background"], CssVariables(theme)["--chip-background"]

    assert Gradient(30) == (
        dict(Fill("#000000", "#ffffff", True), position=30),
        "linear-gradient(to right, #000000, 30%, #ffffff)",
    )
    assert Gradient(50)[1] == "linear-gradient(to right, #000000, #ffffff)"
    # Out of range, not a number or missing (themes from before it)
    assert Gradient(150)[0]["position"] == 100
    assert Gradient(-5)[0]["position"] == 0
    assert Gradient(12.6)[0]["position"] == 13
    for bad in ("30", True, float("nan"), None):
        assert Gradient(bad)[0]["position"] == 50, bad
    before = {"color": "#000000", "color2": "#ffffff", "gradient": True, "direction": "to top"}
    normalized = NormalizeLayoutTheme({"name": "x", "values": {"chip": {"background": before}}})
    assert normalized["values"]["chip"]["background"]["position"] == 50
    assert css["--bracket-score-background"] == "#26272c"
    assert css["--bracket-sponsor-background"] == "rgba(0, 0, 0, 0.0)"
    # Toggles aren't CSS
    assert "--chip-pronouns-display" not in css

    assert CssVariables(NormalizeLayoutTheme({}))["--general-font-family"] == "inherit"

    exported = StateExport(theme)
    assert exported["name"] == "t"
    assert exported["values"]["chip"]["pronouns_display"] is True
    assert exported["stylesheet"].startswith(":root {\n")
    assert (
        "  --chip-background: linear-gradient(to bottom, #000000, #ffffff);\n"
        in exported["stylesheet"]
    )

    # The custom properties ApplyLayoutTheme() in layout/include/globals.js
    # maps onto the layouts' own
    defaults = CssVariables(NormalizeLayoutTheme({}))
    for key in (
        "--general-text-color",
        "--general-background",
        "--general-border-radius",
        "--general-chip-radius",
        "--general-primary-color",
        "--general-secondary-color",
        "--teams-team1-color",
        "--teams-team2-color",
        "--teams-team1-score-color",
        "--teams-team2-score-color",
        "--chip-text-color",
        "--chip-background",
        "--bracket-score-background",
        "--bracket-sponsor-background",
        "--bracket-winner-color",
        "--bracket-lines-color",
        "--stage-strike-striked-color",
        "--stage-strike-selected-color",
        "--versus-team1-sponsor-color",
        "--versus-team2-sponsor-color",
    ):
        assert key in defaults, key
    assert defaults["--stage-strike-striked-color"] == "rgba(0, 0, 0, 0.69)"
    print("TestCss: OK")


def TestLayoutDefaults():
    values = DefaultValues()
    # The default theme leaves the layouts' own colors alone...
    assert values["general"]["apply_colors"] is False
    assert values["versus"]["custom_sponsor_colors"] is False
    # ...and its display options show everything, as the layouts do
    assert values["general"]["text_case"] == "layout"
    assert values["animation"] == {"enabled": True, "speed": 100}
    assert all(values["chip"][k] is True for k in values["chip"] if k.endswith("_display"))

    # Its colors are the layouts' own (main.css), so turning "Use this
    # theme's colors" on doesn't change the look, and they change together
    import re

    with open("layout/main.css", encoding="utf-8") as f:
        root = re.search(r":root \{(.*?)\n\}", f.read(), re.S).group(1)
    tokens = dict(re.findall(r"(--[a-z0-9-]+):\s*(#[0-9a-f]{6});", root))
    for token, (section, field) in {
        "--accent-color": ("general", "primary_color"),
        "--accent-secondary-color": ("general", "secondary_color"),
        "--text-color": ("general", "text_color"),
        "--p1-score-bg-color": ("teams", "team1_color"),
        "--p2-score-bg-color": ("teams", "team2_color"),
        "--bracket-score-bg": ("bracket", "score_background"),
    }.items():
        value = values[section][field]
        value = value["color"] if isinstance(value, dict) else value
        assert tokens[token] == value, (token, tokens[token], value)
    assert values["bracket"]["winner_color"] == tokens["--accent-color"]

    theme = NormalizeLayoutTheme(
        {
            "values": {
                "general": {"text_case": "shouting"},
                "animation": {"speed": 1000},
                "standings": {"highlight_top": -3},
            }
        }
    )["values"]
    assert theme["general"]["text_case"] == "layout"
    assert theme["animation"]["speed"] == 400
    assert theme["standings"]["highlight_top"] == 0
    # The bracket focus layout's design is the layout as made (its index.css
    # and HyperDrive Companion's source have the same defaults)
    focus = values["bracket_focus"]
    assert not any(v for k, v in focus.items() if k.endswith("_custom"))
    assert (focus["loser_fade"], focus["score_width"], focus["line_width"]) == (40, 52, 5)
    assert (focus["focus_padding"], focus["caption_margin"], focus["min_zoom"]) == (60, 32, 0)
    assert all(focus[k] == 100 for k in focus if k.endswith("_size") and "accent" not in k)
    assert focus["caption_position"] == "bottom_center" and focus["easing"] == "smooth"
    css = CssVariables(NormalizeLayoutTheme({}))
    assert css["--bracket-focus-score-width"] == "52px"
    assert css["--bracket-focus-name-font"] == "inherit"
    assert "--bracket-focus-loser-mark" not in css
    # Every one index.css or index.js reads is a field
    with open("layout/bracket_focus/index.css", encoding="utf-8") as f:
        used = set(re.findall(r"--bracket-focus-([a-z-]+)", f.read()))
    with open("layout/bracket_focus/index.js", encoding="utf-8") as f:
        js = f.read()
    used |= set(re.findall(r'BF\("([a-z_]+)"', js))
    for block in ("STYLE_CHOICES", "STYLE_SWITCHES", "STYLE_SCALES"):
        body = re.search(block + r" = [{\[](.*?)[}\]];", js, re.S).group(1)
        used |= set(re.findall(r'^\s*"?([a-z_]+)"?[:,]', body, re.M))
    used = {key.replace("-", "_") for key in used} - {"color", "dim"}
    assert used <= set(focus), used - set(focus)
    print("TestLayoutDefaults: OK")


def TestImportExport():
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "Shared.json")
        theme = NormalizeLayoutTheme(
            {"name": "Shared", "values": {"general": {"primary_color": "#123456"}}}
        )
        ExportLayoutTheme(theme, path)
        with open(path) as f:
            assert json.load(f)["hyperdrive_layout_theme"] == 1
        assert ImportLayoutTheme(path) == theme

        # No name: the file's
        with open(path, "w") as f:
            json.dump({"hyperdrive_layout_theme": 1, "values": {}}, f)
        assert ImportLayoutTheme(path)["name"] == "Shared"

        # Files exported before the rename have the old key
        with open(path, "w") as f:
            json.dump({"tsh_layout_theme": 1, "values": {}}, f)
        assert ImportLayoutTheme(path)["name"] == "Shared"

        for content in ["{}", "not json", json.dumps({"values": {}})]:
            with open(path, "w") as f:
                f.write(content)
            try:
                ImportLayoutTheme(path)
                raise AssertionError(content)
            except ValueError:
                pass
        try:
            ImportLayoutTheme(os.path.join(folder, "missing.json"))
            raise AssertionError("missing file")
        except ValueError:
            pass
    print("TestImportExport: OK")


def TestManager():
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "user_data", "layout_themes.json")
        LayoutThemes.Load(path)
        assert LayoutThemes.ActiveName() == DEFAULT_THEME
        assert LayoutThemes.Active()["values"] == DefaultValues()
        assert LayoutThemes.UserThemes() == {}

        LayoutThemes.ExportToState()
        assert StateManager.state["layout_theme"]["name"] == "Default"

        # The default theme can't be overwritten
        for name in ("", DEFAULT_THEME):
            try:
                LayoutThemes.SaveTheme({"name": name, "values": {}})
                raise AssertionError(name)
            except ValueError:
                pass

        LayoutThemes.SaveTheme(
            {"name": "Mine", "values": {"general": {"primary_color": "#111111"}}}
        )
        assert LayoutThemes.UniqueName("Mine") == "Mine (2)"
        assert LayoutThemes.UniqueName("Default") == "Default (2)"
        # Saving a theme that isn't in use doesn't change the layouts, only the list
        assert StateManager.state["layout_theme"]["name"] == "Default"
        assert StateManager.state["layout_theme"]["themes"][0] == {"id": "Mine", "name": "Mine"}

        # Found by id or name, and next / previous go around the list
        ids = [theme["id"] for theme in LayoutThemes.List()]
        assert ids == ["Mine", *LayoutThemes.BuiltinNames()]
        assert LayoutThemes.Find("mine") == "Mine"
        assert LayoutThemes.Find("Esports neon") == ids[2]
        assert LayoutThemes.Find("Nope") is None
        assert LayoutThemes.Find("next") == ids[2]
        assert LayoutThemes.Find("previous") == "Mine"
        LayoutThemes.SetActive(ids[-1])
        assert LayoutThemes.Find("next") == "Mine"
        assert StateManager.state["layout_theme"]["id"] == ids[-1]
        LayoutThemes.SetActive(DEFAULT_THEME)

        LayoutThemes.SetActive("Mine")
        assert StateManager.state["layout_theme"]["name"] == "Mine"
        assert StateManager.state["layout_theme"]["css"]["--general-primary-color"] == "#111111"

        # Edits to the theme in use go straight to the layouts
        LayoutThemes.SaveTheme(
            {"name": "Mine", "values": {"general": {"primary_color": "#222222"}}}
        )
        assert StateManager.state["layout_theme"]["css"]["--general-primary-color"] == "#222222"

        # Kept in the file
        LayoutThemes.Load(path)
        assert LayoutThemes.ActiveName() == "Mine"
        assert LayoutThemes.Active()["values"]["general"]["primary_color"] == "#222222"

        # Renaming the theme in use keeps it in use
        LayoutThemes.SaveTheme(dict(LayoutThemes.Active(), name="Renamed"), "Mine")
        assert LayoutThemes.ActiveName() == "Renamed"
        assert list(LayoutThemes.UserThemes()) == ["Renamed"]
        assert StateManager.state["layout_theme"]["name"] == "Renamed"

        # Unknown themes fall back to the default
        LayoutThemes.SetActive("Nope")
        assert LayoutThemes.ActiveName() == DEFAULT_THEME

        LayoutThemes.SetActive("Renamed")
        LayoutThemes.DeleteTheme("Renamed")
        assert LayoutThemes.ActiveName() == DEFAULT_THEME
        assert StateManager.state["layout_theme"]["name"] == "Default"

        # A broken file means no user themes, not a crash
        with open(path, "w") as f:
            f.write("[1, 2")
        LayoutThemes.Load(path)
        assert LayoutThemes.UserThemes() == {}
        with open(path, "w") as f:
            json.dump({"active": "x", "themes": {"x": {"values": "bad"}, "y": {"values": {}}}}, f)
        LayoutThemes.Load(path)
        assert list(LayoutThemes.UserThemes()) == ["y"]
        assert LayoutThemes.ActiveName() == DEFAULT_THEME
    print("TestManager: OK")


def TestApplyColorsFields():
    """The fields the theme window says need "apply_colors" are the ones
    globals.js only sends with it on"""
    import re

    fields = {(s.key, f.key) for s in LayoutThemeSchema() for f in s.fields}
    assert APPLY_COLORS_FIELDS <= fields, APPLY_COLORS_FIELDS - fields
    with open("layout/include/globals.js", encoding="utf-8") as f:
        globalsJs = f.read()
    block = re.search(r"const THEME_COLORS = \{(.*?)\};", globalsJs, re.S).group(1)
    sent = set(re.findall(r'"--[a-z0-9-]+":\s*"(--[a-z0-9-]+)"', block))
    css = {f"--{s}-{f}".replace("_", "-"): (s, f) for s, f in fields}
    gated = {css[prop] for prop in sent}
    # Also behind apply_colors there: the background and the sponsor colors
    gated |= {
        ("general", "background"),
        ("versus", "custom_sponsor_colors"),
        ("versus", "team1_sponsor_color"),
        ("versus", "team2_sponsor_color"),
    }
    assert gated == APPLY_COLORS_FIELDS, gated ^ APPLY_COLORS_FIELDS
    print("TestApplyColorsFields: OK")


def TestValuesFromBase():
    from src.Theme import Contrast

    for base in ("#ff4d5e", "#2dd4bf", "#808080", "#000000", "#ffffff"):
        for light in (False, True):
            values = ValuesFromBase(base, light)
            # Only colors: the fonts, corners and what's shown stay as they are
            assert "font_family" not in values["general"] and "animation" not in values
            theme = NormalizeLayoutTheme({"values": values}, "x")["values"]
            for sectionKey, fields in values.items():
                for fieldKey, value in fields.items():
                    assert theme[sectionKey][fieldKey] == value, (base, light, fieldKey)
            general, teams = values["general"], values["teams"]
            assert Contrast(general["text_color"], values["chip"]["background"]["color"]) >= 7
            for team in ("team1", "team2"):
                assert Contrast(teams[team + "_score_color"], teams[team + "_color"]) >= 4.5
    assert ValuesFromBase("#2dd4bf")["general"]["primary_color"] == "#2dd4bf"
    print("TestValuesFromBase: OK")


def TestBuiltinThemes():
    import re

    assert list(BuiltinThemeNames()) == list(_BUILTIN_VALUES)
    schema = {s.key: {f.key: f for f in s.fields} for s in LayoutThemeSchema()}
    defaults = DefaultValues()
    with open("layout/main.css", encoding="utf-8") as f:
        fonts = set(re.findall(r'font-family:\s*"([^"]+)"', f.read()))

    for name, values in _BUILTIN_VALUES.items():
        theme = LayoutThemes.BuiltinTheme(name)
        assert theme["name"] == name
        for sectionKey, fields in values.items():
            for fieldKey, value in fields.items():
                # Every value is valid, so none was replaced by its default
                assert fieldKey in schema[sectionKey], (name, sectionKey, fieldKey)
                assert theme["values"][sectionKey][fieldKey] == value, (name, fieldKey)
                # They change the look only
                isCheckbox = schema[sectionKey][fieldKey].type == "checkbox"
                assert not isCheckbox or fieldKey == "apply_colors", (name, fieldKey)
        assert theme["values"]["general"]["apply_colors"] is True
        # What isn't set is the default
        for sectionKey, fields in defaults.items():
            for fieldKey, value in fields.items():
                if fieldKey not in values.get(sectionKey, {}):
                    assert theme["values"][sectionKey][fieldKey] == value, (name, fieldKey)
        # The layouts can load the font
        font = theme["values"]["general"]["font_family"]
        assert not font or font in fonts, (name, font)

    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "user_data", "layout_themes.json")
        LayoutThemes.Load(path)
        builtins = LayoutThemes.BuiltinNames()
        assert builtins[0] == DEFAULT_THEME and builtins[1:] == list(_BUILTIN_VALUES)

        name = BUILTIN_PREFIX + "esports_neon"
        assert LayoutThemes.IsBuiltin(name)
        LayoutThemes.SetActive(name)
        assert LayoutThemes.ActiveName() == name
        assert StateManager.state["layout_theme"]["name"] == "Esports Neon"
        assert StateManager.state["layout_theme"]["css"]["--general-primary-color"] == "#00e5ff"
        # Kept in the file, but not as a user theme
        LayoutThemes.Load(path)
        assert LayoutThemes.ActiveName() == name
        assert LayoutThemes.UserThemes() == {}

        # Built-in themes can't be overwritten, and their names are taken
        for taken in (name, BUILTIN_PREFIX + "new"):
            try:
                LayoutThemes.SaveTheme({"name": taken, "values": {}})
                raise AssertionError(taken)
            except ValueError:
                pass
        assert LayoutThemes.UniqueName("Esports Neon") == "Esports Neon (2)"

        # A file edited by hand can't sneak a user theme in under a built-in name
        with open(path, "w") as f:
            json.dump({"active": name, "themes": {name: {"values": {}}}}, f)
        LayoutThemes.Load(path)
        assert LayoutThemes.UserThemes() == {}
        assert LayoutThemes.Active()["values"]["general"]["primary_color"] == "#00e5ff"
    print("TestBuiltinThemes: OK")


if __name__ == "__main__":
    TestSchema()
    TestApplyColorsFields()
    TestBuiltinThemes()
    TestValuesFromBase()
    TestNormalize()
    TestCss()
    TestLayoutDefaults()
    TestImportExport()
    TestManager()
