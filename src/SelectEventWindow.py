import requests
from loguru import logger
from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .GameAssetManager import GameAssetManager
from .Settings.Controls import Description, NavList, SearchField, SettingsPage, Sidebar
from .Theme import Blend, Theme
from .TournamentDataProvider.TournamentEventLookup import (
    ERROR_NO_EVENTS,
    ERROR_NOT_FOUND,
    STATE_ACTIVE,
    STATE_COMPLETED,
    STATE_UPCOMING,
    FetchTournamentEvents,
    IsSameEvent,
    TournamentLookupError,
)
from .Workers import Worker

SIDEBAR_WIDTH = 264
# Of the tournament's icon at the top of the sidebar, and how strong its
# colors are behind the tournament before they fade out
TOURNAMENT_ICON_SIZE = 76
BACKDROP_OPACITY = 0.6
# Of the game's logo behind an event, and how far it is from the card's right
LOGO_OPACITY = 0.3
LOGO_RIGHT = 110
LOCATION_ICON_SIZE = 22
DETAIL_ICON_SIZE = 14
STATES = (STATE_ACTIVE, STATE_UPCOMING, STATE_COMPLETED)
# Width of a selected event's border. The list draws it inside the item, so
# the card gets that much less room than its size hint on each side
SELECTED_BORDER = 2
LOCATION_ICONS = {
    "online": ["online"],
    "offline": ["offline"],
    "hybrid": ["offline", "online"],
}
# Glyph colors for each location badge, on dark and on light themes
LOCATION_GLYPHS = {
    "online": ("./assets/icons/online.svg", {"dark": "#60a5fa", "light": "#1d4ed8"}),
    "offline": ("./assets/icons/offline.svg", {"dark": "#4ade80", "light": "#15803d"}),
}


def LocationNames():
    return {
        "online": QApplication.translate("app", "Online"),
        "offline": QApplication.translate("app", "Offline"),
        "hybrid": QApplication.translate("app", "Hybrid (Online and Offline)"),
    }


def GameLogoPath(provider, gameId):
    # Same ids the providers switch the game with (see SetGameFromProvider),
    # so an event shows an icon when HyperDrive has that game installed
    if gameId is None:
        return None
    key = "smashgg_game_id" if provider == "startgg" else "igdb_game_id"
    for game in GameAssetManager.instance.games.values():
        if str(game.get(key, "")) == str(gameId):
            return game.get("logo_path")
    return None


def ThemeColors():
    theme = Theme.Colors()
    return {
        "text": theme["text"],
        "window": theme["window"],
        "card": theme["surface"],
        "tile": theme["raised"],
        "border": theme["border"],
        "muted": theme["muted"],
        "highlight": theme["accent"],
        "hover": Blend(theme["surface"], theme["accent"], 0.7),
        "selected": theme["accentSoft"],
    }


def TintedIcon(path, color, size):
    pixmap = QIcon(path).pixmap(size, size)
    painter = QPainter(pixmap)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    painter.fillRect(pixmap.rect(), color)
    painter.end()
    return pixmap


def LocationBadge(kind, colors, size):
    # The glyph on a circle in the theme's colors, so the badge stands out
    # from the card (and the selection highlight) in any theme
    path, glyphColors = LOCATION_GLYPHS[kind]
    glyph = QColor(glyphColors["dark" if Theme.IsDark() else "light"])
    scale = QApplication.primaryScreen().devicePixelRatio() if QApplication.primaryScreen() else 1.0
    pixmap = QPixmap(round(size * scale), round(size * scale))
    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(colors["border"], 1))
    painter.setBrush(colors["tile"])
    painter.drawEllipse(QRectF(0.5, 0.5, size - 1, size - 1))
    # A whole number of pixels on each side, so the glyph is in the middle
    offset = round(size * 0.15)
    inner = size - 2 * offset
    painter.drawPixmap(QRect(offset, offset, inner, inner), TintedIcon(path, glyph, inner))
    painter.end()
    return pixmap


def StatusStyle(state):
    # Label and dot color of each event state
    if state == STATE_ACTIVE:
        return QApplication.translate("app", "In Progress"), QColor("#4ade80")
    if state == STATE_COMPLETED:
        return QApplication.translate("app", "Completed"), QColor("#9298ab")
    return QApplication.translate("app", "Upcoming"), QColor("#60a5fa")


