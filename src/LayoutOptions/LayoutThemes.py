# Layout themes: the colors, fonts and display options the stream layouts use,
# so a whole look can be switched or shared without editing the layouts. A
# theme is a value for each field of LayoutThemeSchema(), grouped by section.
# There's a built-in default theme (the schema's defaults) and any number of
# user themes, which can be imported and exported as .json files. The theme in
# use is exported to the program state as "layout_theme": its values, plus
# ready to use CSS custom properties ("css" and "stylesheet") for layouts.
import json
import math
import os

import orjson
from loguru import logger
from qtpy.QtGui import QColor
from qtpy.QtWidgets import QApplication

from ..Fonts import Fonts, ParseFont
from ..StateManager import StateManager
from ..Theme import ColorsFromBase, Contrast

THEMES_FILE = "./user_data/layout_themes.json"
THEME_FILE_VERSION = 1

# The built-in theme's name in the file, whatever its translated label
DEFAULT_THEME = "default"

FIELD_CHECKBOX = "checkbox"
FIELD_COLOR = "color"
# A color, or a linear gradient between two colors, meeting at a position
FIELD_FILL = "fill"
FIELD_DROPDOWN = "dropdown"
FIELD_NUMBER = "number"
FIELD_FONT = "font"
FIELD_TEXT = "text"

GRADIENT_DIRECTIONS = [
    "to top left",
    "to top",
    "to top right",
    "to left",
    "to right",
    "to bottom left",
    "to bottom",
    "to bottom right",
]


# =====================================================
# SCHEMA
# =====================================================
# Where a gradient's two colors meet half and half, in % of the way from the
# first color's side; 50 is an even blend
DEFAULT_GRADIENT_POSITION = 50


def Fill(color, color2=None, gradient=False, direction="to right", position=None):
    return {
        "color": color,
        "color2": color2 or color,
        "gradient": gradient,
        "direction": direction,
        "position": DEFAULT_GRADIENT_POSITION if position is None else position,
    }


class Field:
    def __init__(
        self,
        key,
        label,
        type,
        default,
        options=None,
        minimum=0,
        maximum=100,
        suffix="",
        tooltip=None,
        enabled_by=None,
        group=None,
    ):
        self.key = key
        self.label = label
        self.type = type
        self.default = default
        # FIELD_DROPDOWN: [(value, label), ...]
        self.options = options or []
        # FIELD_NUMBER
        self.minimum = minimum
        self.maximum = maximum
        self.suffix = suffix
        self.tooltip = tooltip
        # Key of a checkbox of the same section: the field is only editable
        # (and only used) while it's on
        self.enabled_by = enabled_by
        # A heading the editor shows over this field and the ones after it
        # with the same group
        self.group = group


class Section:
    def __init__(self, key, label, fields):
        self.key = key
        self.label = label
        self.fields = fields


def _tr(text):
    return QApplication.translate("layout_themes", text)


def GradientDirectionLabels():
    return [
        ("to top left", _tr("Up and Left")),
        ("to top", _tr("Up")),
        ("to top right", _tr("Up and Right")),
        ("to left", _tr("Left")),
        ("to right", _tr("Right")),
        ("to bottom left", _tr("Down and Left")),
        ("to bottom", _tr("Down")),
        ("to bottom right", _tr("Down and Right")),
    ]


def FocusGlowFields():
    """The bracket section's focus glow options: for each focus mode, the
    glow on or off, and its own color instead of the focus highlight."""
    fields = []
    for mode, name in (
        ("sets", _tr("Focus Glow: Selection (Ctrl+Click)")),
        ("rounds", _tr("Focus Glow: Round Mode")),
        ("side", _tr("Focus Glow: Winners/Losers Side")),
        ("player", _tr("Focus Glow: Player's Run")),
        ("follow", _tr("Focus Glow: Followed Set")),
        ("tour", _tr("Focus Glow: Tour")),
    ):
        fields += [
            Field(
                f"focus_glow_{mode}",
                _tr("Glow"),
                FIELD_CHECKBOX,
                True,
                tooltip=_tr(
                    "The outline and glow around the sets the bracket focus layout zooms to, and their lines, in this focus mode"
                ),
                group=name,
            ),
            Field(
                f"focus_glow_custom_{mode}",
                _tr("Own Color"),
                FIELD_CHECKBOX,
                False,
                tooltip=_tr("Off: the glow takes the focus highlight color"),
                group=name,
            ),
            Field(
                f"focus_glow_color_{mode}",
                _tr("Color"),
                FIELD_COLOR,
                "#ffb800",
                enabled_by=f"focus_glow_custom_{mode}",
                group=name,
            ),
        ]
    return fields


