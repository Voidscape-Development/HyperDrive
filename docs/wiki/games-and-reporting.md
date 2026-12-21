# Games and reporting

Each scoreboard keeps track of the set's games: who won each one and with which
characters (and on which stage, for games with stages). Under the score on the
[Scoreboard](scoreboard.md) there's a square per game, and a **Games** button.

The score and the games follow each other: raising a team's score gives it the next game,
and setting a game's winner changes the score. The characters on the scoreboard are filled
in for each game as it's won.

## Editing games

- **Click a game square** to open that game: click a team to make it the winner (or
  press **1** or **2**), and change the characters. The arrows, or **←** and **→**, go
  to the other games. The game being played shows the characters on the scoreboard in
  italics until it's won.
- **Click Games** to see every game at once, with the score after each one. The game
  being played is highlighted, and games the set won't need are greyed out. **1** and
  **2** pick the winner of the game being played.
- **Right-click a game square** to set its winner (or a draw, or *Not played*) without
  opening anything.
- Clicking a character opens the character grid.
- **☰ › Clear games**, in the Games pop-up, empties every game's result, stage and
  characters.

Stages are set by [stage strike](stage-strike.md), or in a game's pop-up for games with
stages.

Layouts get the games in `score.N.games` (see [Making layouts](making-layouts.md)).

## Reporting the set to Start.GG

HyperDrive can report the set, with its games, characters and stages, to Start.GG. This
needs a Start.GG API token from an account that's an **admin of the tournament**:

1. On Start.GG, open **Developer Settings** and create a token.
2. Paste it in [Settings › API keys](hyperdrive://open/settings/api-keys), under
   *Start.GG token*.
3. Click **Games**, then **☰ › Check Start.GG token** to make sure it works.

Then, with a set loaded from Start.GG:

- When a game's winner takes the set, its pop-up offers to **Report to Start.GG**.
- The Games pop-up's button says what it reports, e.g. **Report 3–1 · Tweek wins**
  (**Ctrl+Enter**). Until the set is won it reads **Report when the set ends**, greyed out.
  When it's greyed out, pointing at it says why reporting isn't possible yet, e.g. when the set's bracket hasn't started on
  Start.GG.
- Its **☰** menu has the rest:

| Item | What it does |
| - | - |
| **Send Games Now** | Sends the games so far without ending the set (when games aren't sent as they're played) |
| **Retry** | Sends the last request to Start.GG again, after an error |
| **Check Start.GG Token** | Checks the token in Settings works |
| **Reset set on Start.GG** | Resets the set on Start.GG so it can be reported again. Sets that depend on it are reset too. The games here are kept |

Without a token, or without a set from Start.GG, the report buttons aren't shown.

To report sets that aren't on a scoreboard, or let players report their own sets for an
admin to approve, see [Web reporting](web-reporting.md).

## Reporting settings

In [Settings › Start.GG reporting](hyperdrive://open/settings/startgg-reporting):

- **Send Each Game to Start.GG as It's Played**: viewers can follow the set on Start.GG.
  Otherwise the games are sent when the set is reported.
- **Mark Loaded Sets as In Progress**: when they're loaded on a scoreboard.
- **Ask Before Reporting a Set**.

> The token is saved in plain text in `user_data/settings.json`. Don't share that file.
