# HyperDrive's own look: a palette and style sheet on top of Qt's Fusion style.
# A theme is a set of colors plus corner roundness, spacing and font. There
# are two built-in themes (dark and light, with a configurable accent),
# "follow system", and any number of named custom themes, which can be
# imported and exported as .json files. Settings live under "appearance"
# and are edited on the Appearance page of the settings window.
import json
import os
import re

from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .Fonts import Fonts
from .SettingsManager import SettingsManager

THEME_DARK = "dark"
THEME_LIGHT = "light"
THEME_SYSTEM = "system"
# appearance.theme is "custom:<name>" for a custom theme
CUSTOM_PREFIX = "custom:"
# and "preset:<key>" for one of the built-in presets
PRESET_PREFIX = "preset:"

DEFAULT_THEME = THEME_DARK
# The HyperDrive logo's amber (assets/BRAND.md). On a light background the
# logo uses a deeper amber, so the light theme does too.
DEFAULT_ACCENT = "#ffb800"
DEFAULT_ACCENT_ON_LIGHT = "#f0a500"
# The tint of notices that aren't warnings, blended into each theme's colors
INFO_COLOR = "#4f8cff"
DANGER_COLOR = "#e5484d"
# A status light that's on (the command bar's completed sets). It's only a
# dot, so one green does for dark and light themes.
STATUS_OK_COLOR = "#3fbf6f"
DEFAULT_UI_SCALE = 100
UI_SCALES = [80, 90, 100, 110, 125, 150, 175, 200]
# Qt waits 700 ms before showing a tooltip
TOOLTIP_DELAY_MS = 100
# After a theme is applied, before the widgets that don't show are styled:
# time for the window to be painted
RESTYLE_HIDDEN_MS = 50

# The colors a theme sets. Hover and disabled shades are worked out from them.
COLOR_KEYS = ["window", "surface", "raised", "border", "text", "muted", "accent"]

DEFAULT_RADIUS = 6
MAX_RADIUS = 16

SPACING_COMPACT = "compact"
SPACING_NORMAL = "normal"
SPACING_COMFORTABLE = "comfortable"
DEFAULT_SPACING = SPACING_NORMAL
# Padding (vertical, horizontal) in px for each kind of control
_SPACING = {
    SPACING_COMPACT: {
        "button": (2, 8),
        "input": (1, 5),
        "tab": (4, 10),
        "menu": (3, 20),
        "item": (1, 5),
    },
    SPACING_NORMAL: {
        "button": (4, 10),
        "input": (3, 6),
        "tab": (6, 12),
        "menu": (5, 24),
        "item": (3, 6),
    },
    SPACING_COMFORTABLE: {
        "button": (7, 14),
        "input": (6, 8),
        "tab": (8, 16),
        "menu": (7, 28),
        "item": (6, 8),
    },
}

THEME_FILE_VERSION = 1

_BUILTIN_COLORS = {
    THEME_DARK: {
        "window": "#14151b",
        "surface": "#1c1e26",
        "raised": "#262935",
        "border": "#353a4a",
        "text": "#e9eaf0",
        "muted": "#9298ab",
    },
    THEME_LIGHT: {
        "window": "#f2f3f7",
        "surface": "#ffffff",
        "raised": "#e7e9f0",
        "border": "#c9cdd9",
        "text": "#1b1d27",
        "muted": "#5c6275",
    },
}


def _Preset(colors, radius=None):
    # A preset from its colors, in COLOR_KEYS' order
    preset = {"colors": dict(zip(COLOR_KEYS, colors.split()))}
    return preset if radius is None else {**preset, "radius": radius}


# Ready-made themes to start from. They can't be edited, but "New custom
# theme..." copies the one in use. Names are in PresetNames().
_PRESETS = {
    "midnight": {
        "colors": {
            "window": "#0b1020",
            "surface": "#121a2e",
            "raised": "#1b2540",
            "border": "#2a3658",
            "text": "#e6ebf7",
            "muted": "#8f9bbd",
            "accent": "#4f8cff",
        },
        "radius": 8,
    },
    "graphite": {
        "colors": {
            "window": "#1a1a1a",
            "surface": "#232323",
            "raised": "#2e2e2e",
            "border": "#3d3d3d",
            "text": "#ececec",
            "muted": "#a3a3a3",
            "accent": "#ff7a1a",
        },
        "radius": 4,
    },
    "oled": {
        "colors": {
            "window": "#000000",
            "surface": "#0a0a0a",
            "raised": "#161616",
            "border": "#2a2a2a",
            "text": "#f2f2f2",
            "muted": "#9a9a9a",
            "accent": DEFAULT_ACCENT,
        },
    },
    "synthwave": {
        "colors": {
            "window": "#1a1029",
            "surface": "#231538",
            "raised": "#2f1d4a",
            "border": "#4a2d6e",
            "text": "#f3e8ff",
            "muted": "#b49ad6",
            "accent": "#ff4fd8",
        },
        "radius": 10,
    },
    "forest": {
        "colors": {
            "window": "#0f1a14",
            "surface": "#15231b",
            "raised": "#1d3026",
            "border": "#2c4638",
            "text": "#e4f2e9",
            "muted": "#93b3a0",
            "accent": "#4ade80",
        },
    },
    "paper": {
        "colors": {
            "window": "#f4efe6",
            "surface": "#fbf8f2",
            "raised": "#ebe4d6",
            "border": "#d4c9b4",
            "text": "#2b2620",
            "muted": "#665d50",
            "accent": "#c2410c",
        },
    },
    "soft_blue": {
        "colors": {
            "window": "#eef3fb",
            "surface": "#ffffff",
            "raised": "#e1e9f6",
            "border": "#c3d0e6",
            "text": "#1a2433",
            "muted": "#526077",
            "accent": "#2563eb",
        },
        "radius": 8,
    },
    # The same looks as the layout themes of the same names
    "crimson": _Preset("#170d0f #211316 #2e1a1f #4a2a31 #f5e9ea #b89a9f #ff4d5e"),
    "inferno": _Preset("#140b08 #1f110b #2c1810 #4a2818 #fbeee6 #bc9c8a #ff7a1a", 2),
    "espresso": _Preset("#1b1512 #251d18 #322720 #4a3a30 #f2e8dd #b5a08d #e0a458"),
    "abyss": _Preset("#071a1e #0c252b #13343c #1f4c57 #e2f4f5 #8ab3b8 #2dd4bf", 8),
    "glacier": _Preset("#0b1b2e #10263f #163452 #23496f #f0f9ff #8fb0cc #7dd3fc", 10),
    "frost": _Preset("#242933 #2e3440 #3b4252 #4c566a #eceff4 #a9b4c8 #88c0d0"),
    "pitch": _Preset("#08170f #0d2117 #143021 #22492f #f1f8f3 #8fb39c #b6f23c", 4),
    "voltage": _Preset("#0d0f12 #14171c #1e2229 #2f3541 #eef1f5 #949cab #b6f23c", 3),
    "arcade": _Preset("#020a04 #06140a #0a1f0e #1f6b2a #d6ffd0 #7fc487 #39ff14", 0),
    "blackout": _Preset("#0a0a0a #121212 #1c1c1c #333333 #ffffff #a0a0a0 #ff3347", 0),
    "dusk": _Preset("#16161d #1e1e28 #292936 #3c3c4f #e8e8f2 #9a9ab0 #a78bfa", 10),
    "royal": _Preset("#140a26 #1d1036 #2a1650 #45297a #fbf5ff #b3a0d0 #e9c46a"),
    "sunset": _Preset("#24102f #32153f #431c50 #6a2c66 #fff1f5 #d0a3bf #ff6b4a", 12),
    "rose": _Preset("#faf0f1 #ffffff #f3e1e4 #e0c4c9 #2d1b1f #755860 #d6336c", 8),
    "sakura": _Preset("#fdf2f8 #ffffff #fbe3ef #f0c2d8 #3b1026 #7a5068 #7c3aed", 12),
    "sage": _Preset("#eef4ef #fbfdfb #dfeae1 #bfd0c3 #1a2a20 #53685a #15803d"),
    # Borders in the text color and square corners, so every control's edge
    # stands out
    "high_contrast_dark": {
        "colors": {
            "window": "#000000",
            "surface": "#000000",
            "raised": "#1a1a1a",
            "border": "#ffffff",
            "text": "#ffffff",
            "muted": "#e0e0e0",
            "accent": "#ffff00",
        },
        "radius": 0,
        "spacing": SPACING_COMFORTABLE,
    },
    "high_contrast_light": {
        "colors": {
            "window": "#ffffff",
            "surface": "#ffffff",
            "raised": "#f0f0f0",
            "border": "#000000",
            "text": "#000000",
            "muted": "#262626",
            "accent": "#0033cc",
        },
        "radius": 0,
        "spacing": SPACING_COMFORTABLE,
    },
}


