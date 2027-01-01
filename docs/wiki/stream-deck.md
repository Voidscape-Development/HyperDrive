# Stream Deck

The HyperDrive plugin for Stream Deck runs HyperDrive from its keys, and they show what's
happening live: the score and team color on a score key, whether a layout is shown, the
active player of a crew battle.

It needs Stream Deck 7.1 or newer, on Windows 10 or macOS 12 and up.

## Installing it

1. Download `HyperDrive.streamDeckPlugin` from the
   [releases page](https://github.com/Voidscape-Development/HyperDrive/releases) and open
   it.
2. Drag a HyperDrive action onto a key.
3. If HyperDrive runs on another computer, type its address (and its port, if you changed
   it from 5500) at the bottom of the action's settings. Every action uses the same
   address, and the settings say whether it's connected.

Keys whose HyperDrive can't be reached are dimmed with a red badge, and pressing one shows
an alert, as does an action HyperDrive refuses (e.g. nothing to undo).

## Actions

| Action | Key | Dial (Stream Deck +) |
| - | - | - |
| Team Score | Add or Remove: adds a point, or takes one. Shows the team, its score and color | Turn: change the score. Push: swap the teams. Touch: add (or take) a point |
| Swap Teams | Swaps the scoreboard's teams | |
| Reset Scoreboard | The scores, the match, the players or everything. Held, so it isn't pressed by mistake (unless you turn that off) | |
| Team Color | Sets a team's color, lit while the team has it | |
| Load Set | The next set of the stream queue (shown on the key), the set on stream, or the set selector | |
| Display Controls | Toggles, shows or hides a layout folder, a group or everything. Lit while shown | Turn: pick the layout. Push or touch: show/hide it |
| Lower Third | Shows a [lower third](lower-third.md): one of the Lower Third tab's list. Lit while it's on screen: press it again to hide it. Or hides them all or one [channel](lower-third.md#channels)'s (lit while it shows one), or starts and stops the playlist (lit while it's on) | |
| Layout Theme | Switches the layouts' theme: a given one (lit while in use), or the next or previous one | Turn: switch themes. Push or touch: next theme |
| Team Battle Score | A team scores (Stock Pool: the other team loses a stock), or undoes a point. Shows the active player, *Pick a player* while the team has to pick who plays, or *Team out* | Turn: score or undo. Push or touch: next player |
| Team Battle Player | Makes the next player, or a given one, active. A given player's key shows their stocks or wins, *Out*, and when only some of the players play, *On deck* or *Didn't play* | |
| Team Battle Reset | Every player's stocks, or the whole battle. Held (unless turned off) | |
| Stage Strike | Undo, redo, restart (held), the winner of rock-paper-scissors or of the game, or a gentleman's pick on/off (lit while on) | |
| Stage | Sets the stage of the game being played, for the game log and the set's report. Shows the stage's picture, lit while it's the game's stage | |
| Bracket Focus | The whole bracket, next/previous round, the winners or losers side, the set on a scoreboard, a tour, a player's run, which phase a focus channel shows, or projected winners on/off | Turn: next/previous round. Push: follow the scoreboard's set. Touch: whole bracket |
| Set Info | Sets the best of or the phase and match (lit while it's the set's), or puts a team on the losers side (pressed again, it's off it) | Turn: change the best of. Push or touch: clear it |
| Refresh | Gets the bracket, its sets' results, the stream queue or a scoreboard's player stats again | |
| Load Player | Loads a player of the player database, by tag, as a scoreboard's player or a commentator | |
| Game | Switches the game, lit while it's the game picked | |
| Load Tournament | Loads an event, by its URL | |

The actions with scoreboards have a scoreboard setting, so one profile can run several
streams.

## What keys show

Keys look like HyperDrive: dark tiles with light text, and the amber border and fill of
what's picked in HyperDrive while they're lit. A team's color is a bar along the bottom.

Long names (a layout's, a lower third's, a game's) are shown whole on up to three lines,
as big as fits, and only cut with … when that isn't enough. For a shorter name, type one
as the key's **Title** in Stream Deck: `SB Tide` instead of
`scoreboard - StationSquare Tide`. It's drawn in the key's image in place of its name and
nothing else: a score key still shows its score under it. Leave the title empty for the
name HyperDrive gives. Keep Stream Deck's **Show Title** off (as it is at first), or it
draws the title over the key as well.

A dial has no title: type its name in the action's **Label** setting instead, which a
key uses too when it has no title.

## Other controllers

Bitfocus Companion, Stream Deck's *Website* action and similar tools can call HyperDrive's
links directly. See [Display controls](display-controls.md#controlling-it-from-other-tools)
and [Remote control](remote-control.md).
