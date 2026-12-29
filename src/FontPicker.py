# The font picker: the window Settings › Appearance and Layout themes open
# to choose a font (and its weight and italic), and the button that shows
# the font chosen and opens it. See Fonts.py for the fonts themselves.
from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

from .FlowLayout import FlowLayout
from .Fonts import (
    SOURCE_BUNDLED,
    SOURCE_IMPORTED,
    SOURCE_SYSTEM,
    Family,
    Fonts,
    FormatFont,
    ParseFont,
)
from .SelectSetWindow import DrawPill, ScaledFont, ThemeColors
from .Theme import Theme, ThemedIcon

ROLE_FAMILY = Qt.ItemDataRole.UserRole
ROLE_HEADER = Qt.ItemDataRole.UserRole + 1

# A font a theme asks for that isn't on this computer
SOURCE_MISSING = "missing"
# The row of the layouts' or the system's own font
SOURCE_DEFAULT = "default"

ROW_PADDING = 12
SAMPLE_TEXT = "Grand Finals · Player One 3 – 2 Player Two"


def _tr(text):
    return QApplication.translate("app", text)


def WeightNames():
    return {
        100: _tr("Thin"),
        200: _tr("ExtraLight"),
        300: _tr("Light"),
        400: _tr("Regular"),
        500: _tr("Medium"),
        600: _tr("SemiBold"),
        700: _tr("Bold"),
        800: _tr("ExtraBold"),
        900: _tr("Black"),
    }


def SourceNames():
    return {
        SOURCE_BUNDLED: _tr("Included"),
        SOURCE_IMPORTED: _tr("Added"),
        SOURCE_SYSTEM: _tr("System"),
        SOURCE_MISSING: _tr("Not Available"),
    }


def FontLabel(value, default):
    """A theme's font as text: "Saira Condensed · SemiBold Italic\""""
    name, weight, italic = ParseFont(value)
    if not name:
        return default
    family = Fonts.Family(name)
    style = " ".join(s for s in [WeightNames().get(weight), _tr("Italic") if italic else ""] if s)
    return " · ".join(s for s in [family.name if family else name, style] if s)


def SetFace(widget, font, css=""):
    """Shows a widget in a font. Its family goes in a style sheet too: the
    application's, with a theme font, would otherwise set its own."""
    widget.setFont(font)
    family = font.family().replace('"', "")
    widget.setStyleSheet(f'font-family: "{family}"; {css}')


def FamilyOf(value):
    """The family of a theme's font, a missing one for a font that isn't
    here, None for no font"""
    name = ParseFont(value)[0]
    return (Fonts.Family(name) or Family(name, SOURCE_MISSING)) if name else None


