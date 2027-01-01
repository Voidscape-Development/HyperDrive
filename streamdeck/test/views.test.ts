import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

import type { State } from "../src/hyperdrive/state.ts";
import { renderKey, renderStrip } from "../src/render/key.ts";
import { fitLines } from "../src/render/svg.ts";
import * as views from "../src/views.ts";

const locale = JSON.parse(readFileSync(new URL("../com.voidscape.hyperdrive.sdPlugin/en.json", import.meta.url), "utf8"));

/** Translates like the plugin does, and fails on keys en.json doesn't have */
const t: views.Translate = (key, values) => {
	const text = key.split(".").reduce((node, k) => node?.[k], locale.Localization);
	if (typeof text !== "string") {
		throw new Error(`Missing translation: ${key}`);
	}
	return Object.entries(values ?? {}).reduce((s, [k, v]) => s.replaceAll(`{${k}}`, String(v)), text);
};

const state: State = {
	score: {
		"1": {
			best_of: 3,
			team: {
				"1": { score: 1, color: "#e54c4c", player: { "1": { name: "Alice" } } },
				"2": { score: 0, color: "#2e89ff", teamName: "Team B" },
			},
		},
	},
	display: { folders: { scoreboard: false }, groups: {} },
	layout_theme: { id: "default", themes: [{ id: "default", name: "Default" }, { id: "builtin:daytime", name: "Daytime" }] },
	team_battle: {
		battle_mode: "STOCK_POOL",
		battle_value: 3,
		team: { "1": { sponsor: "Crew", active_player: 1, player: { "1": { name: "", dynamic_spinner: 2 } } } },
	},
	bracket: { focus: { main: { mode: "all", label: "" } } },
};