def BracketFocusFields():
    """The bracket focus layout's design, as HyperDrive Companion's native
    source has it: sets, text, lines, round names, arrows' labels, standings,
    the focus caption and the camera. Their defaults are the layout as made."""

    def Number(key, label, default, minimum, maximum, suffix, group, tooltip=None):
        return Field(
            key,
            label,
            FIELD_NUMBER,
            default,
            minimum=minimum,
            maximum=maximum,
            suffix=suffix,
            group=group,
            tooltip=tooltip,
        )

    def Choice(key, label, options, group, tooltip=None):
        return Field(
            key, label, FIELD_DROPDOWN, options[0][0], options=options, group=group, tooltip=tooltip
        )

    def OwnColor(key, label, default, group, tooltip=None, fill=False):
        """A color of its own (or, for text, a color or gradient), used once switched on"""
        return [
            Field(f"{key}_custom", label, FIELD_CHECKBOX, False, group=group, tooltip=tooltip),
            Field(
                f"{key}_fill" if fill else f"{key}_color",
                _tr("Color"),
                FIELD_FILL if fill else FIELD_COLOR,
                Fill(default) if fill else default,
                enabled_by=f"{key}_custom",
                group=group,
            ),
        ]

    sets, text, lines = _tr("Sets"), _tr("Text and Shadows"), _tr("Lines")
    rounds, arrows = _tr("Round Names"), _tr("Arrow Labels")
    standings, caption, camera = _tr("Pool Standings"), _tr("Focus Caption"), _tr("Camera")
    sides = [("left", _tr("Left")), ("right", _tr("Right"))]
    accents = [
        ("under", _tr("Bar Under")),
        ("over", _tr("Bar Over")),
        ("left", _tr("Bar on the Left")),
        ("outline", _tr("Outline")),
        ("fill", _tr("Filled")),
        ("none", _tr("None")),
    ]
    shapes = [
        ("theme", _tr("Theme's Corners")),
        ("pill", _tr("Pill")),
        ("square", _tr("Square")),
    ]
    return [
        Number(
            "loser_fade",
            _tr("Loser Darkening"),
            40,
            0,
            90,
            "%",
            sets,
            _tr('How much the player who lost a set darkens, with "Dim Set Losers" on'),
        ),
        Choice(
            "loser_mark",
            _tr("Loser's Name"),
            [("none", _tr("Plain")), ("strike", _tr("Struck Through")), ("italic", _tr("Italic"))],
            sets,
        ),
        Choice(
            "winner_mark",
            _tr("Winner's Mark"),
            [
                ("none", _tr("None")),
                ("bar", _tr("Bar on the Left")),
                ("check", _tr("Check Mark")),
                ("color", _tr("Name in the Winner Highlight")),
            ],
            sets,
        ),
        Choice("score_side", _tr("Score Side"), sides[::-1], sets),
        Number("score_width", _tr("Score Width"), 52, 30, 120, "px", sets),
        Number("score_size", _tr("Score Text Size"), 100, 50, 200, "%", sets),
        Choice(
            "live_marker",
            _tr("Sets Being Played"),
            [("none", _tr("Not Marked")), ("dot", _tr("Red Dot")), ("edge", _tr("Red Edge"))],
            sets,
            _tr("Sets with a score that aren't over"),
        ),
        Choice(
            "sponsor_tag",
            _tr("Sponsor Tag"),
            [
                ("accent", _tr("Primary Color")),
                ("text", _tr("Text Color")),
                ("hidden", _tr("Hidden")),
            ],
            sets,
        ),
        Field(
            "sponsor_separator",
            _tr("Between Sponsor and Name"),
            FIELD_TEXT,
            "",
            group=sets,
            tooltip=_tr("E.g. | for TAG | Name. Empty: a space"),
        ),
        Choice(
            "long_names",
            _tr("Names Too Long"),
            [("squeeze", _tr("Squeezed to Fit")), ("ellipsis", _tr("Cut With …"))],
            sets,
        ),
        Choice(
            "seed_style",
            _tr("Seed Style"),
            [("plain", "1"), ("hash", "#1"), ("badge", _tr("Badge"))],
            sets,
        ),
        Choice("seed_side", _tr("Seed Side"), sides, sets),
        Choice(
            "icon_shape",
            _tr("Avatars, Flags and Logos"),
            [
                ("theme", _tr("Theme's Corners")),
                ("square", _tr("Square")),
                ("rounded", _tr("Rounded")),
                ("circle", _tr("Round")),
            ],
            sets,
        ),
        Number("icon_size", _tr("Avatars, Flags and Logos Size"), 100, 50, 150, "%", sets),
        *OwnColor("winners", _tr("Winners Side's Own Background"), "#12111c", sets),
        *OwnColor("losers", _tr("Losers Side's Own Background"), "#12111c", sets),
        Number("text_size", _tr("Text Size"), 100, 50, 200, "%", text),
        Field("name_font", _tr("Names' Font"), FIELD_FONT, "", group=text),
        *OwnColor("name_text", _tr("Names' Own Color"), "#ffffff", text, fill=True),
        *OwnColor(
            "score_text",
            _tr("Scores' Own Color"),
            "#ffffff",
            text,
            _tr("The winner's score keeps the text color of the winner highlight"),
            fill=True,
        ),
        Choice(
            "name_weight",
            _tr("Names' Weight"),
            [("bold", _tr("Bold")), ("normal", _tr("Regular"))],
            text,
        ),
        Field("score_font", _tr("Scores' Font"), FIELD_FONT, "", group=text),
        Number("letter_spacing", _tr("Letter Spacing"), 1, 0, 10, "px", text),
        Number("shadow", _tr("Shadow Strength"), 100, 0, 200, "%", text),
        Choice(
            "line_shape",
            _tr("Line Shape"),
            [
                ("square", _tr("Square Elbows")),
                ("rounded", _tr("Rounded Elbows")),
                ("diagonal", _tr("Straight")),
            ],
            lines,
        ),
        Number("line_width", _tr("Line Width"), 5, 1, 20, "px", lines),
        *OwnColor(
            "line_decided",
            _tr("Own Color out of Decided Sets"),
            "#000000",
            lines,
            _tr("Off: the bracket lines color"),
        ),
        *OwnColor("line_pending", _tr("Own Color out of Sets Not Decided"), "#000000", lines),
        Field(
            "pending_dashed",
            _tr("Dashed out of Sets Not Decided"),
            FIELD_CHECKBOX,
            False,
            group=lines,
        ),
        *OwnColor("round_background", _tr("Own Background"), "#12111c", rounds),
        *OwnColor("round_text", _tr("Own Text Color"), "#ffffff", rounds, fill=True),
        Number("round_text_size", _tr("Text Size"), 100, 50, 200, "%", rounds),
        Field("round_font", _tr("Font"), FIELD_FONT, "", group=rounds),
        Field("round_corners_custom", _tr("Own Corners"), FIELD_CHECKBOX, False, group=rounds),
        Field(
            "round_corners",
            _tr("Corner Roundness"),
            FIELD_NUMBER,
            6,
            minimum=0,
            maximum=40,
            suffix="px",
            enabled_by="round_corners_custom",
            group=rounds,
        ),
        Choice(
            "round_accent",
            _tr("Round in Focus"),
            accents,
            rounds,
            _tr("Where the focus highlight goes on the name of a round in focus"),
        ),
        Number("round_accent_size", _tr("Its Thickness"), 4, 1, 16, "px", rounds),
        Choice("arrow_shape", _tr("Shape"), shapes, arrows),
        *OwnColor("arrow_background", _tr("Own Background"), "#12111c", arrows),
        *OwnColor("arrow_text", _tr("Own Text Color"), "#ffffff", arrows),
        Field(
            "standings_columns",
            _tr("Columns, in Order"),
            FIELD_TEXT,
            "rank,name,record,points,diff,buchholz",
            group=standings,
            tooltip=_tr(
                "rank, name, record, points, diff and buchholz, separated by commas. "
                "The Standings section says which are shown"
            ),
        ),
        Field(
            "standings_zebra", _tr("Shade Every Other Row"), FIELD_CHECKBOX, False, group=standings
        ),
        *OwnColor(
            "standings_top",
            _tr("Own Color for the Top"),
            "#ffb800",
            standings,
            _tr("Off: the winner highlight"),
        ),
        Choice(
            "caption_position",
            _tr("Position"),
            [
                ("bottom_center", _tr("Bottom Center")),
                ("bottom_left", _tr("Bottom Left")),
                ("bottom_right", _tr("Bottom Right")),
                ("top_center", _tr("Top Center")),
                ("top_left", _tr("Top Left")),
                ("top_right", _tr("Top Right")),
                ("middle_left", _tr("Middle Left")),
                ("middle_right", _tr("Middle Right")),
            ],
            caption,
            _tr("The camera keeps that side free"),
        ),
        Number("caption_margin", _tr("Margin"), 32, 0, 200, "px", caption),
        Choice("caption_accent", _tr("Accent"), accents, caption),
        Number("caption_accent_size", _tr("Accent Thickness"), 4, 1, 16, "px", caption),
        Choice("caption_shape", _tr("Shape"), shapes, caption),
        Number("caption_padding", _tr("Padding"), 28, 0, 80, "px", caption),
        Number("caption_text_size", _tr("Text Size"), 100, 50, 200, "%", caption),
        Number("caption_opacity", _tr("Background Opacity"), 100, 0, 100, "%", caption),
        *OwnColor("caption_background", _tr("Own Background"), "#12111c", caption),
        *OwnColor("caption_text", _tr("Own Text Color"), "#ffffff", caption, fill=True),
        Number("focus_padding", _tr("Room Around What's in Focus"), 60, 0, 400, "px", camera),
        Number(
            "min_zoom",
            _tr("Minimum Zoom"),
            0,
            0,
            500,
            "%",
            camera,
            _tr(
                "How small the bracket is drawn, at least: a big one stays readable, cropped. 0 for none"
            ),
        ),
        Choice(
            "easing",
            _tr("Movement"),
            [
                ("smooth", _tr("Smooth")),
                ("sine", _tr("Gentle")),
                ("out", _tr("Fast Then Slow")),
                ("linear", _tr("Steady")),
            ],
            camera,
        ),
    ]


