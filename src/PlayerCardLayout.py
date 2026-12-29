"""The fields of the player cards (ScoreboardPlayerWidget, TeamPlayerWidget).

Each field is an attribute of the card (card.nameEdit...). The object names
are what the display options, swapping and clearing find fields by, and the
keys they're exported under. The texts are in the "Form" context: these were .ui files, and
that's where their translations are."""

from qtpy.QtCore import *
from qtpy.QtGui import *
from qtpy.QtWidgets import *

Policy = QSizePolicy.Policy
# Written out at each text, so lupdate finds them
translate = QApplication.translate


def _Named(widget, name, size=9, bold=False, policy=None):
    widget.setObjectName(name)
    if size:
        font = QFont()
        font.setPointSize(size)
        font.setBold(bold)
        widget.setFont(font)
    if policy is not None:
        widget.setSizePolicy(policy, Policy.Fixed)
    return widget


def _Edit(name, placeholder, policy):
    edit = _Named(QLineEdit(), name, policy=policy)
    edit.setPlaceholderText(placeholder)
    return edit


def _Combo(name, placeholder):
    combo = _Named(QComboBox(), name, policy=Policy.Minimum)
    combo.setEditable(True)
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setPlaceholderText(placeholder)
    return combo


def _Label(name, text, policy=Policy.Fixed, width=70):
    label = _Named(QLabel(text), name, 8, True, policy)
    label.setMaximumWidth(width)
    return label


def _Row(name, *widgets):
    row = QHBoxLayout()
    row.setObjectName(name)
    for widget in widgets:
        row.addWidget(widget)
    return row


def _Card(card):
    """The card's grid. The widgets made first come first in the tab order."""
    card.setSizePolicy(Policy.Preferred, Policy.Maximum)
    font = QFont()
    font.setPointSize(8)
    card.setFont(font)
    # Seeds and stocks as plain digits in every language
    card.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    grid = QGridLayout(card)
    grid.setContentsMargins(5, 5, 5, 5)
    return grid


def _Tag(card):
    card.teamEdit = _Edit("team", translate("Form", "Sponsor"), Policy.Maximum)
    card.teamEdit.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    card.nameEdit = _Edit("name", translate("Form", "GamerTag"), Policy.Expanding)
    return card.teamEdit, card.nameEdit


def _Location(card):
    card.locationLabel = _Label("locationLabel", translate("Form", "LOCATION"))
    card.countryCombo = _Combo("country", translate("Form", "Region"))
    card.stateCombo = _Combo("state", translate("Form", "Country"))
    return _Row("locationLayout", card.locationLabel, card.countryCombo, card.stateCombo)


def _Characters(card):
    """The box the widget fills with a row for each character"""
    card.character_container = _Named(
        QGroupBox(translate("Form", "CHARACTERS")), "characters", 8, True
    )
    QVBoxLayout(card.character_container).setContentsMargins(-1, 2, -1, 6)
    return card.character_container


def BuildScoreboardPlayer(card):
    grid = _Card(card)
    card.titleLabel = _Named(QLabel(translate("Form", "PLAYER")), "title", 10, True)
    card.titleLabel.setMargin(24)
    card.titleRow = _Row("titleContainer", card.titleLabel, *_Tag(card))
    grid.addLayout(card.titleRow, 1, 2)

    card.seedLabel = _Label("seedLabel", translate("Form", "SEED"))
    # In the theme's font, like the other spin boxes
    card.seedSpin = _Named(QSpinBox(), "seed", None, policy=Policy.Maximum)
    card.seedSpin.setMaximum(100000)
    card.realNameEdit = _Edit("real_name", translate("Form", "Real Name"), Policy.Preferred)
    card.pronounEdit = _Edit("pronoun", translate("Form", "Pronouns"), Policy.Preferred)
    grid.addLayout(
        _Row("seedLayout", card.seedLabel, card.seedSpin, card.realNameEdit, card.pronounEdit),
        2,
        2,
    )
    card.socialsRow = _Row("socialsLayout")
    grid.addLayout(card.socialsRow, 6, 2)
    grid.addLayout(_Location(card), 12, 2)
    grid.addWidget(_Characters(card), 15, 0, 1, 4)


def BuildTeamPlayer(card):
    grid = _Card(card)
    card.pronounEdit = _Edit("pronoun", translate("Form", "Pronouns"), Policy.Maximum)
    grid.addLayout(_Row("nameInfo", *_Tag(card), card.pronounEdit), 1, 1)
    grid.addWidget(_Characters(card), 13, 0, 1, 3)
    grid.addLayout(_Location(card), 12, 1)
    card.socialsRow = _Row("socialsLayout")
    grid.addLayout(card.socialsRow, 5, 1)

    card.activeCheck = _Named(QCheckBox(translate("Form", "ACTIVE")), "activePlayer", 8, True)
    card.deadCheck = _Named(QCheckBox(translate("Form", "ELIMINATED")), "dead", 8, True)
    card.stocksLabel = _Label(
        "dynamicLabel", translate("Form", "STOCKS/LIVES"), Policy.Preferred, 90
    )
    card.stocksLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
    card.dynamicSpinner = _Named(QSpinBox(), "dynamicSpinner", 8, True, Policy.Fixed)
    card.dynamicSpinner.setMaximumWidth(100)
    card.dynamicSpinner.setAlignment(Qt.AlignmentFlag.AlignCenter)
    card.titleRow = _Row(
        "titleContainer", card.activeCheck, card.deadCheck, card.stocksLabel, card.dynamicSpinner
    )
    grid.addLayout(card.titleRow, 0, 1)