describe("views", () => {
	it("draws a team's score in its color", () => {
		expect(views.scoreKey(t, { team: "1" }, state)).toMatchObject({ color: "#e54c4c", top: "Alice", main: "1", icon: "plus" });
		expect(views.scoreKey(t, { team: "2", direction: "down" }, state)).toMatchObject({ top: "Team B", main: "0", icon: "minus" });
		expect(views.scoreStrip(t, { team: "1" }, state)).toMatchObject({ top: "Alice", main: "1", bottom: "SB1 · Team 1 · Best of 3" });
	});

	it("lights a team color key while the team has it", () => {
		expect(views.teamColorKey(t, { team: "1", color: "#E54C4C" }, state).state).toBe("on");
		expect(views.teamColorKey(t, { team: "1", color: "#000000" }, state).state).toBeUndefined();
		expect(views.teamColorKey(t, { team: "1", color: "#2e89ff" }, state).swatch).toBe("#2e89ff");
	});

	it("shows whether a layout is shown", () => {
		expect(views.displayKey(t, { target: "folder:scoreboard" }, state)).toMatchObject({ state: "off", bottom: "Hidden", icon: "eyeOff" });
		expect(views.displayKey(t, { target: "group:nope" }, state)).toMatchObject({ state: undefined, bottom: "Unknown" });
		expect(views.displayKey(t, {}, state).main).toBe("Pick a layout");
	});

	it("shows a stage's picture, lit while it's the game's stage", () => {
		const game = { stages: { bf: { codename: "bf", name: "Battlefield", path: "./bf.png" }, fd: { codename: "fd", name: "FD" } } };
		const games = { "1": { stage: "fd", winner: 1 }, "2": { stage: "bf", current: true } };
		const withStages: State = { game, score: { "1": { games } } };
		const look = views.stageKey(t, { stage: "bf" }, withStages, "data:image/png;base64,AAAA");
		expect(look).toMatchObject({ bottom: "Battlefield", state: "on", image: "data:image/png;base64,AAAA" });
		expect(renderKey(look)).toContain('xlink:href="data:image/png;base64,AAAA"');
		expect(views.stageKey(t, { stage: "fd" }, withStages)).toMatchObject({ bottom: "FD", state: undefined, icon: "stage" });
		expect(views.stageKey(t, { stage: "bf", scoreboard: "2" }, withStages)).toMatchObject({ top: "SB2", state: undefined });
		// Another game's stage, and no stage picked
		expect(views.stageKey(t, { stage: "nope" }, withStages, "data:x").image).toBeUndefined();
		expect(views.stageKey(t, { stage: "nope" }, state).bottom).toBe("Not in this game");
		expect(views.stageKey(t, {}, state).bottom).toBe("Pick a stage");
	});

	it("lights the lower third on screen", () => {
		const presets = [{ id: "a", name: "Break", title: "Break", subtitle: "" }, { id: "b", name: "A — B", title: "A", subtitle: "B" }];
		const up = (...ids: string[]): State => ({ lower_third: { active: { left: ids[0] ? { id: ids[0] } : null, right: ids[1] ? { id: ids[1] } : null }, presets } });
		expect(views.lowerThirdKey(t, { what: "preset:A — B" }, up("b"))).toMatchObject({ state: "on", main: "A — B" });
		expect(views.lowerThirdKey(t, { what: "preset:Break" }, up("b")).state).toBe("off");
		// One in each position
		expect(views.lowerThirdKey(t, { what: "preset:Break" }, up("b", "a")).state).toBe("on");
		expect(views.lowerThirdKey(t, { what: "preset:Gone" }, up("b"))).toMatchObject({ state: "off", main: "Gone" });
		expect(views.lowerThirdKey(t, { what: "hide" }, up())).toEqual({ icon: "eyeOff", top: "Lower third", bottom: "Hide" });
		expect(views.lowerThirdKey(t, {}, up("a"))).toEqual({ icon: "eyeOff", top: "Lower third", bottom: "Hide" });
		// A channel's: lit while it shows one, which it names
		const channels = (active: object): State => ({ lower_third: { active, presets: [{ id: "a", name: "Break", channel: "ads" }], channels: [{ name: "main" }, { name: "ads" }] } });
		expect(views.lowerThirdKey(t, { what: "channel:ads" }, channels({ main: { channel: "main", title: "A" }, ads: { channel: "ads", title: "Sponsor" } }))).toEqual({ icon: "eyeOff", top: "ads", bottom: "Sponsor", state: "on" });
		expect(views.lowerThirdKey(t, { what: "channel:ads" }, channels({ main: { channel: "main", title: "A" }, ads: null }))).toEqual({ icon: "eyeOff", top: "ads", bottom: "Hide", state: "off" });
		// With several channels, a lower third's key says which it's in
		expect(views.lowerThirdKey(t, { what: "preset:Break" }, channels({}))).toMatchObject({ top: "ads", main: "Break", state: "off" });
		expect(views.lowerThirdKey(t, { what: "playlist" }, { lower_third: { playing: true } })).toMatchObject({ icon: "play", bottom: "Playlist", state: "on" });
		expect(views.lowerThirdKey(t, { what: "playlist" }, { lower_third: { playing: false } }).state).toBe("off");
		// A HyperDrive without lower thirds
		expect(views.lowerThirdKey(t, { what: "preset:Break" }, state).state).toBeUndefined();
	});

	it("lights the layout theme in use", () => {
		expect(views.layoutThemeKey(t, { theme: "default" }, state)).toMatchObject({ state: "on", main: "Default" });
		expect(views.layoutThemeKey(t, { theme: "builtin:daytime" }, state)).toMatchObject({ state: "off", main: "Daytime" });
		expect(views.layoutThemeKey(t, {}, state)).toMatchObject({ main: "Default", bottom: "Next theme" });
		expect(views.layoutThemeStrip(t, state).main).toBe("Default");
	});

	it("steps through the layouts on a dial", () => {
		expect(views.stepDisplayTarget(state, "all", 1)).toBe("folder:scoreboard");
		expect(views.stepDisplayTarget(state, "all", -1)).toBe("folder:scoreboard");
		expect(views.stepDisplayTarget(state, undefined, 1)).toBe("all");
	});

	it("names an unnamed team battle player by number", () => {
		expect(views.battleScoreKey(t, { team: "1" }, state)).toMatchObject({ top: "Crew", main: "Player 1", bottom: "2 stocks" });
		expect(views.battleStrip(t, { team: "1" }, state).bar).toEqual({ value: 2, max: 3 });
		expect(views.battleScoreKey(t, { team: "2" }, state).bottom).toBe("No team battle");
	});

	it("shows who's on deck when only some team battle players play", () => {
		const player = (name: string, extra = {}) => ({ name, dynamic_spinner: 3, ...extra });
		const crew = (players: Record<string, object>, extra = {}) => ({
			team_battle: { battle_mode: "STOCK_POOL", battle_value: 3, plays: 2, team: { "1": { sponsor: "Crew", player: players, ...extra } } },
		});
		const picking: State = crew(
			{ "1": player("Ace", { dead: true, dynamic_spinner: 0, status: "out", active: true }), "2": player("Bolt", { status: "on_deck" }), "3": player("Cyan", { status: "on_deck" }) },
			{ active_player: 1, plays_left: 1 },
		);
		expect(views.battlePlayerKey(t, { team: "1", mode: "player", player: "2" }, picking)).toMatchObject({ bottom: "On deck", state: undefined });
		expect(views.battleScoreKey(t, { team: "1" }, picking)).toMatchObject({ top: "Crew", bottom: "Pick a player" });
		expect(views.battleStrip(t, { team: "1" }, picking).main).toBe("Pick a player");
		expect(views.battlePlayerKey(t, { team: "1" }, picking).main).toBe("Pick a player");

		const out: State = crew(
			{ "1": player("Ace", { dead: true, status: "out" }), "2": player("Bolt", { dead: true, status: "out" }), "3": player("Cyan", { status: "unused" }) },
			{ plays_left: 0 },
		);
		expect(views.battlePlayerKey(t, { team: "1", mode: "player", player: "3" }, out)).toMatchObject({ bottom: "Didn't play", state: "off", color: undefined });
		expect(views.battleScoreKey(t, { team: "1" }, out).bottom).toBe("Team out");

		// Everyone plays: on deck players show their stocks, as before
		const everyone: State = { team_battle: { ...crew({ "1": player("Ace", { active: true }), "2": player("Bolt") }).team_battle, plays: 2 } };
		expect(views.battlePlayerKey(t, { team: "1", mode: "player", player: "2" }, everyone).bottom).toBe("3 stocks");
	});

	it("doesn't repeat the bracket focus mode", () => {
		expect(views.focusStrip(t, {}, state)).toMatchObject({ main: "Whole bracket", bottom: "" });
		expect(views.focusKey(t, { mode: "all" }, state).state).toBe("on");
		expect(views.focusKey(t, { mode: "follow", scoreboard: "1" }, state).state).toBeUndefined();
	});

	it("lights the side in focus", () => {
		const losers: State = { bracket: { focus: { main: { mode: "side", side: "losers", label: "Losers Side" } } } };
		expect(views.focusKey(t, { mode: "losers" }, losers)).toMatchObject({ bottom: "Losers side", state: "on" });
		expect(views.focusKey(t, { mode: "winners" }, losers)).toMatchObject({ bottom: "Winners side", state: undefined });
		expect(views.focusStrip(t, {}, losers)).toMatchObject({ main: "Losers Side", bottom: "" });
	});

	it("names the phase a channel shows, lit while it's shown", () => {
		const pinned: State = {
			bracket: {
				phases: [
					{ id: "phase1", name: "Pools - A1" },
					{ id: "phase2", name: "Top 8" },
				],
				focus: { main: { mode: "all", phase: "phase1" } },
			},
		};
		expect(views.focusKey(t, { mode: "phase", phase: "phase1" }, pinned)).toMatchObject({ bottom: "Pools - A1", state: "on" });
		expect(views.focusKey(t, { mode: "phase", phase: "phase2" }, pinned)).toMatchObject({ bottom: "Top 8", state: undefined });
		expect(views.focusKey(t, { mode: "phase" }, pinned)).toMatchObject({ bottom: "Pick a phase", state: undefined });
	});

	it("lights the projected winners toggle while they're shown", () => {
		const on: State = { bracket: { focus: { main: { mode: "all", projected: true } } } };
		expect(views.focusKey(t, { mode: "projected" }, on)).toMatchObject({ icon: "trophy", bottom: "Projected", state: "on" });
		expect(views.focusKey(t, { mode: "projected" }, { bracket: { focus: { main: { mode: "all" } } } })).toMatchObject({ state: undefined });
	});

	it("lights the set's best of, phase and losers side", () => {
		const set = { score: { "1": { best_of: 5, phase: "Top 8", match: "Winners Final", team: { "2": { losers: true } } } } };
		expect(views.setInfoKey(t, { bestOf: "5" }, set)).toMatchObject({ main: "5", bottom: "Best of", state: "on" });
		expect(views.setInfoKey(t, {}, set)).toMatchObject({ main: "3", state: undefined });
		expect(views.setInfoKey(t, { kind: "losers", team: "2" }, set)).toMatchObject({ top: "Team 2", bottom: "Losers", state: "on" });
		expect(views.setInfoKey(t, { kind: "losers" }, set).state).toBeUndefined();
		expect(views.setInfoKey(t, { kind: "phase", phase: "Top 8", match: "Winners Final" }, set)).toMatchObject({ top: "Top 8", main: "Winners Final", state: "on" });
		// An empty one isn't set, so it isn't compared
		expect(views.setInfoKey(t, { kind: "phase", match: "Winners Final" }, set).state).toBe("on");
		expect(views.setInfoKey(t, { kind: "phase", phase: "Pools" }, set).state).toBeUndefined();
		expect(views.setInfoKey(t, { kind: "phase" }, set)).toMatchObject({ bottom: "Pick a phase", state: undefined });
		expect(views.setInfoStrip(t, {}, set)).toMatchObject({ top: "Scoreboard 1", main: "Best of 5", bottom: "Top 8 · Winners Final" });
		expect(views.setInfoStrip(t, {}, {}).main).toBe("No best of");
	});

	it("shows what the event keys load", () => {
		expect(views.refreshKey(t, { target: "stats", scoreboard: "2" })).toMatchObject({ top: "SB2", bottom: "Player stats" });
		expect(views.loadPlayerKey(t, { team: "2", player: "2", tag: "Bob" }, state)).toMatchObject({ color: "#2e89ff", top: "Team 2 · Player 2", main: "Bob" });
		expect(views.loadPlayerKey(t, { who: "commentator" }, state)).toMatchObject({ top: "Commentator 1", bottom: "Type a tag" });
		expect(views.gameKey(t, { game: "ssbu" }, { game: { codename: "ssbu" } }, "Smash Ultimate")).toMatchObject({ main: "Smash Ultimate", state: "on" });
		expect(views.gameKey(t, { game: "sf6" }, { game: { codename: "ssbu" } })).toMatchObject({ main: "sf6", state: undefined });
		expect(views.gameKey(t, {}, state).bottom).toBe("Pick a game");
		expect(views.tournamentKey(t, { url: "https://www.start.gg/tournament/big-house/event/ultimate-singles/overview" })).toMatchObject({
			top: "big-house",
			main: "ultimate-singles",
			bottom: "Load event",
		});
		expect(views.tournamentKey(t, {})).toMatchObject({ top: "Tournament", bottom: "Type an event's URL" });
	});

	it("lights a gentleman's pick", () => {
		expect(views.strikeKey(t, { command: "gentlemans" }, { score: { "1": { stage_strike: { gentlemans: true } } } })).toMatchObject({ bottom: "Gentleman's", state: "on" });
		expect(views.strikeKey(t, { command: "gentlemans" }, state).state).toBeUndefined();
	});

	it("has every translation it uses", () => {
		for (const target of ["bracket", "bracket-sets", "queue", "stats"] as const) views.refreshKey(t, { target });
		const all: views.Translate = (key, values) => t(key, values);
		for (const kind of ["scores", "match", "players", "all"] as const) views.resetKey(all, { kind });
		for (const command of ["undo", "redo", "reset", "rps", "win"] as const) views.strikeKey(all, { command }, state);
		for (const mode of ["all", "next-round", "previous-round", "winners", "losers", "follow", "tour", "player"] as const) {
			views.focusKey(all, { mode }, state);
		}
		for (const source of ["queue", "stream", "selector"] as const) views.loadSetKey(all, { source }, state);
		for (const action of ["toggle", "show", "hide"] as const) views.displayKey(all, { target: "all", action }, state);
		views.battlePlayerKey(all, { mode: "player", player: "3" }, state);
		views.battleResetKey(all, { kind: "all" });
		views.swapKey(all, {}, state);
		for (const status of ["connected", "connecting", "disconnected"]) t(`status.${status}`, { url: "x" });
	});
});

