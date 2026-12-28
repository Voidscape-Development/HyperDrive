# Tournaments

HyperDrive pulls tournament data from **Start.GG**. Loading an event
fills in the scoreboard's sets, the players and their seeds, the bracket and the stream
queue.

## Loading an event

1. Click [Load tournament](hyperdrive://open/set-tournament) in the top bar.
2. Paste one of:
   - the tournament's link, e.g. `https://www.start.gg/tournament/genesis-x`
   - an event's link (that event is selected for you)
   - a Start.GG short link
   - the tournament's slug, e.g. `genesis-x`
3. Pick the event in the list and press **Load Event**. The events are grouped into in
   progress, upcoming and completed, each with its game, entrants, start date and whether
   it's online or offline. The left side narrows the list down by text, status or game.

The game is selected from the event. The top bar then shows the tournament and event; click
it for **Repull Entrants**, **Load a different tournament…** and **Unload Tournament**, with
the tournament's events listed below them: click one to switch to it.

## Players who registered late

The players are pulled when the event is loaded. **Repull Entrants**, in the tournament's
menu in the top bar, pulls them again, for the ones who registered after. Players already pulled are updated, not removed.

## Completed sets

**Completed Sets** in the top bar pulls the sets that just finished, for the
`completed_sets` layouts (a ticker, a list, a column, a scrolling list or cards of recent
results, and an alert when a set is an upset). ⟳ next to it pulls them now. Click it and
check **Auto Pull** to pull them periodically; the interval (60 seconds by default) is
**Pull Completed Sets Every** in [Settings › General](hyperdrive://open/settings/general). The bar shows when the next pull
is.

## Using the data

| To… | Use |
| - | - |
| Put a set on the scoreboard | **Load a set…** on the [Scoreboard](scoreboard.md) |
| Follow a stream or a station | **Track a stream or station…** on the [Scoreboard](scoreboard.md) |
| Load the next streamed set automatically | [Stream queue](stream-queue.md) |
| Show the bracket | [Bracket](bracket.md) |
| Show the final standings (top 8) | [Player list](player-list.md) |
| Show the tournament's name, logo and date | [Tournament info](tournament-info.md) |
| Report results back to Start.GG | [Games and reporting](games-and-reporting.md) |

## Without a tournament

Everything works by hand too: type players on the scoreboard, build a bracket in the
[Bracket](bracket.md) tab, and seed players in the [Seed editor](player-database.md#seeds).
