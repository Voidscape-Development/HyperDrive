# Layout themes

A layout theme is the colors, fonts and display options the layouts share, so you can change
the look of every layout at once without editing them, and switch or share whole looks.

Open it from ☰ › [Layout themes](hyperdrive://open/layout-themes). Your themes and the
built-in ones are listed on the left; click one to use it. The theme's options are in the
middle, in sections, and a **Preview** on the right draws a scoreboard, bracket, stage
strike, stream queue, standings or versus screen in the theme as you change it (click a
small one under it to see it big). It's an approximation: your layouts in OBS update live too.

Hover an option, or tab to it, and the preview points at what it changes: it's outlined and
the rest is dimmed. If another preview shows it better (e.g. a stage strike option while the
scoreboard is shown), the preview switches to it until the mouse moves on. An option that's
off, or that the preview doesn't draw, says so. Turn this off with **Point at what an option
changes** under the preview.

## Built-in themes

**Default** leaves every layout looking as it was made. The others give all the layouts a
shared look to get started quickly:

| Theme | Look |
| - | - |
| Esports Neon | Dark purple with neon cyan and magenta, gradients, square corners, UPPERCASE, quick animations |
| Clean Minimal | Slate and soft indigo, rounded corners, text as typed, calmer animations |
| Classic Broadcast | Navy and gold, a TV sports look in Roboto Condensed and UPPERCASE |
| Daytime | Light backgrounds with dark text and blue highlights, rounded corners |
| Crimson | Dark warm red, Saira Condensed and UPPERCASE |
| Inferno | Charcoal with orange and amber, square corners, UPPERCASE, quick animations |
| Espresso | Warm brown and caramel in Roboto Condensed and UPPERCASE |
| Abyss | Deep sea teal with an orange second team, rounded corners |
| Glacier | Deep blue with icy cyan, rounded corners, calmer animations |
| Frost | Muted arctic blue-grey, flat colors, calmer animations |
| Pitch | Turf green with lime and yellow in Roboto Condensed and UPPERCASE |
| Voltage | Near-black with electric lime, square corners, UPPERCASE, quick animations |
| Arcade | Phosphor green and amber on black, square corners, UPPERCASE, quick animations |
| Blackout | Black and white with one red, square corners, UPPERCASE, no gradients |
| Dusk | Charcoal with soft violet and pink, rounded corners, calmer animations |
| Royal | Deep purple and gold, UPPERCASE |
| Sunset | Magenta fading to plum with coral and gold, very rounded corners |
| Rosé | Light blush pink with raspberry, in Roboto |
| Sakura | Light pink with raspberry and violet, rounded corners |
| Sage | Light green-grey with deep green and amber, rounded corners |

Those sixteen have an application theme of the same name in
[Settings › Appearance](hyperdrive://open/settings/appearance), so HyperDrive's window can
match the layouts.

They only change colors, fonts, corners and animations, never what the layouts show
(avatars, seeds, pronouns, flags...), so switching between them never hides anything.

## Making your own theme

Built-in themes stay as they are: change any option of one and HyperDrive makes it your own
copy (e.g. *Esports Neon (custom)*) and switches to it, with **Undo** to go back. **Customize
a copy** does the same without changing anything, and **+** or **Duplicate** start a new
theme from the one in use. Changes are saved and sent to the layouts as you make them, so you
can watch them in OBS.

**Use this theme's colors, fonts and corners in layouts**, at the top, decides whether the
layouts take the theme's colors and corners at all. While it's off, the options that need it
are dimmed and each layout keeps its own colors and corners; the font, text case and outline,
what's shown and the animations still apply.

**Base Color**, under it, works the theme's colors out from one you pick: it becomes the
primary color and team 1, its opposite is team 2, and the backgrounds, lines and text are
tinted with it, dark or, with **Light Theme** checked, light. Fonts, corners and what's shown
stay as they are, and every color can still be changed after.

**Find an option in any section** (Ctrl+F) leaves only the options that match. A dot before
an option means it isn't at its default; ↶ next to it puts the default back.

| Section | What it changes |
| - | - |
| General | The primary, secondary and text colors, the background (a color or a gradient), the font, the text case and corner roundness |
| Animations | Whether changes animate, and how fast |
| Teams | Each team's color and score text color |
| Player chips | What the boxes with a player's name show (pronouns, seed, socials, flags, avatar, the losers [L] badge) and their colors |
| Bracket | What the bracket layouts show: avatars, characters, flags, seeds, round names, set letters, and the bracket focus layout's highlight, dimming, zoom and caption. The **Focus Glow** table turns the outline and glow around the sets in focus on or off for each focus mode (Ctrl+click selection, round mode, winners/losers side, player's run, followed set, tour), and its **Color** is the **Focus Highlight** or that mode's **Own Color** |
| Bracket Focus | The bracket focus layout's design, shared with HyperDrive Companion's native Bracket Focus source in OBS. **Sets**: how much a loser darkens, struck through or italic; the winner with a bar, a check mark or its name in the winner highlight; the score's side, width and size; sets being played marked with a red dot or edge; the sponsor tag's color (or hidden) and what's between it and the name; long names squeezed or cut with "…"; seeds as `1`, `#1` or a badge, left or right; avatars, flags and logos' shape and size; a background of their own for the winners and losers sides. **Text and Shadows**: text size, the names' and scores' fonts, weight, letter spacing, shadow strength, and a color or gradient of their own for the names and the scores. The round names' and the caption's text take a color or gradient too. **Lines**: square or rounded elbows or straight, their width, colors of their own out of decided and undecided sets, the latter dashed. **Round Names** and **Arrow Labels**: colors, size, font, corners, and where the focus highlight goes on a round in focus. **Pool Standings**: the columns' order, shaded rows, a color for the top. **Focus Caption**: any of 8 places along the edges (the camera keeps that side free), its margin, accent, shape, padding, size, opacity and colors. **Camera**: the room around what's in focus, a minimum zoom, and how it moves |
| Standings | The standings' columns (game difference, points, Buchholz) and how many players at the top are highlighted |
| Stage strike, Stream queue | Those layouts' options |
| Versus | Custom sponsor colors on versus screens |

**Layout Default** (e.g. for the font or text case) means each layout keeps its own.

## Fonts

A font option shows the font chosen, in that font. Click it to choose another: fonts are
listed by where they're from, each drawn in its own face, with a search, and a sample (type
your own text in it) of the one selected.

