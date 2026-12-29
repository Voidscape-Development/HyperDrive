from html import escape

from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *


def TagHtml(sponsor, tag):
    """A sponsor and tag as rich text, the sponsor in the accent color like
    PlayerTagDelegate draws it."""
    if not sponsor:
        return escape(tag)
    color = QApplication.palette().color(QPalette.ColorRole.Link).name()
    return f'<span style="color: {color}">{escape(sponsor)}</span> {escape(tag)}'


class PlayerTagDelegate(QStyledItemDelegate):
    """A player's tag with its sponsor in bold, in the accent color. The
    item's data under role is the player (only its prefix is read)."""

    def __init__(self, parent=None, role=Qt.ItemDataRole.UserRole):
        super().__init__(parent)
        self.role = role

    def paint(self, painter, option, index):
        option = QStyleOptionViewItem(option)
        self.initStyleOption(option, index)
        player = index.data(self.role)
        sponsor = (player.get("prefix") or "") + " " if isinstance(player, dict) else " "
        if sponsor == " " or not option.text.startswith(sponsor):
            return super().paint(painter, option, index)
        style = option.widget.style() if option.widget else QApplication.style()
        rect = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, option, option.widget)
        margin = style.pixelMetric(QStyle.PixelMetric.PM_FocusFrameHMargin, option, option.widget)
        rect.adjust(margin + 1, 0, -margin - 1, 0)
        tag = option.text[len(sponsor) :]
        option.text = ""
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, option, painter, option.widget)

        painter.save()
        bold = QFont(option.font)
        bold.setBold(True)
        flags = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        for font, color, text in [
            (bold, QPalette.ColorRole.Link, sponsor),
            (option.font, QPalette.ColorRole.Text, tag),
        ]:
            metrics = QFontMetrics(font)
            painter.setFont(font)
            painter.setPen(option.palette.color(color))
            text = metrics.elidedText(text, Qt.TextElideMode.ElideRight, max(0, rect.width()))
            painter.drawText(rect, flags, text)
            rect.setLeft(rect.left() + metrics.horizontalAdvance(text))
        painter.restore()


class CompleterProxyModel(QSortFilterProxyModel):
    def __init__(self, completer, parent=None):
        super().__init__(parent)
        self._completer = completer

    _SEARCH_KEYS = {"gamerTag", "prefix", "name", "twitter"}

    def filterAcceptsRow(self, sourceRow, sourceParent):
        index0 = self.sourceModel().index(sourceRow, 0, sourceParent)
        prefix = self._completer.local_completion_prefix.lower()
        data = self.sourceModel().data(index0, Qt.ItemDataRole.UserRole)

        if data:
            return any(
                isinstance(v, str) and prefix in v.lower() for v in map(data.get, self._SEARCH_KEYS)
            )

        display = self.sourceModel().data(index0)
        return isinstance(display, str) and prefix in display.lower()


class _PopupScreenClamp(QObject):
    """Moves the popup back inside the screen when it's shown, as QCompleter
    places it for the width of the field, not the popup's own"""

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Show:
            screen = obj.screen().availableGeometry()
            geometry = obj.geometry()
            if geometry.right() > screen.right():
                obj.move(max(screen.left(), screen.right() - geometry.width() + 1), geometry.y())
        return False


class CustomPlayerCompleter(QCompleter):
    # Rows measured to size the popup; enough for what it can scroll through
    _MEASURED_ROWS = 200

    def __init__(self, parent=None):
        super().__init__(parent)
        self.local_completion_prefix = ""
        self.source_model = None
        self._proxy_model = CompleterProxyModel(self)
        self._screen_clamp = _PopupScreenClamp(self)
        self.popup().installEventFilter(self._screen_clamp)
        self.popup().setItemDelegate(PlayerTagDelegate(self.popup()))

    def setModel(self, model):
        self.source_model = model
        self._proxy_model.setSourceModel(model)
        super().setModel(self._proxy_model)

    def splitPath(self, path):
        self.local_completion_prefix = path
        self._proxy_model.invalidateFilter()
        self._FitPopupToNames()
        return [""]

    def _FitPopupToNames(self):
        # QCompleter makes the popup as wide as the field, cutting long names
        # off in narrow fields. A minimum width lets it grow to fit them.
        popup = self.popup()
        metrics = popup.fontMetrics()
        text_width = 0
        for row in range(min(self._proxy_model.rowCount(), self._MEASURED_ROWS)):
            text = self._proxy_model.index(row, 0).data()
            if isinstance(text, str):
                text_width = max(text_width, metrics.horizontalAdvance(text))

        icon_width = popup.iconSize().width()
        if icon_width <= 0:
            icon_width = popup.style().pixelMetric(QStyle.PixelMetric.PM_SmallIconSize)

        # Icon, the spacing around it and the text, the scrollbar and the frame
        width = (
            text_width
            + icon_width
            + 24
            + popup.verticalScrollBar().sizeHint().width()
            + 2 * popup.frameWidth()
        )

        widget = self.widget()
        if widget is not None and widget.screen() is not None:
            width = min(width, widget.screen().availableGeometry().width())

        popup.setMinimumWidth(width)