# =====================================================
# THE LIST
# =====================================================
class FontRowDelegate(QStyledItemDelegate):
    """Draws the group headers and the fonts, each in its own face"""

    def __init__(self, parent, default, current):
        super().__init__(parent)
        self.colors = ThemeColors()
        # (name, description) of the row of no font, and the family in use
        self.default = default
        self.current = current

    def sizeHint(self, option, index):
        lineHeight = option.fontMetrics.height()
        if index.data(ROLE_HEADER) is not None:
            return QSize(0, lineHeight + 16)
        return QSize(0, 2 * lineHeight + 10)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = self.colors
        rect = option.rect.adjusted(ROW_PADDING, 0, -ROW_PADDING, 0)
        middle = Qt.AlignmentFlag.AlignVCenter
        small = ScaledFont(option.font, 0.92)
        header = index.data(ROLE_HEADER)
        if header is not None:
            painter.setFont(ScaledFont(option.font, 0.92, bold=True))
            painter.setPen(c["muted"])
            painter.drawText(rect.adjusted(0, 6, 0, 0), middle | Qt.AlignmentFlag.AlignLeft, header)
            painter.restore()
            return

        family = index.data(ROLE_FAMILY)
        box = QRectF(option.rect.adjusted(2, 1, -2, -1))
        if option.state & QStyle.StateFlag.State_Selected:
            painter.setPen(QPen(c["accent"], 1.5))
            painter.setBrush(c["selected"])
            painter.drawRoundedRect(box.adjusted(1, 1, -1, -1), Theme.Radius(), Theme.Radius())
        elif option.state & QStyle.StateFlag.State_MouseOver:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(c["hover"])
            painter.drawRoundedRect(box, Theme.Radius(), Theme.Radius())

        # Everything on one line: the middle of the pill, with each text's
        # capitals around it, as the pill's are. A font's line isn't even
        # around them, and less so from one font to the next.
        pillHeight = QFontMetrics(small).height() + 4
        line = rect.top() + (rect.height() - pillHeight) // 2 + pillHeight / 2

        def Text(font, text, right=False):
            metrics = QFontMetricsF(font)
            capitals = metrics.tightBoundingRect("H").height() or metrics.capHeight()
            x = rect.right() - metrics.horizontalAdvance(text) if right else rect.left()
            painter.setFont(font)
            painter.drawText(QPointF(x, line + capitals / 2), text)

        # A check before the font in use
        if family.name == self.current:
            pen = QPen(c["accentText"], 2)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            x, y = rect.left() + 1, line
            painter.drawPolyline([QPointF(x, y), QPointF(x + 4, y + 4), QPointF(x + 11, y - 4)])
        rect.setLeft(rect.left() + 22)

        # From the right: where it's from, then how many styles it has
        if family.source == SOURCE_DEFAULT:
            meta = self.default[1]
        else:
            text = SourceNames()[family.source]
            width = QFontMetrics(small).horizontalAdvance(text) + 16
            # DrawPill puts it a pixel under the middle
            pill = QRect(rect.right() - width, rect.top() - 1, width, rect.height())
            background, foreground, border = {
                SOURCE_BUNDLED: (c["selected"], c["accentText"], None),
                SOURCE_IMPORTED: (c["raised"], c["text"], None),
                SOURCE_SYSTEM: (None, c["muted"], c["border"]),
                SOURCE_MISSING: (Theme.Colors()["dangerSoft"], Theme.Colors()["danger"], None),
            }[family.source]
            if family.source == SOURCE_BUNDLED and option.state & QStyle.StateFlag.State_Selected:
                # Its tint is the selection's: outlined there
                background, border = None, c["accentText"]
            DrawPill(painter, pill, text, small, background, foreground, border)
            rect.setRight(pill.left() - 10)
            styles = len(family.faces)
            meta = (
                _tr("Variable")
                if family.Variable()
                else _tr("{0} styles").format(styles)
                if styles > 1
                else ""
            )
        painter.setPen(c["muted"])
        Text(small, meta, right=True)
        rect.setRight(rect.right() - QFontMetrics(small).horizontalAdvance(meta) - 10)

        if family.source in (SOURCE_DEFAULT, SOURCE_MISSING):
            font, name = QFont(option.font), family.name or self.default[0]
        else:
            font, name = Fonts.QtFont(family.name, ScaledFont(option.font, 1.35)), family.name
        painter.setPen(c["text"])
        Text(font, QFontMetrics(font).elidedText(name, Qt.TextElideMode.ElideRight, rect.width()))
        painter.restore()


