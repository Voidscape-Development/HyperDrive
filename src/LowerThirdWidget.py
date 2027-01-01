import os
import re
import uuid
from urllib.parse import quote

from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .ColorButton import ColorButton
from .DisplayControls import DisplayURL
from .FlowLayout import FlowLayout
from .Settings.Controls import Banner, ToggleSwitch
from .SettingsManager import SettingsManager
from .StateManager import StateManager
from .Theme import LevelButton, RoundPopup, ThemedIcon

PRESETS_KEY = "lower_third.presets"
CHANNELS_KEY = "lower_third.channels"
STYLES_KEY = "lower_third.styles"
# The channel that's always there
MAIN_CHANNEL = "main"
# The pictures a browser may send, and how big
IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")
MAX_IMAGE_BYTES = 10 * 1024 * 1024
# The picture library: where the pictures for lower thirds are kept, so
# layouts can load them
IMAGES_DIR = "./user_data/lower_third"
POSITIONS = ("left", "center", "right")
# What a style has, with what it is without it. A color is "#rrggbb", or ""
# for the layout theme's; a font is a family's name, or "" for the layout's
STYLE_FIELDS = {
    "name": "",
    "fill": "background",
    "background": "",
    "accent": "",
    "text": "",
    "bar": "left",
    "corners": "theme",
    "font": "",
    "picture": "square",
    "motion": "slide",
}
# The fields of a style that are one of a few values, the first without it
STYLE_CHOICES = {
    "fill": ("background", "accent", "none"),
    "bar": ("left", "bottom", "none"),
    "corners": ("theme", "square", "round", "pill"),
    "picture": ("square", "squircle", "circle"),
    "motion": ("slide", "fade", "wipe", "pop"),
}
# Every style to pick from: the built-in ones, then the user's. The widget
# keeps it up to date
STYLES = []
# What a lower third has, with what it is without it
FIELDS = {
    "title": "",
    "subtitle": "",
    "channel": MAIN_CHANNEL,
    "seconds": 0,
    "position": "left",
    "style": "default",
    "color": "",
    "image": "",
    "loop": False,
}
# For a lower third that stays until it's hidden, in the playlist
PLAYLIST_SECONDS = 8
# What a channel gives the lower thirds added to it
CHANNEL_DEFAULTS = ("position", "style", "color", "seconds")
# The tab's editor moves under the list when the tab is narrower
NARROW = 760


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


def Labels():
    """The names of the positions, of a style's choices and of the fields"""
    tr = QApplication.translate
    return {
        "left": tr("app", "Left"),
        "center": tr("app", "Center"),
        "right": tr("app", "Right"),
        "background": tr("app", "Background"),
        "accent": tr("app", "Accent"),
        "none": tr("app", "None"),
        "bottom": tr("app", "Underline"),
        "theme": tr("app", "Theme"),
        "square": tr("app", "Square"),
        "round": tr("app", "Rounded"),
        "pill": tr("app", "Pill"),
        "squircle": tr("app", "Squircle"),
        "circle": tr("app", "Circle"),
        "slide": tr("app", "Slide"),
        "fade": tr("app", "Fade"),
        "wipe": tr("app", "Wipe"),
        "pop": tr("app", "Pop"),
        "fill": tr("app", "Filled With"),
        "text": tr("app", "Text"),
        "bar": tr("app", "Accent Bar"),
        "corners": tr("app", "Corners"),
        "font": tr("app", "Font"),
        "picture": tr("app", "Picture"),
        "motion": tr("app", "Animation"),
        "color": tr("app", "Color"),
        "channel": tr("app", "Channel"),
        "title": tr("app", "Title"),
        "subtitle": tr("app", "Subtitle"),
        "position": tr("app", "Position"),
        "style": tr("app", "Style"),
        "seconds": tr("app", "Duration"),
        "loop": tr("app", "Loop"),
    }


def Hex(color):
    """A color as it's kept: "#rrggbb", or "" for none"""
    color = str(color or "").strip()
    return color if not color or color.startswith("#") else "#" + color


def Style(values):
    """A style from what a client or the settings gave: every field, of the
    right kind. One with no id is the user's, and gets one."""
    style = {key: str(values.get(key) or default).strip() for key, default in STYLE_FIELDS.items()}
    for key, choices in STYLE_CHOICES.items():
        if style[key] not in choices:
            style[key] = choices[0]
    for key in ("background", "accent", "text"):
        style[key] = Hex(style[key])
    style["id"] = str(values.get("id") or uuid.uuid4().hex[:8])
    style["builtin"] = bool(values.get("builtin"))
    return style


def BuiltinStyles():
    """The styles that are always there, and stay as they are. Their colors
    are the layout theme's."""
    tr = QApplication.translate
    return [
        Style({"id": id, "name": name, "builtin": True, **values})
        for id, name, values in (
            ("default", tr("app", "Card"), {}),
            ("solid", tr("app", "Solid"), {"fill": "accent", "bar": "none"}),
            ("minimal", tr("app", "Text Only"), {"fill": "none"}),
        )
    ]


def StyleId(style):
    """The id of a style given by its id or its name, whatever the case:
    the first one's for one that isn't there"""
    style = str(style or "").strip().lower()
    styles = STYLES or BuiltinStyles()
    return next((s["id"] for s in styles if style in (s["id"], s["name"].lower())), "default")


def FindStyle(id):
    return next((s for s in STYLES or BuiltinStyles() if s["id"] == id), None)


def ChannelName(name):
    """A channel's name as it's kept: no dots (it's a key of the state) or
    extra spaces, like the bracket's channels"""
    return " ".join(str(name or "").replace(".", " ").split())


def Channel(values):
    """A channel from what the settings gave: its name, and what lower
    thirds added to it start with"""
    card = Card(values)
    return {"name": ChannelName(values.get("name")), **{k: card[k] for k in CHANNEL_DEFAULTS}}


def Card(values):
    """A lower third from what a client or the settings gave: every field,
    of the right kind"""
    card = {key: type(default)(values.get(key) or default) for key, default in FIELDS.items()}
    card["channel"] = ChannelName(card["channel"]) or MAIN_CHANNEL
    card["title"], card["subtitle"] = card["title"].strip(), card["subtitle"].strip()
    card["seconds"] = max(card["seconds"], 0)
    if card["position"] not in POSITIONS:
        card["position"] = "left"
    card["style"] = StyleId(card["style"])
    card["color"] = Hex(card["color"])
    card["id"] = str(values.get("id") or uuid.uuid4().hex[:8])
    return card


def Name(card):
    return " — ".join(filter(None, (card["title"], card["subtitle"])))


def Sample(text):
    """A text as a preview shows it: each token as its name"""
    names = {token: name for name, token in Tokens()}
    return re.sub(r"\{([\w.]+)\}", lambda match: names.get(match[1], match[1]), text or "")