def DotIcon(color):
    pixmap = QPixmap(16, 16)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawEllipse(4, 4, 8, 8)
    painter.end()
    icon = QIcon(pixmap)
    # Headings are disabled items: keep their dot's color
    icon.addPixmap(pixmap, QIcon.Mode.Disabled)
    return icon


def TileStyle(colors):
    # The box a logo, or initials in its place, sits in
    return (
        f"background: {colors['tile'].name()}; border-radius: {Theme.Radius() + 2}px;"
        f"color: {colors['muted'].name()}; font-weight: bold;"
    )


def Initials(name):
    words = [w for w in (name or "").split() if w[:1].isalnum()]
    return "".join(w[0] for w in words[:2]).upper() or "?"


class EventCard(QWidget):
    def __init__(self, provider, event, parent=None):
        super().__init__(parent)
        colors = ThemeColors()
        muted = colors["muted"]

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 9, 12, 9)
        layout.setSpacing(8)

        # The game's logo is painted behind the event, see paintEvent
        logoPath = GameLogoPath(provider, event.get("gameId"))
        self.logo = QPixmap(logoPath) if logoPath else QPixmap()

        column = QVBoxLayout()
        column.setSpacing(4)
        layout.addLayout(column, 1)

        name = QLabel(event.get("name", ""))
        name.setStyleSheet(f"color: {colors['text'].name()};")
        font = name.font()
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 1.15)
        name.setFont(font)
        column.addWidget(name)

        # Online/offline as icons, so it reads at a glance
        location = event.get("location")
        tooltip = LocationNames().get(location)
        for kind in LOCATION_ICONS.get(location, []):
            label = QLabel()
            label.setPixmap(LocationBadge(kind, colors, LOCATION_ICON_SIZE))
            label.setToolTip(tooltip)
            layout.addWidget(label)

        details = QHBoxLayout()
        details.setSpacing(4)
        column.addLayout(details)

        def addDetail(iconPath, value):
            if details.count() > 0:
                details.addSpacing(10)
            if iconPath:
                icon = QLabel()
                icon.setPixmap(TintedIcon(iconPath, muted, DETAIL_ICON_SIZE))
                details.addWidget(icon)
            label = QLabel(value)
            label.setStyleSheet(f"color: {muted.name()};")
            details.addWidget(label)

        if event.get("game"):
            addDetail(None, event.get("game"))
        addDetail(
            "./assets/icons/people.svg",
            QApplication.translate("app", "{0} entrants").format(event.get("numEntrants", 0)),
        )
        if event.get("startAt"):
            date = QDateTime.fromSecsSinceEpoch(int(event.get("startAt")))
            addDetail(
                "./assets/icons/calendar.svg",
                QLocale().toString(date, QLocale.FormatType.ShortFormat),
            )
        details.addStretch()

        # Checked while the event is the selected one
        self.radio = QRadioButton()
        self.radio.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.radio.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addSpacing(4)
        layout.addWidget(self.radio)

    def paintEvent(self, event):
        # The game's logo, faded into the right half of the card
        if self.logo.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setOpacity(LOGO_OPACITY)
        logo = self.logo.scaledToHeight(
            self.height() - 8, Qt.TransformationMode.SmoothTransformation
        )
        painter.drawPixmap(
            self.width() - logo.width() - LOGO_RIGHT, (self.height() - logo.height()) // 2, logo
        )