describe("rendering", () => {
	it("shrinks long text, wraps it, then cuts it", () => {
		const box = { width: 124, height: 94, lines: 3 };
		expect(fitLines("12", box, 60, 15)).toEqual({ lines: ["12"], size: 60 });
		// A layout's name: whole, on lines broken at its spaces and after _ and -
		expect(fitLines("scoreboard - StationSquare Tide", box, 60, 15).lines).toEqual(["scoreboard -", "StationSquare", "Tide"]);
		expect(fitLines("player_presentation_clean", box, 60, 15).lines.join("")).toBe("player_presentation_clean");
		const long = fitLines("A very long player name indeed", { width: 124, height: 20, lines: 1 }, 22, 13);
		expect(long.size).toBe(13);
		expect(long.lines).toHaveLength(1);
		expect(long.lines[0]!.endsWith("…")).toBe(true);
	});

	it("escapes names in the SVG", () => {
		const svg = renderKey({ top: `<script>&"`, main: "1" });
		expect(svg).toContain("&lt;script&gt;&amp;&quot;");
		expect(svg).not.toContain("<script>");
	});

	it("marks offline images", () => {
		expect(renderKey({ main: "1", offline: true })).toContain('opacity="0.35"');
		expect(renderStrip({ main: "1" })).toMatch(/^<svg[^>]+width="200" height="100"/);
	});

	it("draws keys as HyperDrive's tiles, with the team color as a bar", () => {
		const svg = renderKey({ color: "#e54c4c", main: "2" });
		expect(svg).toContain('fill="#1c1e26" stroke="#353a4a"');
		expect(svg).toContain('<rect x="24" y="130" width="96" height="6" rx="3" fill="#e54c4c"/>');
		// Lit: the amber border and soft fill of what's picked in HyperDrive
		expect(renderKey({ main: "A", state: "on" })).toContain('fill="#3a2e0c" stroke="#ffb800" stroke-width="4"');
		expect(renderKey({ swatch: "#2e89ff", bottom: "Team 2" })).toContain('<circle cx="72" cy="46" r="21" fill="#2e89ff"');
	});
});
