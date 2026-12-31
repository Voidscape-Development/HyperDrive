# Lower third

A card with the title and subtitle typed in HyperDrive's Lower Third tab
(`lower_third.active`): an announcement, what's up next, a guest's name and
role. It slides in when **Show** is clicked, and out on **Hide** or when its
duration is up.

Tokens in the text are filled in from the state, and follow it: `{p1}`,
`{p2}`, `{score1}`, `{score2}`, `{phase}`, `{match}`, `{best_of}`,
`{tournament}`, `{event}`, `{c1}`, `{c2}`, or any path in `score`,
`tournamentInfo` and `commentary` (`{tournamentInfo.hashtag}`). The players
and the set are those of the scoreboard in `?scoreboardNumber=` (1 by
default).

`index.html` is the only page. Add it once to each scene that should show
lower thirds: it's empty while none is shown.

## Settings

Set them in this folder's `settings.json`, or in the page's URL
(`index.html?position=center`).

| Setting | Default | |
| - | - | - |
| `position` | `"left"` | `"left"`, `"center"` or `"right"`, along the bottom |