class TournamentHeader(QWidget):
    """The tournament at the top of the sidebar: its icon, name and dates, on
    the icon's colors fading down into the bar."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.backdrop = QImage()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 20, 16, 22)
        layout.setSpacing(4)

        self.tile = QLabel()
        self.tile.setFixedSize(TOURNAMENT_ICON_SIZE, TOURNAMENT_ICON_SIZE)
        self.tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tile.setStyleSheet(TileStyle(ThemeColors()) + "font-size: 22px;")
        layout.addWidget(self.tile)
        layout.addSpacing(8)
        self.name = QLabel()
        self.name.setWordWrap(True)
        font = self.name.font()
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 1.5)
        self.name.setFont(font)
        layout.addWidget(self.name)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)

    def SetTournament(self, name, dates, events):
        self.name.setText(name)
        self.tile.setText(Initials(name))
        colors = ThemeColors()
        self.detail.setText(
            f'<b style="color: {colors["highlight"].name()}">{dates}</b>'
            f'<br><span style="color: {colors["muted"].name()}">{events}</span>'
        )

    def SetIcon(self, data):
        """data: the icon's file, as downloaded"""
        image = QImage.fromData(data)
        if image.isNull():
            return
        # A few pixels of it, stretched over the header: its colors, blurred
        self.backdrop = image.scaled(
            3,
            3,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        scale = self.devicePixelRatioF()
        size = round(TOURNAMENT_ICON_SIZE * scale)
        icon = QPixmap(size, size)
        icon.fill(Qt.GlobalColor.transparent)
        painter = QPainter(icon)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        radius = (Theme.Radius() + 6) * scale
        clip.addRoundedRect(QRectF(0, 0, size, size), radius, radius)
        painter.setClipPath(clip)
        painter.drawImage(
            QRect(0, 0, size, size),
            image.scaled(
                size,
                size,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            ),
            QRect(0, 0, size, size),
        )
        painter.end()
        icon.setDevicePixelRatio(scale)
        self.tile.setStyleSheet("")
        self.tile.setPixmap(icon)
        self.update()

    def paintEvent(self, event):
        if self.backdrop.isNull():
            return
        layer = QPixmap(self.size())
        layer.fill(Qt.GlobalColor.transparent)
        painter = QPainter(layer)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawImage(layer.rect(), self.backdrop)
        # Strongest at the top, gone at the bottom
        fade = QLinearGradient(0, 0, 0, self.height())
        fade.setColorAt(0, QColor(0, 0, 0, round(255 * BACKDROP_OPACITY)))
        fade.setColorAt(1, QColor(0, 0, 0, 0))
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
        painter.fillRect(layer.rect(), fade)
        painter.end()
        QPainter(self).drawPixmap(0, 0, layer)


class SelectEventWindow(QDialog):
    def __init__(self, parent, threadPool, onEventSelected):
        super().__init__(parent)
        self.threadPool = threadPool
        self.onEventSelected = onEventSelected
        self.provider = None
        self.selectedEventUrl = None

        self.setWindowTitle(QApplication.translate("app", "Select an Event"))
        self.setWindowModality(Qt.WindowModal)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        colors = ThemeColors()

        # The tournament, and what narrows its events down
        sidebar, bar = Sidebar(SIDEBAR_WIDTH)
        layout.addWidget(sidebar)
        # The tournament reaches the bar's edges; the rest keeps its margins
        margins = bar.contentsMargins()
        bar.setContentsMargins(0, 0, 1, margins.bottom())
        self.tournament = TournamentHeader()
        bar.addWidget(self.tournament)
        side = QVBoxLayout()
        side.setContentsMargins(margins.left(), 0, margins.right(), 0)
        side.setSpacing(bar.spacing())
        bar.addLayout(side, 1)
        font = self.font()
        font.setBold(True)

        self.searchBar = SearchField(QApplication.translate("app", "Filter..."))
        self.searchBar.textChanged.connect(self.FilterList)
        side.addWidget(self.searchBar)
        self.nav = NavList()
        self.nav.currentItemChanged.connect(self.FilterList)
        side.addWidget(self.nav, 1)

        content = QVBoxLayout()
        content.setSpacing(0)
        layout.addLayout(content, 1)
        page = SettingsPage(
            QApplication.translate("app", "Select an Event"),
            QApplication.translate("app", "Loading events..."),
        )
        content.addWidget(page, 1)
        # What's loading, or why it didn't
        self.header = page.description

        self.eventList = QListWidget()
        self.eventList.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.eventList.itemDoubleClicked.connect(lambda item: self.LoadSelectedEvent())
        self.eventList.currentItemChanged.connect(self.EventSelected)
        self.eventList.installEventFilter(self)
        # Each event is a rounded box on the window's background, under its
        # status
        self.eventList.setSpacing(3)
        self.eventList.setFrameShape(QFrame.Shape.NoFrame)
        self.eventList.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.eventList.setStyleSheet(f"""
            QListWidget {{ background: {colors["window"].name()}; border: none; outline: none; }}
            QListWidget::item {{
                background: {colors["card"].name()};
                border: 1px solid {colors["border"].name()};
                border-radius: {Theme.Radius() + 4}px;
            }}
            QListWidget::item:disabled {{
                background: transparent; border: none; color: {colors["text"].name()};
            }}
            QListWidget::item:hover:enabled {{
                border: 1px solid {colors["hover"].name()};
            }}
            QListWidget::item:selected {{
                background: {colors["selected"].name()};
                border: {SELECTED_BORDER}px solid {colors["highlight"].name()};
            }}
        """)
        page.AddWidget(self.eventList, 1)

        line = QFrame()
        line.setObjectName("settingsSeparator")
        line.setFixedHeight(1)
        content.addWidget(line)
        footer = QHBoxLayout()
        footer.setContentsMargins(24, 10, 24, 12)
        footer.setSpacing(8)
        content.addLayout(footer)
        selected = QVBoxLayout()
        selected.setSpacing(2)
        footer.addLayout(selected, 1)
        self.selectedName = QLabel()
        self.selectedName.setFont(font)
        selected.addWidget(self.selectedName)
        self.selectedNote = Description("")
        selected.addWidget(self.selectedNote)
        cancel = QPushButton(QApplication.translate("app", "Cancel"))
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        self.okButton = QPushButton(QApplication.translate("app", "Load Event"))
        self.okButton.setObjectName("primaryButton")
        self.okButton.setDefault(True)
        self.okButton.setDisabled(True)
        self.okButton.clicked.connect(self.LoadSelectedEvent)
        footer.addWidget(self.okButton)

        self.resize(980, 680)

    # =====================================================
    # EVENT LIST
    # =====================================================
    def Load(self, parsed):
        # An event link's event is selected once the list loads
        self.selectedEventUrl = parsed.get("eventUrl")
        worker = Worker(
            lambda progress_callback=None, cancel_event=None: FetchTournamentEvents(parsed)
        )
        worker.signals.result.connect(self.SetEvents)
        worker.signals.error.connect(self.ShowError)
        self.threadPool.start(worker)
        self.show()

    def SetEvents(self, result):
        self.provider = result.get("provider")
        events = result.get("events", [])
        dates = sorted(
            QDateTime.fromSecsSinceEpoch(int(e["startAt"])).date()
            for e in events
            if e.get("startAt")
        )
        self.tournament.SetTournament(
            result.get("tournamentName", ""),
            " - ".join(
                QLocale().toString(d, QLocale.FormatType.ShortFormat)
                for d in dict.fromkeys(dates[:1] + dates[-1:])
            ),
            QApplication.translate("app", "{0} events").format(len(events)),
        )
        if result.get("logo"):
            worker = Worker(
                lambda progress_callback=None, cancel_event=None: (
                    requests.get(result["logo"], timeout=10).content
                )
            )
            worker.signals.result.connect(self.tournament.SetIcon)
            # Without its icon, the tournament keeps its initials
            worker.signals.error.connect(
                lambda error: logger.warning(f"Tournament icon: {error[1]}")
            )
            self.threadPool.start(worker)
        self.header.setText(
            QApplication.translate(
                "app", "The event HyperDrive follows for its sets, entrants and bracket."
            )
        )

        self.eventList.clear()
        self.nav.blockSignals(True)
        self.nav.clear()
        self.nav.AddHeading(QApplication.translate("app", "Status"))
        everything = self.nav.AddItem(
            QApplication.translate("app", "All Events"),
            icon=DotIcon(ThemeColors()["text"]),
            count=len(events),
        )
        bold = self.font()
        bold.setBold(True)
        for state in (STATE_ACTIVE, STATE_UPCOMING, STATE_COMPLETED):
            # Any other state counts as upcoming, as in StatusStyle
            group = [
                e
                for e in events
                if (e.get("state") if e.get("state") in STATES else STATE_UPCOMING) == state
            ]
            if not group:
                continue
            text, color = StatusStyle(state)
            self.nav.AddItem(text, ("state", state), DotIcon(color), len(group))
            heading = QListWidgetItem(DotIcon(color), text)
            heading.setFlags(Qt.ItemFlag.NoItemFlags)
            heading.setFont(bold)
            self.eventList.addItem(heading)
            for event in group:
                event = {**event, "state": state}
                card = EventCard(self.provider, event)
                item = QListWidgetItem()
                item.setData(Qt.ItemDataRole.UserRole, event)
                # What the filter matches against
                item.setData(
                    Qt.ItemDataRole.UserRole + 1,
                    f"{event.get('name', '')} {event.get('game', '')}".lower(),
                )
                # Room for the border, so the card's margins (and the logo) stay even
                item.setSizeHint(card.sizeHint() + QSize(0, 2 * SELECTED_BORDER))
                self.eventList.addItem(item)
                self.eventList.setItemWidget(item, card)
        games = [e.get("game") for e in events if e.get("game")]
        if len(set(games)) > 1:
            self.nav.AddHeading(QApplication.translate("app", "Game"))
            for game in sorted(set(games), key=str.lower):
                self.nav.AddItem(game, ("game", game), count=games.count(game))
        self.nav.setCurrentItem(everything)
        self.nav.blockSignals(False)

        items = self.EventItems()
        if items:
            selected = next(
                (
                    item
                    for item in items
                    if IsSameEvent(
                        item.data(Qt.ItemDataRole.UserRole).get("url"), self.selectedEventUrl
                    )
                ),
                items[0],
            )
            self.eventList.setCurrentItem(selected)
            self.eventList.scrollToItem(selected)
        self.eventList.setFocus()

    def EventItems(self):
        """The events' items that aren't filtered out, without the headings"""
        items = [self.eventList.item(i) for i in range(self.eventList.count())]
        return [i for i in items if i.data(Qt.ItemDataRole.UserRole) and not i.isHidden()]

    def EventSelected(self, current, _previous=None):
        for i in range(self.eventList.count()):
            item = self.eventList.item(i)
            card = self.eventList.itemWidget(item)
            if card is not None:
                card.radio.setChecked(item is current)
        event = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.okButton.setEnabled(bool(event))
        self.selectedName.setText((event or {}).get("name", ""))
        self.selectedNote.setText(
            " · ".join(
                [
                    StatusStyle(event.get("state"))[0],
                    QApplication.translate("app", "{0} entrants").format(
                        event.get("numEntrants", 0)
                    ),
                ]
            )
            if event
            else ""
        )

    def ShowError(self, error):
        value = error[1]
        code = value.code if isinstance(value, TournamentLookupError) else None
        message = {
            ERROR_NOT_FOUND: QApplication.translate(
                "app", "The tournament could not be found. Check the link or slug and try again."
            ),
            ERROR_NO_EVENTS: QApplication.translate("app", "This tournament has no events."),
        }.get(code, QApplication.translate("app", "The tournament's events could not be loaded."))
        self.header.setText(message)
        logger.error(f"Could not load tournament events: {value}")

    def FilterList(self, *_):
        text = self.searchBar.text().lower()
        nav = self.nav.currentItem()
        key = nav.data(Qt.ItemDataRole.UserRole) if nav else None
        heading = None
        for i in range(self.eventList.count()):
            item = self.eventList.item(i)
            event = item.data(Qt.ItemDataRole.UserRole)
            if event is None:
                # A status shows once one of its events does
                heading = item
                item.setHidden(True)
                continue
            hidden = text not in item.data(Qt.ItemDataRole.UserRole + 1) or (
                key is not None and event.get(key[0]) != key[1]
            )
            item.setHidden(hidden)
            if not hidden:
                heading.setHidden(False)
        # Keep an event selected, so the button and Enter load what's on screen
        visible = self.EventItems()
        if self.eventList.currentItem() not in visible:
            self.eventList.setCurrentItem(visible[0] if visible else None)

    # =====================================================
    # PICKING AN EVENT
    # =====================================================
    def LoadSelectedEvent(self):
        item = self.eventList.currentItem()
        if item not in self.EventItems():
            return
        event = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
        self.onEventSelected(event.get("url"))

    def eventFilter(self, obj, event):
        if obj is self.eventList and event.type() == QEvent.KeyPress:
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.LoadSelectedEvent()
                return True
        return super().eventFilter(obj, event)
