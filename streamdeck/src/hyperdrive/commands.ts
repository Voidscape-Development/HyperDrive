/**
 * The web server's links the actions use (see src/WebServer.py, or
 * /api/docs on a running HyperDrive). Teams are 1 (left) or 2 (right).
 */

import type { DisplayTarget } from "./state.ts";

/** timeout: for links that answer once HyperDrive is done, in ms */
export type Request = { path: string; method?: "GET" | "POST"; body?: unknown; timeout?: number };

/** For links that wait for start.gg, or for a game to load */
const SLOW = 130_000;

const enc = encodeURIComponent;

export type ResetKind = "scores" | "match" | "players" | "all";

export const scoreboard = {
	scoreUp: (sb: number, team: number): Request => ({ path: `/scoreboard${sb}-team${team}-scoreup` }),
	scoreDown: (sb: number, team: number): Request => ({ path: `/scoreboard${sb}-team${team}-scoredown` }),
	swapTeams: (sb: number): Request => ({ path: `/scoreboard${sb}-swap-teams` }),
	/** "#rrggbb" */
	teamColor: (sb: number, team: number, color: string): Request => ({
		path: `/scoreboard${sb}-team${team}-color-${color.replace(/^#/, "")}`,
	}),
	reset: (sb: number, kind: ResetKind): Request => ({
		path: `/scoreboard${sb}-${{ scores: "reset-scores", match: "reset-match", players: "reset-players", all: "clear-all" }[kind]}`,
	}),
	/** The stage of the game being played, by its codename */
	setStage: (sb: number, stage: string): Request => ({ path: `/scoreboard${sb}-set-stage-${enc(stage)}` }),
	/** The stage's picture, a small square */
	stageIcon: (stage: string): Request => ({ path: `/stage-icon/${enc(stage)}` }),
	/** The set on stream from start.gg */
	pullStreamSet: (sb: number): Request => ({ path: `/scoreboard${sb}-pull-stream` }),
	/** The next set of the stream queue showing on this scoreboard */
	loadNextQueued: (sb: number): Request => ({ path: `/stream-queue/load-next?scoreboard=${sb}` }),
	/** Opens the set selection window in HyperDrive */
	openSetSelector: (sb: number): Request => ({ path: `/scoreboard${sb}-open-set` }),
	/** The set's best of, phase or match, or whether a team is on the losers side */
	setInfo: (sb: number, info: Record<string, string | number | boolean>): Request => ({
		path: `/scoreboard${sb}-set?${Object.entries(info).map(([k, v]) => `${k}=${enc(v)}`).join("&")}`,
	}),
	/** A player of the player database, by tag. player: from 1 */
	loadPlayer: (sb: number, team: number, player: number, tag: string, noMains = false): Request => ({
		path: `/scoreboard${sb}-load-player-from-tag-${team}-${player}?tag=${enc(tag)}${noMains ? "&no-mains" : ""}`,
	}),
};

/** commentator: from 1 */
export const loadCommentator = (commentator: number, tag: string, noMains = false): Request => ({
	path: `/load-commentator-from-tag-${commentator}?tag=${enc(tag)}${noMains ? "&no-mains" : ""}`,
});

export type RefreshTarget = "bracket" | "bracket-sets" | "queue" | "stats";

/** Gets the bracket, its sets' results, the stream queue or a scoreboard's player stats again */
export const refresh = (target: RefreshTarget, sb: number): Request => ({
	path: { bracket: "/update-bracket", "bracket-sets": "/update-bracket-sets", queue: "/stream-queue/refresh", stats: `/scoreboard${sb}-stats-refresh` }[target],
	timeout: SLOW,
});

/** Answers once the game's assets are loaded */
export const setGame = (codename: string, mods: boolean): Request => ({
	path: "/update-game",
	method: "POST",
	body: { codename, mods_active: mods },
	timeout: SLOW,
});

/** The games HyperDrive has: {codename: {name}} */
export const games: Request = { path: "/games" };

/** An event's URL */
export const setTournament = (url: string): Request => ({ path: `/set-tournament?url=${enc(url)}` });

/** A layout theme by its id or name, or "next" / "previous" */
export const layoutTheme = (theme: string): Request => ({ path: `/layout-theme/${enc(theme)}` });

/** what: one of the list by its name (preset), or for "hide" a channel's; "hide" without either hides them all. "playlist" starts or stops the playlist */
export const lowerThird = (action: "show" | "hide" | "toggle" | "playlist", what: { preset?: string; channel?: string } = {}): Request => ({
	path: `/lower-third/${action}${Object.entries(what)
		.filter(([, value]) => value !== undefined)
		.map(([key, value], i) => `${i ? "&" : "?"}${key}=${enc(value)}`)
		.join("")}`,
});

export const display = {
	set: (target: DisplayTarget, action: "show" | "hide" | "toggle"): Request => ({
		path:
			target.kind === "all"
				? `/display/all/${action}`
				: `/display/${target.kind}/${enc(target.name ?? "")}/${action}`,
	}),
};

export const teamBattle = {
	scoreUp: (team: number): Request => ({ path: `/team-battle-team${team}-scoreup` }),
	scoreDown: (team: number): Request => ({ path: `/team-battle-team${team}-scoredown` }),
	nextPlayer: (team: number): Request => ({ path: `/team-battle-team${team}-next-player` }),
	/** player: from 1 */
	setActive: (team: number, player: number): Request => ({ path: `/team-battle-team${team}-player${player}-active` }),
	resetStocks: (): Request => ({ path: "/team-battle-reset-stocks" }),
	reset: (): Request => ({ path: "/team-battle-reset" }),
};

export type StrikeCommand = "undo" | "redo" | "reset" | "rps" | "win" | "gentlemans";

export const stageStrike = {
	/** team: the winner, for "rps" and "win". gentlemans: turned on or off */
	run: (sb: number, command: StrikeCommand, team?: number, gentlemans?: boolean): Request => {
		const body: Record<string, unknown> = { scoreboardNumber: sb };
		if (command === "gentlemans") {
			body.value = gentlemans;
		}
		if (command === "rps" || command === "win") {
			// The stage strike's players are 0 (left) and 1 (right)
			body.winner = (team ?? 1) - 1;
		}
		const path = {
			undo: "/stage_strike_undo",
			redo: "/stage_strike_redo",
			reset: "/stage_strike_reset",
			rps: "/stage_strike_rps_win",
			win: "/stage_strike_match_win",
			gentlemans: "/stage_strike_set_gentlemans",
		}[command];
		return { path, method: "POST", body };
	},
};

export type FocusMode = "all" | "next-round" | "previous-round" | "winners" | "losers" | "follow" | "tour" | "player" | "phase" | "projected";

export const bracketFocus = {
	set: (
		mode: FocusMode,
		options: { channel?: string; scoreboard?: number; interval?: number; player?: string; phase?: string } = {},
	): Request => {
		const params = new URLSearchParams();
		if (mode === "follow") params.set("scoreboard", String(options.scoreboard ?? 1));
		if (mode === "tour" && options.interval) params.set("interval", String(options.interval));
		if (mode === "player" && options.player) params.set("id", options.player);
		if (mode === "phase") params.set("phase", options.phase ?? "");
		if (options.channel && options.channel !== "main") params.set("channel", options.channel);
		const query = params.toString();
		return { path: `/bracket-focus/${mode}${query ? `?${query}` : ""}` };
	},
	/** What can be picked: the rounds, sets, players and phases */
	state: (channel?: string): Request => ({
		path: `/bracket-focus${channel && channel !== "main" ? `?channel=${enc(channel)}` : ""}`,
	}),
};