def LayoutThemeSchema():
    """Everything a layout theme sets. Adding a field here is all it takes for
    it to be editable, saved in themes and exported."""
    # Colors, fonts and shapes only reach the layouts with "apply_colors" on,
    # so the default theme leaves every layout looking as it was made. Display
    # options and animations always apply (their defaults change nothing).
    return [
        Section(
            "general",
            _tr("General"),
            [
                Field(
                    "apply_colors",
                    _tr("Use This Theme's Colors in Layouts"),
                    FIELD_CHECKBOX,
                    False,
                    tooltip=_tr(
                        "Off: layouts keep their own colors and corners, and only this theme's "
                        "display options, font and animations apply"
                    ),
                ),
                Field(
                    "primary_color",
                    _tr("Primary Color"),
                    FIELD_COLOR,
                    "#ffb800",
                    tooltip=_tr("Highlights: winners, the current set, the selected stage"),
                ),
                Field(
                    "secondary_color",
                    _tr("Secondary Color"),
                    FIELD_COLOR,
                    "#121212",
                    tooltip=_tr("Headers and labels behind the primary color"),
                ),
                Field("text_color", _tr("Text Color"), FIELD_COLOR, "#ffffff"),
                Field("background", _tr("Background"), FIELD_FILL, Fill("#121212")),
                Field(
                    "font_family",
                    _tr("Font"),
                    FIELD_FONT,
                    "",
                    tooltip=_tr("Layout Default: each layout keeps its own font"),
                ),
                Field(
                    "text_case",
                    _tr("Text Case"),
                    FIELD_DROPDOWN,
                    "layout",
                    options=[
                        ("layout", _tr("Layout Default")),
                        ("uppercase", _tr("UPPERCASE")),
                        ("none", _tr("As Typed")),
                    ],
                ),
                Field(
                    "border_radius",
                    _tr("Corner Roundness"),
                    FIELD_NUMBER,
                    0,
                    minimum=0,
                    maximum=64,
                    suffix="px",
                ),
                Field(
                    "chip_radius",
                    _tr("Small Corner Roundness"),
                    FIELD_NUMBER,
                    5,
                    minimum=0,
                    maximum=64,
                    suffix="px",
                    tooltip=_tr("Badges, seeds and other small boxes"),
                ),
            ],
        ),
        Section(
            "animation",
            _tr("Animations"),
            [
                Field(
                    "enabled",
                    _tr("Animate Changes"),
                    FIELD_CHECKBOX,
                    True,
                    tooltip=_tr("Off: layouts change instantly, without fades or slides"),
                ),
                Field(
                    "speed",
                    _tr("Animation Speed"),
                    FIELD_NUMBER,
                    100,
                    minimum=25,
                    maximum=400,
                    suffix="%",
                    tooltip=_tr("Higher is faster"),
                ),
            ],
        ),
        Section(
            "teams",
            _tr("Teams"),
            [
                Field(
                    "team1_color",
                    _tr("Team 1 Color"),
                    FIELD_COLOR,
                    "#e53935",
                    tooltip=_tr(
                        "Used where a layout has no scoreboard team color, e.g. brackets and top 8"
                    ),
                ),
                Field("team2_color", _tr("Team 2 Color"), FIELD_COLOR, "#1e88e5"),
                Field("team1_score_color", _tr("Team 1 Score Text"), FIELD_COLOR, "#ffffff"),
                Field("team2_score_color", _tr("Team 2 Score Text"), FIELD_COLOR, "#ffffff"),
            ],
        ),
        Section(
            "chip",
            _tr("Player Chips"),
            [
                Field("pronouns_display", _tr("Display Player Pronouns"), FIELD_CHECKBOX, True),
                Field("seed_display", _tr("Display Player Seed Number"), FIELD_CHECKBOX, True),
                Field(
                    "social_media_display", _tr("Display Player Social Media"), FIELD_CHECKBOX, True
                ),
                Field(
                    "country_flag_display", _tr("Display Player Country Flag"), FIELD_CHECKBOX, True
                ),
                Field("state_flag_display", _tr("Display Player State Flag"), FIELD_CHECKBOX, True),
                Field("avatar_display", _tr("Display Player Avatar"), FIELD_CHECKBOX, True),
                Field("losers_display", _tr("Display Losers [L] Badge"), FIELD_CHECKBOX, True),
                Field("text_color", _tr("Text Color"), FIELD_COLOR, "#ffffff"),
                Field("background", _tr("Background"), FIELD_FILL, Fill("#121212")),
            ],
        ),
        Section(
            "bracket",
            _tr("Bracket"),
            [
                Field("avatar_display", _tr("Display Player Avatar"), FIELD_CHECKBOX, True),
                Field("character_display", _tr("Display Player Character"), FIELD_CHECKBOX, True),
                Field(
                    "country_flag_display", _tr("Display Player Country Flag"), FIELD_CHECKBOX, True
                ),
                Field("state_flag_display", _tr("Display Player State Flag"), FIELD_CHECKBOX, True),
                Field("seed_display", _tr("Display Player Seed Number"), FIELD_CHECKBOX, True),
                Field("round_names_display", _tr("Display Round Names"), FIELD_CHECKBOX, True),
                Field(
                    "identifier_display",
                    _tr("Display Set Letters"),
                    FIELD_CHECKBOX,
                    False,
                    tooltip=_tr("The set's letter (A, B...) next to each set"),
                ),
                Field(
                    "pending_display",
                    _tr("Display Where Players Come From"),
                    FIELD_CHECKBOX,
                    True,
                    tooltip=_tr('Shows e.g. "Winner of C" in sets still waiting for a player'),
                ),
                Field("dim_losers", _tr("Dim Players Who Lost the Set"), FIELD_CHECKBOX, True),
                Field(
                    "score_background",
                    _tr("Score Background"),
                    FIELD_FILL,
                    # main.css's --bracket-score-bg
                    Fill("#26272c"),
                ),
                Field(
                    "sponsor_background",
                    _tr("Sponsor Background"),
                    FIELD_FILL,
                    # None, as in the layouts
                    Fill("#00000000"),
                ),
                Field("winner_color", _tr("Winner Highlight"), FIELD_COLOR, "#ffb800"),
                Field("lines_color", _tr("Bracket Lines Color"), FIELD_COLOR, "#000000"),
                Field(
                    "focus_color",
                    _tr("Focus Highlight"),
                    FIELD_COLOR,
                    "#ffb800",
                    tooltip=_tr("Outline of the sets the bracket focus layout zooms to"),
                ),
                Field(
                    "focus_dim",
                    _tr("Opacity of Sets Out of Focus"),
                    FIELD_NUMBER,
                    30,
                    minimum=0,
                    maximum=100,
                    suffix="%",
                    tooltip=_tr("In the bracket focus layout, while it zooms to some sets"),
                ),
                Field(
                    "focus_max_zoom",
                    _tr("Bracket Focus Maximum Zoom"),
                    FIELD_NUMBER,
                    200,
                    minimum=50,
                    maximum=500,
                    suffix="%",
                    tooltip=_tr(
                        "How big the bracket focus layout draws a set it zooms to, at most"
                    ),
                ),
                Field(
                    "focus_time",
                    _tr("Bracket Focus Zoom Time"),
                    FIELD_NUMBER,
                    1000,
                    minimum=100,
                    maximum=5000,
                    suffix="ms",
                    tooltip=_tr(
                        "How long the bracket focus layout takes to zoom to what's in focus. "
                        "Longer is smoother"
                    ),
                ),
                Field(
                    "focus_label_display",
                    _tr("Display What's in Focus"),
                    FIELD_CHECKBOX,
                    True,
                    tooltip=_tr(
                        "The bracket focus layout's caption, e.g. the round or the player in focus"
                    ),
                ),
                # The focus highlight's glow, per focus mode (BracketFocusHelper's
                # modes): off, the sets in focus are only zoomed to and the rest
                # dimmed. Its color is the focus highlight's, or the mode's own.
                *FocusGlowFields(),
            ],
        ),
        Section("bracket_focus", _tr("Bracket Focus"), BracketFocusFields()),
        Section(
            "standings",
            _tr("Standings"),
            [
                Field("game_diff_display", _tr("Display Game Difference"), FIELD_CHECKBOX, True),
                Field("points_display", _tr("Display Points"), FIELD_CHECKBOX, True),
                Field(
                    "buchholz_display",
                    _tr("Display Buchholz (Swiss)"),
                    FIELD_CHECKBOX,
                    False,
                    tooltip=_tr("The sum of the opponents' points, used to break ties"),
                ),
                Field(
                    "highlight_top",
                    _tr("Highlight the Top"),
                    FIELD_NUMBER,
                    0,
                    minimum=0,
                    maximum=64,
                    tooltip=_tr(
                        "Highlights this many players at the top, e.g. the ones going on. 0 for none"
                    ),
                ),
            ],
        ),
        Section(
            "stage_strike",
            _tr("Stage Strike"),
            [
                Field("stage_names_display", _tr("Display Stage Names"), FIELD_CHECKBOX, True),
                Field("striker_display", _tr("Display Who Struck or Picked"), FIELD_CHECKBOX, True),
                Field("striked_color", _tr("Struck Stage Tint"), FIELD_COLOR, "#b0000000"),
                Field("selected_color", _tr("Selected Stage Outline"), FIELD_COLOR, "#ffb800"),
            ],
        ),
        Section(
            "stream_queue",
            _tr("Stream Queue"),
            [
                Field(
                    "sets_count",
                    _tr("Sets Displayed"),
                    FIELD_NUMBER,
                    0,
                    minimum=0,
                    maximum=20,
                    tooltip=_tr("0: as many as the layout's own settings say (all by default)"),
                ),
                Field(
                    "first_set_display",
                    _tr("Display the First Set of the Queue"),
                    FIELD_CHECKBOX,
                    True,
                    tooltip=_tr("Off: skips the set being played, which stays first in the queue"),
                ),
                Field("eta_display", _tr("Display When Sets Should Start"), FIELD_CHECKBOX, True),
                Field("station_display", _tr("Display Stations"), FIELD_CHECKBOX, False),
                Field("avatar_display", _tr("Display Player Avatars"), FIELD_CHECKBOX, True),
            ],
        ),
        Section(
            "versus",
            _tr("Versus"),
            [
                Field(
                    "custom_sponsor_colors",
                    _tr("Custom Sponsor Colors"),
                    FIELD_CHECKBOX,
                    False,
                    tooltip=_tr("Off: sponsors take a lighter shade of the team's color"),
                ),
                Field(
                    "team1_sponsor_color",
                    _tr("Team 1 Sponsor Color"),
                    FIELD_COLOR,
                    "#000000",
                    enabled_by="custom_sponsor_colors",
                ),
                Field(
                    "team2_sponsor_color",
                    _tr("Team 2 Sponsor Color"),
                    FIELD_COLOR,
                    "#000000",
                    enabled_by="custom_sponsor_colors",
                ),
            ],
        ),
    ]


