# Lower third

The [Lower Third](hyperdrive://open/lower-third) tab puts cards with a title and a subtitle
on stream, through the `lower_third` layout: an announcement, what's up next, a guest's
name and role, a sponsor.

The tab is a list of lower thirds. **Add** makes a new row; everything about a lower third
is edited in its row, and saved as you go:

| | |
| - | - |
| **Title**, **Subtitle** | Its text. Either can be left empty |
| Picture | Click to pick a logo or an avatar from the [picture library](#picture-library), shown on its left. Right-click for none |
| **Channel** | The [channel](#channels) it's shown in |
| **Position** | Left, center or right of the bottom of the screen |
| **Style** | **Card**, **Solid** (filled with its color) or **Text Only** |
| Color | Its own color, instead of the [layout theme](layout-themes.md)'s accent color. Right-click to go back to the theme's |
| **Duration** | How many seconds it stays up. At 0 (**Until hidden**) it stays until you hide it |
| **Loop** | Whether it's in the [playlist](#playlist) |
| **Show** / **Hide** | Puts it on stream, or takes it off. Lit while it's up |
| ✕ | Deletes it |

Drag a row by its grip to reorder the list.

The top of the tab says what's on screen, and **Hide All** clears it. Editing a lower
third while it's up changes it on stream.

## Picture library

The pictures lower thirds can show are kept in a library, so the logos and avatars of an
event can be added ahead of time and then picked in one click. **Pictures...** at the
bottom of the tab opens it, as does a lower third's picture button: a grid of the
pictures, where clicking one picks it for that lower third.

**Add Pictures...** adds one or several image files (PNG, JPEG, WebP, GIF or SVG).
Right-click a picture to remove it from the library: lower thirds that had it lose it.
The pictures are copied to `user_data/lower_third` in HyperDrive's folder, and are there
every time it starts.

## Channels

One lower third can be up in each channel at the same time: showing another of the same
channel replaces the one there, and leaves the other channels alone. With only the `main`
channel, that's one lower third at a time. Lower thirds stacked in the same position
slide to make room for one that's shown, and to close the gap one leaves.

Add channels to show several at once, e.g. `sponsors` and `alerts` next to `main`. A
channel isn't a place on screen: two channels can both show a lower third on the left,
which then stack, and one channel's lower thirds can be in different positions.

**Channels...** opens [Settings › Lower Third Channels](hyperdrive://open/settings/lower-third),
where channels are added, renamed and deleted. Each has the position, style, color and
duration that lower thirds added to it start with: with more than one channel, **Add**
asks which one. The channels are kept in the settings, so they're there, set up the same,
every time HyperDrive starts. Renaming a channel keeps its lower thirds on it; deleting
one moves them to `main`.

A page of the layout shows every channel, or only one with `?channel=<name>` in its URL:
a scene can get only the sponsors', or two scenes different lower thirds in the same spot.
The link button next to a channel in the settings copies that channel's page link, to add
to OBS as its own browser source.

## Playlist

**Play Loop** shows the lower thirds with **Loop** checked one after the other, in the
list's order and over and over: sponsor reads, announcements, the schedule. Each is shown
in its own channel, for its own duration (8 seconds for one set to **Until hidden**).

The playlist stops when you click **Play Loop** again or **Hide All**, or show or hide a
lower third yourself in the channel its current one is in. Lower thirds in the other
channels can be shown and hidden while it plays.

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
list, is lit while it's on screen, and hides it when pressed again; with several channels
it shows which one the lower third is in. A key can also hide them all, hide one channel's
(lit while that channel shows something, which it names), or start and stop the playlist.

The [web dashboard](web-pages.md#the-dashboard) has a Lower Third section with the same
list, edited and shown from a browser. Its **Pictures** button and each lower third's
picture button open the [picture library](#picture-library), where pictures are also
added from that device (10 MB at most each) and removed. Its Channels panel adds, renames and deletes channels
like the settings do, hides a channel's lower third, and copies each channel's page link.

For other tools (Stream Deck's *Website* action, Bitfocus Companion…), right-click a row
and **Copy Toggle Link**, **Copy Show Link** or **Copy Hide Link**. The links are:

| Link | |
| - | - |
| `/lower-third/show?preset=<which>` | Shows one of the list, by its id (what the copied links use), its number in the list (from 1) or its title and subtitle as `Title — Subtitle` |
| `/lower-third/show?title=<text>&subtitle=<text>` | Shows any text, tokens included. Optional: `channel=<name>` (`main` without it), `seconds=<n>`, `position=left\|center\|right`, `style=default\|solid\|minimal`, `color=<rrggbb>`, `image=<URL or path from HyperDrive's folder>` |
| `/lower-third/toggle?...` | The same two, but hides it if it's the one on screen |
| `/lower-third/hide?...` | Hides that one if it's on screen. With only `channel=`, whichever is there; with nothing, all of them, and stops the playlist |
| `/lower-third/playlist` | Starts the playlist, or stops it. `/lower-third/playlist-on` and `/lower-third/playlist-off` do one or the other |
| `/lower-third` | What's on screen and the list: `{"active": {"<channel>": ...}, "playing", "presets": [...], "channels": [...], "images": [...]}`, each lower third as `{"id", "name", "title", "subtitle", "channel", "seconds", "position", "style", "color", "image", "loop"}` or `null` |

Each answers like `/lower-third`, or with an error and nothing changed: `404` for one that
isn't in the list, `400` when there's nothing to show. Over socket.io, emit `lower_third`
with `{"action": "show", "preset": 1}`. See [Remote control](remote-control.md).

## In OBS

Add `layout/lower_third/index.html` to OBS once (see [OBS setup](obs-setup.md)): it's
empty while no lower third is shown. `?channel=<name>` in its URL shows only that
[channel](#channels)'s.

For a player's or the commentators' names and socials, use the `socials` layouts instead.