def DrawCaption(painter, rect, style, card=None, big=True):
    """Draws a lower third in a style the way the layout shows it, over a
    dark screen: an approximation, to tell the styles apart. Without a card,
    a sample one. Small ones (not big) have only the title, in the middle."""
    card = card or {
        "title": QApplication.translate("app", "Player Name"),
        "subtitle": QApplication.translate("app", "Commentator"),
    }
    theme = StateManager.Get("layout_theme.css") or {}

    def Color(value, variable, fallback):
        color = QColor(value or theme.get(variable) or fallback)
        return color if color.isValid() else QColor(fallback)

    background = Color(style["background"], "--bg-color", "#12111c")
    accent = Color(card.get("color") or style["accent"], "--accent-color", "#ffb800")
    solid = style["fill"] == "accent"
    text = Color(style["text"], "--text-color", "#ffffff")
    if solid and not style["text"]:
        text = background
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#0c0d11"))
    painter.drawRoundedRect(rect, 5, 5)

    size = rect.height() * (0.19 if big else 0.3)
    font = QFont(painter.font())
    if style["font"]:
        font.setFamily(style["font"])
    font.setBold(True)
    font.setPixelSize(max(int(size), 6))
    small = QFont(font)
    small.setPixelSize(max(int(size * 0.65), 5))
    lines = [(Sample(card.get("title")), font, text)]
    if big:
        lines.append((Sample(card.get("subtitle")), small, text if solid else accent))
    lines = [(t, f, c, QFontMetricsF(f)) for t, f, c in lines if t]
    if not lines:
        return
    picture = QPixmap(card["image"]) if big and card.get("image") else QPixmap()
    margin, pad = rect.height() * 0.1, size * 0.6
    side = 0 if picture.isNull() else size * 1.7
    height = sum(m.height() for *_, m in lines) + pad * 0.7
    width = max(m.horizontalAdvance(t) for t, *_, m in lines) + 2 * pad + (side and side + pad / 2)
    width = min(width, rect.width() - 2 * margin)
    left = {
        "center": rect.center().x() - width / 2,
        "right": rect.right() - margin - width,
    }.get(card.get("position") if big else "center", rect.left() + margin)
    top = rect.bottom() - margin - height if big else rect.center().y() - height / 2
    box = QRectF(left, top, width, height)
    radius = {"square": 0, "round": height * 0.2, "pill": height / 2}.get(style["corners"], 3)
    shape = QPainterPath()
    shape.addRoundedRect(box, radius, radius)
    if style["fill"] != "none":
        painter.fillPath(shape, accent if solid else background)
    bar = max(size * 0.16, 2)
    painter.save()
    painter.setClipPath(shape)
    if style["bar"] == "left":
        painter.fillRect(QRectF(left, top, bar, height), text if solid else accent)
    elif style["bar"] == "bottom":
        painter.fillRect(QRectF(left, box.bottom() - bar, width, bar), text if solid else accent)
    painter.restore()
    x = left + pad
    if side:
        square = QRectF(x, box.center().y() - side / 2, side, side)
        painter.save()
        if style["picture"] != "square":
            shape = QPainterPath()
            radius = square.width() * (0.5 if style["picture"] == "circle" else 0.3)
            shape.addRoundedRect(square, radius, radius)
            painter.setClipPath(shape)
        scaled = picture.scaled(
            square.size().toSize(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        painter.drawPixmap(
            QPointF(
                square.center().x() - scaled.width() / 2, square.center().y() - scaled.height() / 2
            ),
            scaled,
        )
        painter.restore()
        x += side + pad / 2
    y = top + pad * 0.35
    for line, lineFont, color, metrics in lines:
        painter.setFont(lineFont)
        painter.setPen(color)
        room = box.right() - pad - x
        painter.drawText(
            QRectF(x, y, room, metrics.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            metrics.elidedText(line, Qt.TextElideMode.ElideRight, room),
        )
        y += metrics.height()


def StylePixmap(style, width, height, big=True):
    """A style's sample lower third as a picture, for a list"""
    pixmap = QPixmap(width, height)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    DrawCaption(painter, QRectF(0, 0, width, height), style, big=big)
    painter.end()
    return pixmap


class Preview(QWidget):
    """A lower third the way the layout shows it: see DrawCaption"""

    def __init__(self, width=0, height=96, big=True):
        super().__init__()
        self.style_, self.card, self.big = None, None, big
        self.setFixedHeight(height)
        if width:
            self.setFixedWidth(width)

    def Set(self, style, card=None):
        self.style_, self.card = style, card
        self.update()

    def paintEvent(self, event):
        if self.style_:
            DrawCaption(QPainter(self), QRectF(self.rect()), self.style_, self.card, self.big)


class Segmented(QWidget):
    """A few choices as buttons side by side, one of them picked: changed
    is given the one the user picks. wrap: on more lines when they don't fit."""

    changed = Signal(object)

    def __init__(self, options, wrap=False):
        super().__init__()
        layout = FlowLayout(self, spacing=4) if wrap else QHBoxLayout(self)
        layout.setSpacing(4)
        layout.setContentsMargins(0, 0, 0, 0)
        self.buttons = {}
        for value, text in options:
            button = self.buttons[value] = QPushButton(text)
            button.setCheckable(True)
            button.clicked.connect(lambda _=False, value=value: self.Pick(value))
            layout.addWidget(button)

    def Pick(self, value):
        self.Set(value)
        self.changed.emit(value)

    def Set(self, value):
        for key, button in self.buttons.items():
            button.setChecked(key == value)

    def Value(self):
        return next((key for key, button in self.buttons.items() if button.isChecked()), None)


class CueRow(QWidget):
    """A lower third of the list: what it looks like, its text and what it
    is, and the button that shows and hides it. Picked to edit it."""

    def __init__(self, cue, owner: "LowerThirdWidget"):
        super().__init__()
        self.id = cue["id"]
        row = QHBoxLayout(self)
        row.setContentsMargins(4, 4, 6, 4)
        # All but the button let the mouse through to the list, which picks
        # and drags the row
        grip = QLabel()
        grip.setPixmap(ThemedIcon("assets/icons/grip.svg").pixmap(16, 16))
        grip.setToolTip(QApplication.translate("app", "Drag to Move"))
        self.preview = Preview(112, 40, big=False)
        self.name, self.meta = QLabel(), QLabel()
        font = self.name.font()
        font.setBold(True)
        self.name.setFont(font)
        self.meta.setEnabled(False)
        text = QVBoxLayout()
        text.setSpacing(1)
        text.addWidget(self.name)
        text.addWidget(self.meta)
        for widget in (grip, self.preview, self.name, self.meta):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        row.addWidget(grip)
        row.addWidget(self.preview)
        row.addLayout(text, 1)
        self.showBt = QPushButton()
        self.showBt.setCheckable(True)
        self.showBt.setFixedWidth(72)
        self.showBt.clicked.connect(lambda: (owner.Toggle(owner.Find(self.id)), owner.Refresh()))
        row.addWidget(self.showBt)
        self.Fill(cue, False)

    def Fill(self, cue, live):
        tr = QApplication.translate
        style = FindStyle(cue["style"])
        self.preview.Set(style, cue)
        self.name.setText(Sample(Name(cue)) or tr("app", "No text yet"))
        self.meta.setText(
            "  ·  ".join(
                filter(
                    None,
                    (
                        tr("app", "On air") if live else "",
                        cue["channel"],
                        style["name"],
                        f"{cue['seconds']} s" if cue["seconds"] else tr("app", "Until hidden"),
                        tr("app", "Loop") if cue["loop"] else "",
                    ),
                )
            )
        )
        self.showBt.setChecked(live)
        self.showBt.setText(tr("app", "Hide") if live else tr("app", "Show"))


class PicturePicker(QFrame):
    """The picture library as a grid, to pick a lower third's picture from
    (picked is given its path, "" for none), add pictures to, and with a
    right-click remove them from. Without picked, only to manage it."""

    def __init__(self, owner: "LowerThirdWidget", current="", picked=None):
        super().__init__(owner, Qt.WindowType.Popup)
        RoundPopup(self)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.owner, self.current, self.picked = owner, current, picked
        layout = QVBoxLayout(self)
        self.grid = QListWidget()
        self.grid.setViewMode(QListView.ViewMode.IconMode)
        self.grid.setMovement(QListView.Movement.Static)
        self.grid.setResizeMode(QListView.ResizeMode.Adjust)
        self.grid.setIconSize(QSize(72, 56))
        self.grid.setGridSize(QSize(100, 92))
        self.grid.setWordWrap(True)
        self.grid.setFixedSize(5 * 100 + 24, 3 * 92 + 8)
        self.grid.itemClicked.connect(self.Pick)
        self.grid.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self.Menu)
        layout.addWidget(self.grid)
        bottom = QHBoxLayout()
        layout.addLayout(bottom)
        addBt = QPushButton(QApplication.translate("app", "Add Pictures..."))
        addBt.setIcon(ThemedIcon("assets/icons/plus.svg"))
        addBt.clicked.connect(self.Add)
        bottom.addWidget(addBt)
        hint = QLabel(QApplication.translate("app", "Right-click a picture to remove it"))
        hint.setEnabled(False)
        bottom.addWidget(hint, 1, Qt.AlignmentFlag.AlignRight)
        self.Fill()

    def Fill(self):
        self.grid.clear()
        tiles = [(p, QIcon(p), os.path.basename(p)) for p in self.owner.Images()]
        if self.picked:
            none = (ThemedIcon("assets/icons/cancel.svg"), QApplication.translate("app", "None"))
            tiles.insert(0, ("", *none))
        for path, icon, name in tiles:
            item = QListWidgetItem(icon, name, self.grid)
            item.setData(Qt.ItemDataRole.UserRole, path)
            item.setToolTip(name)
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            if path == self.current:
                self.grid.setCurrentItem(item)

    def Pick(self, item):
        if self.picked:
            self.picked(item.data(Qt.ItemDataRole.UserRole))
            self.close()

    def Menu(self, pos):
        item = self.grid.itemAt(pos)
        if item is None or not item.data(Qt.ItemDataRole.UserRole):
            return
        menu = QMenu(self)
        delete = menu.addAction(QApplication.translate("app", "Remove from the Library"))
        if menu.exec(self.grid.viewport().mapToGlobal(pos)) is delete:
            self.owner.DeleteImage(item.data(Qt.ItemDataRole.UserRole))
            self.Fill()

    def Add(self):
        # Hidden first: a popup would close itself when the dialog opens
        owner, current, picked, anchor = self.owner, self.current, self.picked, self.anchor
        self.close()
        paths, _ = QFileDialog.getOpenFileNames(
            owner,
            QApplication.translate("app", "Pictures for Lower Thirds"),
            "",
            QApplication.translate("app", "Images") + f" (*{' *'.join(IMAGE_TYPES)})",
        )
        added = [owner.ImportImage(path) for path in paths]
        # One added for a lower third is its picture; else back to the grid
        if picked and len(added) == 1:
            picked(added[0])
        else:
            PicturePicker(owner, current, picked).Show(anchor)

    def Show(self, anchor: QWidget):
        self.anchor = anchor
        self.adjustSize()
        position = anchor.mapToGlobal(QPoint(0, anchor.height()))
        screen = QApplication.screenAt(position) or QApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            if position.y() + self.height() > area.bottom():
                position.setY(anchor.mapToGlobal(QPoint(0, 0)).y() - self.height())
            position.setX(max(area.left(), min(position.x(), area.right() - self.width())))
        self.move(position)
        self.show()


class LowerThirdWidget(QDockWidget):
    """The lower thirds the lower_third layout shows. Its list has each one
    as a row with what it looks like and a button that shows and hides it;
    the one picked is edited in the panel next to it (under it when the tab
    is narrow): its text, picture, style, channel, position and duration.
    The Styles view has the looks to pick from, built-in and the user's own
    (lower_third.styles). One lower third can be on screen in each channel
    (lower_third.active.<channel>), until it's hidden or its time is up:
    a page of the layout shows every channel, or the one in its ?channel=.
    The channels are kept in the settings (Settings > Lower Third Channels).
    The layout fills in the tokens in the text. The playlist shows the ones in
    the loop one after the other. Links, the Stream Deck and socket.io
    clients go through Run(), and the web dashboard also edits the list."""

    instance: "LowerThirdWidget" = None

    def __init__(self, *args):
        super().__init__(*args)
        LowerThirdWidget.instance = self
        tr = QApplication.translate
        labels = Labels()
        self.setWindowTitle(tr("app", "Lower Third"))
        self.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)

        contents = QWidget()
        layout = QVBoxLayout(contents)
        self.setWidget(contents)

        # The view, what's on screen, and what acts on all of them
        top = QHBoxLayout()
        layout.addLayout(top)
        self.views = Segmented(
            [("cues", tr("app", "Lower Thirds")), ("styles", tr("app", "Styles"))]
        )
        self.views.changed.connect(self.SetView)
        top.addWidget(self.views)
        self.status = QLabel()
        # Cut short rather than widen the tab
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        top.addWidget(self.status, 1)
        self.playBt = QPushButton(tr("app", "Play Loop"))
        self.playBt.setCheckable(True)
        self.playBt.setToolTip(
            tr(
                "app",
                "Shows the lower thirds in the loop one after the other, each for its "
                "duration, until it's stopped",
            )
        )
        self.playBt.clicked.connect(lambda on: self.Play() if on else self.StopPlaying())
        top.addWidget(self.playBt)
        self.hideBt = QPushButton(tr("app", "Hide All"))
        self.hideBt.clicked.connect(lambda: self.Hide())
        top.addWidget(self.hideBt)
        self.newBt = QPushButton()
        self.newBt.setIcon(ThemedIcon("assets/icons/plus.svg"))
        self.newBt.setDefault(True)
        self.newBt.clicked.connect(self.New)
        top.addWidget(self.newBt)

        self.splitter = QSplitter()
        self.splitter.setChildrenCollapsible(False)
        layout.addWidget(self.splitter, 1)
        self.pages = QStackedWidget()
        self.splitter.addWidget(self.pages)

        # The list, under the channels that narrow it down
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        chips = QHBoxLayout()
        column.addLayout(chips)
        self.chips = QHBoxLayout()
        chips.addLayout(self.chips)
        self.chipBts = {}
        channelsBt = QToolButton()
        channelsBt.setIcon(ThemedIcon("assets/icons/settings.svg"))
        channelsBt.setToolTip(
            tr(
                "app",
                "The channels: a lower third can be on screen in each, and a page of the "
                "layout can show only one (?channel=)",
            )
        )
        LevelButton(channelsBt)
        channelsBt.clicked.connect(self.OpenChannels)
        chips.addWidget(channelsBt)
        self.quick = QLineEdit()
        self.quick.setPlaceholderText(tr("app", "Quick text: Enter shows it"))
        self.quick.setToolTip(
            tr("app", "Shows a text once, in the channel picked, without adding it to the list")
        )
        self.quick.returnPressed.connect(self.Quick)
        chips.addWidget(self.quick, 1)
        # Dragged by their grip to reorder them
        self.list = QListWidget()
        self.list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.currentItemChanged.connect(lambda item: self.Pick(item, "picked"))
        # Once the drop is over. A list moves its rows or takes one out and
        # puts it back, depending on Qt's version
        self.building = False
        for signal in (self.list.model().rowsMoved, self.list.model().rowsInserted):
            signal.connect(lambda *_: self.building or QTimer.singleShot(0, self.Reordered))
        column.addWidget(self.list, 1)
        self.pages.addWidget(page)

        # The styles, as what a lower third looks like in each
        self.styleGrid = QListWidget()
        self.styleGrid.setViewMode(QListView.ViewMode.IconMode)
        self.styleGrid.setMovement(QListView.Movement.Static)
        self.styleGrid.setResizeMode(QListView.ResizeMode.Adjust)
        self.styleGrid.setIconSize(QSize(168, 72))
        self.styleGrid.setGridSize(QSize(184, 104))
        self.styleGrid.currentItemChanged.connect(lambda item: self.Pick(item, "pickedStyle"))
        self.pages.addWidget(self.styleGrid)

        # The one picked: what it looks like, and what it's made of
        self.panel = QWidget()
        self.panel.setMinimumWidth(300)
        self.splitter.addWidget(self.panel)
        self.splitter.setStretchFactor(0, 1)
        side = QVBoxLayout(self.panel)
        side.setContentsMargins(0, 0, 0, 0)
        head = QHBoxLayout()
        side.addLayout(head)
        self.panelName = QLabel()
        font = self.panelName.font()
        font.setBold(True)
        self.panelName.setFont(font)
        self.panelName.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        head.addWidget(self.panelName, 1)
        self.badge = QLabel()
        self.badge.setEnabled(False)
        head.addWidget(self.badge)
        closeBt = QToolButton()
        closeBt.setIcon(ThemedIcon("assets/icons/cancel.svg"))
        closeBt.setToolTip(tr("app", "Close (pick one to edit it)"))
        LevelButton(closeBt)
        closeBt.clicked.connect(lambda: (setattr(self, "open", False), self.FillPanel()))
        head.addWidget(closeBt)
        self.preview = Preview()
        side.addWidget(self.preview)
        self.forms = QStackedWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.forms)
        side.addWidget(scroll, 1)

        def Seconds(changed):
            seconds = QSpinBox()
            seconds.setRange(0, 600)
            seconds.setSuffix(" s")
            seconds.setSpecialValueText(tr("app", "Until hidden"))
            seconds.setToolTip(tr("app", "How long it stays on screen (0: until it's hidden)"))
            seconds.valueChanged.connect(changed)
            return seconds

        def Color(tooltip, changed):
            color = ColorButton(color=None)
            LevelButton(color)
            color.setToolTip(tooltip)
            color.colorChanged.connect(lambda value: changed(value or ""))
            return color

        # A lower third. Its text is saved when it's done being typed, so
        # text half typed isn't shown
        page = QWidget()
        form = QFormLayout(page)
        self.forms.addWidget(page)
        self.texts = {}
        for key in ("title", "subtitle"):
            edit = self.texts[key] = QLineEdit()
            edit.editingFinished.connect(lambda key=key, edit=edit: self.Changed(key, edit.text()))
            form.addRow(labels[key], edit)
        # Adds a token to the text being typed, or last typed in
        self.lastText = self.texts["title"]
        QApplication.instance().focusChanged.connect(self.FocusChanged)
        self.tokenBt = QPushButton(tr("app", "Insert Live Data"))
        self.tokenBt.setToolTip(
            tr("app", "Adds a value that follows the scoreboard, e.g. Player 1's name")
        )
        self.tokenBt.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tokenBt.setMenu(QMenu(self.tokenBt))
        for name, token in Tokens():
            self.tokenBt.menu().addAction(f"{name}  {{{token}}}").triggered.connect(
                lambda _=False, token=token: self.InsertToken(token)
            )
        form.addRow("", self.tokenBt)
        self.imageBt = QToolButton()
        self.imageBt.setToolTip(
            tr("app", "A picture on it, from the picture library (right-click: none)")
        )
        LevelButton(self.imageBt)
        self.imageBt.clicked.connect(self.PickImage)
        self.imageBt.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.imageBt.customContextMenuRequested.connect(lambda: self.Changed("image", ""))
        form.addRow(labels["picture"], self.imageBt)
        self.styleBox = QComboBox()
        self.styleBox.setIconSize(QSize(56, 24))
        self.styleBox.activated.connect(lambda: self.Changed("style", self.styleBox.currentData()))
        editStyle = QPushButton(tr("app", "Edit..."))
        editStyle.setToolTip(tr("app", "Opens this style in the Styles view"))
        editStyle.clicked.connect(
            lambda: self.SetView("styles", self.styleBox.currentData(), self.picked)
        )
        row = QHBoxLayout()
        row.addWidget(self.styleBox, 1)
        row.addWidget(editStyle)
        form.addRow(labels["style"], row)
        self.channelBox = QComboBox()
        self.channelBox.activated.connect(
            lambda: self.Changed("channel", self.channelBox.currentData())
        )
        form.addRow(labels["channel"], self.channelBox)
        self.positions = Segmented([(p, labels[p]) for p in POSITIONS])
        self.positions.changed.connect(lambda value: self.Changed("position", value))
        form.addRow(labels["position"], self.positions)
        self.colorBt = Color(
            tr("app", "Its own accent color (right-click: its style's)"),
            lambda value: self.Changed("color", value),
        )
        form.addRow(labels["color"], self.colorBt)
        self.seconds = Seconds(lambda value: self.Changed("seconds", value))
        form.addRow(labels["seconds"], self.seconds)
        self.loop = ToggleSwitch()
        self.loop.setToolTip(tr("app", "In the playlist (Play Loop)"))
        self.loop.toggled.connect(lambda on: self.Changed("loop", on))
        form.addRow(tr("app", "In the Loop"), self.loop)

        # A style
        page = QWidget()
        form = QFormLayout(page)
        self.forms.addWidget(page)
        self.builtinNote = Banner(
            tr("app", "Built-in styles stay as they are"),
            tr("app", "Change any option and HyperDrive makes your own copy."),
        )
        form.addRow(self.builtinNote)
        self.styleName = QLineEdit()
        self.styleName.editingFinished.connect(
            lambda: self.StyleChanged("name", self.styleName.text())
        )
        form.addRow(tr("app", "Name"), self.styleName)
        self.styleChoices, self.styleColors = {}, {}

        def Choice(key):
            choice = self.styleChoices[key] = Segmented(
                [(v, labels[v]) for v in STYLE_CHOICES[key]], wrap=True
            )
            choice.changed.connect(lambda value: self.StyleChanged(key, value))
            form.addRow(labels[key], choice)

        Choice("fill")
        for key in ("background", "accent", "text"):
            self.styleColors[key] = Color(
                tr("app", "Right-click: the layout theme's"),
                lambda value, key=key: self.StyleChanged(key, value),
            )
            form.addRow(labels[key], self.styleColors[key])
        Choice("bar")
        Choice("corners")
        self.fontBox = QComboBox()
        self.fontBox.addItem(tr("app", "The Layout's"), "")
        for family in QFontDatabase.families():
            self.fontBox.addItem(family, family)
        self.fontBox.activated.connect(
            lambda: self.StyleChanged("font", self.fontBox.currentData())
        )
        form.addRow(labels["font"], self.fontBox)
        Choice("picture")
        Choice("motion")
        self.usedBy = QLabel()
        self.usedBy.setEnabled(False)
        self.usedBy.setWordWrap(True)
        form.addRow(self.usedBy)

        bottom = QHBoxLayout()
        side.addLayout(bottom)
        self.deleteBt = QPushButton(tr("app", "Delete"))
        self.deleteBt.clicked.connect(self.DeletePicked)
        bottom.addWidget(self.deleteBt)
        bottom.addStretch()
        duplicateBt = QPushButton(tr("app", "Duplicate"))
        duplicateBt.clicked.connect(self.Duplicate)
        bottom.addWidget(duplicateBt)
        self.showBt = QPushButton()
        self.showBt.setCheckable(True)
        self.showBt.clicked.connect(lambda: (self.Toggle(self.Picked()), self.Refresh()))
        bottom.addWidget(self.showBt)

        # Each channel's timer hides its lower third when its time is up, or
        # shows the playlist's next. Here rather than in the layout, so every
        # page showing it hides together and one loaded later doesn't show
        # it again
        self.timers = {}
        self.shown = 0
        self.playing = False
        # The channel the playlist's lower third is in
        self.playChannel = None
        self.active = {}
        self.channels = []
        self.cues = []
        # What the tab shows: the view, the channel the list is narrowed to
        # (None: all), the ones picked, and whether their panel is open
        self.view, self.filter, self.open = "cues", None, True
        self.picked, self.pickedStyle, self.filling = None, "default", False
        self.SetStyles(SettingsManager.Get(STYLES_KEY, []))
        self.cues = [Card(p) for p in SettingsManager.Get(PRESETS_KEY, [])]
        # None is left on screen from the last time HyperDrive ran
        StateManager.Set("lower_third.active", {})
        StateManager.Set("lower_third.images", self.Images())
        self.SetChannels(SettingsManager.Get(CHANNELS_KEY, []))
        self.SetView("cues")
        self.splitter.setSizes([10000, 340])

    def resizeEvent(self, event):
        # The panel goes under the list when there's no room next to it
        narrow = self.width() < NARROW
        self.splitter.setOrientation(
            Qt.Orientation.Vertical if narrow else Qt.Orientation.Horizontal
        )
        super().resizeEvent(event)

    # =====================================================
    # THE TAB
    # =====================================================
    def SetView(self, view, style=None, cue=None):
        """Shows the list ("cues") or the styles, there with one picked: for
        the lower third with the id cue, which gets the copy if that's a
        built-in one and it's changed"""
        self.view, self.open, self.styleFor = view, True, cue
        self.pickedStyle = style or self.pickedStyle
        self.views.Set(view)
        self.pages.setCurrentIndex(view == "styles")
        self.newBt.setText(
            QApplication.translate("app", "New")
            if view == "cues"
            else QApplication.translate("app", "New Style")
        )
        self.RebuildStyles()

    def Pick(self, item, which):
        """A row or a style was picked: it's the one its panel has"""
        if not self.building and item is not None:
            setattr(self, which, item.data(Qt.ItemDataRole.UserRole))
            self.open, self.styleFor = True, None
            self.FillPanel()

    def Picked(self):
        return next((cue for cue in self.cues if cue["id"] == self.picked), None)

    def New(self):
        if self.view == "cues":
            self.Add(channel=self.filter)
        else:
            self.SetView("styles", self.AddStyle()["id"])
            self.styleName.setFocus()
            self.styleName.selectAll()

    def Duplicate(self):
        if self.view == "styles":
            style = FindStyle(self.pickedStyle)
            name = QApplication.translate("app", "{0} Copy").format(style["name"])
            self.SetView("styles", self.AddStyle({**style, "name": name})["id"])
        elif self.Picked():
            self.picked = self.Add(dict(self.Picked()))["id"]
            self.Rebuild()

    def DeletePicked(self):
        if self.view == "styles":
            self.DeleteStyle(self.pickedStyle)
        elif self.Picked():
            self.Delete(self.picked)

    def Quick(self):
        """Shows the text typed once, with what its channel gives"""
        text = self.quick.text().strip()
        channel = next((c for c in self.channels if c["name"] == self.filter), self.channels[0])
        if text:
            seconds = channel["seconds"] or PLAYLIST_SECONDS
            self.Show(
                Card(
                    {
                        **channel,
                        "channel": channel["name"],
                        "title": text,
                        "seconds": seconds,
                        "id": "text:" + text,
                    }
                )
            )
            self.quick.clear()

    def Changed(self, key, value):
        """A field of the lower third picked was changed in its panel"""
        if not self.filling and self.Picked():
            self.Edit(self.picked, {key: value})

    def StyleChanged(self, key, value):
        """A field of the style picked was changed in its panel. A built-in
        one's copy is the one picked from then on."""
        if not self.filling:
            style = self.EditStyle(self.pickedStyle, {key: value})
            if style and style["id"] != self.pickedStyle:
                if self.styleFor:
                    self.Edit(self.styleFor, {"style": style["id"]})
                self.SetView("styles", style["id"])

    def PickImage(self):
        cue = self.Picked()
        if cue:
            PicturePicker(self, cue["image"], lambda path: self.Changed("image", path)).Show(
                self.imageBt
            )

    def FillPanel(self):
        """The panel, with the lower third or the style picked"""
        tr = QApplication.translate
        cues = self.view == "cues"
        cue, style = self.Picked(), FindStyle(self.pickedStyle) or STYLES[0]
        self.panel.setVisible(self.open and (not cues or cue is not None))
        self.forms.setCurrentIndex(not cues)
        self.showBt.setVisible(cues)
        self.filling = True
        if cues and cue:
            live = self.IsUp(cue)
            for key, edit in self.texts.items():
                if edit.text() != cue[key]:
                    edit.setText(cue[key])
            picture = cue["image"] if os.path.isfile(cue["image"]) else ""
            self.imageBt.setIcon(
                QIcon(picture) if picture else ThemedIcon("assets/icons/upload.svg")
            )
            self.styleBox.clear()
            for each in STYLES:
                self.styleBox.addItem(
                    QIcon(StylePixmap(each, 112, 48, big=False)), each["name"], each["id"]
                )
            self.styleBox.setCurrentIndex(self.styleBox.findData(cue["style"]))
            self.channelBox.clear()
            for channel in self.channels:
                self.channelBox.addItem(channel["name"], channel["name"])
            self.channelBox.setCurrentIndex(self.channelBox.findData(cue["channel"]))
            self.positions.Set(cue["position"])
            self.colorBt.setColor(cue["color"] or None)
            self.seconds.setValue(cue["seconds"])
            self.loop.setChecked(cue["loop"])
            self.preview.Set(FindStyle(cue["style"]), cue)
            self.panelName.setText(Sample(Name(cue)) or tr("app", "No text yet"))
            self.badge.setText(tr("app", "ON AIR") if live else tr("app", "OFF AIR"))
            self.showBt.setChecked(live)
            self.showBt.setText(tr("app", "Hide") if live else tr("app", "Show"))
            self.deleteBt.setEnabled(True)
        elif not cues:
            if self.styleName.text() != style["name"]:
                self.styleName.setText(style["name"])
            for key, choice in self.styleChoices.items():
                choice.Set(style[key])
            for key, color in self.styleColors.items():
                color.setColor(style[key] or None)
            self.fontBox.setCurrentIndex(max(self.fontBox.findData(style["font"]), 0))
            used = sum(cue["style"] == style["id"] for cue in self.cues)
            self.usedBy.setText(
                tr("app", "Used by {0} lower thirds. They change with it.").format(used)
                if used
                else tr("app", "Not used by any lower third yet.")
            )
            self.builtinNote.setVisible(style["builtin"])
            self.preview.Set(style)
            self.panelName.setText(style["name"])
            self.badge.setText(tr("app", "BUILT-IN") if style["builtin"] else tr("app", "YOURS"))
            self.deleteBt.setEnabled(not style["builtin"])
        self.filling = False

    # =====================================================
    # STYLES
    # =====================================================
    def SetStyles(self, styles):
        """The user's styles, after the built-in ones. Lower thirds and
        channels in one that's gone get the first."""
        builtin = BuiltinStyles()
        ids = {style["id"] for style in builtin}
        STYLES[:] = builtin + [
            Style({**style, "builtin": False}) for style in styles if style.get("id") not in ids
        ]
        saved = [{k: v for k, v in s.items() if k != "builtin"} for s in STYLES[len(builtin) :]]
        if SettingsManager.Get(STYLES_KEY, []) != saved:
            SettingsManager.Set(STYLES_KEY, saved)
        StateManager.Set("lower_third.styles", [dict(style) for style in STYLES])
        self.cues = [Card(cue) for cue in self.cues]
        for channel, card in self.active.items():
            if card and StyleId(card["style"]) != card["style"]:
                self.SetActive(channel, {**card, "style": "default"})
        self.RebuildStyles()
        if self.channels:
            self.SetChannels(self.channels)

    def AddStyle(self, values=None):
        """Adds a style of the user's, and returns it"""
        style = Style({**(values or {}), "id": None, "builtin": False})
        style["name"] = style["name"] or QApplication.translate("app", "New Style")
        self.SetStyles([*STYLES, style])
        return style

    def EditStyle(self, id, changes):
        """Changes fields of a style, and returns it: for a built-in one,
        the copy of it that has the changes. None without it."""
        style = FindStyle(str(id))
        if style is None:
            return None
        new = Style({**style, **{k: v for k, v in changes.items() if k in STYLE_FIELDS}})
        new["name"] = new["name"] or style["name"]
        if new == style:
            return style
        if style["builtin"]:
            name = changes.get("name") or QApplication.translate("app", "My {0}").format(
                style["name"]
            )
            return self.AddStyle({**new, "name": name})
        self.SetStyles([new if each is style else each for each in STYLES])
        return new

    def DeleteStyle(self, id):
        """Deletes a style of the user's. False for any other."""
        style = FindStyle(str(id))
        if style is None or style["builtin"]:
            return False
        self.SetStyles([each for each in STYLES if each is not style])
        return True

    def RebuildStyles(self):
        self.building = True
        self.styleGrid.clear()
        if FindStyle(self.pickedStyle) is None:
            self.pickedStyle = "default"
        for style in STYLES:
            item = QListWidgetItem(
                QIcon(StylePixmap(style, 336, 144)), style["name"], self.styleGrid
            )
            item.setData(Qt.ItemDataRole.UserRole, style["id"])
            if style["id"] == self.pickedStyle:
                self.styleGrid.setCurrentItem(item)
        self.building = False
        self.FillPanel()

    # =====================================================
    # CHANNELS
    # =====================================================
    def OpenChannels(self):
        from .WikiWindow import WikiWindow

        WikiWindow.APP_LINKS["settings"]("lower-third")

    def Timer(self, channel):
        if channel not in self.timers:
            timer = self.timers[channel] = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(lambda: self.TimeUp(channel))
        return self.timers[channel]

    def SetChannels(self, channels):
        """The channels, main first and always there. The lower thirds of
        one that was renamed follow it, those of one that's gone move to
        main, and the one either showed is hidden."""
        old = [channel["name"] for channel in self.channels]
        named = {}
        for channel in [{"name": MAIN_CHANNEL}, *channels]:
            channel = Channel(channel)
            if channel["name"]:
                # main as saved, rather than the one made up for it
                named[channel["name"]] = channel
        self.channels = list(named.values())
        # The same ones, some with another name: renamed
        renamed = dict(zip(old, named)) if len(old) == len(named) else {}
        self.cues = [
            {**cue, "channel": renamed.get(cue["channel"], cue["channel"])} for cue in self.cues
        ]
        if SettingsManager.Get(CHANNELS_KEY, []) != self.channels:
            SettingsManager.Set(CHANNELS_KEY, [dict(channel) for channel in self.channels])
        StateManager.Set("lower_third.channels", self.channels)
        for channel in [c for c in self.active if c not in named]:
            self.HideChannel(channel)
            StateManager.Unset(f"lower_third.active.{channel}")
            del self.active[channel]
        for channel in named:
            if channel not in self.active:
                self.SetActive(channel, None)
        self.cues = [
            cue if cue["channel"] in named else {**cue, "channel": MAIN_CHANNEL}
            for cue in self.cues
        ]
        # A button for each, and one for all of them, that narrow the list
        self.filter = renamed.get(self.filter, self.filter)
        if self.filter not in named:
            self.filter = None
        while self.chips.count():
            self.chips.takeAt(0).widget().deleteLater()
        self.chipBts = {}
        for name in [None, *named]:
            button = self.chipBts[name] = QPushButton()
            button.setCheckable(True)
            button.clicked.connect(
                lambda _=False, name=name: (setattr(self, "filter", name), self.Refresh())
            )
            self.chips.addWidget(button)
        self.Rebuild()
        self.Save()

    # =====================================================
    # THE LIST
    # =====================================================
    def Rows(self):
        return [self.list.itemWidget(self.list.item(i)) for i in range(self.list.count())]

    def Rebuild(self):
        self.building = True
        self.list.clear()
        if self.Picked() is None:
            self.picked = self.cues[0]["id"] if self.cues else None
        for cue in self.cues:
            row = CueRow(cue, self)
            item = QListWidgetItem(self.list)
            item.setData(Qt.ItemDataRole.UserRole, cue["id"])
            item.setSizeHint(row.sizeHint())
            self.list.setItemWidget(item, row)
            if cue["id"] == self.picked:
                self.list.setCurrentItem(item)
        self.building = False
        self.Refresh()

    def Refresh(self):
        """What the tab shows of the list and of what's on screen: the rows,
        the channels' buttons, the status and the panel"""
        tr = QApplication.translate
        live = {card["id"] for card in self.active.values() if card}
        for index, (row, cue) in enumerate(zip(self.Rows(), self.cues)):
            row.Fill(cue, cue["id"] in live)
            self.list.item(index).setHidden(self.filter not in (None, cue["channel"]))
        for name, button in self.chipBts.items():
            count = sum(name in (None, cue["channel"]) for cue in self.cues)
            # A dot on the ones that have one on screen
            dot = "● " if name and self.active.get(name) else ""
            button.setText(f"{dot}{name or tr('app', 'All')}  {count}")
            button.setChecked(name == self.filter)
        several = len(self.channels) > 1
        shown = [
            f"{p}: {Sample(c['title'] or c['subtitle'])}" if several else Sample(Name(c))
            for p, c in self.active.items()
            if c
        ]
        self.status.setText(
            tr("app", "On air: {0}").format("  ·  ".join(shown))
            if shown
            else tr("app", "Nothing on air")
        )
        self.status.setToolTip(self.status.text())
        self.hideBt.setEnabled(bool(shown))
        self.playBt.setChecked(self.playing)
        self.FillPanel()

    def Named(self):
        """The list, each with its name: the title and subtitle"""
        return [{**cue, "name": Name(cue)} for cue in self.cues]

    def Save(self):
        StateManager.Set("lower_third.presets", self.Named())
        if SettingsManager.Get(PRESETS_KEY, []) != self.cues:
            SettingsManager.Set(PRESETS_KEY, [dict(cue) for cue in self.cues])

    def Find(self, preset):
        """One of the list by its id, its number (from 1) or its name,
        whatever the case"""
        preset = str(preset).strip()
        byId = next((cue for cue in self.cues if cue["id"] == preset), None)
        if byId or not (preset.isdigit() and 0 < int(preset) <= len(self.cues)):
            return byId or next(
                (cue for cue in self.cues if Name(cue).lower() == preset.lower()), None
            )
        return self.cues[int(preset) - 1]

    def Add(self, values=None, channel=None):
        """Adds a lower third, and returns it. It starts with what its
        channel gives (its position, style...) where values don't say."""
        channel = ChannelName(channel or (values or {}).get("channel")) or MAIN_CHANNEL
        defaults = next((c for c in self.channels if c["name"] == channel), self.channels[0])
        defaults = {**defaults, "channel": defaults["name"]}
        cue = Card({**defaults, **(values or {}), "channel": defaults["channel"], "id": None})
        self.cues.append(cue)
        if values is None:
            # Made here: it's picked, to type its text
            self.picked, self.open = cue["id"], True
        self.Rebuild()
        self.Save()
        if values is None:
            self.texts["title"].setFocus()
        return cue

    def Edit(self, preset, changes):
        """Changes fields of one of the list. If it's on screen, that one
        follows, or leaves when its channel changed. False without it."""
        cue = self.Find(preset)
        if cue is None:
            return False
        new = Card({**cue, **{k: v for k, v in changes.items() if k in FIELDS}})
        if new["channel"] not in self.active:
            new["channel"] = cue["channel"]
        if new == cue:
            return True
        self.cues[self.cues.index(cue)] = new
        self.Save()
        for channel, card in self.active.items():
            if card and card["id"] == new["id"]:
                if channel == new["channel"]:
                    self.SetActive(channel, {**new, "key": card["key"]})
                else:
                    self.HideChannel(channel)
        self.Refresh()
        return True

    def Delete(self, preset):
        cue = self.Find(preset)
        if cue is None:
            return False
        self.cues.remove(cue)
        self.Rebuild()
        self.Save()
        return True

    def Reordered(self):
        """The rows were dragged: the list takes their order"""
        order = [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]
        if sorted(order) != sorted(cue["id"] for cue in self.cues):
            return
        self.cues.sort(key=lambda cue: order.index(cue["id"]))
        # A moved row loses its widget
        self.Rebuild()
        self.Save()

    # =====================================================
    # PICTURE LIBRARY
    # =====================================================
    def Images(self):
        """The library's pictures, as paths from HyperDrive's folder"""
        folder = IMAGES_DIR.removeprefix("./")
        names = os.listdir(IMAGES_DIR) if os.path.isdir(IMAGES_DIR) else []
        return [
            f"{folder}/{n}" for n in sorted(names, key=str.lower) if n.lower().endswith(IMAGE_TYPES)
        ]

    def ImportImage(self, path):
        """Adds a picture's file to the library, and returns its path there"""
        with open(path, "rb") as file:
            return self.SaveImage(os.path.basename(path), file.read())

    def SaveImage(self, name, data):
        """Adds a picture (its file's name and bytes) to the library, and
        returns its path from HyperDrive's folder. One already there under
        that name is kept, and this one numbered, unless it's the same."""
        os.makedirs(IMAGES_DIR, exist_ok=True)
        stem, extension = os.path.splitext(os.path.basename(name))
        for number in range(1, 1000):
            path = f"{IMAGES_DIR}/{stem}{f' {number}' if number > 1 else ''}{extension}"
            if not os.path.exists(path):
                with open(path, "wb") as file:
                    file.write(data)
                break
            with open(path, "rb") as file:
                if file.read() == data:
                    break
        StateManager.Set("lower_third.images", self.Images())
        return path.removeprefix("./")

    def DeleteImage(self, path):
        """Removes a picture from the library, and from the lower thirds
        that had it. False when it isn't one of the library's."""
        if path not in self.Images():
            return False
        os.remove(path)
        for cue in [cue for cue in self.cues if cue["image"] == path]:
            self.Edit(cue["id"], {"image": ""})
        StateManager.Set("lower_third.images", self.Images())
        return True

    # =====================================================
    # TOKENS
    # =====================================================
    def FocusChanged(self, old, new):
        if new in self.texts.values():
            self.lastText = new

    def InsertToken(self, token):
        self.lastText.insert(f"{{{token}}}")
        self.lastText.editingFinished.emit()

    # =====================================================
    # SHOWING AND HIDING
    # =====================================================
    def SetActive(self, channel, card):
        self.active[channel] = card
        StateManager.Set(f"lower_third.active.{channel}", card)
        self.Refresh()

    def Show(self, card):
        """Shows a lower third in its channel, instead of the one there.
        By hand: the playlist stops if that's where its own is. False when
        it has no text."""
        if not (card["title"] or card["subtitle"]) or card["channel"] not in self.active:
            return False
        if self.playing and card["channel"] == self.playChannel:
            self.SetPlaying(False)
        self._Show(card)
        return True

    def _Show(self, card):
        # A new key each time, which the layout animates it in for: changes
        # to the one on screen keep theirs
        self.shown += 1
        channel = card["channel"]
        self.Timer(channel).stop()
        if card["seconds"]:
            self.Timer(channel).start(card["seconds"] * 1000)
        self.SetActive(channel, {**card, "key": self.shown})

    def IsUp(self, card):
        active = self.active.get(card["channel"])
        return active is not None and active["id"] == card["id"]

    def Toggle(self, card):
        return self.HideChannel(card["channel"]) if self.IsUp(card) else self.Show(card)

    def HideChannel(self, channel):
        """Hides the lower third in a channel, and stops the playlist if
        it's its own"""
        if self.playing and channel == self.playChannel:
            self.SetPlaying(False)
        self.Timer(channel).stop()
        self.SetActive(channel, None)
        return True

    def Hide(self):
        """Hides them all, and stops the playlist"""
        self.SetPlaying(False)
        for channel in self.active:
            self.HideChannel(channel)

    def TimeUp(self, channel):
        if self.playing and channel == self.playChannel:
            self.Next()
        else:
            self.HideChannel(channel)

    # =====================================================
    # PLAYLIST
    # =====================================================
    def SetPlaying(self, playing):
        self.playing = playing
        if not playing:
            self.playChannel = None
        StateManager.Set("lower_third.playing", playing)
        self.Refresh()

    def Play(self):
        """Starts the playlist from its first lower third. False without any."""
        self.SetPlaying(bool(self.Looped()))
        self.playIndex = -1
        if self.playing:
            self.Next()
        return self.playing

    def StopPlaying(self):
        """Stops the playlist and hides its lower third"""
        channel = self.playChannel
        self.SetPlaying(False)
        if channel:
            self.HideChannel(channel)

    def Looped(self):
        """The playlist: the ones with Loop checked that have text"""
        return [cue for cue in self.cues if cue["loop"] and (cue["title"] or cue["subtitle"])]

    def Next(self):
        """Shows the playlist's next lower third in its channel, for its
        duration or PLAYLIST_SECONDS, and hides the last one if it was in
        another"""
        looped = self.Looped()
        if not looped:
            return self.StopPlaying()
        self.playIndex = (self.playIndex + 1) % len(looped)
        cue = looped[self.playIndex]
        seconds = cue["seconds"] or PLAYLIST_SECONDS
        if len(looped) == 1 and self.IsUp(cue):
            # The only one stays, rather than leave and come back
            return self.Timer(cue["channel"]).start(seconds * 1000)
        last, self.playChannel = self.playChannel, cue["channel"]
        if last and last != self.playChannel:
            self.Timer(last).stop()
            self.SetActive(last, None)
        self._Show({**cue, "seconds": seconds})

    # =====================================================
    # WEB ACTIONS
    # =====================================================
    def State(self):
        return {
            "active": self.active,
            "playing": self.playing,
            "presets": self.Named(),
            "channels": self.channels,
            "styles": STYLES,
            "images": self.Images(),
        }

    def Run(self, action, preset=None, values=None):
        """show, hide or toggle, for a web action. What: one of the list
        (preset: its id, its number from 1 or its name), else the lower
        third in values, when it has text. toggle hides it if it's on
        screen and shows it otherwise. hide without either hides
        values["channel"]'s, or all of them. playlist-on and playlist-off
        start and stop the playlist, and playlist does the one that applies.
        Returns an error and its HTTP status, or None."""
        values = {k: v for k, v in (values or {}).items() if v is not None}
        if action in ("playlist", "playlist-on", "playlist-off"):
            on = not self.playing if action == "playlist" else action == "playlist-on"
            if on == self.playing:
                return None
            if not on:
                return self.StopPlaying()
            return None if self.Play() else ("NOTHING_TO_SHOW", 400)
        if action not in ("show", "hide", "toggle"):
            return "UNKNOWN_ACTION", 400
        card = None
        if preset is not None:
            card = self.Find(preset)
            if card is None:
                return "UNKNOWN_PRESET", 404
        elif values.get("title") or values.get("subtitle"):
            # The same text is the same lower third, to toggle it
            card = Card(values)
            card["id"] = "text:" + Name(card)
        if card is None:
            if action == "show" or (action == "toggle" and not any(self.active.values())):
                return "NOTHING_TO_SHOW", 400
            if ChannelName(values.get("channel")) in self.active:
                self.HideChannel(ChannelName(values["channel"]))
            else:
                self.Hide()
        elif action == "hide" or (action == "toggle" and self.IsUp(card)):
            if self.IsUp(card):
                self.HideChannel(card["channel"])
        elif not self.Show(card):
            return "NOTHING_TO_SHOW", 400

    def contextMenuEvent(self, event):
        """A lower third's links, for a Stream Deck's Website action and the like"""
        item = self.list.itemAt(self.list.viewport().mapFromGlobal(event.globalPos()))
        menu = QMenu(self)

        def Copy(text, path, query=""):
            menu.addAction(text, lambda: QApplication.clipboard().setText(DisplayURL(path) + query))

        if item is not None:
            query = f"?preset={quote(item.data(Qt.ItemDataRole.UserRole))}"
            Copy(QApplication.translate("app", "Copy Toggle Link"), "/lower-third/toggle", query)
            Copy(QApplication.translate("app", "Copy Show Link"), "/lower-third/show", query)
            Copy(QApplication.translate("app", "Copy Hide Link"), "/lower-third/hide", query)
            menu.addSeparator()
        Copy(QApplication.translate("app", "Copy Hide All Link"), "/lower-third/hide")
        Copy(QApplication.translate("app", "Copy Play Loop Link"), "/lower-third/playlist")
        menu.exec(event.globalPos())


