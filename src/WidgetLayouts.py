"""The player cards and the scoreboard and team battle columns.

Each field is an attribute of its card or column (card.nameEdit,
column.teamName...). The object names are the keys the fields are exported
under, and for the cards the keys of card.fields. The texts are in the "Form"
context: these were .ui files, and that's where their translations are."""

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


def _Fields(card):
    """card.fields: what the display options, swapping and clearing work on"""
    card.fields = {
        w.objectName(): w
        for w in card.findChildren(QWidget)
        if w.objectName() and not w.objectName().startswith("qt_")
    }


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
    # Two empty columns after the fields, like the two before them: the
    # fields are as far from both sides
    grid.addWidget(_Characters(card), 15, 0, 1, 5)
    _Fields(card)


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
    _Fields(card)


def _Column(font=None):
    column = QWidget()
    column.setLocale(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    column.setMinimumWidth(1)
    if font:
        column.setFont(font)
    return column


def _Bold(size, bold=True):
    font = QFont()
    font.setPointSize(size)
    font.setBold(bold)
    return font


def _Players(column, frame, margin):
    """The scroll area of the team's players: column.players is their layout"""
    box = QGroupBox()
    box.setSizePolicy(Policy.MinimumExpanding, Policy.MinimumExpanding)
    box.setFont(_Bold(10))
    box.setFlat(True)
    layout = QVBoxLayout(box)
    layout.setContentsMargins(0, 0, 0, 0)
    scroll = QScrollArea()
    scroll.setMinimumWidth(1)
    scroll.setFrameShape(frame)
    scroll.setLineWidth(0)
    scroll.setWidgetResizable(True)
    scroll.setWidget(QWidget())
    column.players = QVBoxLayout(scroll.widget())
    if margin is not None:
        column.players.setContentsMargins(margin, margin, margin, margin)
    layout.addWidget(scroll)
    return box


def _TeamName(column):
    column.teamName = _Named(QLineEdit(), "teamName", None)
    column.teamName.setMinimumWidth(1)
    column.teamName.setPlaceholderText(translate("Form", "Team Name"))
    return column.teamName


def _TeamCheck(name, text):
    check = _Named(QCheckBox(text), name, 10, True, Policy.Maximum)
    check.setMinimumWidth(1)
    check.setIconSize(QSize(32, 16))
    return check


def BuildScoreboardTeam():
    column = _Column()
    layout = QVBoxLayout(column)
    layout.setContentsMargins(0, 0, 0, 0)
    column.teamLabel = _Named(QLabel(translate("Form", "TEAM")), "teamLabel", 10, True)
    column.teamLabel.setMinimumWidth(1)
    column.teamLabel.setAlignment(Qt.AlignmentFlag.AlignCenter)
    name = QVBoxLayout()
    name.addWidget(column.teamLabel)
    name.addWidget(_TeamName(column))
    column.losers = _TeamCheck("losers", translate("Form", "LOSERS"))
    column.header = QHBoxLayout()
    column.header.addLayout(name)
    column.header.addWidget(column.losers)
    layout.addLayout(column.header)
    layout.addWidget(_Players(column, QFrame.Shape.Panel, None))
    return column


def BuildBattleTeam():
    column = _Column()
    layout = QVBoxLayout(column)
    layout.setSizeConstraint(QLayout.SizeConstraint.SetMaximumSize)
    layout.setContentsMargins(10, 10, 10, 10)
    column.teamShortName = _Named(QLineEdit(), "teamShortName", None)
    column.teamShortName.setMaximumWidth(90)
    column.teamShortName.setPlaceholderText(translate("Form", "Short name"))
    column.teamShortName.setToolTip(
        translate(
            "Form",
            "A short name for the layouts with little room, like USCU. Empty, they make one from the team name",
        )
    )
    column.separateSponsors = _TeamCheck("separateSponsors", translate("Form", "SPONSORS?"))
    column.header = _Row(
        "team_header", _TeamName(column), column.teamShortName, column.separateSponsors
    )
    layout.addLayout(column.header)
    layout.addWidget(_Players(column, QFrame.Shape.NoFrame, 6))
    return column


def _Titled(text, field):
    """A field of the score column under its centered title"""
    layout = QVBoxLayout()
    label = QLabel(text)
    label.setFont(_Bold(8))
    layout.addWidget(label, 0, Qt.AlignmentFlag.AlignHCenter)
    layout.addWidget(field) if isinstance(field, QWidget) else layout.addLayout(field)
    return layout


def _Round(name, placeholder):
    combo = _Named(QComboBox(), name, 10)
    combo.setMinimumWidth(10)
    combo.setPlaceholderText(placeholder)
    return combo


def _Score(name):
    spin = _Named(QSpinBox(), name, 16)
    spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return spin


def BuildScoreboardScore():
    column = _Column(_Bold(8))
    column.scoreGroupBox = QGroupBox()
    column.scoreGroupBox.setSizePolicy(Policy.Preferred, Policy.Maximum)
    column.scoreGroupBox.setFont(_Bold(10))
    QVBoxLayout(column).addWidget(column.scoreGroupBox)
    layout = QVBoxLayout(column.scoreGroupBox)

    column.phase = _Round("phase", translate("Form", "Pool A, Bracket, Top 8, etc"))
    column.match = _Round("match", translate("Form", "Winners Finals, Losers Semis, etc"))
    column.best_of = _Named(QSpinBox(), "best_of", 10)
    column.bestOfRow = _Row("bestOfRow", column.best_of)
    column.bestOfRow.setSpacing(0)  # the preset buttons and the box are one control
    column.score_left, column.score_right = _Score("score_left"), _Score("score_right")
    column.scoresRow = _Row("scoresRow", column.score_left, column.score_right)
    column.btResetScore = _Named(
        QPushButton(translate("Form", "RESET SCORE")), "btResetScore", None
    )
    column.btSwapTeams = _Named(QPushButton(translate("Form", "SWAP TEAMS")), "btSwapTeams", None)
    column.btClearAll = _Named(QPushButton(translate("Form", "CLEAR ALL")), "btClearAll", None)
    column.actionsRow = _Row("actionsRow", column.btSwapTeams, column.btClearAll)

    layout.addLayout(_Titled(translate("Form", "PHASE"), column.phase))
    layout.addLayout(_Titled(translate("Form", "MATCH"), column.match))
    bestOfTitled = _Titled(translate("Form", "BEST OF"), column.bestOfRow)
    bestOfTitled.setDirection(QBoxLayout.Direction.LeftToRight)  # the title to its left
    layout.addLayout(bestOfTitled)
    layout.addLayout(column.scoresRow)
    layout.addWidget(column.btResetScore)
    layout.addLayout(column.actionsRow)
    # Once they're in the column, so what's typed is in the theme's font
    column.phase.setEditable(True)
    column.match.setEditable(True)
    return column
