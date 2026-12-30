# Display controls

The [Display Controls](hyperdrive://open/display-controls) tab turns layouts on and off.
Off plays the layout's hide animation (its show animation backwards, unless the layout has
its own), on plays its show animation again. What's off stays off when HyperDrive restarts
or OBS reloads the source.

It's an alternative to hiding sources in OBS: the layout animates out instead of
disappearing. It's also in the [web dashboard](web-pages.md#the-dashboard).

## Layouts and groups

- **Layouts**: every page in a layout folder (e.g. `scoreboard`) is turned on and off
  together. **Look for New Layout Folders** refreshes the list. **+** › **Add a Layout
  Folder...** adds layouts kept outside of `layout/` (a layout folder, or a folder of them
  such as `layout-IG`): they stay where they are, listed under **Added Layouts**, and the same menu removes them.
  Links, the web dashboard and the Stream Deck control them like any other layout. Layouts
  go by their folder's name, so two folders with the same name are turned on and off
  together.
- **Groups**: add `?display=<group>` (or several, `?display=main,top8`) to a layout's URL in
  OBS, and that page is also turned off with its group. Groups show up once a page using
  them is open, or add one with **+ Group**.

Each layout and group is a tile: click it to show or hide it. A highlighted tile with an
eye is shown, an outlined one with a crossed eye is hidden. A page is shown while its
folder and all of its groups are on. **Show All** and **Hide All** turn everything on or
off, and the filter narrows the tiles.

## Controlling it from other tools

The [Stream Deck plugin](stream-deck.md) has a Display Controls action that lights up while
its layout is shown.

For other tools (Stream Deck's *Website* or *API Ninja* actions, Bitfocus Companion…),
click a tile's link button and **Copy Toggle Link**, **Copy Show Link**, **Copy Hide Link** or
**Copy State Link**. A group's menu also has **Copy Layout URL Parameter** (its
`?display=<group>`) and **Remove Group**. Right-click outside the tiles for the links that
show or hide everything. The links are:

| Link | |
| - | - |
| `/display/folder/<folder>/<action>` | A layout folder |
| `/display/group/<group>/<action>` | A group |
| `/display/all/<action>` | Everything |
| `/display/folder/<folder>`, `/display/group/<group>` | Whether it's shown, e.g. to light a button |
| `/display/state` | Every folder and group |

`<action>` is `show`, `hide` or `toggle`. See [Remote control](remote-control.md) for the
socket.io events.