# =====================================================
# THE FONT SELECTED
# =====================================================
class FontDetails(QFrame):
    """The font selected in the list: its styles to pick from, a sample and
    where it works"""

    changed = Signal()

    def __init__(self, layouts, styles):
        super().__init__()
        self.setObjectName("fontDetails")
        self.setFixedWidth(360)
        # Whether it's a layout theme's font, and whether a style can be picked
        self.layouts = layouts
        self.styles = styles
        self.family = None
        self.weight = 0
        self.italic = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        self.nameLabel = QLabel()
        layout.addWidget(self.nameLabel)
        self.metaLabel = QLabel()
        layout.addWidget(self.metaLabel)

        self.styleBox = QWidget()
        styleLayout = QVBoxLayout(self.styleBox)
        styleLayout.setContentsMargins(0, 0, 0, 0)
        styleLayout.setSpacing(6)
        styleHeader = QHBoxLayout()
        self.styleLabel = QLabel(_tr("Style"))
        styleHeader.addWidget(self.styleLabel, 1)
        self.italicCheck = QCheckBox(_tr("Italic"))
        self.italicCheck.toggled.connect(self.SetItalic)
        styleHeader.addWidget(self.italicCheck)
        styleLayout.addLayout(styleHeader)
        self.chipHolder = QWidget()
        self.chipLayout = FlowLayout(self.chipHolder, spacing=4)
        self.chipLayout.setContentsMargins(0, 0, 0, 0)
        self.chips = QButtonGroup(self)
        self.chips.idClicked.connect(self.SetWeight)
        styleLayout.addWidget(self.chipHolder)
        self.styleHint = QLabel(
            _tr(
                "Automatic lets each layout choose its weights. A style makes it the normal weight, with bold text as much heavier."
            )
            if layouts
            else _tr("Automatic is the font's regular weight.")
        )
        self.styleHint.setWordWrap(True)
        styleLayout.addWidget(self.styleHint)
        layout.addWidget(self.styleBox)

        self.sampleLabel = QLabel(_tr("Sample Text"))
        layout.addWidget(self.sampleLabel)
        self.sampleEdit = QLineEdit(SAMPLE_TEXT)
        self.sampleEdit.textChanged.connect(lambda text: self.UpdateSamples())
        layout.addWidget(self.sampleEdit)
        self.sampleBox = QFrame()
        self.sampleBox.setObjectName("fontSamples")
        sampleLayout = QVBoxLayout(self.sampleBox)
        sampleLayout.setContentsMargins(12, 10, 12, 10)
        sampleLayout.setSpacing(6)
        # (label, size, bold, uppercase)
        self.samples = [(QLabel(), 1.7, True, False), (QLabel(), 1.3, False, False)]
        self.samples.append((QLabel(), 1.3, True, True))
        for label, *_ in self.samples:
            label.setWordWrap(True)
            sampleLayout.addWidget(label)
        layout.addWidget(self.sampleBox)

        self.noteLabel = QLabel()
        self.noteLabel.setWordWrap(True)
        layout.addWidget(self.noteLabel)
        layout.addStretch(1)

        buttons = QHBoxLayout()
        self.removeButton = QPushButton(_tr("Remove..."))
        self.removeButton.setAutoDefault(False)
        buttons.addWidget(self.removeButton)
        self.useButton = QPushButton(_tr("Use This Font"))
        self.useButton.setObjectName("primaryButton")
        self.useButton.setAutoDefault(False)
        buttons.addWidget(self.useButton, 1)
        layout.addLayout(buttons)

    def Value(self):
        """The font as a theme has it"""
        return FormatFont(self.family.name, self.weight, self.italic) if self.family else ""

    def SetFamily(self, family, weight=None, italic=None):
        """Shows a family, keeping the style picked when it has it. None for
        no font selected."""
        self.family = family
        real = family is not None and family.source in (
            SOURCE_BUNDLED,
            SOURCE_IMPORTED,
            SOURCE_SYSTEM,
        )
        weights = family.Weights() if real else []
        weight = self.weight if weight is None else weight
        self.weight = weight if weight in weights else 0
        self.italic = bool(
            real and family.HasItalic() and (self.italic if italic is None else italic)
        )

        for button in self.chips.buttons():
            self.chips.removeButton(button)
            self.chipLayout.removeWidget(button)
            # Out of sight at once, not when deleteLater() gets to it
            button.hide()
            button.deleteLater()
        for value in [0, *weights]:
            chip = QPushButton(WeightNames().get(value, _tr("Automatic")))
            chip.setCheckable(True)
            chip.setAutoDefault(False)
            chip.setChecked(value == self.weight)
            if value:
                SetFace(chip, Fonts.QtFont(FormatFont(family.name, value), chip.font()))
            self.chips.addButton(chip, value)
            self.chipLayout.addWidget(chip)
        self.italicCheck.blockSignals(True)
        self.italicCheck.setChecked(self.italic)
        self.italicCheck.setEnabled(real and family.HasItalic())
        self.italicCheck.blockSignals(False)
        self.styleBox.setVisible(self.styles and real and (len(weights) > 1 or family.HasItalic()))
        for widget in (self.sampleLabel, self.sampleEdit, self.sampleBox):
            widget.setVisible(real)
        self.removeButton.setVisible(real and family.source == SOURCE_IMPORTED)
        self.useButton.setVisible(family is not None and family.source != SOURCE_MISSING)
        self.ApplyStyle()

    def SetWeight(self, weight):
        self.weight = weight
        self.UpdateSamples()
        self.changed.emit()

    def SetItalic(self, italic):
        self.italic = italic
        self.UpdateSamples()
        self.changed.emit()

    def SampleFont(self, scale, bold):
        base = ScaledFont(self.font(), scale)
        # A layout's bold text moves with the picked weight, the window's doesn't
        font = Fonts.QtFont(self.Value(), base, bold if self.layouts else None)
        if bold and not self.layouts:
            font.setBold(True)
        return font

    def UpdateSamples(self):
        if self.family is None or self.family.source in (SOURCE_DEFAULT, SOURCE_MISSING):
            return
        for label, scale, bold, upper in self.samples:
            text = self.sampleEdit.text() or self.family.name
            label.setText(text.upper() if upper else text)
            SetFace(label, self.SampleFont(scale, bold), "background: transparent;")

    def ApplyStyle(self):
        c = Theme.Colors()
        self.setStyleSheet(f"""
            QFrame#fontDetails {{
                background: {c["surface"].name()}; border: 1px solid {c["border"].name()};
                border-radius: {Theme.Radius() + 2}px;
            }}
            QFrame#fontSamples {{
                background: {c["raised"].name()}; border-radius: {Theme.Radius()}px;
            }}
        """)
        muted = f"color: {c['muted'].name()};"
        for label in (self.metaLabel, self.styleLabel, self.styleHint, self.sampleLabel):
            label.setStyleSheet(muted)

        family = self.family
        source = family.source if family else None
        title = ScaledFont(self.font(), 2.2, bold=True)
        if source in (SOURCE_BUNDLED, SOURCE_IMPORTED, SOURCE_SYSTEM):
            SetFace(self.nameLabel, Fonts.QtFont(family.name, title, True))
        else:
            SetFace(self.nameLabel, title)
        self.nameLabel.setText(family.name if family else "")
        self.metaLabel.setText(
            {
                SOURCE_BUNDLED: _tr("Included with HyperDrive"),
                SOURCE_IMPORTED: _tr("Added by you"),
                SOURCE_SYSTEM: _tr("Installed on this computer"),
                SOURCE_MISSING: _tr("Not on this computer"),
            }.get(source, "")
        )
        notes = {
            SOURCE_DEFAULT: _tr("Each layout keeps its own font.")
            if self.layouts
            else _tr("The font your system uses."),
            SOURCE_BUNDLED: _tr("Works in every layout on any computer, with nothing to install.")
            if self.layouts
            else "",
            SOURCE_IMPORTED: _tr(
                "Kept in user_data/fonts, and sent with a theme that uses it when you export it."
            ),
            SOURCE_SYSTEM: _tr(
                "Layouts only show this font where it's installed. On another computer running OBS, they use their own font instead."
            )
            if self.layouts
            else _tr("A theme you export with it only looks the same where it's installed."),
            SOURCE_MISSING: _tr(
                "This theme asks for a font that isn't on this computer. Add its file, or pick another font."
            ),
        }
        warning = source == SOURCE_MISSING or (source == SOURCE_SYSTEM and self.layouts)
        color = (
            c["danger"] if source == SOURCE_MISSING else c["accentText"] if warning else c["muted"]
        )
        self.noteLabel.setText(notes.get(source, ""))
        self.noteLabel.setStyleSheet(f"color: {color.name()};")
        self.UpdateSamples()