| Fonts | In layouts |
| - | - |
| **Included** with HyperDrive | Work on any computer, with nothing to install |
| **Added** by you with **Add Font File…** (`.ttf` or `.otf`, kept in `user_data/fonts`) | The same, and they're sent with the theme when you export it |
| **System**: the ones installed on this computer | Only show where they're installed: on another computer running OBS, layouts use their own font instead. The option is marked ⚠ |

**Style**, for the theme's font, picks one of the font's weights, and **Italic**. **Automatic**
leaves the weights to each layout. A weight becomes the layouts' normal weight and their bold
text gets as much heavier, so names and scores still stand out. The bracket focus fonts have
their weight options next to them instead.

A font from a theme someone shared that isn't on this computer is marked in red and listed
as **Not Available**: add its file, or pick another.

An option with **Own…** (a color or corners of its own) only applies once switched on: off,
it follows the rest of the theme.

A background that can be a gradient (**Gradient** checked) takes a second color, a direction
and a **%**: where the two colors meet, from the first color's side. 50% is an even blend;
lower keeps the first color close to its side, higher spreads it further across.

## Sharing themes

- **Export…** saves the theme in use to a file, with the font files you added that it uses.
- **Import…** loads a theme someone shared, and adds its fonts to yours.
- ✎ next to the name renames your theme, and ⊗ deletes it. Right-click a theme in the list
  for the same.

Themes are saved in `user_data/layout_themes.json`.

## Switching from a Stream Deck or OBS

The **Layout Theme** action of the [Stream Deck plugin](stream-deck.md) switches to a theme, or
to the next or previous one, and HyperDrive Companion has hotkeys and automation actions for it.
Other tools can open `/layout-theme/<name>` (or `/layout-theme/next`, `/layout-theme/previous`)
on the web server: see [Remote control](remote-control.md).

## For layout makers

The theme in use is sent to the layouts as `layout_theme`, with ready-to-use CSS custom
properties. See [Making layouts](making-layouts.md).

> Looking for the colors of HyperDrive's own window? That's
> [Settings › Appearance](hyperdrive://open/settings/appearance).