# The fields that only reach the layouts with "apply_colors" on (globals.js's
# THEME_COLORS), as (section, field)
APPLY_COLORS_FIELDS = {
    ("general", "primary_color"),
    ("general", "secondary_color"),
    ("general", "text_color"),
    ("general", "background"),
    ("general", "border_radius"),
    ("general", "chip_radius"),
    ("teams", "team1_color"),
    ("teams", "team2_color"),
    ("teams", "team1_score_color"),
    ("teams", "team2_score_color"),
    ("chip", "text_color"),
    ("chip", "background"),
    ("bracket", "score_background"),
    ("bracket", "sponsor_background"),
    ("bracket", "winner_color"),
    ("bracket", "lines_color"),
    ("stage_strike", "striked_color"),
    ("stage_strike", "selected_color"),
    ("versus", "custom_sponsor_colors"),
    ("versus", "team1_sponsor_color"),
    ("versus", "team2_sponsor_color"),
}


# The other built-in themes' names in the file start with this, so they can't
# clash with a user theme's
BUILTIN_PREFIX = "builtin:"


def BuiltinThemeNames():
    """The ready-made themes after the default one, as {name: label}, in the
    order they're listed."""
    return {
        BUILTIN_PREFIX + "esports_neon": _tr("Esports Neon"),
        BUILTIN_PREFIX + "clean_minimal": _tr("Clean Minimal"),
        BUILTIN_PREFIX + "classic_broadcast": _tr("Classic Broadcast"),
        BUILTIN_PREFIX + "daytime": _tr("Daytime"),
        BUILTIN_PREFIX + "crimson": _tr("Crimson"),
        BUILTIN_PREFIX + "inferno": _tr("Inferno"),
        BUILTIN_PREFIX + "espresso": _tr("Espresso"),
        BUILTIN_PREFIX + "abyss": _tr("Abyss"),
        BUILTIN_PREFIX + "glacier": _tr("Glacier"),
        BUILTIN_PREFIX + "frost": _tr("Frost"),
        BUILTIN_PREFIX + "pitch": _tr("Pitch"),
        BUILTIN_PREFIX + "voltage": _tr("Voltage"),
        BUILTIN_PREFIX + "arcade": _tr("Arcade"),
        BUILTIN_PREFIX + "blackout": _tr("Blackout"),
        BUILTIN_PREFIX + "dusk": _tr("Dusk"),
        BUILTIN_PREFIX + "royal": _tr("Royal"),
        BUILTIN_PREFIX + "sunset": _tr("Sunset"),
        BUILTIN_PREFIX + "rose": _tr("Rosé"),
        BUILTIN_PREFIX + "sakura": _tr("Sakura"),
        BUILTIN_PREFIX + "sage": _tr("Sage"),
    }


