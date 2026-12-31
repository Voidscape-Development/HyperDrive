# Lower third

The [Lower Third](hyperdrive://open/lower-third) tab puts a card with a title and a
subtitle on stream, through the `lower_third` layout: an announcement, what's up next, a
guest's name and role.

- Type the **Title** and **Subtitle** (either can be left empty), then click **Show** or
  press Enter. Showing another one while one is up replaces it.
- **Duration**: how many seconds it stays up. At 0 (**Until hidden**) it stays until you
  click **Hide**.

## Presets

**Save as Preset** keeps the title, subtitle and duration typed in the list on the right.
Click a preset to put it back in the fields, double-click it to show it right away, and
**Delete Preset** removes the selected one.

## Tokens

Text in braces is filled in by the layout from what HyperDrive knows, and follows it while
the lower third is up: `{p1} vs {p2}` with `{phase} · {match}` under it always shows the set
on the scoreboard. The **{ }** button inserts one where you're typing.

| Token | |
| - | - |
| `{p1}`, `{p2}` | The players on the [scoreboard](scoreboard.md) (the team's name in doubles) |
| `{score1}`, `{score2}` | Their scores |
| `{phase}`, `{match}`, `{best_of}` | The set's phase, round and "Best of 5" |
| `{tournament}`, `{event}` | From the [tournament info](tournament-info.md) |
| `{c1}`, `{c2}` | The [commentators](commentary.md) |

A token with no value shows nothing. `?scoreboardNumber=2` in the layout's URL takes the
set from scoreboard 2. Layout makers can use any path of the
[layout data](making-layouts.md#whats-in-the-data), e.g. `{tournamentInfo.hashtag}`, within
`score`, `tournamentInfo` and `commentary`.

## In OBS

Add `layout/lower_third/index.html` to OBS once (see [OBS setup](obs-setup.md)): it's
empty while no lower third is shown. `?position=center` or `?position=right` in its URL
moves the card from the bottom left.

For a player's or the commentators' names and socials, use the `socials` layouts instead.
