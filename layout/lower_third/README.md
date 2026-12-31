# Lower third

A card with the title and subtitle typed in HyperDrive's Lower Third tab
(`lower_third.active`): an announcement, what's up next, a guest's name and
role. It slides in when **Show** is clicked, and out on **Hide** or when its
duration is up.

`index.html` is the only page. Add it once to each scene that should show
lower thirds: it's empty while none is shown.

## Settings

Set them in this folder's `settings.json`, or in the page's URL
(`index.html?position=center`).

| Setting | Default | |
| - | - | - |
| `position` | `"left"` | `"left"`, `"center"` or `"right"`, along the bottom |