# =====================================================
# THEME DATA
# =====================================================
def ColorLabels():
    return {
        "window": QApplication.translate("settings.appearance", "Background"),
        "surface": QApplication.translate("settings.appearance", "Panels and Inputs"),
        "raised": QApplication.translate("settings.appearance", "Buttons"),
        "border": QApplication.translate("settings.appearance", "Borders"),
        "text": QApplication.translate("settings.appearance", "Text"),
        "muted": QApplication.translate("settings.appearance", "Secondary Text"),
        "accent": QApplication.translate("settings.appearance", "Accent"),
    }


def SpacingLabels():
    return {
        SPACING_COMPACT: QApplication.translate("settings.appearance", "Compact"),
        SPACING_NORMAL: QApplication.translate("settings.appearance", "Normal"),
        SPACING_COMFORTABLE: QApplication.translate("settings.appearance", "Comfortable"),
    }


def Blend(a, b, amount):
    # a mixed with amount of b
    a, b = QColor(a), QColor(b)
    return QColor(
        round(a.red() + (b.red() - a.red()) * amount),
        round(a.green() + (b.green() - a.green()) * amount),
        round(a.blue() + (b.blue() - a.blue()) * amount),
    )


def Luminance(color):
    # WCAG relative luminance
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    color = QColor(color)
    return (
        0.2126 * channel(color.red())
        + 0.7152 * channel(color.green())
        + 0.0722 * channel(color.blue())
    )


