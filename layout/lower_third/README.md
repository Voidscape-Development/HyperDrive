# Lower third

The lower thirds shown from HyperDrive's Lower Third tab: an announcement,
what's up next, a guest's name and role, a sponsor. One can be on screen in
each channel (`lower_third.active.<channel>`), each animating in when it's
shown, and out when it's hidden or its duration is up. Those of different
channels in the same position stack, and slide to make room for one that's
shown and to close the gap one leaves.

Each has a title and a subtitle, and optionally:

- a position: `left`, `center` or `right`
- a picture (`image`), on its left
- a style, one of `lower_third.styles` by its id: what it's filled with, its
  colors, accent bar, corners, font, picture shape and animation (slide,
  fade, wipe or pop). `default` (a card), `solid` (filled with its accent
  color) and `minimal` (only the text) are always there; the others are made
  in the Lower Third tab's Styles
- a color of its own (`color`), instead of its style's accent color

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
(`index.html?channel=sponsors`).

| Setting   | Default |                                                                                                                  |
| --------- | ------- | ---------------------------------------------------------------------------------------------------------------- |
| `channel` | `"all"` | `"all"`, or the name of the only channel to show, e.g. `sponsors` for a scene that should only get the sponsors' |