# =====================================================
# THE WINDOW
# =====================================================
class FontPickerWindow(QDialog):
    """Picks a font. value is a theme's font, default the (name, description)
    of the choice of no font, context what the font is for. layouts is on
    for a layout theme's font, styles off for one whose weight is set
    elsewhere. Pick() opens it and returns the font, or None when canceled."""

    @staticmethod
    def Pick(parent, value, default, context="", layouts=False, styles=True):
        window = FontPickerWindow(parent, value, default, context, layouts, styles)
        return window.picked if window.exec() else None

    def __init__(self, parent, value, default, context="", layouts=False, styles=True):
        super().__init__(parent)
        self.setWindowTitle(_tr("Choose a Font"))
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.picked = None
        self.showing = None
        # Fonts installed or added since the last time show now
        Fonts.Refresh()
        name, weight, italic = ParseFont(value)
        self.current = FamilyOf(value)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel(_tr("Choose a Font"))
        title.setFont(ScaledFont(self.font(), 1.4, bold=True))
        titles.addWidget(title)
        self.contextLabel = QLabel(context)
        titles.addWidget(self.contextLabel)
        header.addLayout(titles, 1)
        addButton = QPushButton(_tr("Add Font File..."))
        addButton.setAutoDefault(False)
        addButton.clicked.connect(self.AddFiles)
        header.addWidget(addButton)
        layout.addLayout(header)

        searchRow = QHBoxLayout()
        self.searchBar = QLineEdit()
        self.searchBar.setPlaceholderText(_tr("Search fonts"))
        self.searchBar.setClearButtonEnabled(True)
        self.searchBar.textChanged.connect(lambda text: self.Rebuild())
        searchRow.addWidget(self.searchBar, 1)
        self.showButtons = QButtonGroup(self)
        sources = QHBoxLayout()
        sources.setSpacing(2)
        for source, label in [(None, _tr("All")), *list(SourceNames().items())[:3]]:
            button = QPushButton(label)
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setChecked(source is None)
            button.setProperty("source", source)
            self.showButtons.addButton(button)
            sources.addWidget(button)
        self.showButtons.buttonClicked.connect(self.SetShowing)
        searchRow.addLayout(sources)
        layout.addLayout(searchRow)

        filters = QHBoxLayout()
        self.monospaced = QCheckBox(_tr("Monospaced Only"))
        self.monospaced.toggled.connect(lambda checked: self.Rebuild())
        filters.addWidget(self.monospaced)
        filters.addStretch()
        self.countLabel = QLabel()
        filters.addWidget(self.countLabel)
        layout.addLayout(filters)

        body = QHBoxLayout()
        body.setSpacing(12)
        self.model = QStandardItemModel(self)
        self.fontList = QListView()
        self.fontList.setModel(self.model)
        self.delegate = FontRowDelegate(
            self.fontList, default, self.current.name if self.current else ""
        )
        self.fontList.setItemDelegate(self.delegate)
        self.fontList.setMouseTracking(True)
        self.fontList.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.fontList.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.fontList.doubleClicked.connect(lambda index: self.Use())
        self.fontList.installEventFilter(self)
        self.searchBar.installEventFilter(self)
        self.fontList.selectionModel().selectionChanged.connect(
            lambda selected, deselected: self.details.SetFamily(self.Selected())
        )
        body.addWidget(self.fontList, 1)
        self.details = FontDetails(layouts, styles)
        self.details.useButton.clicked.connect(self.Use)
        self.details.removeButton.clicked.connect(self.Remove)
        body.addWidget(self.details)
        layout.addLayout(body, 1)

        footer = QHBoxLayout()
        footer.addStretch()
        self.hintLabel = QLabel(
            _tr("↑ ↓ to move · Enter or double-click to use · Ctrl+F to search · Esc to close")
        )
        footer.addWidget(self.hintLabel)
        footer.addStretch()
        cancelButton = QPushButton(_tr("Cancel"))
        cancelButton.setAutoDefault(False)
        cancelButton.clicked.connect(self.reject)
        footer.addWidget(cancelButton)
        layout.addLayout(footer)

        QShortcut(QKeySequence(QKeySequence.StandardKey.Find), self, self.searchBar.setFocus)

        colors = ThemeColors()
        for label in (self.contextLabel, self.countLabel, self.hintLabel):
            label.setStyleSheet(f"color: {colors['muted'].name()};")
        self.fontList.setStyleSheet(f"""
            QListView {{
                background: {colors["surface"].name()}; outline: none;
                border: 1px solid {colors["border"].name()};
                border-radius: {Theme.Radius() + 2}px;
            }}
        """)
        self.resize(1000, 700)
        self.Rebuild(self.current.name if self.current else "")
        self.details.SetFamily(self.Selected(), weight, italic)
        self.searchBar.setFocus()

    # =====================================================
    # THE LIST
    # =====================================================
    def SetShowing(self, button):
        self.showing = button.property("source")
        self.Rebuild()

    def Selected(self):
        index = self.fontList.currentIndex()
        return index.data(ROLE_FAMILY) if index.isValid() else None

    def Rebuild(self, select=None):
        """Lists the fonts the search and the filters leave, and selects the
        family of that name, or the one that was"""
        if select is None:
            select = self.Selected().name if self.Selected() else ""
        words = self.searchBar.text().lower().split()
        groups = {
            SOURCE_MISSING: (_tr("Not on This Computer"), []),
            SOURCE_BUNDLED: (_tr("Included with HyperDrive"), []),
            SOURCE_IMPORTED: (_tr("Added by You"), []),
            SOURCE_SYSTEM: (_tr("System"), []),
        }
        missing = self.current is not None and self.current.source == SOURCE_MISSING
        for family in [*([self.current] if missing else []), *Fonts.Families().values()]:
            if (
                all(word in family.name.lower() for word in words)
                and self.showing in (None, family.source)
                and (family.monospaced or not self.monospaced.isChecked())
            ):
                groups[family.source][1].append(family)

        # The style picked stays through the list being emptied and filled
        self.fontList.selectionModel().blockSignals(True)
        self.model.clear()
        rows = []
        if not words and self.showing is None and not self.monospaced.isChecked():
            rows.append(Family("", SOURCE_DEFAULT))
        for title, families in groups.values():
            if families:
                rows += [f"{title.upper()} · {len(families)}", *families]
        selected = None
        for row in rows:
            item = QStandardItem()
            if isinstance(row, str):
                item.setData(row, ROLE_HEADER)
                item.setFlags(Qt.ItemFlag.NoItemFlags)
            else:
                item.setData(row, ROLE_FAMILY)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                if selected is None or row.name == select:
                    selected = item
            self.model.appendRow(item)
        count = sum(len(families) for _title, families in groups.values())
        self.countLabel.setText(_tr("{0} fonts").format(count))
        if selected is not None:
            self.fontList.setCurrentIndex(selected.index())
            self.fontList.scrollTo(selected.index(), QAbstractItemView.ScrollHint.PositionAtCenter)
        self.fontList.selectionModel().blockSignals(False)
        self.details.SetFamily(self.Selected())

    def MoveSelection(self, step):
        row = self.fontList.currentIndex().row() + step
        while 0 <= row < self.model.rowCount():
            index = self.model.index(row, 0)
            if index.data(ROLE_FAMILY) is not None:
                self.fontList.setCurrentIndex(index)
                return
            row += step

    def eventFilter(self, obj, event):
        if obj in (self.fontList, self.searchBar) and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.Use()
                return True
            if key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
                self.MoveSelection(-1 if key == Qt.Key.Key_Up else 1)
                return True
        return super().eventFilter(obj, event)

    # =====================================================
    # PICKING, ADDING AND REMOVING
    # =====================================================
    def Use(self):
        family = self.Selected()
        if family is not None and family.source != SOURCE_MISSING:
            self.picked = self.details.Value()
            self.accept()

    def AddFiles(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, _tr("Add Font File"), "", _tr("Fonts") + " (*.ttf *.otf)"
        )
        added, failed = None, []
        for path in paths:
            try:
                added = Fonts.Import(path)
            except ValueError:
                failed.append(QFileInfo(path).fileName())
        if failed:
            QMessageBox.warning(
                self,
                _tr("Add Font File"),
                _tr("These files aren't fonts HyperDrive can use (.ttf or .otf):")
                + "\n\n"
                + "\n".join(failed),
            )
        if added:
            # The font a theme was missing may be here now
            if self.current is not None and self.current.source == SOURCE_MISSING:
                self.current = FamilyOf(self.current.name)
            self.searchBar.clear()
            self.Rebuild(added)

    def Remove(self):
        family = self.Selected()
        answer = QMessageBox.question(
            self,
            _tr("Remove Font"),
            _tr("Remove {0} and delete its files from user_data/fonts?").format(family.name)
            + "\n\n"
            + _tr("Themes that use it go back to their own font."),
        )
        if answer == QMessageBox.StandardButton.Yes:
            Fonts.Remove(family)
            if self.current is not None and self.current.name == family.name:
                self.current = FamilyOf(family.name)
            self.Rebuild()