def _Look(colors, teams, fills, style=None, speed=None, light=False):
    """A built-in theme's values from its palette. colors: primary, secondary,
    text, bracket lines. teams: the two teams' colors, then their score text
    colors (team 1's is also the bracket scores' text). fills: the background,
    the chips, the bracket scores and sponsors, each a color or a gradient as
    "color color2 direction". style: the font, text case and the two corner radii,
    or None to leave them out."""
    primary, secondary, text, lines = colors.split()
    background, chip, score, sponsor = (
        Fill(*fill[:2], True, " ".join(fill[2:])) if len(fill) > 1 else Fill(*fill)
        for fill in map(str.split, fills)
    )
    font, case, radius, chipRadius = style.split() if style else [None] * 4
    teamKeys = ("team1_color", "team2_color", "team1_score_color", "team2_score_color")
    return {
        "general": {
            "apply_colors": True,
            "primary_color": primary,
            "secondary_color": secondary,
            "text_color": text,
            "background": background,
            **(
                {
                    "font_family": font,
                    "text_case": case,
                    "border_radius": int(radius),
                    "chip_radius": int(chipRadius),
                }
                if style
                else {}
            ),
        },
        **({"animation": {"speed": speed}} if speed else {}),
        "teams": dict(zip(teamKeys, teams.split())),
        "chip": {"text_color": text, "background": chip},
        "bracket": {
            "score_background": score,
            "sponsor_background": sponsor,
            "winner_color": primary,
            "lines_color": lines,
            "focus_color": primary,
        },
        "stage_strike": {
            "striked_color": "#b3ffffff" if light else "#c0" + secondary[1:],
            "selected_color": primary,
        },
    }


def ValuesFromBase(base, light=False):
    """A theme's colors worked out from one, as the values to change: the base
    color as the primary color and team 1, its opposite hue as team 2, and the
    backgrounds, lines and text tinted with it. Fonts, corners and what's shown
    aren't in it."""
    c = ColorsFromBase(base, light)
    accent = QColor(c["accent"])
    hue, saturation, lightness, _ = accent.getHslF()
    team2 = QColor.fromHslF((max(hue, 0) + 0.5) % 1, saturation, lightness).name()
    score1, score2 = (
        max("#ffffff", "#000000", key=lambda color: Contrast(color, team))
        for team in (c["accent"], team2)
    )
    return _Look(
        f"{c['accent']} {c['window']} {c['text']} {c['border']}",
        f"{c['accent']} {team2} {score1} {score2}",
        [f"{c['surface']} {c['window']} to bottom", c["raised"], c["accent"], c["border"]],
        light=light,
    )


