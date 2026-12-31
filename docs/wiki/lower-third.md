# Lower third

The [Lower Third](hyperdrive://open/lower-third) tab puts a card with a title and a
subtitle on stream, through the `lower_third` layout: an announcement, what's up next, a
guest's name and role.

- Type the **Title** and **Subtitle** (either can be left empty), then click **Show** or
  press Enter. Showing another one while one is up replaces it.
- **Duration**: how many seconds it stays up. At 0 (**Until hidden**) it stays until you
  click **Hide**.

## Presets

**Save as Preset** keeps the title, subtitle and duration typed in the list on the right
(its checkbox is for the [playlist](#playlist)).
Click a preset to put it back in the fields, double-click it to show it right away, and
**Delete Preset** removes the selected one.

## Playlist

**Play Presets** shows the checked presets one after the other, in the list's order and
over and over: sponsor reads, announcements, the schedule. Each stays for its own duration;
one saved as **Until hidden** stays for the tab's duration instead, or 8 seconds when that
is **Until hidden** too. Uncheck a preset to leave it out.

The playlist stops when you click **Play Presets** again, **Hide**, or show a lower third
yourself (from the tab, a link or a Stream Deck key).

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

## Links and the Stream Deck

The [Stream Deck plugin](stream-deck.md) has a Lower Third action: a key shows a preset or
what's typed in the tab, is lit while it's on screen, and hides it when pressed again.
A key can also hide whichever is up, or start and stop the playlist.

The [web dashboard](web-pages.md#the-dashboard) has a Lower Third section that does what
the tab does, from a browser: its text is typed there, the presets and the playlist are
HyperDrive's.

For other tools (Stream Deck's *Website* action, Bitfocus Companion…), right-click a preset
and **Copy Toggle Link**, **Copy Show Link** or **Copy Hide Link**. The links are:

| Link | |
| - | - |
| `/lower-third/show?preset=<preset>` | Shows a preset, by its number in the list (from 1) or its name as listed |
| `/lower-third/show?title=<text>&subtitle=<text>&seconds=<n>` | Shows any text, tokens included. Without `seconds`, for the tab's duration |
| `/lower-third/show` | Shows what's typed in the tab |
| `/lower-third/toggle` | The same three, but hides it if it's the one on screen. Without a preset or text, hides whichever is up |
| `/lower-third/hide` | Hides the one on screen, and stops the playlist |
| `/lower-third/playlist` | Starts the playlist, or stops it. `/lower-third/playlist-on` and `/lower-third/playlist-off` do one or the other |
| `/lower-third` | What's on screen and the presets: `{"active": {"title", "subtitle"} or null, "playing", "presets": [{"name", "title", "subtitle", "seconds", "loop"}]}` |

Each answers like `/lower-third`, or with an error and nothing changed: `404` for a preset
that doesn't exist, `400` when there's nothing to show. Over socket.io, emit `lower_third`
with `{"action": "show", "preset": 1}`. See [Remote control](remote-control.md).

## In OBS

Add `layout/lower_third/index.html` to OBS once (see [OBS setup](obs-setup.md)): it's
empty while no lower third is shown. `?position=center` or `?position=right` in its URL
moves the card from the bottom left.

For a player's or the commentators' names and socials, use the `socials` layouts instead.
