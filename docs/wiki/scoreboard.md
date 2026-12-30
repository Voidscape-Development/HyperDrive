# Scoreboard

The [Scoreboard Manager](hyperdrive://open/scoreboard) tab is where you run the set on
stream: the players, their characters, the score, the phase and the match. Everything you
change shows up on the layouts right away.

## The score area

| Control | What it does |
| - | - |
| **Phase** | Where in the event the set is, e.g. *Pool A*, *Bracket*, *Top 8* |
| **Match** | The round, e.g. *Winners Finals*, *Losers Semis* |
| **Best Of** | How many games the set lasts. **3**, **5**, **7** and **9** set it in one click (click the one in use to clear it); type any other in the box |
| **Score** | Each team's score. Use the arrows, or type it |
| **Swap teams** | Switches the left and right teams |
| **Reset score** | Sets both scores to 0 |
| **Clear All** | Clears the players, scores, phase and match, and unlinks the loaded set |

The squares under the score are the set's games: click one to open it, right-click it to
set who won it. **Games** shows every game at once (see
[Games and reporting](games-and-reporting.md)).

The phase and match dropdowns list the usual names. You can rename them, or add your own,
in [Settings › Match & phase names](hyperdrive://open/settings/match-names).

## Teams and players

Each side has a **Team** column:

- **Team name**: for doubles or crews. Its logo is the one named after it in
  [Player database › Team logos](player-database.md#logos).
- **Losers**: check it when the team comes from the losers side, to show *[L]* on the
  layouts in a grand final.
- The **color** button: the team's color on the layouts. The defaults are in
  [Settings › Appearance](hyperdrive://open/settings/appearance).

Each player card has the sponsor, tag, real name, pronouns, location, socials, seed and
characters. Type a tag and pick the player in the popup to fill in the rest from the
tournament's entrants or your [Player database](player-database.md).

The socials are a row of chips, one per account: click a chip to retype its handle (empty it,
or use its **x**, to remove it), and **+** adds another platform.

On each card:

- **Save New Player** / **Update Player** saves the card to the player database.
- **Media…** opens the player's avatar, sponsor logos and custom data.
- **Clear** empties the card.
- **Show Details** / **Hide Details** shows the fields hidden by compact cards.
- Drag a card by its grip to reorder the players or move one to the other team.

## What's on the cards

Above the teams:

- **Characters per Player** (gamepad icon): how many characters each player can pick
  (e.g. 2 for a team game or a secondary).
- **Players per Team** (people icon): 1 for singles, 2 for doubles, and so on.
- The 👁 menu hides fields you don't use (real name, socials, seed, location,
  characters, pronouns, additional information), and **Compact Player Cards** shows only
  the tag, sponsor and characters. The defaults are in
  [Settings › Player cards](hyperdrive://open/settings/display-options).

## Loading a set from your tournament

With a [tournament](tournaments.md) loaded:

- **Load a set...** lists the event's sets: filter them by status (**Not Finished**,
  **In Progress**, **Completed**, **All**), stream, station or phase, or search them.
  Double-click one (or select it and **Load Set**) to load its players, characters, phase,
  match and best of.
- **Track a stream or station...** follows a Start.GG stream or station: whenever its set
  changes, the new set is loaded. The next set waits a few seconds first (**Load Now**
  loads it at once, **Hold** keeps the current set until you do).

After loading, the scoreboard keeps itself up to date from Start.GG (the score and the
characters reported there) while **Keep Scores Updated** is checked in the set list. A bar
above the buttons says what's being followed and when it checks again: **Change** picks
another set, stream or station, and **Stop** stops the updates. You can turn this off, or
change how often it updates, in
[Settings › Scoreboard](hyperdrive://open/settings/scoreboard).

To load the next set automatically when a set ends, use the [Stream queue](stream-queue.md).

## Several scoreboards

For several streams (or a stream plus a station), click **+ Scoreboard** at the right of
the Scoreboard Manager's tabs. Each scoreboard gets its own tab: double-click a tab (or
right-click it and pick **Rename scoreboard...**) to rename it. **−** removes the last scoreboard.

Layouts show scoreboard 1. To show another one, add `?scoreboardNumber=2` to the layout's
URL (see [Adding layouts to OBS](obs-setup.md#layouts-with-options-use-a-url)).

## Editing the scoreboard from a phone

The link under the buttons, `http://<address>:5500/scoreboard`, opens the scoreboard in any
browser on your network: handy for a producer, or a second screen. It's also the Scoreboard
section of the [web dashboard](web-pages.md#the-dashboard).

- Tap a side to give it a point. Each side has **−** below it to take one away, and every
  score change shows a toast with **Undo**.
- The line above the score says where the set stands (game 4, match point, final game).
  Once a side wins, **Load Next Set** takes you to the list of sets.
- The person button below a side opens its players: tag (pick one from the player
  database to fill in the rest), sponsor, characters and costumes, plus the side's name
  and color.
- On a phone, **Live** and **Up Next** at the bottom switch between the score and the
  sets. On a wider screen the sets are always on the right, and the keyboard works too:
  **Q** / **P** add a point to the left / right side, **Shift+Q** / **Shift+P** take one
  away and **S** swaps the sides.

## Related settings

In [Settings › Scoreboard](hyperdrive://open/settings/scoreboard):

- **Update the Loaded Set Automatically** (and how often, **Check Every**) / **Update the
  score automatically**: the Start.GG updates. Turn them off to stop them.
- **Default Best-of for Start.GG Sets**: for sets Start.GG doesn't give one.
- **Show the Best-of Preset Buttons**: off hides the 3, 5, 7 and 9 buttons, leaving the
  number box.
- **Fill in Characters When a Set Loads**: off, the characters you set stay.
- **Wait Before Loading a Tracked Stream's Next Set**: 0 loads it at once.
- **Players Can Change the Score**: players report game winners from the
  [stage strike](stage-strike.md) page.
- **Allow Gentleman's Pick**: off, the stage strike page has no Gentleman's Pick button.
- **Use Local Player Database Info**: takes socials, pronouns and location from
  your player database instead of Start.GG.