# Their values, over the defaults. They only change how the layouts look
# (colors, fonts, corners, animations), never what they show. Their fonts
# are ones layout/main.css loads, so they work without being installed.
_BUILTIN_VALUES = {
    BUILTIN_PREFIX + "esports_neon": {
        "general": {
            "apply_colors": True,
            "primary_color": "#00e5ff",
            "secondary_color": "#0a0618",
            "text_color": "#ffffff",
            "background": Fill("#0a0618", "#1a0b3a", True, "to bottom right"),
            "text_case": "uppercase",
            "border_radius": 0,
            "chip_radius": 2,
        },
        "animation": {"speed": 150},
        "teams": {
            "team1_color": "#ff2bd6",
            "team2_color": "#00e5ff",
            "team1_score_color": "#ffffff",
            "team2_score_color": "#0a0618",
        },
        "chip": {
            "text_color": "#ffffff",
            "background": Fill("#1a0b3a", "#0a0618", True, "to right"),
        },
        "bracket": {
            "score_background": Fill("#ff2bd6", "#7a00ff", True, "to right"),
            "sponsor_background": Fill("#7a00ff", "#0a0618", True, "to right"),
            "winner_color": "#00e5ff",
            "lines_color": "#ff2bd6",
            "focus_color": "#00e5ff",
        },
        "stage_strike": {"striked_color": "#c00a0618", "selected_color": "#00e5ff"},
    },
    BUILTIN_PREFIX + "clean_minimal": {
        "general": {
            "apply_colors": True,
            "primary_color": "#a5b4fc",
            "secondary_color": "#1e293b",
            "text_color": "#f1f5f9",
            "background": Fill("#0f172a"),
            "font_family": "NotoSans",
            "text_case": "none",
            "border_radius": 12,
            "chip_radius": 8,
        },
        "animation": {"speed": 85},
        "teams": {
            "team1_color": "#f87171",
            "team2_color": "#60a5fa",
            "team1_score_color": "#0f172a",
            "team2_score_color": "#0f172a",
        },
        "chip": {"text_color": "#f1f5f9", "background": Fill("#1e293b")},
        "bracket": {
            "score_background": Fill("#334155"),
            "sponsor_background": Fill("#475569"),
            "winner_color": "#a5b4fc",
            "lines_color": "#475569",
            "focus_color": "#a5b4fc",
        },
        "stage_strike": {"striked_color": "#b30f172a", "selected_color": "#a5b4fc"},
    },
    BUILTIN_PREFIX + "classic_broadcast": {
        "general": {
            "apply_colors": True,
            "primary_color": "#d4a017",
            "secondary_color": "#0b1f3a",
            "text_color": "#ffffff",
            "background": Fill("#132f57", "#0b1f3a", True, "to bottom"),
            "font_family": "RobotoCondensed",
            "text_case": "uppercase",
            "border_radius": 2,
            "chip_radius": 2,
        },
        "teams": {
            "team1_color": "#c8102e",
            "team2_color": "#1d4ed8",
            "team1_score_color": "#ffffff",
            "team2_score_color": "#ffffff",
        },
        "chip": {
            "text_color": "#ffffff",
            "background": Fill("#132f57", "#0b1f3a", True, "to bottom"),
        },
        "bracket": {
            "score_background": Fill("#d4a017", "#a87c0c", True, "to bottom"),
            "sponsor_background": Fill("#132f57"),
            "winner_color": "#d4a017",
            "lines_color": "#3a5a85",
            "focus_color": "#d4a017",
        },
        "stage_strike": {"striked_color": "#c00b1f3a", "selected_color": "#d4a017"},
    },
    BUILTIN_PREFIX + "daytime": {
        "general": {
            "apply_colors": True,
            "primary_color": "#2563eb",
            "secondary_color": "#e2e8f0",
            "text_color": "#0f172a",
            "background": Fill("#ffffff", "#f1f5f9", True, "to bottom"),
            "font_family": "NotoSans",
            "border_radius": 8,
            "chip_radius": 6,
        },
        "teams": {
            "team1_color": "#dc2626",
            "team2_color": "#2563eb",
            "team1_score_color": "#ffffff",
            "team2_score_color": "#ffffff",
        },
        "chip": {"text_color": "#0f172a", "background": Fill("#ffffff")},
        "bracket": {
            "score_background": Fill("#2563eb"),
            "sponsor_background": Fill("#e2e8f0"),
            "winner_color": "#f59e0b",
            "lines_color": "#94a3b8",
            "focus_color": "#2563eb",
        },
        "stage_strike": {"striked_color": "#b3ffffff", "selected_color": "#2563eb"},
    },
    # The same looks as the application themes of the same names
    BUILTIN_PREFIX + "crimson": _Look(
        "#ff4d5e #170d0f #f5e9ea #6b3a44",
        "#ff4d5e #f5e9ea #170d0f #170d0f",
        ["#2e1a1f #170d0f to bottom", "#3a2127", "#ff4d5e", "#4a2a31"],
        "SairaCondensed uppercase 2 2",
    ),
    BUILTIN_PREFIX + "inferno": _Look(
        "#ff7a1a #140b08 #ffffff #8a3716",
        "#ff3b30 #ffb300 #140b08 #140b08",
        ["#2a0f08 #0d0706 to bottom right", "#2a140c", "#ffb300 #ff7a1a to bottom", "#4a2818"],
        "SairaCondensed uppercase 0 2",
        speed=140,
    ),
    BUILTIN_PREFIX + "espresso": _Look(
        "#e0a458 #1b1512 #f2e8dd #6b5445",
        "#e0a458 #f2e8dd #1b1512 #1b1512",
        ["#322720 #1b1512 to bottom", "#3d3027", "#e0a458", "#4a3a30"],
        "RobotoCondensed uppercase 4 3",
    ),
    BUILTIN_PREFIX + "abyss": _Look(
        "#2dd4bf #071a1e #e2f4f5 #2f6c7a",
        "#2dd4bf #fb923c #071a1e #071a1e",
        ["#13343c #071a1e to bottom right", "#163d46", "#2dd4bf", "#1f4c57"],
        "NotoSans none 8 6",
    ),
    BUILTIN_PREFIX + "glacier": _Look(
        "#7dd3fc #0b1b2e #f0f9ff #3b6a94",
        "#fb7185 #38bdf8 #0b1b2e #0b1b2e",
        ["#12304d #0b1b2e to bottom", "#163a5c", "#e0f2fe", "#23496f"],
        "NotoSans none 10 6",
        speed=85,
    ),
    BUILTIN_PREFIX + "frost": _Look(
        "#88c0d0 #2e3440 #eceff4 #616e88",
        "#bf616a #5e81ac #ffffff #ffffff",
        ["#2e3440", "#3b4252", "#4c566a", "#434c5e"],
        "NotoSans none 6 4",
        speed=85,
    ),
    BUILTIN_PREFIX + "pitch": _Look(
        "#b6f23c #08170f #ffffff #2f6b47",
        "#facc15 #f8fafc #08170f #08170f",
        ["#0f2a1b #08170f to bottom", "#143524", "#b6f23c", "#22492f"],
        "RobotoCondensed uppercase 4 3",
    ),
    BUILTIN_PREFIX + "voltage": _Look(
        "#b6f23c #0d0f12 #eef1f5 #4a5262",
        "#b6f23c #eef1f5 #0d0f12 #0d0f12",
        ["#0d0f12", "#1e2229", "#b6f23c", "#2f3541"],
        "SairaCondensed uppercase 0 0",
        speed=150,
    ),
    BUILTIN_PREFIX + "arcade": _Look(
        "#39ff14 #020a04 #d6ffd0 #1f6b2a",
        "#39ff14 #ffb000 #020a04 #020a04",
        ["#020a04", "#0a1f0e", "#39ff14", "#0f3315"],
        "Roboto uppercase 0 0",
        speed=150,
    ),
    BUILTIN_PREFIX + "blackout": _Look(
        "#ffffff #000000 #ffffff #555555",
        "#e11d2e #ffffff #ffffff #000000",
        ["#0a0a0a", "#1c1c1c", "#e11d2e", "#333333"],
        "Roboto uppercase 0 0",
    ),
    BUILTIN_PREFIX + "dusk": _Look(
        "#a78bfa #16161d #e8e8f2 #55556e",
        "#a78bfa #f0abfc #16161d #16161d",
        ["#292936 #16161d to bottom right", "#2f2f3e", "#a78bfa", "#3c3c4f"],
        "NotoSans none 12 8",
        speed=85,
    ),
    BUILTIN_PREFIX + "royal": _Look(
        "#e9c46a #1a0f2e #fbf5ff #5b3a94",
        "#e9c46a #9d4edd #1a0f2e #ffffff",
        ["#2a1650 #140a26 to bottom right", "#33205c", "#e9c46a #c79a2e to bottom", "#45297a"],
        "SairaCondensed uppercase 6 4",
    ),
    BUILTIN_PREFIX + "sunset": _Look(
        "#ffd166 #2b0f3a #ffffff #d0608a",
        "#ff6b4a #ffd166 #2b0f3a #2b0f3a",
        ["#b3245f #2b0f3a to bottom", "#2b0f3a", "#ffb347 #ff6b4a to bottom", "#6a2c66"],
        "NotoSans none 14 10",
    ),
    BUILTIN_PREFIX + "rose": _Look(
        "#d6336c #f3e1e4 #2d1b1f #cfa5ad",
        "#d6336c #2d1b1f #ffffff #ffffff",
        ["#faf0f1 #f3e1e4 to bottom", "#ffffff", "#d6336c", "#f3e1e4"],
        "Roboto layout 4 4",
        light=True,
    ),
    BUILTIN_PREFIX + "sakura": _Look(
        "#be185d #fce7f3 #3b1026 #e9a8c6",
        "#db2777 #7c3aed #ffffff #ffffff",
        ["#fff5f9 #fde2ee to bottom", "#ffffff", "#be185d", "#fce7f3"],
        "NotoSans none 12 8",
        light=True,
    ),
    BUILTIN_PREFIX + "sage": _Look(
        "#15803d #dfeae1 #1a2a20 #9db5a3",
        "#15803d #b45309 #ffffff #ffffff",
        ["#fbfdfb #eef4ef to bottom", "#ffffff", "#15803d", "#dfeae1"],
        "NotoSans none 8 6",
        light=True,
    ),
}


