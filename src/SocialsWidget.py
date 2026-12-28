import os

from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .FlowLayout import FlowLayout
from .Helpers import SocialsHelper
from .Theme import SetLabelIcon, ThemedIcon

# A copy of the icons is in layout/icons for the layouts; the app doesn't
# load files from the layout folder
ICONS_DIR = "./assets/icons/socials"
# Of the field a chip turns into while its handle is typed: at least this
# wide, and this much wider than the handle (its icon, remove button and room to type)
EDITOR_WIDTH = 130
EDITOR_EXTRA = 80


def PlatformIcon(platform):
    """The platform's icon in the theme's colors, or None."""
    path = f"{ICONS_DIR}/{platform}.svg"
    return ThemedIcon(path) if os.path.isfile(path) else None


def SetPlatformIcon(label: QLabel, platform):
    """Shows the platform's icon in label instead of its text, with the
    platform's name as tooltip. Returns False when it has no icon."""
    icon = PlatformIcon(platform)
    if icon is None:
        return False
    SetLabelIcon(label, f"{ICONS_DIR}/{platform}.svg", SocialsHelper.Label(platform))
    return True


class SocialsChips(QWidget):
    """A player's socials as a row of chips, one per account: click one to
    retype its handle, + adds another platform. Twitter's handle stays in
    twitterEdit, the hidden field the player widgets export; this keeps the
    others.

    changed is emitted when any of them, Twitter included, changes."""

    changed = Signal()

    def __init__(self, twitterEdit: QLineEdit, parent=None):
        super().__init__(parent)
        self.setObjectName("socials")
        self.twitterEdit = twitterEdit
        self.others = {}
        # The platform whose handle is being typed, and its field
        self.editing = None
        self.editor = None

        self.flow = FlowLayout(self, spacing=4)
        self.flow.setContentsMargins(0, 0, 0, 0)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

        # Kept through every rebuild: it's the one with the menu open
        self.addButton = QToolButton()
        self.addButton.setText("+")
        self.addButton.setToolTip(QApplication.translate("app", "Add a Social"))
        self.addButton.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.addButton.setStyleSheet("QToolButton::menu-indicator { image: none; }")
        self.addButton.setMenu(QMenu(self.addButton))
        self.addButton.menu().aboutToShow.connect(self.FillMenu)

        twitterEdit.hide()
        twitterEdit.editingFinished.connect(self.Changed)
        twitterEdit.textChanged.connect(lambda _: self.Rebuild())
        self.Rebuild()

    @staticmethod
    def Attach(twitterEdit: QLineEdit):
        """Creates the chips in twitterEdit's place in its parent's layout."""
        chips = SocialsChips(twitterEdit, twitterEdit.parentWidget())
        layout = SocialsChips._FindLayout(twitterEdit.parentWidget().layout(), twitterEdit)
        if layout is not None:
            layout.replaceWidget(twitterEdit, chips)
        return chips

    @staticmethod
    def _FindLayout(layout, widget):
        """The layout, layout or one inside it, that holds widget."""
        if layout is None:
            return None
        if layout.indexOf(widget) >= 0:
            return layout
        for i in range(layout.count()):
            found = SocialsChips._FindLayout(layout.itemAt(i).layout(), widget)
            if found is not None:
                return found
        return None

    # =====================================================
    # SOCIALS
    # =====================================================
    def Socials(self):
        """Every social, Twitter first."""
        socials = {"twitter": self.twitterEdit.text()}
        socials.update(self.others)
        return SocialsHelper.Clean(socials)

    def Others(self):
        return dict(self.others)

    def SetOthers(self, others):
        """Replaces the socials other than Twitter."""
        others = SocialsHelper.Clean(others)
        others.pop("twitter", None)
        if others != self.others:
            self.others = others
            self.Changed()

    def MergeOthers(self, socials):
        """Adds socials' platforms other than Twitter, keeping the ones only
        this player has."""
        self.SetOthers(SocialsHelper.Merge(self.others, socials))

    def Clear(self):
        self.SetOthers({})

    def Changed(self):
        self.Rebuild()
        self.changed.emit()

    # =====================================================
    # CHIPS
    # =====================================================
    def Rebuild(self):
        while self.flow.count():
            widget = self.flow.takeAt(0).widget()
            if widget is not self.addButton:
                widget.deleteLater()
        self.editor = None
        socials = self.Socials()
        # The one being added comes last, an existing one keeps its place
        for platform in dict.fromkeys(list(socials) + [self.editing or "twitter"]):
            if platform == self.editing:
                self.flow.addWidget(self.Editor(platform, socials.get(platform, "")))
            elif platform in socials:
                self.flow.addWidget(self.Chip(platform, socials[platform]))
        self.flow.addWidget(self.addButton)
        self.updateGeometry()
        if self.editor is not None:
            self.editor.show()
            self.editor.setFocus()

    def Chip(self, platform, handle):
        name = SocialsHelper.Label(platform)
        icon = PlatformIcon(platform)
        chip = QToolButton()
        chip.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        if icon is not None:
            chip.setIcon(icon)
        # The space keeps the handle off its icon
        chip.setText(f" {handle}" if icon is not None else f"{name}: {handle}")
        chip.setToolTip(name)
        chip.clicked.connect(lambda _=False: self.Edit(platform))
        return chip

    def Editor(self, platform, handle):
        name = SocialsHelper.Label(platform)
        self.editor = QLineEdit(handle)
        self.editor.setObjectName(f"social_{platform}")
        self.editor.setPlaceholderText(name)
        self.editor.setToolTip(name)
        # About as wide as its chip, so the other chips mostly stay where they are
        typed = self.editor.fontMetrics().horizontalAdvance(handle)
        self.editor.setFixedWidth(max(EDITOR_WIDTH, typed + EDITOR_EXTRA))
        icon = PlatformIcon(platform)
        if icon is not None:
            self.editor.addAction(icon, QLineEdit.ActionPosition.LeadingPosition)
        remove = self.editor.addAction(
            ThemedIcon("assets/icons/cancel.svg"), QLineEdit.ActionPosition.TrailingPosition
        )
        remove.setToolTip(QApplication.translate("app", "Remove"))
        remove.triggered.connect(lambda: self.Set(platform, ""))
        self.editor.editingFinished.connect(self.Commit)
        return self.editor

    def FillMenu(self):
        self.Commit()
        menu = self.addButton.menu()
        menu.clear()
        for platform in SocialsHelper.PLATFORM_KEYS:
            if platform not in self.Socials():
                action = menu.addAction(SocialsHelper.Label(platform))
                action.setIcon(PlatformIcon(platform) or QIcon())
                action.triggered.connect(lambda _=False, p=platform: self.Edit(p))

    # =====================================================
    # EDITING
    # =====================================================
    def Edit(self, platform):
        """Turns the platform's chip into a field, or adds one for it."""
        self.Commit()
        self.editing = platform
        self.Rebuild()

    def Commit(self):
        """Takes over what's typed in the field, if one is open."""
        if self.editor is not None:
            self.Set(self.editing, self.editor.text())

    def Set(self, platform, handle):
        # Enter and then losing the focus both finish the field
        if platform is None or platform != self.editing:
            return
        self.editing = None
        if platform == "twitter":
            if SocialsHelper.CleanHandle(handle) != self.twitterEdit.text():
                self.twitterEdit.setText(SocialsHelper.CleanHandle(handle))
            # Exports twitter, and Changed() through the connection above
            self.twitterEdit.editingFinished.emit()
        else:
            self.others = SocialsHelper.Clean({**self.others, platform: handle})
            self.Changed()
