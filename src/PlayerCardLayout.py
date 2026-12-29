"""The fields of the player cards (ScoreboardPlayerWidget, TeamPlayerWidget).

The object names are what the display options, swapping and clearing find the
fields by. The texts are in the "Form" context: these were .ui files, and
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


def _Tag():
    sponsor = _Edit("team", translate("Form", "Sponsor"), Policy.Maximum)
    sponsor.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return sponsor, _Edit("name", translate("Form", "GamerTag"), Policy.Expanding)


def _Location():
    return _Row(
        "locationLayout",
        _Label("locationLabel", translate("Form", "LOCATION")),
        _Combo("country", translate("Form", "Region")),
        _Combo("state", translate("Form", "Country")),
    )


def _Characters():
    """The box the widget fills with a row for each character"""
    box = _Named(QGroupBox(translate("Form", "CHARACTERS")), "characters", 8, True)
    QVBoxLayout(box).setContentsMargins(-1, 2, -1, 6)
    return box


def BuildScoreboardPlayer(card):
    grid = _Card(card)
    title = _Named(QLabel(translate("Form", "PLAYER")), "title", 10, True)
    title.setMargin(24)
    grid.addLayout(_Row("titleContainer", title, *_Tag()), 1, 2)

    seed = _Named(QSpinBox(), "seed", None, policy=Policy.Maximum)
    seed.setMaximum(100000)
    grid.addLayout(
        _Row(
            "seedLayout",
            _Label("seedLabel", translate("Form", "SEED")),
            seed,
            _Edit("real_name", translate("Form", "Real Name"), Policy.Preferred),
            _Edit("pronoun", translate("Form", "Pronouns"), Policy.Preferred),
        ),
        2,
        2,
    )
    grid.addLayout(_Row("socialsLayout"), 6, 2)
    grid.addLayout(_Location(), 12, 2)
    grid.addWidget(_Characters(), 15, 0, 1, 4)


def BuildTeamPlayer(card):
    grid = _Card(card)
    grid.addLayout(
        _Row("nameInfo", *_Tag(), _Edit("pronoun", translate("Form", "Pronouns"), Policy.Maximum)),
        1,
        1,
    )
    grid.addWidget(_Characters(), 13, 0, 1, 3)
    grid.addLayout(_Location(), 12, 1)
    grid.addLayout(_Row("socialsLayout"), 5, 1)

    stocksLabel = _Label("dynamicLabel", translate("Form", "STOCKS/LIVES"), Policy.Preferred, 90)
    stocksLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
    stocks = _Named(QSpinBox(), "dynamicSpinner", 8, True, Policy.Fixed)
    stocks.setMaximumWidth(100)
    stocks.setAlignment(Qt.AlignmentFlag.AlignCenter)
    grid.addLayout(
        _Row(
            "titleContainer",
            _Named(QCheckBox(translate("Form", "ACTIVE")), "activePlayer", 8, True),
            _Named(QCheckBox(translate("Form", "ELIMINATED")), "dead", 8, True),
            stocksLabel,
            stocks,
        ),
        0,
        1,
    )
