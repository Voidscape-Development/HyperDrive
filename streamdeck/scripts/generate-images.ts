/**
 * Writes the plugin's images: the action list icons, and the keys' images
 * until the plugin draws them. Run with `npm run images`
 * after changing an icon (Node.js 22.18 or newer, which runs TypeScript).
 *
 * The images in imgs/plugin/ aren't written here: the category icon
 * (category.svg) and the marketplace icon (marketplace*.png) are HyperDrive's
 * logo, assets/icons/icon.svg, the latter at 144 and 288 pixels.
 */

import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";

import { ICONS, type IconName } from "../src/render/icons.ts";
import { renderKey, type Look } from "../src/render/key.ts";

const root = path.join(import.meta.dirname, "..", "com.voidscape.hyperdrive.sdPlugin", "imgs");

/** The action list's icons: white lines, as Stream Deck wants them */
function listIcon(name: IconName): string {
	return (
		`<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" ` +
		`stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="${ICONS[name]}"/></svg>\n`
	);
}

const actions: Record<string, { icon: IconName; key: Look }> = {
	score: { icon: "plus", key: { color: "#e54c4c", icon: "plus", top: "Team 1", main: "0" } },
	"swap-teams": { icon: "swap", key: { icon: "swap", bottom: "Swap teams" } },
	reset: { icon: "reset", key: { icon: "reset", top: "Hold to reset", bottom: "Reset scores" } },
	"team-color": { icon: "color", key: { swatch: "#e54c4c", bottom: "Team 1" } },
	"load-set": { icon: "queue", key: { icon: "queue", bottom: "Load next" } },
	display: { icon: "eye", key: { icon: "eye", main: "Display", bottom: "Shown", state: "on" } },
	"lower-third": { icon: "lowerThird", key: { icon: "lowerThird", top: "Lower third", main: "Welcome" } },
	"layout-theme": { icon: "palette", key: { icon: "palette", top: "Theme", main: "Default" } },
	"battle-score": { icon: "stocks", key: { icon: "plus", top: "Team 1", main: "—" } },
	"battle-player": { icon: "next", key: { icon: "next", bottom: "Next player" } },
	"battle-reset": { icon: "reset", key: { icon: "reset", top: "Hold to reset", bottom: "Reset stocks" } },
	"stage-strike": { icon: "scissors", key: { icon: "undo", bottom: "Undo" } },
	stage: { icon: "stage", key: { icon: "stage", bottom: "Stage" } },
	"set-info": { icon: "trophy", key: { icon: "trophy", main: "3", bottom: "Best of" } },
	refresh: { icon: "refresh", key: { icon: "refresh", top: "Refresh", bottom: "Bracket" } },
	"load-player": { icon: "user", key: { icon: "user", top: "Team 1 · Player 1", bottom: "Type a tag" } },
	game: { icon: "gamepad", key: { icon: "gamepad", top: "Game", bottom: "Pick a game" } },
	tournament: { icon: "trophy", key: { icon: "trophy", top: "Tournament", bottom: "Load event" } },
	"bracket-focus": { icon: "bracket", key: { icon: "expand", top: "Bracket", bottom: "Whole bracket" } },
};

mkdirSync(path.join(root, "actions"), { recursive: true });
mkdirSync(path.join(root, "keys"), { recursive: true });

for (const [name, { icon, key }] of Object.entries(actions)) {
	writeFileSync(path.join(root, "actions", `${name}.svg`), listIcon(icon));
	writeFileSync(path.join(root, "keys", `${name}.svg`), renderKey(key) + "\n");
}

console.log(`Images written to ${root}`);
