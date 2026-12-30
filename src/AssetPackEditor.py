# The asset pack editor: copies a game's asset pack as a pack of its own and
# sets its eyesights (where each character's eyes are, which the layouts
# center on) by clicking on the images. Changes are kept until they're saved
# to the pack's config.json (leaving the pack or the window asks), a copy
# can be brought up to date with the pack it was copied from, and the games
# are loaded again when the window closes.
import copy
import os

from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .GameAssetManager import GameAssetManager
from .Helpers import AssetPackHelper
from .Settings.Controls import SearchField
from .Theme import Theme, ThemedIcon

IMAGE_ROLE = Qt.ItemDataRole.UserRole


def _tr(text):
    return QApplication.translate("app", text)


class EyesightView(QWidget):
    """A character's image, fit to the widget, with its eyesight marked:
    clicking or dragging on it moves the eyesight there."""

    # The eyesight while it's moved, in the image's pixels, and once it's let go
    moved = Signal(int, int)
    picked = Signal(int, int)

    def __init__(self):
        super().__init__()
        self.pixmap = QPixmap()
        self.point = None
        self.own = True
        self.setMinimumSize(320, 320)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def SetImage(self, path):
        self.pixmap = QPixmap(path)
        self.update()

    def SetPoint(self, point, own=True):
        self.point, self.own = point, own
        self.update()

    def Target(self):
        """Where the image is drawn"""
        size = self.pixmap.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        return QRectF(
            (self.width() - size.width()) / 2,
            (self.height() - size.height()) / 2,
            max(1, size.width()),
            max(1, size.height()),
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        colors = Theme.Colors()
        painter.fillRect(self.rect(), colors["window"])
        if self.pixmap.isNull():
            return
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        target = self.Target()
        painter.drawPixmap(target, self.pixmap, QRectF(self.pixmap.rect()))
        if self.point is None:
            return
        x = target.x() + self.point["x"] * target.width() / self.pixmap.width()
        y = target.y() + self.point["y"] * target.height() / self.pixmap.height()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Dashed while it's the character's first eyesight, not the skin's own
        style = Qt.PenStyle.SolidLine if self.own else Qt.PenStyle.DashLine
        for color, width in ((QColor("black"), 4), (colors["accent"], 2)):
            painter.setPen(QPen(color, width, style))
            painter.drawLine(QPointF(target.left(), y), QPointF(target.right(), y))
            painter.drawLine(QPointF(x, target.top()), QPointF(x, target.bottom()))
            painter.drawEllipse(QPointF(x, y), 8, 8)

    def _Pick(self, event, signal):
        if (
            self.pixmap.isNull()
            or not (event.buttons() | event.button()) & Qt.MouseButton.LeftButton
        ):
            return
        target = self.Target()
        pos = event.position()
        x = round((pos.x() - target.x()) * self.pixmap.width() / target.width())
        y = round((pos.y() - target.y()) * self.pixmap.height() / target.height())
        signal.emit(max(0, min(x, self.pixmap.width())), max(0, min(y, self.pixmap.height())))

    def mousePressEvent(self, event):
        self._Pick(event, self.moved)

    def mouseMoveEvent(self, event):
        self._Pick(event, self.moved)

    def mouseReleaseEvent(self, event):
        self._Pick(event, self.picked)


class AssetPackEditor(QDialog):
    def __init__(self, parent=None, reload=None):
        """reload: loads the current game's assets again, once the games are"""
        super().__init__(parent)
        self.title = _tr("Asset Pack Editor")
        # [*] shows while there are unsaved changes
        self.setWindowTitle(self.title + "[*]")
        self.resize(900, 640)
        self.reload = reload
        self.changed = False
        # The pack's config as edited, and as it was read
        self.config = {}
        self.saved = {}
        # The game's and pack's indexes of the pack that's loaded
        self.loaded = (-1, -1)
        self.names = {}

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        layout.addLayout(top)
        self.game = QComboBox()
        self.game.currentIndexChanged.connect(lambda: self.Picked(self.LoadPacks))
        top.addWidget(self.game, 1)
        self.pack = QComboBox()
        self.pack.currentIndexChanged.connect(lambda: self.Picked(self.LoadPack))
        top.addWidget(self.pack, 1)
        self.btCopy = QPushButton(_tr("Copy Pack..."))
        self.btCopy.setIcon(ThemedIcon("assets/icons/copy.svg"))
        self.btCopy.setToolTip(
            _tr(
                "Copies the pack as a pack of its own, to edit without asset updates undoing it. Layouts use it with its folder as their asset_key."
            )
        )
        self.btCopy.clicked.connect(lambda: self.CopyPack())
        top.addWidget(self.btCopy)
        self.btUpdate = QPushButton(_tr("Update from Original"))
        self.btUpdate.setIcon(ThemedIcon("assets/icons/refresh.svg"))
        self.btUpdate.setToolTip(
            _tr(
                "Brings a copy up to date with the pack it was copied from, keeping the eyesights and files changed in the copy. Downloading the original's updates does it too."
            )
        )
        self.btUpdate.clicked.connect(self.UpdatePack)
        top.addWidget(self.btUpdate)
        self.btFolder = QPushButton(_tr("Open Folder"))
        self.btFolder.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.abspath(self.PackDir())))
        )
        top.addWidget(self.btFolder)

        body = QHBoxLayout()
        layout.addLayout(body, 1)
        side = QVBoxLayout()
        body.addLayout(side)
        self.filter = SearchField(_tr("Filter characters"))
        self.filter.textChanged.connect(self.ApplyFilter)
        side.addWidget(self.filter)
        self.images = QListWidget()
        self.images.setFixedWidth(260)
        self.images.currentItemChanged.connect(lambda: self.ShowImage())
        side.addWidget(self.images, 1)

        right = QVBoxLayout()
        body.addLayout(right, 1)
        self.view = EyesightView()
        self.view.moved.connect(lambda x, y: self.view.SetPoint({"x": x, "y": y}))
        self.view.picked.connect(lambda x, y: self.SetEyesight((x, y)))
        right.addWidget(self.view, 1)
        bottom = QHBoxLayout()
        right.addLayout(bottom)
        self.status = QLabel()
        self.status.setWordWrap(True)
        bottom.addWidget(self.status, 1)
        self.btClear = QPushButton(_tr("Remove Eyesight"))
        self.btClear.setToolTip(_tr("The skin goes back to the character's first eyesight"))
        self.btClear.clicked.connect(lambda: self.SetEyesight(None))
        bottom.addWidget(self.btClear)
        self.btSave = QPushButton(_tr("Save"))
        self.btSave.setIcon(ThemedIcon("assets/icons/save.svg"))
        self.btSave.setShortcut(QKeySequence.StandardKey.Save)
        self.btSave.clicked.connect(self.Save)
        bottom.addWidget(self.btSave)

        for button in (self.btCopy, self.btUpdate, self.btFolder, self.btClear, self.btSave):
            button.setAutoDefault(False)

    # =====================================================
    # WINDOW
    # =====================================================
    def Open(self):
        # Not over a pack that's being edited
        if not self.isVisible():
            self.game.blockSignals(True)
            self.game.clear()
            for game, name in AssetPackHelper.Games().items():
                self.game.addItem(name, game)
            current = (GameAssetManager.instance.selectedGame or {}).get("codename")
            self.game.setCurrentIndex(max(0, self.game.findData(current)))
            self.game.blockSignals(False)
            self.LoadPacks()
        self.show()
        self.raise_()
        self.activateWindow()

    def reject(self):
        # Closing the window, or Esc
        if self.Confirm():
            super().reject()

    def hideEvent(self, event):
        # The scoreboards and layouts get what changed
        if self.changed:
            self.changed = False
            manager = GameAssetManager.instance
            if self.reload:
                manager.signals.onLoadAssets.connect(
                    self.reload, Qt.ConnectionType.SingleShotConnection
                )
            manager.LoadGames()
        super().hideEvent(event)

    def PackDir(self):
        return os.path.join(
            AssetPackHelper.GAMES_DIR, self.game.currentData() or "", self.pack.currentData() or ""
        )

    # =====================================================
    # SAVING
    # =====================================================
    def Save(self):
        """Saves the changes to the pack's config. Returns whether it did."""
        game, pack = (combo.itemData(i) for combo, i in zip((self.game, self.pack), self.loaded))
        try:
            # Over the file as it is now: it may have been updated since
            config = AssetPackHelper.Merge(
                self.saved, self.config, AssetPackHelper.ReadConfig(game, pack)
            )
            AssetPackHelper.WriteConfig(game, pack, config)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, self.title, str(e))
            return False
        self.config, self.saved = config, copy.deepcopy(config)
        self.changed = True
        self.Refresh()
        return True

    def Confirm(self):
        """Asks what to do with unsaved changes. False to stay with them."""
        if self.config == self.saved:
            return True
        buttons = QMessageBox.StandardButton
        answer = QMessageBox.question(
            self,
            self.title,
            _tr("Save the changes to this pack?"),
            buttons.Save | buttons.Discard | buttons.Cancel,
        )
        if answer == buttons.Save:
            return self.Save()
        if answer == buttons.Discard:
            self.config = copy.deepcopy(self.saved)
            self.Refresh()
        return answer == buttons.Discard

    def Picked(self, load):
        """Loads what was picked, or picks the loaded pack again if its
        unsaved changes are kept."""
        if self.Confirm():
            return load()
        for combo, index in zip((self.game, self.pack), self.loaded):
            combo.blockSignals(True)
            combo.setCurrentIndex(index)
            combo.blockSignals(False)

    # =====================================================
    # PACKS
    # =====================================================
    def LoadPacks(self, select=None):
        game = self.game.currentData()
        self.pack.blockSignals(True)
        self.pack.clear()
        if game:
            self.names = AssetPackHelper.Characters(game)
            for pack, name in AssetPackHelper.Packs(game).items():
                self.pack.addItem(f"{name} ({pack})", pack)
        if select:
            self.pack.setCurrentIndex(self.pack.findData(select))
        self.pack.blockSignals(False)
        self.LoadPack()

    def LoadPack(self):
        game, pack = self.game.currentData(), self.pack.currentData()
        self.images.clear()
        self.config = AssetPackHelper.ReadConfig(game, pack) if pack else {}
        self.saved = copy.deepcopy(self.config)
        self.loaded = (self.game.currentIndex(), self.pack.currentIndex())
        for enabled in (self.btCopy, self.btFolder):
            enabled.setEnabled(bool(pack))
        self.btUpdate.setEnabled(bool(pack and AssetPackHelper.Source(game, pack)))
        for codename, skin, file in AssetPackHelper.PackImages(game, pack) if pack else []:
            item = QListWidgetItem()
            item.setData(IMAGE_ROLE, (codename, skin, file))
            self.images.addItem(item)
            self.UpdateItem(item)
        self.ApplyFilter()
        self.images.setCurrentRow(0)
        self.ShowImage()

    def CopyPack(self, name=None):
        title = _tr("Copy Pack")
        game, pack = self.game.currentData(), self.pack.currentData()
        if name is None:
            name, ok = QInputDialog.getText(
                self,
                title,
                _tr("Name of the copy:"),
                text=_tr("{0} (Custom)").format(self.config.get("name") or pack),
            )
            if not ok:
                return
        try:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                folder = AssetPackHelper.CopyPack(game, pack, name)
            finally:
                QApplication.restoreOverrideCursor()
        except ValueError:
            QMessageBox.warning(self, title, _tr("The name needs letters or numbers."))
        except FileExistsError as e:
            QMessageBox.warning(
                self, title, _tr('There\'s already a pack in the folder "{0}".').format(e)
            )
        except OSError as e:
            QMessageBox.warning(self, title, str(e))
        else:
            self.changed = True
            # Unsaved changes go to the copy, still unsaved
            saved, config = self.saved, self.config
            self.LoadPacks(folder)
            self.config = AssetPackHelper.Merge(saved, config, self.saved)
            self.Refresh()

    def UpdatePack(self):
        if not self.Confirm():
            return
        game, pack = self.game.currentData(), self.pack.currentData()
        try:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                copied = AssetPackHelper.UpdatePack(game, pack)
            finally:
                QApplication.restoreOverrideCursor()
        except (OSError, ValueError, KeyError) as e:
            return QMessageBox.warning(self, self.title, str(e))
        self.changed = True
        self.LoadPack()
        QMessageBox.information(
            self,
            self.title,
            _tr('Updated from "{0}": {1} new or changed files.').format(
                AssetPackHelper.Source(game, pack), copied
            ),
        )

    # =====================================================
    # EYESIGHTS
    # =====================================================
    def UpdateItem(self, item):
        codename, skin, _file = item.data(IMAGE_ROLE)
        own = AssetPackHelper.Eyesight(self.config, codename, skin)[1]
        # ● marks the skins with an eyesight of their own
        item.setText(f"{self.names.get(codename, codename)} · {skin}" + ("  ●" if own else ""))

    def ApplyFilter(self):
        text = self.filter.text().strip().lower()
        for i in range(self.images.count()):
            item = self.images.item(i)
            item.setHidden(text not in item.text().lower())

    def Refresh(self):
        # A character's first eyesight is also its other skins'
        for i in range(self.images.count()):
            self.UpdateItem(self.images.item(i))
        self.ShowImage()

    def ShowImage(self):
        item = self.images.currentItem()
        self.btSave.setEnabled(self.config != self.saved)
        self.setWindowModified(self.config != self.saved)
        self.btClear.setEnabled(False)
        if item is None:
            self.view.SetImage("")
            self.status.setText(_tr("This pack has no character images."))
            return
        codename, skin, file = item.data(IMAGE_ROLE)
        point, own = AssetPackHelper.Eyesight(self.config, codename, skin)
        self.view.SetImage(os.path.join(self.PackDir(), file))
        self.view.SetPoint(point, own)
        self.btClear.setEnabled(own)
        if point is None:
            text = _tr("No eyesight: layouts center on the middle. Click on the eyes to set it.")
        elif own:
            text = _tr("Eyesight: {0}, {1}. Click or drag to move it.")
        else:
            text = _tr(
                "Eyesight: {0}, {1}, the character's first. Click to give this skin its own."
            )
        self.status.setText(f"{file}\n" + text.format(*[point[k] for k in "xy"] if point else []))

    def SetEyesight(self, point):
        item = self.images.currentItem()
        if item is None:
            return
        codename, skin, _file = item.data(IMAGE_ROLE)
        AssetPackHelper.SetEyesight(self.config, codename, skin, point)
        self.Refresh()