# =====================================================
# THE BUTTON
# =====================================================
class FontButton(QPushButton):
    """Shows a theme's font, in that font, and opens the picker to change
    it. See FontPickerWindow for default, context, layouts and styles."""

    changed = Signal()

    def __init__(self, default, context="", layouts=False, styles=True, parent=None):
        super().__init__(parent)
        self.default = default
        self.context = context
        self.layouts = layouts
        self.styles = styles
        self.value = ""
        self.setMinimumWidth(200)
        self.clicked.connect(self.Pick)
        self.SetValue("")

    def Value(self):
        return self.value

    def SetValue(self, value):
        self.value = value or ""
        family = FamilyOf(self.value)
        source = family.source if family else None
        self.setText(FontLabel(self.value, self.default[0]))
        base = QApplication.font()
        SetFace(self, base if source in (None, SOURCE_MISSING) else Fonts.QtFont(self.value, base))
        warning = {
            SOURCE_MISSING: _tr("This font isn't on this computer."),
            SOURCE_SYSTEM: _tr("A system font: layouts only show it where it's installed.")
            if self.layouts
            else "",
        }.get(source, "")
        self.setToolTip(warning)
        color = "danger" if source == SOURCE_MISSING else "accentText"
        self.setIcon(ThemedIcon("assets/icons/warning.svg", color=color) if warning else QIcon())

    def Pick(self):
        value = FontPickerWindow.Pick(
            self.window(), self.value, self.default, self.context, self.layouts, self.styles
        )
        if value is not None and value != self.value:
            self.SetValue(value)
            self.changed.emit()
