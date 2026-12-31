# Lower third

The [Lower Third](hyperdrive://open/lower-third) tab puts a card with a title and a
subtitle on stream, through the `lower_third` layout: an announcement, what's up next, a
guest's name and role.

- Type the **Title** and **Subtitle** (either can be left empty), then click **Show** or
  press Enter. Showing another one while one is up replaces it.
- **Duration**: how many seconds it stays up. At 0 (**Until hidden**) it stays until you
  click **Hide**.

Add `layout/lower_third/index.html` to OBS once (see [OBS setup](obs-setup.md)): it's
empty while no lower third is shown. `?position=center` or `?position=right` in its URL
moves the card from the bottom left.

For a player's or the commentators' names and socials, use the `socials` layouts instead.