def DefaultValues(schema=None):
    return {
        section.key: {field.key: _Copy(field.default) for field in section.fields}
        for section in (schema or LayoutThemeSchema())
    }


# =====================================================
# NORMALIZING VALUES
# =====================================================
def _Copy(value):
    return dict(value) if isinstance(value, dict) else value


def _Color(value, default):
    color = QColor(value.strip()) if isinstance(value, str) else QColor()
    if not color.isValid():
        return default
    # Same format as ColorButton
    if color.alpha() < 255:
        return color.name(QColor.NameFormat.HexArgb)
    return color.name()


def NormalizeValue(field, value):
    """value checked against the field, or the field's default."""
    if field.type == FIELD_CHECKBOX:
        return value if isinstance(value, bool) else field.default
    if field.type == FIELD_COLOR:
        return _Color(value, field.default)
    if field.type == FIELD_FILL:
        default = field.default
        if isinstance(value, str):
            # A plain color
            color = _Color(value, default["color"])
            return Fill(color, color)
        if not isinstance(value, dict):
            return _Copy(default)
        direction = value.get("direction")
        position = value.get("position")
        if (
            isinstance(position, bool)
            or not isinstance(position, (int, float))
            or not math.isfinite(position)
        ):
            # Themes from before it: an even blend
            position = default.get("position", DEFAULT_GRADIENT_POSITION)
        return {
            "color": _Color(value.get("color"), default["color"]),
            "color2": _Color(value.get("color2"), default["color2"]),
            "gradient": value.get("gradient")
            if isinstance(value.get("gradient"), bool)
            else default["gradient"],
            "direction": direction if direction in GRADIENT_DIRECTIONS else default["direction"],
            "position": max(0, min(100, round(position))),
        }
    if field.type == FIELD_DROPDOWN:
        values = [option[0] for option in field.options]
        return value if value in values else field.default
    if field.type == FIELD_NUMBER:
        if isinstance(value, bool):
            return field.default
        try:
            number = int(value)
        except (TypeError, ValueError):
            return field.default
        return max(field.minimum, min(field.maximum, number))
    if field.type in (FIELD_FONT, FIELD_TEXT):
        return value.strip() if isinstance(value, str) else field.default
    return field.default


def NormalizeLayoutTheme(data, name=None, schema=None):
    """Checks a layout theme (from the themes file or a shared file) and
    fills in what's missing with the defaults. Raises ValueError if it isn't
    a layout theme."""
    if not isinstance(data, dict) or not isinstance(data.get("values", {}), dict):
        raise ValueError("Not a HyperDrive layout theme")
    values = data.get("values", {})
    schema = schema or LayoutThemeSchema()

    theme = {"name": str(name or data.get("name") or "").strip(), "values": {}}
    for section in schema:
        stored = values.get(section.key)
        stored = stored if isinstance(stored, dict) else {}
        theme["values"][section.key] = {
            field.key: NormalizeValue(field, stored.get(field.key, field.default))
            for field in section.fields
        }
    return theme


# =====================================================
# CSS
# =====================================================
def CssColor(color):
    # Qt writes alpha first (#AARRGGBB), CSS last; rgba() reads the same in both
    qcolor = QColor(color)
    if not qcolor.isValid():
        return "transparent"
    if qcolor.alpha() < 255:
        return (
            f"rgba({qcolor.red()}, {qcolor.green()}, {qcolor.blue()}, {round(qcolor.alphaF(), 3)})"
        )
    return qcolor.name()


def CssValue(field, value):
    """The value as a CSS property value, or None if it isn't one."""
    if field.type == FIELD_COLOR:
        return CssColor(value)
    if field.type == FIELD_FILL:
        if value.get("gradient"):
            colors = [CssColor(value["color"]), CssColor(value["color2"])]
            position = value.get("position", DEFAULT_GRADIENT_POSITION)
            # A color hint moves where they meet; an even blend needs none
            if position != DEFAULT_GRADIENT_POSITION:
                colors.insert(1, f"{position}%")
            return f"linear-gradient({value['direction']}, {', '.join(colors)})"
        return CssColor(value["color"])
    if field.type == FIELD_NUMBER:
        return f"{value}{field.suffix}"
    if field.type == FIELD_FONT:
        if not value:
            return "inherit"
        return '"' + ParseFont(value)[0].replace('"', "").replace("\\", "") + '"'
    return None


def CssVariables(theme, schema=None):
    """--<section>-<field> custom properties, with underscores as dashes."""
    css = {}
    for section in schema or LayoutThemeSchema():
        for field in section.fields:
            value = CssValue(field, theme["values"][section.key][field.key])
            if value is not None:
                css[f"--{section.key}-{field.key}".replace("_", "-")] = value
    return css


def FontValues(theme, schema=None):
    """The theme's fonts, as the font fields have them"""
    return [
        theme["values"][section.key][field.key]
        for section in schema or LayoutThemeSchema()
        for field in section.fields
        if field.type == FIELD_FONT and theme["values"][section.key][field.key]
    ]


def StateExport(theme, schema=None):
    css = CssVariables(theme, schema)
    return {
        "name": theme["name"],
        "values": theme["values"],
        "css": css,
        # Rules of the same font are the same: once each
        "fonts": list(
            {str(rule): rule for v in FontValues(theme, schema) for rule in Fonts.Faces(v)}.values()
        ),
        "stylesheet": ":root {\n" + "".join(f"  {k}: {v};\n" for k, v in css.items()) + "}\n",
    }


