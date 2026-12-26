# Player list

The [Player List](hyperdrive://open/player-list) tab holds a list of players for the
`top_8`, `top_8_single_elim`, `top_8 - MTF`, `top_8 - StationSquare` and `top_n_list`
layouts: final standings, a top 8 graphic, or any list of players.

`top_8 - StationSquare` shows the winner's character art in a circle and the next seven
in rows with their flags, characters and record (`index.html` for double elimination,
`index_single_elim.html` for single). Its bottom bar has the Start.GG tournament's logo
on the left; put your series' logo in its folder as `series_logo.png` for the right.

## Filling it in

- **Load Tournament Standings** fills it with the event's final standings from Start.GG.
- Or fill it by hand: each slot works like a [scoreboard](scoreboard.md) player card.

| Option | What it does |
| - | - |
| **Number of Slots** (list icon) | How many places, e.g. 8 for a top 8 |
| **Players per Slot** (people icon) | 2 for a doubles top 8 |
| **Characters per Player** (gamepad icon) | How many characters each player shows |
| **Collapse All** / **Expand All** | Collapses every slot to its title, or shows every slot's players |

The eye button's menu has the list's other options, above the player fields to show:

| Option | What it does |
| - | - |
| **Show Scores** | Adds a score to each slot, beside its team name |
| **Start Slots Collapsed** | Slots open collapsed to their title. Off: they open as you left them |
| **Compact Players** | Folds every player's details away, keeping their tag, sponsor and characters |

## More than one list

The list isn't only for a top 8: it can hold groups, pools or any set of players. **+** at
the end of the tabs adds another list beside **Main**, with its own slots and options.
Double-click a list's tab to rename it; its **x** removes it. HyperDrive remembers the lists
and their names, not their players.

The layouts show the main list. Add `?list=` with a list's name or number (in its tab's
tooltip) to a layout's URL to show that one, e.g. `top_n_list/index.html?list=Pool A`.
Layouts of your own find it under `player_lists` (see `HD.playerList()`).

## Collapsing slots

The chevron at the start of a slot collapses it to its title: its place, team name and score,
which you can still edit. A slot with no team name shows its players' tags in grey. Each
player's own chevron folds away their details. HyperDrive remembers which slots and players
are folded for next time.

## Results text

**Generate Descriptive Text for Results** writes the results as text, e.g. to post on
social media. The **Simple** tab picks what's included (date, game, bracket link, seeds,
characters, Twitter…) and adds text at the top and bottom; the **Template** tab lets you
edit the **Header**, **Each Placement**, **Each Player** and **Footer** templates.

In a template, `{name}` is replaced by the value. A part in `[[ ]]` is only shown when every
value in it is filled in, e.g. `[[ ({twitter})]]`. **Copy Text** copies the result, and
**Reset Templates** goes back to the defaults.
