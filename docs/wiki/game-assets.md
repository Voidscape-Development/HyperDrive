# Game assets

Game assets are each game's character icons, portraits and stages. They're what lets you
pick characters on the scoreboard and what the layouts show.

## Downloading assets

Open ☰ › [Download assets](hyperdrive://open/download-assets). Games you have packs for
are listed first. The search box finds games and packs by name or description, and
**Installed** and **Updates** narrow the list.

Pick a game, tick the packs you want, and click **Download**. Each pack lists its size,
whether it includes stage and eyesight data, a description and its credits (hover over a
pack to read them in full). A game's *Base files* hold its characters and stages: every
other pack needs them, so they're added for you when you pick a pack of a game you don't
have yet. You can tick packs of several games before downloading.

Up to three packs download at a time, while finished ones unpack, in the **Downloads** panel at the bottom of the window,
with their progress and time left. Cancel one with ✕, or try a failed one again with
**Retry**. HyperDrive stays usable meanwhile, and downloads keep going if you close the
window.

A pack with a newer version shows **Update available** and an **Update** button.
**Review Updates** lists every update with its size, to untick any you'd rather skip
before updating. ⋯ on an installed pack opens its folder or removes it.

When a pack you have has an update, ☰ › **Download Assets** gets a badge.
Without a connection, the window shows the packs you already have.

Packs go in `user_data/games/<game>/`. The assets come from the community
[StreamHelperAssets](https://github.com/joaorb64/StreamHelperAssets/) database: to add a
game or fix a character, contribute there.

## Copying a pack and editing eyesights

A pack's *eyesights* are where each character's eyes are in its images: the layouts center
on them. To change them, or to keep a version of a pack of your own, open ☰ ›
[Asset Pack Editor](hyperdrive://open/asset-pack-editor) and pick the game and the pack.

- **Copy Pack...** copies the pack as a pack of its own, in `user_data/games/<game>/<name>/`.
  Asset updates replace a downloaded pack's files, your changes included; they leave a copy
  alone. A layout uses the copy with its folder name as its `asset_key`.
- Pick an image in the list, then click (or drag) on the character's eyes. A skin without
  an eyesight of its own (no ●, a dashed mark) has the character's first; **Remove
  Eyesight** takes it back there.
- Nothing is written until you **Save** (Ctrl+S): the title shows a `*` while there are
  unsaved changes, and picking another pack or closing the window asks whether to save or
  discard them. Copying a pack with unsaved changes takes them to the copy.
- A copy follows the pack it was copied from: when that pack's update is downloaded, the
  copy gets its new and changed images and eyesights by itself, and keeps the eyesights,
  name and images you changed in it. **Update from Original** does the same on demand.
  Copies made before this have no record of their original, and stay as they are.

The game's assets load again when the window closes.

## Picking the game

The game dropdown at the top of the window picks the game; it's set for you when a
Start.GG event is loaded. Type to filter it. The ⌄ button next to it (*Game options*) has
**Reload Game Assets** (e.g. after adding files by hand), **Download Assets**, and for
games with modded characters, **Modded Content** to include them.

## Languages

Character and stage names follow ☰ › **Game Asset Language**, which can differ from
HyperDrive's own language.

## Character select

The scoreboard's character grid shows the player's mains and recently picked characters on
top. Turn those rows off in
[Settings › Character select](hyperdrive://open/settings/character-select).