# =====================================================
# THEME FILES
# =====================================================
def ExportLayoutTheme(theme, path):
    theme = NormalizeLayoutTheme(theme)
    data = {"hyperdrive_layout_theme": THEME_FILE_VERSION, **theme}
    # The fonts the user added go with it, so it looks the same elsewhere
    fonts = Fonts.Embed(FontValues(theme))
    if fonts:
        data["fonts"] = fonts
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def ImportLayoutTheme(path):
    """Reads a layout theme file. Raises ValueError if it isn't one."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(str(e))
    # Files exported before the rename to HyperDrive have the old key
    if not isinstance(data, dict) or not (
        "hyperdrive_layout_theme" in data or "tsh_layout_theme" in data
    ):
        raise ValueError("Not a HyperDrive layout theme")
    name = data.get("name") or os.path.splitext(os.path.basename(path))[0]
    theme = NormalizeLayoutTheme(data, name)
    Fonts.Install(data.get("fonts"))
    return theme


# =====================================================
# SAVED THEMES
# =====================================================
class LayoutThemes:
    """The user's layout themes and which one is in use, kept in
    user_data/layout_themes.json:
    {"active": name, "themes": {name: {"values": {...}}}}"""

    data = {"active": DEFAULT_THEME, "themes": {}}
    path = THEMES_FILE

    # =====================================================
    # SAVED THEMES
    # =====================================================
    @staticmethod
    def Load(path=None):
        LayoutThemes.path = path or THEMES_FILE
        try:
            with open(LayoutThemes.path, "rb") as f:
                data = orjson.loads(f.read())
            if not isinstance(data, dict):
                raise ValueError("Not a layout themes file")
        except FileNotFoundError:
            data = {}
        except Exception as e:
            logger.error(f"Could not read {LayoutThemes.path}: {e}")
            data = {}
        themes = data.get("themes") if isinstance(data.get("themes"), dict) else {}
        LayoutThemes.data = {
            "active": data.get("active") if isinstance(data.get("active"), str) else DEFAULT_THEME,
            "themes": themes,
        }

    @staticmethod
    def Save():
        try:
            os.makedirs(os.path.dirname(LayoutThemes.path) or ".", exist_ok=True)
            with open(LayoutThemes.path, "wb") as f:
                f.write(orjson.dumps(LayoutThemes.data, option=orjson.OPT_INDENT_2))
        except OSError as e:
            logger.error(f"Could not save {LayoutThemes.path}: {e}")

    @staticmethod
    def UserThemes():
        themes = {}
        for name, data in LayoutThemes.data["themes"].items():
            if LayoutThemes.IsBuiltin(name) or name.startswith(BUILTIN_PREFIX):
                continue
            try:
                themes[name] = NormalizeLayoutTheme(data, name)
            except ValueError:
                pass
        return themes

    @staticmethod
    def SaveTheme(theme, oldName=None):
        theme = NormalizeLayoutTheme(theme)
        if not theme["name"] or theme["name"] == DEFAULT_THEME:
            raise ValueError("A layout theme needs a name")
        if theme["name"].startswith(BUILTIN_PREFIX):
            raise ValueError("Built-in layout themes can't be changed")
        themes = LayoutThemes.data["themes"]
        if oldName and oldName != theme["name"]:
            themes.pop(oldName, None)
            if LayoutThemes.data.get("active") == oldName:
                LayoutThemes.data["active"] = theme["name"]
        themes[theme["name"]] = {"values": theme["values"]}
        LayoutThemes.Save()
        # Also when it isn't in use: the list of themes changed
        LayoutThemes.ExportToState()
        return theme

    @staticmethod
    def DeleteTheme(name):
        LayoutThemes.data["themes"].pop(name, None)
        if LayoutThemes.data.get("active") == name:
            LayoutThemes.data["active"] = DEFAULT_THEME
        LayoutThemes.Save()
        LayoutThemes.ExportToState()

    @staticmethod
    def UniqueName(name):
        name = (name or "").strip() or _tr("Custom Theme")
        taken = set(LayoutThemes.UserThemes())
        for builtin in LayoutThemes.BuiltinNames():
            taken |= {builtin, LayoutThemes.DisplayName(builtin)}
        if name not in taken:
            return name
        i = 2
        while f"{name} ({i})" in taken:
            i += 1
        return f"{name} ({i})"

    # =====================================================
    # BUILT-IN THEMES
    # =====================================================
    @staticmethod
    def DefaultTheme():
        return {"name": DEFAULT_THEME, "values": DefaultValues()}

    @staticmethod
    def BuiltinNames():
        """The default theme and the ready-made ones, in the order they're listed."""
        return [DEFAULT_THEME, *BuiltinThemeNames()]

    @staticmethod
    def BuiltinTheme(name):
        if name == DEFAULT_THEME:
            return LayoutThemes.DefaultTheme()
        return NormalizeLayoutTheme({"values": _BUILTIN_VALUES[name]}, name)

    @staticmethod
    def DisplayName(name):
        if name == DEFAULT_THEME:
            return _tr("Default")
        return BuiltinThemeNames().get(name, name)

    @staticmethod
    def List():
        """Every theme as {"id", "name"}, in the order the window lists them:
        the user's, then the built-in ones"""
        names = [*sorted(LayoutThemes.UserThemes(), key=str.lower), *LayoutThemes.BuiltinNames()]
        return [{"id": name, "name": LayoutThemes.DisplayName(name)} for name in names]

    @staticmethod
    def Find(name):
        """A theme's id from its id or its name (case ignored), or "next" /
        "previous" for the one after or before the one in use, or None"""
        ids = [theme["id"] for theme in LayoutThemes.List()]
        if name in ("next", "previous"):
            i = ids.index(LayoutThemes.ActiveName())
            return ids[(i + (1 if name == "next" else -1)) % len(ids)]
        name = str(name).strip().casefold()
        return next(
            (
                t["id"]
                for t in LayoutThemes.List()
                if name in (t["id"].casefold(), t["name"].casefold())
            ),
            None,
        )

    @staticmethod
    def IsBuiltin(name):
        return name == DEFAULT_THEME or name in _BUILTIN_VALUES

    # =====================================================
    # ACTIVE THEME
    # =====================================================
    @staticmethod
    def ActiveName():
        active = LayoutThemes.data.get("active")
        if LayoutThemes.IsBuiltin(active) or active in LayoutThemes.UserThemes():
            return active
        return DEFAULT_THEME

    @staticmethod
    def Active():
        """The theme in use, as a theme dict."""
        name = LayoutThemes.ActiveName()
        if LayoutThemes.IsBuiltin(name):
            return LayoutThemes.BuiltinTheme(name)
        return LayoutThemes.UserThemes()[name]

    @staticmethod
    def SetActive(name):
        known = LayoutThemes.IsBuiltin(name) or name in LayoutThemes.UserThemes()
        LayoutThemes.data["active"] = name if known else DEFAULT_THEME
        LayoutThemes.Save()
        LayoutThemes.ExportToState()

    @staticmethod
    def ExportToState():
        theme = dict(LayoutThemes.Active())
        theme["name"] = LayoutThemes.DisplayName(theme["name"])
        StateManager.Set(
            "layout_theme",
            {**StateExport(theme), "id": LayoutThemes.ActiveName(), "themes": LayoutThemes.List()},
        )
