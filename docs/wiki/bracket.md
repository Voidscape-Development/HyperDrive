# Bracket

The [Bracket](hyperdrive://open/bracket) tab shows brackets on stream: Start.GG phase
groups, or brackets you build yourself. It supports double elimination, single elimination,
round robin and swiss.

## The layout of the tab

- **The header** shows the [channel](#channels) tabs, the channel's phase as its title (click it
  to show another phase), the people button for the phases and players window, and on the right
  the **Start.GG** button: where the bracket comes from, and loading it.
- **The bar under it** is what goes on stream: the channel's **Top** N, **Projected** and
  the [focus](#bracket-focus).
- **Over the bracket**, bottom right: **Update Sets** and **Auto Update** (once a Start.GG
  phase group is loaded), then zoom out, zoom in and **Fit**. Bottom left, when sets have
  players placed by hand: **Clear Manual Changes**.

## Loading a bracket from Start.GG

With a [tournament](tournaments.md) loaded, click the **Start.GG** button in the header:

1. Pick the **Phase** (e.g. *Top 8*), and its **Phase Group** when it has more than one.
2. Click **Load**. The group's players and sets are loaded, and shown on this channel in
   place of the group loaded on it before (which is kept while another channel shows it,
   or a phase built here takes seeds from it).
   Loading it again reloads it.

Once it's loaded, **Update Sets** in the bracket's bottom right corner updates the results
without reloading the players. **Auto Update**, next to it, does it periodically as the
bracket progresses, and counts down to the next update; the interval is in
[Settings › General](hyperdrive://open/settings/general). If the phase group itself changed
on Start.GG (players added, removed or replaced, reseeded, or sets rewired), either one loads it again.

Results come from Start.GG. Changes you make here only change what's shown on stream.

## Building a bracket by hand

Click the people button (or the phase title, then **Phases and players...**) to open the phases and players
window, then **New Phase**:

| Option | What it does |
| - | - |
| **Name**, **Type** | The phase's name, and double elimination, single elimination, round robin or swiss |
| **Starting in Losers** | How many of the last seeds start on the losers side |
| **Grand Final Reset**, **3rd place match** | Extra sets |
| **Players Going On** | How many players go on to another phase instead of playing to a champion. The bracket shows an arrow out of the sets they go on from, with the phase that takes them |
| **Seeds** | The players, in seed order. ▲ ▼ move them |
| **Take from phases…** | Seeds this phase with the top players of other phases (e.g. pools), spread out so players from the same pool don't meet early |
| **Player List Order** | Seeds it with the player list, in its order |
| **Rebuild Bracket** | Builds the bracket again from the seeds, clearing its results |
| **Pair Next Round** (swiss) | Pairs the next round from the standings, avoiding rematches |

**Players** edits the player list. Double-click a set in the bracket to enter its score, or
right-click it to set its winner, clear its result or focus the layout on it. Drag a player
onto another slot to swap them, and double-click a round's name to rename it.

## What goes on stream

- **Top**: only sends the sets of players who can still finish in the top N, e.g. a top 8
  out of a bigger bracket.
- **Projected**: sets not played yet show the players projected by seeding, like Start.GG's
  projected bracket.
- **Clear Manual Changes** (over the bracket, when there are some): puts back the players
  the bracket gives each set, undoing players placed by hand.
- **Fit** zooms the view to the whole bracket.

## Channels

Each tab of the bracket is a *channel*: it shows one phase on its own, e.g. a pool bracket
on one screen and top 8 on another. **+** adds a channel; right-click a tab to rename or
remove it (removing one asks whether the Start.GG group only it shows goes too). With more
channels than fit, the tabs scroll and a ▾ button lists them all.

Layouts show the `main` channel. Add `?channel=<name>` to a layout's URL to show another one.

## Bracket focus

`layout/bracket_focus` zooms to part of the bracket and follows the action. **Focus** picks
what it shows, one mode at a time; the setting of the mode in use shows next to it. What the
layout shows now is in the header, next to the Start.GG button. How it looks (its sets, lines, round names,
caption and camera) is the **Bracket Focus** section of the [layout theme](layout-themes.md),
with the theme's colors and gradients.

| Mode | What it does |
| - | - |
| **Whole** | Shows everything |
| **Selected** | Zooms to the sets and rounds you Ctrl+click, and highlights them. **Unselect** clears them |
| **Round** | Zooms to a round; ◀ ▶ step through the rounds |
| **Side** | **Winners** zooms to the winners side and the grand final, and dims the losers side; **Losers** zooms to the losers side and dims the rest. **Losers** is off for brackets without a losers side |
| **Player** | Zooms to every set of the player you pick |
| **Follow** | Keeps zooming to the set on a **Scoreboard** |
| **Tour** | Shows the whole bracket, then each round in turn, over and over, **Each Step** seconds; ◀ ▶ skip steps |

The sets in focus are outlined with a glow. To show some modes without it (e.g. a whole side, where every set would glow), turn off that mode's **Focus Glow** in [Layout themes](layout-themes.md), under Bracket. Each mode can also have a glow color of its own (**Own Color**), otherwise it's the theme's **Focus Highlight** color.

The focus can also be driven from a phone at `/bracket-focus-app` (see
[Web pages](web-pages.md)) or a [Stream Deck](stream-deck.md).

## Layouts

| Layout | Shows |
| - | - |
| `bracket/index.html`, `index_expanded.html` | The bracket |
| `bracket/winners_only.html`, `losers_only.html` | One side |
| `bracket/round_robin.html`, `standings.html` | Round robin and swiss |
| `bracket_ultimate/` | A bracket with character art |
| `bracket_focus/` | The zooming bracket |

The bracket's colors and options are in [Layout themes](layout-themes.md), under Bracket and
Standings.

With [HyperDrive Companion](https://github.com/Voidscape-Development/HyperDrive-Companion), the
OBS plugin, a **HyperDrive Bracket Focus** source shows the same bracket and focus drawn by OBS
itself, without a browser, for the smoothest camera. HyperDrive places the bracket for it
(`bracket.channels.<channel>.placement`, see
[docs/layout-data.md](https://github.com/Voidscape-Development/HyperDrive/blob/main/docs/layout-data.md)).