def Contrast(a, b):
    # WCAG contrast ratio, from 1 to 21
    la, lb = sorted([Luminance(a), Luminance(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def ReadableOn(background, color, ratio=4.5):
    """color, made darker or lighter until it reads as text on background."""
    color = QColor(color)
    lighten = Luminance(background) < 0.18
    for _ in range(20):
        if Contrast(color, background) >= ratio:
            break
        color = color.lighter(112) if lighten else color.darker(112)
    return color


def ColorsFromBase(base, light=False):
    """A whole theme's colors worked out from one: the backgrounds, borders and
    text tinted with its hue, and the color itself, kept visible, as the accent."""
    base = QColor(base)
    hue, tint = max(base.hslHueF(), 0), min(base.hslSaturationF(), 0.6)
    # Each color's lightness in a dark theme, then in a light one
    levels = {
        "window": (0.08, 0.95),
        "surface": (0.115, 0.99),
        "raised": (0.16, 0.91),
        "border": (0.26, 0.8),
        "text": (0.93, 0.13),
        "muted": (0.66, 0.38),
    }
    colors = {key: QColor.fromHslF(hue, tint, level[light]) for key, level in levels.items()}
    colors["muted"] = ReadableOn(colors["raised"], colors["muted"])
    # As picked unless it would all but vanish into the window: text on and in
    # the accent is worked out apart, so it needn't read as text itself
    accent = ReadableOn(colors["window"], base, 1.5)
    # Black can't be lightened, nor white darkened
    colors["accent"] = accent if Contrast(accent, colors["window"]) >= 1.5 else colors["text"]
    return {key: colors[key].name() for key in COLOR_KEYS}


def BuiltinTheme(mode, accent=DEFAULT_ACCENT):
    colors = dict(_BUILTIN_COLORS[mode])
    accent = QColor(accent).name() if QColor(accent).isValid() else DEFAULT_ACCENT
    if mode == THEME_LIGHT and accent == DEFAULT_ACCENT:
        accent = DEFAULT_ACCENT_ON_LIGHT
    colors["accent"] = accent
    return {
        "name": QApplication.translate("settings.appearance", "Dark")
        if mode == THEME_DARK
        else QApplication.translate("settings.appearance", "Light"),
        "colors": colors,
        "radius": DEFAULT_RADIUS,
        "spacing": DEFAULT_SPACING,
        "font": "",
    }


def PresetNames():
    """The presets' keys and names, in the order they're listed."""
    return {
        "midnight": QApplication.translate("settings.appearance", "Midnight"),
        "graphite": QApplication.translate("settings.appearance", "Graphite"),
        "oled": QApplication.translate("settings.appearance", "OLED Black"),
        "synthwave": QApplication.translate("settings.appearance", "Synthwave"),
        "forest": QApplication.translate("settings.appearance", "Forest"),
        "paper": QApplication.translate("settings.appearance", "Paper"),
        "soft_blue": QApplication.translate("settings.appearance", "Soft Blue"),
        "crimson": QApplication.translate("settings.appearance", "Crimson"),
        "inferno": QApplication.translate("settings.appearance", "Inferno"),
        "espresso": QApplication.translate("settings.appearance", "Espresso"),
        "abyss": QApplication.translate("settings.appearance", "Abyss"),
        "glacier": QApplication.translate("settings.appearance", "Glacier"),
        "frost": QApplication.translate("settings.appearance", "Frost"),
        "pitch": QApplication.translate("settings.appearance", "Pitch"),
        "voltage": QApplication.translate("settings.appearance", "Voltage"),
        "arcade": QApplication.translate("settings.appearance", "Arcade"),
        "blackout": QApplication.translate("settings.appearance", "Blackout"),
        "dusk": QApplication.translate("settings.appearance", "Dusk"),
        "royal": QApplication.translate("settings.appearance", "Royal"),
        "sunset": QApplication.translate("settings.appearance", "Sunset"),
        "rose": QApplication.translate("settings.appearance", "Rosé"),
        "sakura": QApplication.translate("settings.appearance", "Sakura"),
        "sage": QApplication.translate("settings.appearance", "Sage"),
        "high_contrast_dark": QApplication.translate("settings.appearance", "High Contrast Dark"),
        "high_contrast_light": QApplication.translate("settings.appearance", "High Contrast Light"),
    }


def PresetTheme(key):
    return NormalizeTheme(_PRESETS[key], PresetNames()[key])


def ClosestBuiltinMode(colors):
    # The built-in theme a set of colors is closest to, judged by its background
    window = QColor(str((colors or {}).get("window", "")))
    return THEME_LIGHT if window.isValid() and window.lightnessF() >= 0.5 else THEME_DARK


def DefaultColors(colors):
    """The colors a custom theme resets to: the built-in theme it is closest to,
    with the default accent."""
    return BuiltinTheme(ClosestBuiltinMode(colors))["colors"]


def NormalizeTheme(data, name=None):
    """Checks a theme (from settings or a file) and fills in what's missing.
    Raises ValueError if it isn't a theme."""
    if not isinstance(data, dict) or not isinstance(data.get("colors", {}), dict):
        raise ValueError("Not a HyperDrive theme")
    colors = data.get("colors", {})
    if not any(k in colors for k in COLOR_KEYS):
        raise ValueError("The theme has no colors")

    # Missing colors come from the built-in theme closest to it
    base = BuiltinTheme(ClosestBuiltinMode(colors))
    theme = {"name": str(name or data.get("name") or "").strip(), "colors": {}}
    for key in COLOR_KEYS:
        color = QColor(str(colors.get(key, "")))
        theme["colors"][key] = color.name() if color.isValid() else base["colors"][key]

    try:
        radius = int(data.get("radius", DEFAULT_RADIUS))
    except (TypeError, ValueError):
        radius = DEFAULT_RADIUS
    theme["radius"] = max(0, min(MAX_RADIUS, radius))
    spacing = data.get("spacing", DEFAULT_SPACING)
    theme["spacing"] = spacing if spacing in _SPACING else DEFAULT_SPACING
    font = data.get("font", "")
    theme["font"] = font.strip() if isinstance(font, str) else ""
    return theme


# =====================================================
# THEME FILES
# =====================================================
def ExportTheme(theme, path):
    theme = NormalizeTheme(theme)
    data = {"hyperdrive_theme": THEME_FILE_VERSION, **theme}
    # A font the user added goes with it
    fonts = Fonts.Embed([theme["font"]])
    if fonts:
        data["fonts"] = fonts
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def ImportTheme(path):
    """Reads a theme file. Raises ValueError if it isn't a HyperDrive theme."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(str(e))
    # Files exported before the rename to HyperDrive have the old key
    if not isinstance(data, dict) or not ("hyperdrive_theme" in data or "tsh_theme" in data):
        raise ValueError("Not a HyperDrive theme")
    name = data.get("name") or os.path.splitext(os.path.basename(path))[0]
    theme = NormalizeTheme(data, name)
    Fonts.Install(data.get("fonts"))
    return theme


# =====================================================
# ICONS
# =====================================================
_ICONS = {
    "chevron-down": '<path d="M6 9l6 6 6-6" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>',
    "chevron-up": '<path d="M6 15l6-6 6 6" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>',
    "dot": '<circle cx="12" cy="12" r="5" fill="{color}"/>',
    "close": '<path d="M7 7l10 10M17 7L7 17" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round"/>',
}


def ThemeIcon(name, color):
    # Style sheets can only draw arrows and check marks from image files, so
    # write one in the theme's colors and return its path for url()
    folder = os.path.join(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.TempLocation),
        "hyperdrive-theme",
    )
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{name}-{QColor(color).name()[1:]}.svg")
    if not os.path.isfile(path):
        with open(path, "w") as f:
            f.write(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
                + _ICONS[name].format(color=QColor(color).name())
                + "</svg>"
            )
    return path.replace("\\", "/")


# Shared by every themed icon: the same file is used by many widgets (each
# player card has a dozen), and working out and tinting an icon is done
# pixel by pixel. The tint color is in the key, so theme changes still show.
_ICON_SOURCES = {}


_ICON_KINDS = {}


_TINTED_PIXMAPS = {}


_TINTED_PIXMAPS_MAX = 512


class ThemedIconEngine(QIconEngine):
    """Draws HyperDrive's one-color icons in the theme's text color.

    The icons in assets/icons are white glyphs with a black outline (made
    for a dark background) or plain black glyphs. They're drawn as a single
    color, worked out when painted, so they follow theme changes. Icons with
    any other color are drawn as they are."""

    def __init__(self, path, badge=None, color="text", shift=0):
        super().__init__()
        self.path = path
        self.badge = badge
        self.color = color
        self.shift = shift
        self.source = _ICON_SOURCES.get(path)
        if self.source is None:
            self.source = _ICON_SOURCES[path] = QIcon(path)
        self.kind = _ICON_KINDS.get(path)

    # =====================================================
    # QT ICON ENGINE
    # =====================================================
    def clone(self):
        return ThemedIconEngine(self.path, self.badge, self.color, self.shift)

    def scaledPixmap(self, size, mode, state, scale):
        return self._Pixmap(size, mode, state, scale)

    def pixmap(self, size, mode, state):
        return self._Pixmap(size, mode, state, 1.0)

    def paint(self, painter, rect, mode, state):
        scale = painter.device().devicePixelRatioF() if painter.device() else 1.0
        painter.drawPixmap(rect, self._Pixmap(rect.size(), mode, state, scale))

    def actualSize(self, size, mode, state):
        return self.source.actualSize(size, mode, state)

    # =====================================================
    # TINTING
    # =====================================================
    def _Kind(self):
        # "outlined" (white glyph, black outline), "solid" (one dark color)
        # or "color" (leave alone), from a small render of the icon
        if self.kind is None:
            image = self.source.pixmap(32, 32).toImage()
            light = dark = 0
            self.kind = "solid"
            for y in range(image.height()):
                for x in range(image.width()):
                    pixel = image.pixelColor(x, y)
                    if pixel.alpha() < 128:
                        continue
                    if pixel.hsvSaturationF() > 0.15:
                        self.kind = "color"
                        _ICON_KINDS[self.path] = self.kind
                        return self.kind
                    if pixel.lightnessF() > 0.6:
                        light += 1
                    else:
                        dark += 1
            if light > 0:
                self.kind = "outlined"
            elif dark == 0:
                self.kind = "color"
            _ICON_KINDS[self.path] = self.kind
        return self.kind

    def _Color(self, mode, state):
        colors = Theme.Colors()
        if mode == QIcon.Mode.Disabled:
            return colors["disabled"]
        if state == QIcon.State.On:
            return colors["accentText"]
        return colors[self.color]

    def _Pixmap(self, size, mode, state, scale):
        if self._Kind() == "color":
            pixmap = self.source.pixmap(size, scale, mode, state)
        else:
            color = self._Color(mode, state)
            key = (self.path, size.width(), size.height(), scale, color.rgba())
            pixmap = _TINTED_PIXMAPS.get(key)
            if pixmap is None:
                pixmap = self._Tinted(size, scale, color)
                if len(_TINTED_PIXMAPS) >= _TINTED_PIXMAPS_MAX:
                    _TINTED_PIXMAPS.clear()
                _TINTED_PIXMAPS[key] = pixmap
        if self.badge:
            pixmap = QPixmap(pixmap)
            painter = QPainter(pixmap)
            side = pixmap.width() * 0.4
            painter.drawPixmap(
                QRectF(pixmap.width() - side, 0, side, side).toRect(),
                QIcon(self.badge).pixmap(int(side), int(side)),
            )
            painter.end()
        if self.shift:
            source, pixmap = pixmap, QPixmap(pixmap.size())
            pixmap.setDevicePixelRatio(source.devicePixelRatio())
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            painter.drawPixmap(0, self.shift, source)
            painter.end()
        return pixmap

    def _Tinted(self, size, scale, color):
        image = (
            self.source.pixmap(size, scale).toImage().convertToFormat(QImage.Format.Format_ARGB32)
        )
        outlined = self.kind == "outlined"
        for y in range(image.height()):
            for x in range(image.width()):
                pixel = image.pixelColor(x, y)
                alpha = pixel.alphaF()
                if alpha == 0:
                    continue
                if outlined:
                    # Keep the white glyph, drop the black outline
                    alpha *= pixel.lightnessF()
                image.setPixelColor(
                    x, y, QColor(color.red(), color.green(), color.blue(), round(alpha * 255))
                )
        pixmap = QPixmap.fromImage(image)
        pixmap.setDevicePixelRatio(scale)
        return pixmap


# Of a combo box's arrow, at the right of its text
COMBO_ARROW_WIDTH = 22
# Around the rows of a suggestion list, as in a combo box's list
SUGGESTIONS_PADDING = 4


class _PopupBox(QObject):
    """Paints a pop-up's rounded box, in the theme's colors, under what's in it"""

    def __init__(self, parent, color="window", radius=4, grow=0):
        super().__init__(parent)
        self.color = color
        # More than the theme's
        self.radius = radius
        # How much taller than it's made the pop-up is to be, and its height then
        self.grow = grow
        self.grown = None

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Paint:
            colors = Theme.Colors()
            painter = QPainter(obj)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(colors["border"])
            painter.setBrush(colors[self.color])
            radius = Theme.Radius() + self.radius
            painter.drawRoundedRect(
                QRectF(obj.rect()).adjusted(0.5, 0.5, -0.5, -0.5), radius, radius
            )
            painter.end()
        elif event.type() == QEvent.Type.Resize and self.grow and obj.height() != self.grown:
            self.grown = obj.height() + self.grow
            obj.resize(obj.width(), self.grown)
        return False


def RoundPopup(popup):
    """Rounds the corners of a pop-up window (a QFrame): the window itself
    is see-through, and its box is painted with rounded corners."""
    popup.setWindowFlags(
        popup.windowFlags()
        | Qt.WindowType.FramelessWindowHint
        # The system's shadow would still be a rectangle
        | Qt.WindowType.NoDropShadowWindowHint
    )
    popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    popup.setFrameShape(QFrame.Shape.NoFrame)
    popup.installEventFilter(_PopupBox(popup))


def ThemedIcon(path, badge=None, color="text", shift=0):
    """An icon from assets/icons that follows the theme's colors. badge is
    another icon drawn on its top right corner, color the theme color it's
    drawn in and shift how many pixels down it's drawn."""
    return QIcon(ThemedIconEngine(path, badge, color, shift))


def TextIcon(path, **options):
    """A themed icon for a button with text, level with its capitals."""
    return ThemedIcon(path, shift=Theme.CapDrop(), **options)


def TabIcon(name):
    """A dock tab's icon. Qt puts a tab's icon a pixel above the middle of
    the tab (it rounds the middle of an even height up), so it's drawn a
    pixel down."""
    return ThemedIcon(f"assets/icons/tabs/{name}.svg", shift=1 + Theme.CapDrop())


LABEL_ICON_SIZE = 20


class _LabelIconRefresher(QObject):
    """Draws a label's icon again when the theme changes: a pixmap, unlike
    an icon on a button, keeps the colors it was drawn with."""

    def __init__(self, label, icon, size):
        super().__init__(label)
        self.label = label
        self.icon = icon
        self.size = size
        self.Draw()
        label.installEventFilter(self)

    def Draw(self):
        self.label.setPixmap(self.icon.pixmap(self.size, self.size))

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.PaletteChange, QEvent.Type.StyleChange):
            self.Draw()
        return False


def SetLabelIcon(label, path, name, size=LABEL_ICON_SIZE):
    """Shows the icon at path (from assets/icons) in label instead of its
    text, in the theme's colors, with name as its tooltip."""
    _LabelIconRefresher(label, ThemedIcon(path), size)
    # As wide as the icon, not as the text it replaces
    label.setMinimumWidth(0)
    label.setFixedWidth(size + 4)
    label.setToolTip(name)
    label.setAccessibleName(name)


def LevelButton(button):
    """Makes an icon's tool button a square as tall as the buttons with
    text. Qt makes one a few pixels taller, with a side that's odd: its
    icon can't be in the middle of it. Without the arrow of a button with a
    menu, which would be drawn over the icon's corner."""
    side = QPushButton("X").sizeHint().height()
    button.setFixedSize(side, side)
    button.setStyleSheet("QToolButton::menu-indicator { image: none; }")
    return button


def LevelLabel(label):
    """Lifts a label's text to the middle of its line, level with the icons
    of the buttons next to it: some fonts draw their capitals lower (see
    CapDrop)."""
    label.setContentsMargins(0, 0, 0, 2 * Theme.CapDrop())
    return label


def IconLabel(icon, name):
    """A label showing an icon from assets/icons, with name as its tooltip."""
    label = QLabel(name)
    SetLabelIcon(label, f"assets/icons/{icon}.svg", name)
    return label


def CountSpin(icon, name, changed, minimum=0, maximum=99):
    """The icon and spin box of a count: of slots (list), players (people)
    or characters (gamepad). name is the tooltip of both."""
    spin = QSpinBox()
    spin.setRange(minimum, maximum)
    spin.setToolTip(name)
    spin.setAccessibleName(name)
    spin.valueChanged.connect(changed)
    return IconLabel(icon, name), spin


# =====================================================
# UI SCALE
# =====================================================
def ApplyUIScale():
    # Qt only reads the scale factor when the application is created, so this
    # runs before that and a change takes effect on the next start. A scale
    # set in the environment wins.
    if "QT_SCALE_FACTOR" in os.environ:
        return
    try:
        scale = int(SettingsManager.Get("appearance.ui_scale", DEFAULT_UI_SCALE))
    except (TypeError, ValueError):
        return
    if scale != 100 and scale in UI_SCALES:
        os.environ["QT_SCALE_FACTOR"] = str(scale / 100)


class _NoPaint(QObject):
    """Keeps a combo box's pop-up from painting its square panel behind the
    rounded list in it"""

    def eventFilter(self, obj, event):
        return event.type() == QEvent.Type.Paint


_noPaint = _NoPaint()


class AppStyle(QProxyStyle):
    """Fusion, with tooltips that show almost as soon as the mouse stops"""

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_ToolTip_WakeUpDelay:
            return TOOLTIP_DELAY_MS
        return super().styleHint(hint, option, widget, returnData)

    def polish(self, widget):
        # A group box made once the style sheet is set lays itself out before
        # the sheet applies to it, without the room for its title (e.g. the
        # CHARACTERS of a player card added later) until its style changes
        if isinstance(widget, QGroupBox):
            QApplication.postEvent(widget, QEvent(QEvent.Type.StyleChange))
        # Menus and the lists of combo boxes: see-through windows, so the
        # rounded corners the style sheet gives them show
        # (changing the flags polishes the widget again)
        if (
            # (the style is also asked to polish the application and palettes)
            isinstance(widget, QWidget)
            and (
                isinstance(widget, QMenu)
                or widget.inherits("QComboBoxPrivateContainer")
                # The suggestions under a field being typed in
                or (
                    isinstance(widget, QAbstractItemView)
                    and widget.windowType() == Qt.WindowType.Popup
                )
            )
            and not widget.windowFlags() & Qt.WindowType.FramelessWindowHint
        ):
            widget.setWindowFlags(
                widget.windowFlags()
                | Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.NoDropShadowWindowHint
            )
            widget.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            # Qt's own delegates for these lists don't draw rows as the style
            # sheet says (rounded); a delegate of ours is left alone
            view = widget if isinstance(widget, QAbstractItemView) else widget.findChild(QListView)
            if view is not None and view.itemDelegate().metaObject().className() in (
                "QComboBoxDelegate",
                "QComboMenuDelegate",
                "QCompleterItemDelegate",
            ):
                view.setItemDelegate(QStyledItemDelegate(view))
            if widget.inherits("QComboBoxPrivateContainer"):
                widget.installEventFilter(_noPaint)
            elif not isinstance(widget, QMenu):
                # A see-through window doesn't get the style sheet's box. A
                # completer makes its list just as tall as the rows, without
                # the padding that keeps them off the box: it's added.
                pad = 2 * SUGGESTIONS_PADDING
                widget.installEventFilter(_PopupBox(widget, "surface", 2, pad))
                widget.setProperty("suggestions", True)
        return super().polish(widget)


# Rules of one part of the window, for the application's style sheet. A
# widget with a style sheet of its own has every widget in it styled several
# times over when the theme changes, so a part with many widgets gives its
# rules here instead: a function of the theme's colors and radius, registered
# when its module is imported. Each selector is kept to what's in `scope`.
_PART_STYLES = []


def PartStyle(scope=""):
    def register(rules):
        _PART_STYLES.append((scope, rules))
        return rules

    return register


def _PartStyles(colors, radius):
    return "".join(
        re.sub(
            r"[^{}]+(?={)",
            lambda m: ",".join(f"\n{scope} {s.strip()}" for s in m[0].split(",")),
            rules(colors, radius),
        )
        for scope, rules in _PART_STYLES
    )


# =====================================================
# APPLYING THEMES
# =====================================================
class Theme:
    _systemSignalConnected = False
    _defaultFont = None
    _style = None  # kept alive: the application doesn't own it from Python
    _colors = {}
    _capDrop = (None, 0)
    _applied = 0  # themes applied so far: a later one takes over what's left to style
    _sizes = None  # of the theme applied: its radius, spacing and font

    # =====================================================
    # CUSTOM THEMES
    # =====================================================
    @staticmethod
    def CustomThemeName():
        mode = Theme.Mode()
        return mode[len(CUSTOM_PREFIX) :] if mode.startswith(CUSTOM_PREFIX) else None

    @staticmethod
    def CustomThemes():
        themes = {}
        stored = SettingsManager.Get("appearance.custom_themes", {})
        for name, data in (stored if isinstance(stored, dict) else {}).items():
            try:
                themes[name] = NormalizeTheme(data, name)
            except ValueError:
                pass
        return themes

    @staticmethod
    def SaveCustomTheme(theme, oldName=None):
        themes = dict(SettingsManager.Get("appearance.custom_themes", {}) or {})
        if oldName and oldName != theme["name"]:
            themes.pop(oldName, None)
        themes[theme["name"]] = NormalizeTheme(theme)
        SettingsManager.Set("appearance.custom_themes", themes)

    @staticmethod
    def DeleteCustomTheme(name):
        themes = dict(SettingsManager.Get("appearance.custom_themes", {}) or {})
        themes.pop(name, None)
        SettingsManager.Set("appearance.custom_themes", themes)

    @staticmethod
    def UniqueName(name):
        name = (name or "").strip() or QApplication.translate("settings.appearance", "Custom Theme")
        existing = Theme.CustomThemes()
        if name not in existing:
            return name
        i = 2
        while f"{name} ({i})" in existing:
            i += 1
        return f"{name} ({i})"

    # =====================================================
    # CURRENT THEME
    # =====================================================
    @staticmethod
    def PresetName():
        mode = Theme.Mode()
        return mode[len(PRESET_PREFIX) :] if mode.startswith(PRESET_PREFIX) else None

    @staticmethod
    def Mode():
        """The theme the user picked: dark, light, system, preset:<key> or
        custom:<name>."""
        mode = SettingsManager.Get("appearance.theme", None)
        if mode in (THEME_DARK, THEME_LIGHT, THEME_SYSTEM):
            return mode
        if (
            isinstance(mode, str)
            and mode.startswith(PRESET_PREFIX)
            and mode[len(PRESET_PREFIX) :] in _PRESETS
        ):
            return mode
        if (
            isinstance(mode, str)
            and mode.startswith(CUSTOM_PREFIX)
            and mode[len(CUSTOM_PREFIX) :] in Theme.CustomThemes()
        ):
            return mode
        # Before the Appearance settings, light mode was a menu toggle
        return THEME_LIGHT if SettingsManager.Get("light_mode", False) else DEFAULT_THEME

    @staticmethod
    def SystemIsDark():
        hints = QApplication.styleHints()
        if hasattr(hints, "colorScheme"):
            return hints.colorScheme() != Qt.ColorScheme.Light
        return True

    @staticmethod
    def Current():
        """The theme in use, as a theme dict."""
        mode = Theme.Mode()
        custom = Theme.CustomThemeName()
        if custom:
            return Theme.CustomThemes()[custom]
        preset = Theme.PresetName()
        if preset:
            return PresetTheme(preset)
        if mode == THEME_SYSTEM:
            mode = THEME_DARK if Theme.SystemIsDark() else THEME_LIGHT
        return BuiltinTheme(mode, SettingsManager.Get("appearance.accent_color", DEFAULT_ACCENT))

    @staticmethod
    def IsDark():
        return QColor(Theme.Current()["colors"]["window"]).lightnessF() < 0.5

    @staticmethod
    def Colors(theme=None):
        """The theme's colors, for widgets that paint or style themselves.
        Each is a QColor."""
        theme = theme or Theme.Current()
        # Every themed icon asks for these when a theme is applied
        key = tuple(theme["colors"].items())
        if key not in Theme._colors:
            Theme._colors = {key: Theme._Colors(theme)}
        return dict(Theme._colors[key])

    @staticmethod
    def _Colors(theme):
        colors = {k: QColor(v) for k, v in theme["colors"].items()}
        dark = colors["window"].lightnessF() < 0.5
        colors["raisedHover"] = Blend(colors["raised"], colors["text"], 0.08)
        colors["disabled"] = Blend(colors["muted"], colors["window"], 0.45)
        accent = colors["accent"]
        colors["accentHover"] = accent.lighter(115)
        # White or black, whichever reads better on the accent
        onWhite, onBlack = Contrast(accent, "#ffffff"), Contrast(accent, "#111111")
        colors["onAccent"] = QColor("#ffffff") if onWhite >= onBlack else QColor("#111111")
        colors["accentSoft"] = Blend(colors["surface"], accent, 0.22)
        # Notices that aren't warnings (the settings' restart banner)
        colors["info"] = Blend(colors["border"], QColor(INFO_COLOR), 0.55)
        colors["infoSoft"] = Blend(colors["surface"], QColor(INFO_COLOR), 0.12)
        # Buttons that undo work (the scoreboard's Reset Score)
        danger = QColor(DANGER_COLOR)
        colors["danger"] = ReadableOn(colors["window"], danger)
        colors["dangerSoft"] = Blend(colors["surface"], danger, 0.16)
        colors["dangerHover"] = Blend(colors["surface"], danger, 0.3)
        colors["dangerBorder"] = Blend(colors["surface"], danger, 0.55)
        # Accent color readable as text on the window (a light accent like
        # the default amber is darkened on a light theme)
        colors["accentText"] = ReadableOn(
            colors["window"], Blend(accent, colors["text"], 0.25) if dark else accent
        )
        return colors

    @staticmethod
    def CapDrop():
        """How many pixels under the middle of a line the font's capitals
        and digits are drawn. Qt centers a line by its whole height, and a
        font with more room above its capitals than under the baseline
        (Segoe UI, Windows' font) has them a pixel low: in a spin box, and
        next to an icon. Measured from a drawn digit, as fonts' metrics
        don't tell how they're rounded."""
        font = QApplication.font()
        if Theme._capDrop[0] != font.key():
            image = QImage(64, 64, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            painter.setFont(font)
            painter.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, "0")
            painter.end()
            rows = [
                y for y in range(64) if any(image.pixelColor(x, y).alpha() > 127 for x in range(64))
            ]
            Theme._capDrop = (font.key(), int((rows[0] + rows[-1] - 63) / 2) if rows else 0)
        return Theme._capDrop[1]

    @staticmethod
    def Radius():
        return Theme.Current()["radius"]

    # =====================================================
    # APPLYING
    # =====================================================
    @staticmethod
    def Apply():
        app = QApplication.instance()
        # Setting the style again styles every widget again
        if Theme._defaultFont is None:
            Theme._style = AppStyle("Fusion")
            app.setStyle(Theme._style)
            Theme._defaultFont = QFont(app.font())
        theme = Theme.Current()
        colors = Theme.Colors(theme)
        app.setPalette(Theme.Palette(colors))

        app.setFont(Fonts.QtFont(theme["font"], Theme._defaultFont))

        # A list lays out every row again when its style changes, even while
        # hidden: with uniform sizes it only measures the first. Each player
        # has a list of every country and character.
        for widget in app.allWidgets():
            if isinstance(widget, QComboBox) and isinstance(widget.view(), QListView):
                widget.view().setUniformItemSizes(True)
        # Given another style sheet, Qt styles each widget it has the rules
        # of once for every widget it's inside of, about 10 times each. So
        # it's made to forget the rules (unpolish), which leaves it nothing
        # to style, and each widget is styled once here.
        restyle = bool(app.styleSheet())
        if restyle:
            app.style().unpolish(app)
        app.setStyleSheet(Theme.StyleSheet(colors, theme))
        sizes = (theme["radius"], theme["spacing"], theme["font"])
        if restyle:
            app.style().polish(app)
            Theme._applied += 1
            applied = Theme._applied
            if sizes != Theme._sizes:
                # Widgets that show measure those in them that don't
                Theme._Restyle(())
            else:
                # Only colors change: the widgets that show now, the others
                # (most of them) once the window has been painted
                shown = Theme._Restyle()
                QTimer.singleShot(
                    RESTYLE_HIDDEN_MS,
                    lambda: applied == Theme._applied and Theme._Restyle(shown),
                )
        Theme._sizes = sizes
        Theme.RefreshLinks()

        if not Theme._systemSignalConnected:
            hints = QApplication.styleHints()
            if hasattr(hints, "colorSchemeChanged"):
                hints.colorSchemeChanged.connect(
                    lambda scheme: Theme.Apply() if Theme.Mode() == THEME_SYSTEM else None
                )
                Theme._systemSignalConnected = True

    @staticmethod
    def _Restyle(skip=None):
        """Styles the widgets that show, or those not in skip, with the
        application's style sheet. Returns them."""
        app = QApplication.instance()
        # A widget before those in it
        widgets = [w for w in app.allWidgets() if not w.parentWidget()]
        for widget in widgets:
            widgets += widget.findChildren(
                QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly
            )
        styled = [w for w in widgets if (w.isVisible() if skip is None else w not in skip)]
        for widget in styled:
            widget.style().polish(widget)
        # Once they're all styled, as Qt does: they measure each other
        change = QEvent(QEvent.Type.StyleChange)
        for widget in styled:
            app.sendEvent(widget, change)
            widget.update()
        return set(styled)

    @staticmethod
    def RefreshLinks():
        """Links in labels take the palette's link color (the accent) when
        their text is set, and keep it: they're set again so they take the
        new one. Setting the same text does nothing, so it's cleared first."""
        for widget in QApplication.allWidgets():
            if (
                isinstance(widget, QLabel)
                and widget.textFormat() != Qt.TextFormat.PlainText
                and "<a " in widget.text()
            ):
                text = widget.text()
                widget.setText("")
                widget.setText(text)

    @staticmethod
    def Palette(c):
        palette = QPalette()
        roles = QPalette.ColorRole
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
            palette.setColor(group, roles.Window, c["window"])
            palette.setColor(group, roles.WindowText, c["text"])
            palette.setColor(group, roles.Base, c["surface"])
            palette.setColor(group, roles.AlternateBase, Blend(c["surface"], c["raised"], 0.5))
            palette.setColor(group, roles.Text, c["text"])
            palette.setColor(group, roles.Button, c["raised"])
            palette.setColor(group, roles.ButtonText, c["text"])
            palette.setColor(group, roles.BrightText, c["onAccent"])
            palette.setColor(group, roles.Highlight, c["accent"])
            palette.setColor(group, roles.HighlightedText, c["onAccent"])
            palette.setColor(group, roles.ToolTipBase, c["raised"])
            palette.setColor(group, roles.ToolTipText, c["text"])
            palette.setColor(group, roles.PlaceholderText, c["muted"])
            palette.setColor(group, roles.Link, c["accentText"])
            palette.setColor(group, roles.LinkVisited, c["accentText"])
            palette.setColor(group, roles.Light, c["raisedHover"])
            palette.setColor(group, roles.Midlight, c["raised"])
            palette.setColor(group, roles.Mid, c["border"])
            palette.setColor(group, roles.Dark, Blend(c["border"], c["window"], 0.5))
            palette.setColor(group, roles.Shadow, QColor(0, 0, 0, 120))
        disabled = QPalette.ColorGroup.Disabled
        for role, color in [
            (roles.Window, c["window"]),
            (roles.Base, c["window"]),
            (roles.Button, c["raised"]),
            (roles.WindowText, c["disabled"]),
            (roles.Text, c["disabled"]),
            (roles.ButtonText, c["disabled"]),
            (roles.PlaceholderText, c["disabled"]),
            (roles.Highlight, c["border"]),
            (roles.HighlightedText, c["muted"]),
        ]:
            palette.setColor(disabled, role, color)
        return palette

    @staticmethod
    def StyleSheet(c, theme=None):
        theme = theme or Theme.Current()
        r = theme["radius"]
        pad = {k: f"{v}px {h}px" for k, (v, h) in _SPACING[theme["spacing"]].items()}
        # A menu's text starts after its check marks' column: with half the
        # padding before it, it's as far from the left edge as from the right
        menuLeft = _SPACING[theme["spacing"]]["menu"][1] // 2
        buttonV = _SPACING[theme["spacing"]]["button"][0]
        # A family name can't hold a quote, but don't let one break the sheet
        # Digits in the middle of a spin box, whatever the font: see CapDrop
        inputV = _SPACING[theme["spacing"]]["input"][0]
        # A spin box is 3px and a combo box 1px taller than a line edit with
        # the same padding: they take less, so a row of them is one height
        spinTop = max(inputV - 2 - Theme.CapDrop(), 0)
        spinBottom = max(2 * inputV - 3 - spinTop, 0)
        font = Fonts.QtFont(theme["font"]).family().replace('"', "") if theme["font"] else ""
        fontRule = f'QWidget {{ font-family: "{font}"; }}' if font else ""
        drop = max(-1, min(Theme.CapDrop(), 3))
        icons = {
            "down": ThemeIcon("chevron-down", c["muted"]),
            "up": ThemeIcon("chevron-up", c["muted"]),
            "downDisabled": ThemeIcon("chevron-down", c["disabled"]),
            "upDisabled": ThemeIcon("chevron-up", c["disabled"]),
            "check": ThemeIcon("check", c["onAccent"]),
            "dot": ThemeIcon("dot", c["onAccent"]),
            "checkDisabled": ThemeIcon("check", c["disabled"]),
            "menuCheck": ThemeIcon("check", c["text"]),
            "dotDisabled": ThemeIcon("dot", c["disabled"]),
            "close": ThemeIcon("close", c["muted"]),
            "closeHover": ThemeIcon("close", c["text"]),
        }
        colors, c = c, {k: v.name() for k, v in c.items()}
        return (
            fontRule
            + f"""
        QComboBox::down-arrow {{ image: url({icons["down"]}); width: 12px; height: 12px; }}
        QComboBox::down-arrow:disabled {{ image: url({icons["downDisabled"]}); }}
        QAbstractSpinBox::up-arrow {{ image: url({icons["up"]}); width: 10px; height: 10px; }}
        QAbstractSpinBox::down-arrow {{ image: url({icons["down"]}); width: 10px; height: 10px; }}
        QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {{ image: url({icons["upDisabled"]}); }}
        QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {{ image: url({icons["downDisabled"]}); }}

        QCheckBox::indicator, QRadioButton::indicator,
        QAbstractItemView::indicator, QGroupBox::indicator {{
            width: 14px; height: 14px;
            background: {c["surface"]}; border: 1.5px solid {c["muted"]};
        }}
        QCheckBox::indicator, QAbstractItemView::indicator, QGroupBox::indicator {{ border-radius: {min(r, 4)}px; }}
        QRadioButton::indicator {{ border-radius: 8px; }}
        QCheckBox::indicator:hover, QRadioButton::indicator:hover {{ border-color: {c["accent"]}; }}
        QCheckBox::indicator:checked, QAbstractItemView::indicator:checked, QGroupBox::indicator:checked {{
            background: {c["accent"]}; border-color: {c["accent"]}; image: url({icons["check"]});
        }}
        QCheckBox::indicator:indeterminate {{ background: {c["accentSoft"]}; border-color: {c["accent"]}; }}
        QRadioButton::indicator:checked {{
            background: {c["accent"]}; border-color: {c["accent"]}; image: url({icons["dot"]});
        }}
        QCheckBox::indicator:disabled, QRadioButton::indicator:disabled {{
            background: {c["window"]}; border-color: {c["raised"]};
        }}
        /* Still shows what's checked, e.g. in a built-in layout theme */
        QCheckBox::indicator:checked:disabled {{
            border-color: {c["disabled"]}; image: url({icons["checkDisabled"]});
        }}
        QRadioButton::indicator:checked:disabled {{
            border-color: {c["disabled"]}; image: url({icons["dotDisabled"]});
        }}

        QToolTip {{
            background: {c["raised"]}; color: {c["text"]};
            border: 1px solid {c["border"]}; border-radius: {min(r, 4)}px; padding: 1px 4px;
        }}

        QPushButton, QToolButton {{
            background: {c["raised"]}; color: {c["text"]};
            border: 1px solid {c["border"]}; border-radius: {r}px;
            padding: {pad["button"]};
        }}
        QToolButton {{ padding: {buttonV}px; }}
        /* As tall without an icon as with one (16px). Not the ones with a
           height of their own (fixedHeight), which this would override */
        QPushButton {{ min-height: 16px; }}
        QPushButton[fixedHeight="true"] {{ min-height: 0; }}
        QPushButton:hover, QToolButton:hover {{
            background: {c["raisedHover"]}; border-color: {c["accent"]};
        }}
        QPushButton:pressed, QToolButton:pressed,
        QPushButton:checked, QToolButton:checked {{
            background: {c["accentSoft"]}; border-color: {c["accent"]};
        }}
        /* A segmented control: buttons that touch, then a box (the best of) */
        QPushButton[segment="first"], QPushButton[segment="mid"], QAbstractSpinBox[segment="last"] {{
            border-radius: 0px; padding-left: 0px; padding-right: 0px;
        }}
        QPushButton[segment="first"] {{
            border-top-left-radius: {r}px; border-bottom-left-radius: {r}px;
        }}
        QPushButton[segment="mid"], QAbstractSpinBox[segment="last"] {{ border-left: none; }}
        QAbstractSpinBox[segment="last"] {{
            border-top-right-radius: {r}px; border-bottom-right-radius: {r}px;
        }}
        QPushButton[segment="first"]:checked, QPushButton[segment="mid"]:checked {{
            background: {c["accent"]}; color: {c["onAccent"]};
        }}
        QPushButton:default {{
            background: {c["accent"]}; color: {c["onAccent"]}; border-color: {c["accent"]};
        }}
        QPushButton:default:hover {{ background: {c["accentHover"]}; }}
        QPushButton:disabled, QToolButton:disabled {{
            background: {c["window"]}; color: {c["disabled"]}; border-color: {c["raised"]};
        }}
        QPushButton[danger="true"] {{
            background: {c["dangerSoft"]}; color: {c["danger"]}; border-color: {c["dangerBorder"]};
        }}
        QPushButton[danger="true"]:hover {{
            background: {c["dangerHover"]}; border-color: {c["danger"]};
        }}
        QPushButton[danger="true"]:pressed {{ background: {c["dangerBorder"]}; }}
        QPushButton::menu-indicator {{ subcontrol-position: right center; right: 6px; }}

        QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox, QComboBox {{
            background: {c["surface"]}; color: {c["text"]};
            border: 1px solid {c["border"]}; border-radius: {r}px;
            padding: {pad["input"]};
            selection-background-color: {c["accent"]}; selection-color: {c["onAccent"]};
        }}
        QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover, QAbstractSpinBox:hover, QComboBox:hover {{
            border-color: {c["muted"]};
        }}
        QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QAbstractSpinBox:focus, QComboBox:focus {{
            border-color: {c["accent"]};
        }}
        QLineEdit:disabled, QTextEdit:disabled, QPlainTextEdit:disabled,
        QAbstractSpinBox:disabled, QComboBox:disabled {{
            background: {c["window"]}; color: {c["disabled"]}; border-color: {c["raised"]};
        }}
        QAbstractSpinBox {{ padding-top: {spinTop}px; padding-bottom: {spinBottom}px; }}
        QComboBox {{ padding-bottom: {max(inputV - 1, 0)}px; }}
        QComboBox QLineEdit {{ border: none; padding: 0px; background: transparent; }}
        QComboBox::drop-down {{ border: none; width: {COMBO_ARROW_WIDTH}px; }}
        QComboBox QAbstractItemView {{
            background: {c["surface"]}; color: {c["text"]};
            border: 1px solid {c["border"]}; border-radius: {r + 2}px; padding: {SUGGESTIONS_PADDING}px;
            selection-background-color: {c["accentSoft"]}; selection-color: {c["text"]};
            outline: none;
        }}
        QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
            border: none; width: 18px; background: transparent;
        }}
        QAbstractSpinBox::up-button:hover, QAbstractSpinBox::down-button:hover {{
            background: {c["raisedHover"]};
        }}

        QAbstractItemView {{
            background: {c["surface"]}; color: {c["text"]};
            alternate-background-color: {c["raised"]};
            selection-background-color: {c["accentSoft"]}; selection-color: {c["text"]};
            border: 1px solid {c["border"]}; border-radius: {r}px;
            outline: none;
        }}
        QListView::item {{ padding: {pad["item"]}; border-radius: {max(r - 2, 0)}px; }}
        QAbstractItemView[suggestions="true"] {{ padding: {SUGGESTIONS_PADDING}px; }}
        QAbstractItemView::item:hover {{ background: {c["raised"]}; }}
        QAbstractItemView::item:selected {{ background: {c["accentSoft"]}; color: {c["text"]}; }}
        QHeaderView::section {{
            background: {c["raised"]}; color: {c["muted"]};
            border: none; border-right: 1px solid {c["border"]}; border-bottom: 1px solid {c["border"]};
            padding: 4px 6px; font-weight: bold;
        }}
        QTableCornerButton::section {{ background: {c["raised"]}; border: none; }}

        QTabWidget::pane {{
            border: 1px solid {c["border"]}; border-radius: {r}px; top: -1px;
            background: {c["window"]};
        }}
        QTabBar::tab {{
            background: transparent; color: {c["muted"]};
            padding: {pad["tab"]}; border: none; border-bottom: 2px solid transparent;
        }}
        QTabBar::tab:hover {{ color: {c["text"]}; background: {c["raised"]}; }}
        QTabBar::tab:selected {{ color: {c["text"]}; border-bottom: 2px solid {c["accent"]}; }}
        QTabBar::close-button {{
            subcontrol-position: right; image: url({icons["close"]});
            width: 12px; height: 12px; border-radius: {min(r, 4)}px;
            /* Level with the title's capitals, centered above the tab's bottom border */
            padding: {1 + drop}px 2px {3 - drop}px 2px;
        }}
        QTabBar::close-button:hover {{ image: url({icons["closeHover"]}); background: {c["raisedHover"]}; }}
        /* Document mode tab widgets draw no pane, and their tab bar's base
           was drawn as a stray line above the tabs */
        QTabWidget[documentMode="true"] > QTabBar {{ qproperty-drawBase: 0; }}

        /* An opaque scroll area painted over the rounded corners of the
           frame or group box around it */
        QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; }}

        QDockWidget {{ color: {c["muted"]}; }}
        QDockWidget::title {{
            background: {c["window"]}; padding: 4px 6px; text-align: left;
            border-bottom: 1px solid {c["border"]};
        }}
        QMainWindow::separator {{ background: {c["border"]}; width: 1px; height: 1px; }}
        QSplitter::handle {{ background: {c["border"]}; }}
        QSplitter::handle:hover {{ background: {c["accent"]}; }}

        /* The title is a header inside the box, not a break in its border */
        QGroupBox {{
            border: 1px solid {c["border"]}; border-radius: {r + 2}px;
            margin-top: 0px; padding-top: 0px;
        }}
        QGroupBox[title] {{ padding-top: 20px; }}
        QGroupBox::title {{
            subcontrol-origin: border; subcontrol-position: top left;
            left: 10px; top: 5px; color: {c["muted"]};
        }}

        QMenu {{
            background: {c["surface"]}; color: {c["text"]};
            border: 1px solid {c["border"]}; border-radius: {r + 2}px; padding: 4px;
        }}
        QMenu::item {{
            padding: {pad["menu"]}; padding-left: {menuLeft}px; border-radius: {max(r - 2, 0)}px;
        }}
        /* Placed and drawn here, so a check mark is at the left on every system */
        QMenu::indicator {{
            subcontrol-origin: padding; subcontrol-position: left center;
            width: 14px; height: 14px; left: 8px;
        }}
        QMenu::indicator:checked {{ image: url({icons["menuCheck"]}); }}
        QMenu::indicator:checked:disabled {{ image: url({icons["checkDisabled"]}); }}
        QMenu::item:selected {{ background: {c["accentSoft"]}; }}
        QMenu::item:disabled {{ color: {c["disabled"]}; }}
        QMenu::separator {{ height: 1px; background: {c["border"]}; margin: 4px 8px; }}
        QMenu::icon {{ padding-left: 10px; }}
        QMenuBar {{ background: {c["window"]}; }}
        QMenuBar::item:selected {{ background: {c["raised"]}; border-radius: {max(r - 2, 0)}px; }}

        QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
        QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
        QScrollBar::handle {{ background: {c["border"]}; border-radius: {min(r, 3)}px; }}
        QScrollBar::handle:vertical {{ min-height: 24px; }}
        QScrollBar::handle:horizontal {{ min-width: 24px; }}
        QScrollBar::handle:hover {{ background: {c["muted"]}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ width: 0px; height: 0px; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

        QProgressBar {{
            background: {c["surface"]}; color: {c["text"]};
            border: 1px solid {c["border"]}; border-radius: {r}px; text-align: center;
        }}
        QProgressBar::chunk {{ background: {c["accent"]}; border-radius: {max(r - 1, 0)}px; }}

        QSlider::groove:horizontal {{ height: 4px; background: {c["border"]}; border-radius: 2px; }}
        QSlider::sub-page:horizontal {{ background: {c["accent"]}; border-radius: 2px; }}
        QSlider::handle:horizontal {{
            background: {c["accent"]}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
        }}

        QCheckBox, QRadioButton {{ spacing: 6px; }}
        QStatusBar {{ background: {c["window"]}; color: {c["muted"]}; }}

        /* The main window's command bar (CommandBar.py) */
        QFrame#commandBar {{ background: {c["surface"]}; border-bottom: 1px solid {c["border"]}; }}
        QFrame#barSeparator {{ background: {c["border"]}; }}
        QToolButton#contextChip {{
            background: {c["surface"]}; border: 1px solid {c["border"]};
            border-radius: {r + 2}px; padding: 0px;
        }}
        QToolButton#contextChip:hover {{ background: {c["raised"]}; border-color: {c["muted"]}; }}
        QToolButton#contextChip[primary="true"] {{ background: {c["accent"]}; border-color: {c["accent"]}; }}
        QToolButton#contextChip[primary="true"]:hover {{ background: {c["accentHover"]}; }}
        QToolButton#contextChip[primary="true"] QLabel {{ color: {c["onAccent"]}; }}
        QToolButton#statusPill {{
            background: {c["window"]}; border: 1px solid {c["border"]};
            border-radius: 15px; padding: 0px;
        }}
        QToolButton#statusPill:hover {{ background: {c["raised"]}; border-color: {c["muted"]}; }}
        QToolButton#barButton {{ background: transparent; border: 1px solid transparent; padding: 6px; }}
        QToolButton#barButton:hover {{ background: {c["raised"]}; border-color: {c["border"]}; }}
        QToolButton#contextChip::menu-indicator, QToolButton#statusPill::menu-indicator,
        QToolButton#barButton::menu-indicator {{ image: none; width: 0px; }}
        QLabel#chipCaption {{ color: {c["muted"]}; }}
        QLabel#statusDot {{ background: {c["disabled"]}; border-radius: 4px; }}
        QLabel#statusDot[status="ok"] {{ background: {STATUS_OK_COLOR}; }}
        QLabel#statusDot[status="busy"] {{ background: {c["accent"]}; }}

        /* Settings pages (Settings/Controls.py) */
        QFrame#settingsGroup {{
            background: {c["surface"]}; border: 1px solid {c["border"]}; border-radius: {r + 4}px;
        }}
        QFrame#settingsSeparator {{ background: {c["raised"]}; border: none; margin: 0px 8px; }}
        QWidget#settingRow {{ border-radius: {r}px; }}
        QWidget#settingRow[highlight="true"] {{ background: {c["accentSoft"]}; }}
        QLabel#settingsDescription {{ color: {c["muted"]}; }}
        QLabel#settingsDescription:disabled {{ color: {c["disabled"]}; }}
        QLabel#settingsBadge {{
            color: {c["accentText"]}; background: {c["accentSoft"]};
            border-radius: 7px; padding: 0px 6px;
        }}
        QFrame#settingsBanner {{
            background: {c["infoSoft"]}; border: 1px solid {c["info"]}; border-radius: {r + 4}px;
        }}
        QFrame#settingsBanner[kind="accent"] {{
            background: {c["accentSoft"]}; border-color: {c["accent"]};
        }}
        QPushButton#primaryButton {{
            background: {c["accent"]}; color: {c["onAccent"]}; border-color: {c["accent"]};
        }}
        QPushButton#primaryButton:hover {{ background: {c["accentHover"]}; }}
        QFrame#settingsSidebar {{ background: {c["surface"]}; border: none; border-right: 1px solid {c["border"]}; }}
        QFrame#settingsAside {{ background: {c["surface"]}; border: none; border-left: 1px solid {c["border"]}; }}
        QFrame#settingsAside QFrame#settingsGroup {{ background: {c["window"]}; }}
        QToolButton#sectionToggle {{ background: transparent; border: none; padding: 6px 8px; text-align: left; }}
        QFrame#settingsAside QScrollArea, QFrame#settingsAside QScrollArea > QWidget > QWidget {{ background: transparent; }}
        QFrame#settingsSidebar QListWidget {{ background: transparent; border: none; }}
        QFrame#settingsSidebar QListWidget::item {{ padding: 5px 8px; border-radius: {r}px; }}
        QFrame#settingsSidebar QListWidget::item:selected {{ color: {c["accentText"]}; }}
        QFrame#settingsSidebar QListWidget::item:disabled {{ color: {c["muted"]}; background: transparent; }}
        """
            + _PartStyles(colors, r)
        )