class ChannelsEditor(QWidget):
    """The settings' page of the lower third channels: their names, and the
    position, style, color and duration lower thirds added to each start
    with. Saved as they're edited, and there the next time HyperDrive runs."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        self.rows = QVBoxLayout()
        layout.addLayout(self.rows)
        addBt = QPushButton(QApplication.translate("app", "Add a Channel"))
        addBt.setIcon(ThemedIcon("assets/icons/plus.svg"))
        addBt.clicked.connect(self.Add)
        layout.addWidget(addBt, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()
        self.Fill()

    def Channels(self):
        return [dict(channel) for channel in LowerThirdWidget.instance.channels]

    def showEvent(self, event):
        self.Fill()
        super().showEvent(event)

    def Set(self, channels, refill=True):
        LowerThirdWidget.instance.SetChannels(channels)
        if refill or self.Channels() != channels:
            self.Fill()

    def Add(self):
        names = {channel["name"] for channel in self.Channels()}
        number = next(n for n in range(2, len(names) + 3) if f"channel {n}" not in names)
        self.Set([*self.Channels(), {"name": f"channel {number}"}])

    def Fill(self):
        while self.rows.count():
            self.rows.takeAt(0).widget().deleteLater()
        labels = Labels()
        for index, channel in enumerate(self.Channels()):

            def Edit(key, value, index=index):
                channels = self.Channels()
                channels[index][key] = value
                self.Set(channels, refill=False)

            widget = QWidget()
            row = QHBoxLayout(widget)
            row.setContentsMargins(0, 0, 0, 0)
            name = QLineEdit(channel["name"])
            # main is the one layouts and links use when they name none
            name.setEnabled(index > 0)
            name.editingFinished.connect(lambda name=name, Edit=Edit: Edit("name", name.text()))
            row.addWidget(name, 1)
            styles = {style["id"]: style["name"] for style in STYLES}
            for key, values in (("position", {p: labels[p] for p in POSITIONS}), ("style", styles)):
                combo = QComboBox()
                for value, name in values.items():
                    combo.addItem(name, value)
                combo.setCurrentIndex(combo.findData(channel[key]))
                combo.setToolTip(labels[key])
                combo.currentIndexChanged.connect(
                    lambda _, key=key, combo=combo, Edit=Edit: Edit(key, combo.currentData())
                )
                row.addWidget(combo)
            color = ColorButton(color=None)
            LevelButton(color)
            color.setColor(channel["color"] or None)
            color.colorChanged.connect(lambda value, Edit=Edit: Edit("color", value or ""))
            row.addWidget(color)
            seconds = QSpinBox()
            seconds.setRange(0, 600)
            seconds.setSuffix(" s")
            seconds.setSpecialValueText(QApplication.translate("app", "Until hidden"))
            seconds.setValue(channel["seconds"])
            seconds.setToolTip(labels["seconds"])
            seconds.valueChanged.connect(lambda value, Edit=Edit: Edit("seconds", value))
            row.addWidget(seconds)
            link = QToolButton()
            link.setIcon(ThemedIcon("assets/icons/link.svg"))
            link.setToolTip(
                QApplication.translate(
                    "app", "Copy the link of the page that shows only this channel, for OBS"
                )
            )
            LevelButton(link)
            link.clicked.connect(
                lambda _=False, name=channel["name"]: QApplication.clipboard().setText(
                    DisplayURL("/layout/lower_third/index.html") + f"?channel={quote(name)}"
                )
            )
            row.addWidget(link)
            delete = QToolButton()
            delete.setIcon(ThemedIcon("assets/icons/cancel.svg"))
            delete.setToolTip(QApplication.translate("app", "Delete"))
            LevelButton(delete)
            delete.setEnabled(index > 0)
            delete.clicked.connect(
                lambda _=False, index=index: self.Set(
                    [c for i, c in enumerate(self.Channels()) if i != index]
                )
            )
            row.addWidget(delete)
            self.rows.addWidget(widget)
