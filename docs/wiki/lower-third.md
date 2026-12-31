# Lower third

The [Lower Third](hyperdrive://open/lower-third) tab puts cards with a title and a subtitle
on stream, through the `lower_third` layout: an announcement, what's up next, a guest's
name and role, a sponsor.

The tab is a list of lower thirds. **Add** makes a new row; everything about a lower third
is edited in its row, and saved as you go:

| | |
| - | - |
| **Title**, **Subtitle** | Its text. Either can be left empty |
| Picture | Click to pick a logo or an avatar shown on its left, right-click to remove it |
| **Position** | Left, center or right of the bottom of the screen |
| **Style** | **Card**, **Solid** (filled with its color) or **Text Only** |
| Color | Its own color, instead of the [layout theme](layout-themes.md)'s accent color. Right-click to go back to the theme's |
| **Duration** | How many seconds it stays up. At 0 (**Until hidden**) it stays until you hide it |
| **Loop** | Whether it's in the [playlist](#playlist) |
| **Show** / **Hide** | Puts it on stream, or takes it off. Lit while it's up |
| ✕ | Deletes it |

Drag a row by its grip to reorder the list.

One lower third can be up in each position at the same time: showing another in the same
position replaces the one there, and leaves the other positions alone. The top of the tab
says what's on screen, and **Hide All** clears it. Editing a lower third while it's up
changes it on stream.

## Playlist

**Play Loop** shows the lower thirds with **Loop** checked one after the other, in the
list's order and over and over: sponsor reads, announcements, the schedule. Each is shown
in its own position, for its own duration (8 seconds for one set to **Until hidden**).

The playlist stops when you click **Play Loop** again or **Hide All**, or show or hide a
lower third yourself in the position its current one is in. Lower thirds in the other
positions can be shown and hidden while it plays.

## Tokens

Text in braces is filled in by the layout from what HyperDrive knows, and follows it while
the lower third is up: `{p1} vs {p2}` with `{phase} · {match}` under it always shows the set
on the scoreboard. The **{ }** button inserts one in the text you last typed in.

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

The [Stream Deck plugin](stream-deck.md) has a Lower Third action: a key shows one of the
list, is lit while it's on screen, and hides it when pressed again. A key can also hide
them all, or start and stop the playlist.

The [web dashboard](web-pages.md#the-dashboard) has a Lower Third section with the same
list, edited and shown from a browser. Pictures are picked in HyperDrive.

For other tools (Stream Deck's *Website* action, Bitfocus Companion…), right-click a row
and **Copy Toggle Link**, **Copy Show Link** or **Copy Hide Link**. The links are:

| Link | |
| - | - |
| `/lower-third/show?preset=<which>` | Shows one of the list, by its id (what the copied links use), its number in the list (from 1) or its title and subtitle as `Title — Subtitle` |
| `/lower-third/show?title=<text>&subtitle=<text>` | Shows any text, tokens included. Optional: `seconds=<n>`, `position=left\|center\|right`, `style=default\|solid\|minimal`, `color=<rrggbb>`, `image=<URL or path from HyperDrive's folder>` |
| `/lower-third/toggle?...` | The same two, but hides it if it's the one on screen |
| `/lower-third/hide?...` | Hides that one if it's on screen. With only `position=`, whichever is there; with nothing, all of them, and stops the playlist |
| `/lower-third/playlist` | Starts the playlist, or stops it. `/lower-third/playlist-on` and `/lower-third/playlist-off` do one or the other |
| `/lower-third` | What's on screen and the list: `{"active": {"left", "center", "right"}, "playing", "presets": [...]}`, each lower third as `{"id", "name", "title", "subtitle", "seconds", "position", "style", "color", "image", "loop"}` or `null` |

Each answers like `/lower-third`, or with an error and nothing changed: `404` for one that
isn't in the list, `400` when there's nothing to show. Over socket.io, emit `lower_third`
with `{"action": "show", "preset": 1}`. See [Remote control](remote-control.md).

## In OBS

Add `layout/lower_third/index.html` to OBS once (see [OBS setup](obs-setup.md)): it's
empty while no lower third is shown. `?position=left`, `center` or `right` in its URL
shows only that position's, for a scene where the others would cover something.

For a player's or the commentators' names and socials, use the `socials` layouts instead.
