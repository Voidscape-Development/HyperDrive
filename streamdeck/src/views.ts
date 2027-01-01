/**
 * What each action shows, from its settings and HyperDrive's state. Kept
 * apart from the actions (and the SDK) so it can be tested on its own.
 */

import type { IconName } from "./render/icons.ts";
import type { Look, StripLook } from "./render/key.ts";
import * as hd from "./hyperdrive/state.ts";
import type { State } from "./hyperdrive/state.ts";
import type { FocusMode, RefreshTarget, ResetKind, StrikeCommand } from "./hyperdrive/commands.ts";

/** Translates a key of en.json's Localization, with {name} placeholders. */
export type Translate = (key: string, values?: Record<string, string | number>) => string;

// ---------------------------------------------------------------------------
// Settings, as saved by the property inspectors (selects save strings)

/** direction is the key's type: Add ("up") or Remove ("down") */
export type ScoreSettings = { scoreboard?: string; team?: string; direction?: "up" | "down" };
export type SwapSettings = { scoreboard?: string };
export type ResetSettings = { scoreboard?: string; kind?: ResetKind; requireHold?: boolean };
export type TeamColorSettings = { scoreboard?: string; team?: string; color?: string };
export type StageSettings = { scoreboard?: string; stage?: string };
export type LoadSetSettings = { scoreboard?: string; source?: "queue" | "stream" | "selector" };
/** kind "phase": the phase and/or the match typed */
export type SetInfoSettings = { scoreboard?: string; kind?: "bestOf" | "losers" | "phase"; bestOf?: string; team?: string; phase?: string; match?: string };
export type RefreshSettings = { scoreboard?: string; target?: RefreshTarget };
/** player: the player's number in the team, or the commentator's */
export type LoadPlayerSettings = { scoreboard?: string; who?: "player" | "commentator"; team?: string; player?: string; tag?: string; noMains?: boolean };
export type GameSettings = { game?: string; mods?: boolean };
export type TournamentSettings = { url?: string };
export type DisplaySettings = { target?: string; action?: "toggle" | "show" | "hide" };
/** what: "typed" (what's typed in HyperDrive), "hide", "playlist", or "preset:<name>" */
export type LowerThirdSettings = { what?: string };
/** theme: a theme's id, or "next" / "previous" */
export type LayoutThemeSettings = { theme?: string };
export type BattleScoreSettings = { team?: string; direction?: "up" | "down" };
export type BattlePlayerSettings = { team?: string; mode?: "next" | "player"; player?: string };
export type BattleResetSettings = { kind?: "stocks" | "all"; requireHold?: boolean };
export type StrikeSettings = { scoreboard?: string; command?: StrikeCommand; team?: string; requireHold?: boolean };
export type FocusSettings = { channel?: string; mode?: FocusMode; scoreboard?: string; interval?: string; player?: string; phase?: string };

export function num(value: unknown, fallback: number, min = 1): number {
	const n = Number(value);
	return Number.isInteger(n) && n >= min ? n : fallback;
}

export const teamOf = (value: unknown): 1 | 2 => (String(value) === "2" ? 2 : 1);

/** "Team 1", or its name */
function teamLabel(t: Translate, name: string | undefined, team: number): string {
	return name || t("team", { team });
}

// ---------------------------------------------------------------------------
// Scoreboard

export function scoreKey(t: Translate, s: ScoreSettings, state: State): Look {
	const sb = num(s.scoreboard, 1);
	const team = teamOf(s.team);
	const info = hd.scoreboardTeam(state, sb, team);
	return {
		color: info?.color,
		icon: s.direction === "down" ? "minus" : "plus",
		top: teamLabel(t, info?.name, team),
		main: String(info?.score ?? 0),
		bottom: info?.losers ? t("losers") : sb > 1 ? t("scoreboardShort", { scoreboard: sb }) : "",
	};
}

export function scoreStrip(t: Translate, s: ScoreSettings, state: State): StripLook {
	const sb = num(s.scoreboard, 1);
	const team = teamOf(s.team);
	const info = hd.scoreboardTeam(state, sb, team);
	const bestOf = hd.bestOf(state, sb);
	const where = `${t("scoreboardShort", { scoreboard: sb })} · ${t("team", { team })}`;
	return {
		color: info?.color,
		icon: "users",
		top: info?.name || t("team", { team }),
		main: String(info?.score ?? 0),
		bottom: bestOf ? `${where} · ${t("bestOf", { bestOf })}` : where,
	};
}

export function swapKey(t: Translate, s: SwapSettings, state: State): Look {
	const sb = num(s.scoreboard, 1);
	const names = [1, 2].map((team) => teamLabel(t, hd.scoreboardTeam(state, sb, team)?.name, team));
	return {
		icon: "swap",
		top: `${names[0]} · ${names[1]}`,
		bottom: t("swapTeams"),
	};
}

const RESET_LABELS: Record<ResetKind, string> = {
	scores: "resetScores",
	match: "resetMatch",
	players: "resetPlayers",
	all: "clearAll",
};

export function resetKey(t: Translate, s: ResetSettings): Look {
	const sb = num(s.scoreboard, 1);
	return {
		icon: "reset",
		top: t("scoreboard", { scoreboard: sb }),
		bottom: t(RESET_LABELS[s.kind ?? "scores"] ?? "resetScores"),
	};
}

export function teamColorKey(t: Translate, s: TeamColorSettings, state: State): Look {
	const sb = num(s.scoreboard, 1);
	const team = teamOf(s.team);
	const color = validColor(s.color) ?? "#e54c4c";
	const current = hd.scoreboardTeam(state, sb, team)?.color;
	return {
		swatch: color,
		bottom: t("team", { team }),
		state: current?.toLowerCase() === color.toLowerCase() ? "on" : undefined,
	};
}

export function loadSetKey(t: Translate, s: LoadSetSettings, state: State): Look {
	const sb = num(s.scoreboard, 1);
	switch (s.source) {
		case "stream":
			return { icon: "load", top: t("scoreboardShort", { scoreboard: sb }), bottom: t("loadStreamSet") };
		case "selector":
			return { icon: "window", top: t("scoreboardShort", { scoreboard: sb }), bottom: t("pickSet") };
		default: {
			const next = hd.nextQueuedSet(state, sb);
			return next
				? { icon: "queue", top: t("next"), main: next, bottom: t("loadNext") }
				: { icon: "queue", top: t("scoreboardShort", { scoreboard: sb }), bottom: t("queueEmpty") };
		}
	}
}

/** image: the stage's picture, once the action got it */
export function stageKey(t: Translate, s: StageSettings, state: State, image?: string): Look {
	const sb = num(s.scoreboard, 1);
	const stage = hd.stages(state).find((x) => x.codename === s.stage);
	return {
		icon: "stage",
		image: stage && image,
		top: sb > 1 ? t("scoreboardShort", { scoreboard: sb }) : "",
		bottom: stage?.name ?? (s.stage ? t("noStage") : t("pickStage")),
		state: stage && hd.currentStage(state, sb) === stage.codename ? "on" : undefined,
	};
}

export function setInfoKey(t: Translate, s: SetInfoSettings, state: State): Look {
	const sb = num(s.scoreboard, 1);
	const where = sb > 1 ? t("scoreboardShort", { scoreboard: sb }) : "";
	if (s.kind === "losers") {
		const team = teamOf(s.team);
		const info = hd.scoreboardTeam(state, sb, team);
		return { color: info?.color, icon: "down", top: teamLabel(t, info?.name, team), bottom: t("losers"), state: info?.losers ? "on" : undefined };
	}
	if (s.kind === "phase") {
		const now = hd.setNames(state, sb);
		const on = !!(s.phase || s.match) && (!s.phase || s.phase === now.phase) && (!s.match || s.match === now.match);
		return { icon: "tag", top: s.phase || where, main: s.match, bottom: s.phase || s.match ? "" : t("pickPhase"), state: on ? "on" : undefined };
	}
	const bestOf = num(s.bestOf, 3);
	return { icon: "trophy", top: where, main: String(bestOf), bottom: t("bestOfLabel"), state: hd.bestOf(state, sb) === bestOf ? "on" : undefined };
}

export function setInfoStrip(t: Translate, s: SetInfoSettings, state: State): StripLook {
	const sb = num(s.scoreboard, 1);
	const bestOf = hd.bestOf(state, sb);
	const { phase, match } = hd.setNames(state, sb);
	return { icon: "trophy", top: t("scoreboard", { scoreboard: sb }), main: bestOf ? t("bestOf", { bestOf }) : t("noBestOf"), bottom: [phase, match].filter(Boolean).join(" · ") };
}

const REFRESH: Record<RefreshTarget, string> = { bracket: "bracket", "bracket-sets": "bracketSets", queue: "streamQueue", stats: "playerStats" };

export function refreshKey(t: Translate, s: RefreshSettings): Look {
	const target = s.target && s.target in REFRESH ? s.target : "bracket";
	const sb = num(s.scoreboard, 1);
	return { icon: "refresh", top: target === "stats" && sb > 1 ? t("scoreboardShort", { scoreboard: sb }) : t("refresh"), bottom: t(REFRESH[target]) };
}

export function loadPlayerKey(t: Translate, s: LoadPlayerSettings, state: State): Look {
	const number = num(s.player, 1);
	if (s.who === "commentator") {
		return { icon: "user", top: t("commentator", { commentator: number }), main: s.tag, name: "main", bottom: s.tag ? "" : t("pickTag") };
	}
	const team = teamOf(s.team);
	const info = hd.scoreboardTeam(state, num(s.scoreboard, 1), team);
	return { color: info?.color, icon: "user", top: `${t("team", { team })} · ${t("player", { player: number })}`, main: s.tag, name: "main", bottom: s.tag ? "" : t("pickTag") };
}

/** name: the game's, once the action got it */
export function gameKey(t: Translate, s: GameSettings, state: State, name?: string): Look {
	const current = hd.get<string>(state, "game.codename");
	return {
		icon: "gamepad",
		top: t("game"),
		main: s.game ? name || s.game : undefined,
		name: "main",
		bottom: s.game ? "" : t("pickGame"),
		state: s.game && current === s.game ? "on" : undefined,
	};
}

export function tournamentKey(t: Translate, s: TournamentSettings): Look {
	// start.gg/tournament/<tournament>/event/<event>
	const [, tournament, event] = /tournament\/([^/?#]+)(?:\/event\/([^/?#]+))?/.exec(s.url ?? "") ?? [];
	return { icon: "trophy", top: tournament ?? t("tournament"), main: event, name: "main", bottom: s.url ? t("loadEvent") : t("pickEvent") };
}

// ---------------------------------------------------------------------------
// Display Controls

export function displayName(t: Translate, target: hd.DisplayTarget | undefined): string {
	if (!target) return t("pickLayout");
	return target.kind === "all" ? t("everything") : (target.name ?? "");
}

function displayState(t: Translate, target: hd.DisplayTarget | undefined, state: State) {
	const shown = target ? hd.displayShown(state, target) : undefined;
	return {
		shown,
		icon: (shown === false ? "eyeOff" : target?.kind === "all" ? "layers" : "eye") as IconName,
		label: shown === undefined ? t("unknown") : shown ? t("shown") : t("hidden"),
		look: (shown === undefined ? undefined : shown ? "on" : "off") as Look["state"],
	};
}

export function displayKey(t: Translate, s: DisplaySettings, state: State): Look {
	const target = hd.parseDisplayTarget(s.target);
	const d = displayState(t, target, state);
	const action = s.action ?? "toggle";
	return {
		icon: action === "toggle" ? d.icon : action === "show" ? "eye" : "eyeOff",
		main: displayName(t, target),
		name: "main",
		bottom: action === "toggle" ? d.label : `${t(action)} · ${d.label}`,
		state: d.look,
	};
}

export function displayStrip(t: Translate, s: DisplaySettings, state: State): StripLook {
	const target = hd.parseDisplayTarget(s.target);
	const d = displayState(t, target, state);
	return {
		icon: d.icon,
		top: t("displayControls"),
		main: displayName(t, target),
		name: "main",
		bottom: d.label,
		state: d.look,
	};
}

/** The target after (or before) the current one, for the dial. */
export function stepDisplayTarget(state: State, current: string | undefined, ticks: number): string | undefined {
	const targets = hd.displayTargets(state).map(hd.formatDisplayTarget);
	if (targets.length === 0) return current;
	const index = current ? targets.indexOf(current) : -1;
	const next = (((index < 0 ? 0 : index + ticks) % targets.length) + targets.length) % targets.length;
	return targets[next];
}

// ---------------------------------------------------------------------------
// Lower third

/** The name of the preset a key shows, if it shows one */
/** The name after "preset:" or "channel:" in what the key does */
const lowerThirdWhat = (s: LowerThirdSettings, kind: string): string | undefined => (s.what?.startsWith(`${kind}:`) ? s.what.slice(kind.length + 1) : undefined);
export const lowerThirdPreset = (s: LowerThirdSettings): string | undefined => lowerThirdWhat(s, "preset");
/** The channel a key hides the lower third of */
export const lowerThirdChannel = (s: LowerThirdSettings): string | undefined => lowerThirdWhat(s, "channel");

export function lowerThirdKey(t: Translate, s: LowerThirdSettings, state: State): Look {
	const active = hd.lowerThirdActive(state);
	const top = t("lowerThird");
	if (s.what === "playlist") {
		const playing = hd.lowerThirdPlaying(state);
		return { icon: "play", top, bottom: t("lowerThirdPlaylist"), state: playing === undefined ? undefined : playing ? "on" : "off" };
	}
	const channel = lowerThirdChannel(s);
	if (channel !== undefined) {
		// Lit while the channel shows one, named under it
		const shown = active?.find((x) => x.channel === channel);
		return { icon: "eyeOff", top: channel, bottom: shown?.title || shown?.subtitle || t("hide"), state: active === undefined ? undefined : shown ? "on" : "off" };
	}
	const name = lowerThirdPreset(s);
	if (name === undefined) {
		return { icon: "eyeOff", top, bottom: t("hide") };
	}
	const preset = hd.lowerThirdPresets(state).find((x) => x.name === name);
	const up = !!preset && !!active?.some((x) => x.id === preset.id);
	// With several channels, the one it's shown in
	const several = hd.lowerThirdChannels(state).length > 1;
	return { icon: "lowerThird", top: (several && preset?.channel) || top, main: name, name: "main", state: active === undefined ? undefined : up ? "on" : "off" };
}

// ---------------------------------------------------------------------------
// Layout themes

export function layoutThemeKey(t: Translate, s: LayoutThemeSettings, state: State): Look {
	const theme = s.theme ?? "next";
	const active = hd.activeLayoutTheme(state);
	const name = (id: string | undefined) => hd.layoutThemes(state).find((x) => x.id === id)?.name;
	if (theme === "next" || theme === "previous") {
		return { icon: theme === "next" ? "right" : "left", top: t("layoutTheme"), main: name(active) ?? "", bottom: t(`${theme}Theme`) };
	}
	return { icon: "palette", top: t("layoutTheme"), main: name(theme) ?? theme, name: "main", state: active === undefined ? undefined : active === theme ? "on" : "off" };
}

export function layoutThemeStrip(t: Translate, state: State): StripLook {
	const active = hd.activeLayoutTheme(state);
	return { icon: "palette", top: t("layoutTheme"), main: hd.layoutThemes(state).find((x) => x.id === active)?.name ?? t("unknown") };
}

// ---------------------------------------------------------------------------
// Crew/Team Battle

function battleValue(t: Translate, team: hd.BattleTeam, value: number): string {
	return team.mode === "FIRST_TO" ? t("wins", { count: value }) : t("stocks", { count: value });
}

/**
 * Why a team has nobody to score for: it's out, or it has to pick who plays
 * (after a reset, or when only some players play and theirs was eliminated)
 */
function battleWaiting(t: Translate, team: hd.BattleTeam): string | undefined {
	if (!team.players.length) {
		return undefined;
	}
	if (team.playsLeft === 0) {
		return t("teamOut");
	}
	if (!team.active || (team.limited && team.active.dead)) {
		return t("pickPlayer");
	}
	return undefined;
}

export function battleScoreKey(t: Translate, s: BattleScoreSettings, state: State): Look {
	const teamNumber = teamOf(s.team);
	const team = hd.teamBattleTeam(state, teamNumber);
	if (!team) {
		return { icon: s.direction === "down" ? "minus" : "plus", top: t("team", { team: teamNumber }), bottom: t("noTeamBattle") };
	}
	const active = team.active;
	const waiting = battleWaiting(t, team);
	if (waiting) {
		return { color: team.color, icon: s.direction === "down" ? "minus" : "plus", top: teamLabel(t, team.name, teamNumber), bottom: waiting };
	}
	return {
		color: team.color,
		icon: s.direction === "down" ? "minus" : "plus",
		top: teamLabel(t, team.name, teamNumber),
		main: active ? active.name || t("player", { player: active.number }) : undefined,
		bottom: active ? battleValue(t, team, active.value) : t("noPlayer"),
	};
}

export function battleStrip(t: Translate, s: BattleScoreSettings, state: State): StripLook {
	const teamNumber = teamOf(s.team);
	const team = hd.teamBattleTeam(state, teamNumber);
	if (!team) {
		return { icon: "users", top: t("team", { team: teamNumber }), main: t("noTeamBattle") };
	}
	const active = team.active;
	const max = team.mode === "STOCK_POOL" ? team.battleValue : 0;
	const waiting = battleWaiting(t, team);
	if (waiting) {
		return { color: team.color, icon: team.mode === "FIRST_TO" ? "trophy" : "stocks", top: teamLabel(t, team.name, teamNumber), main: waiting };
	}
	return {
		color: team.color,
		icon: team.mode === "FIRST_TO" ? "trophy" : "stocks",
		top: teamLabel(t, team.name, teamNumber),
		main: active ? active.name || t("player", { player: active.number }) : t("noPlayer"),
		bottom: active
			? max
				? t("stocksOf", { count: active.value, max })
				: battleValue(t, team, active.value)
			: "",
		bar: active && max ? { value: active.value, max } : undefined,
	};
}

export function battlePlayerKey(t: Translate, s: BattlePlayerSettings, state: State): Look {
	const teamNumber = teamOf(s.team);
	const team = hd.teamBattleTeam(state, teamNumber);
	if (s.mode !== "player") {
		return {
			color: team?.color,
			icon: "next",
			top: teamLabel(t, team?.name, teamNumber),
			main:
				(team && battleWaiting(t, team)) ??
				(team?.active ? team.active.name || t("player", { player: team.active.number }) : undefined),
			bottom: t("nextPlayer"),
		};
	}
	const number = num(s.player, 1);
	const player = team?.players.find((p) => p.number === number);
	// Out, or never got to play: dimmed
	const off = player?.dead || player?.status === "unused";
	let bottom = "";
	if (player) {
		if (player.dead) {
			bottom = t("eliminated");
		} else if (player.status === "unused") {
			bottom = t("didntPlay");
		} else if (team!.limited && player.status === "on_deck") {
			// Waiting for the team to pick them
			bottom = t("onDeck");
		} else {
			bottom = battleValue(t, team!, player.value);
		}
	}
	return {
		color: off ? undefined : team?.color,
		icon: "user",
		top: teamLabel(t, team?.name, teamNumber),
		main: player?.name || t("player", { player: number }),
		bottom,
		state: off ? "off" : player?.active || team?.active?.number === number ? "on" : undefined,
	};
}

export function battleResetKey(t: Translate, s: BattleResetSettings): Look {
	return { icon: "reset", top: t("teamBattle"), bottom: s.kind === "all" ? t("resetBattle") : t("resetStocks") };
}

// ---------------------------------------------------------------------------
// Stage strike

const STRIKE: Record<StrikeCommand, { icon: IconName; label: string }> = {
	undo: { icon: "undo", label: "undoStrike" },
	redo: { icon: "redo", label: "redoStrike" },
	reset: { icon: "reset", label: "resetStrike" },
	rps: { icon: "scissors", label: "rpsWinner" },
	win: { icon: "trophy", label: "wonGame" },
	gentlemans: { icon: "users", label: "gentlemans" },
};

export function strikeKey(t: Translate, s: StrikeSettings, state: State): Look {
	const sb = num(s.scoreboard, 1);
	const command = s.command && s.command in STRIKE ? s.command : "undo";
	const { icon, label } = STRIKE[command];
	if (command === "rps" || command === "win") {
		const team = teamOf(s.team);
		const info = hd.scoreboardTeam(state, sb, team);
		return { color: info?.color, icon, top: teamLabel(t, info?.name, team), bottom: t(label) };
	}
	const on = command === "gentlemans" && hd.gentlemans(state, sb);
	return { icon, top: t("scoreboardShort", { scoreboard: sb }), bottom: t(label), state: on ? "on" : undefined };
}

// ---------------------------------------------------------------------------
// Bracket focus

const FOCUS: Record<FocusMode, { icon: IconName; label: string }> = {
	all: { icon: "expand", label: "focusAll" },
	"next-round": { icon: "right", label: "nextRound" },
	"previous-round": { icon: "left", label: "previousRound" },
	winners: { icon: "up", label: "winnersSide" },
	losers: { icon: "down", label: "losersSide" },
	follow: { icon: "follow", label: "followSet" },
	tour: { icon: "play", label: "tour" },
	player: { icon: "user", label: "playerRun" },
	phase: { icon: "layers", label: "showPhase" },
	projected: { icon: "trophy", label: "projected" },
};

export function focusKey(t: Translate, s: FocusSettings, state: State): Look {
	const channel = s.channel || "main";
	const mode = s.mode && s.mode in FOCUS ? s.mode : "all";
	const focus = hd.bracketFocus(state, channel);
	const { icon, label } = FOCUS[mode];
	let active: boolean | undefined;
	if (focus && (mode === "all" || mode === "tour")) {
		active = focus.mode === mode;
	} else if (focus && (mode === "winners" || mode === "losers")) {
		active = focus.mode === "side" && focus.side === mode;
	} else if (focus && mode === "follow") {
		active = focus.mode === "follow" && Number(focus.scoreboard) === num(s.scoreboard, 1);
	} else if (focus && mode === "player") {
		active = focus.mode === "player" && String(focus.player) === String(s.player);
	} else if (focus && mode === "phase") {
		active = !!s.phase && focus.phase === s.phase;
	} else if (focus && mode === "projected") {
		active = !!focus.projected;
	}
	return {
		icon,
		top: mode === "next-round" || mode === "previous-round" ? focus?.label || channelLabel(t, channel) : channelLabel(t, channel),
		bottom:
			mode === "follow"
				? t("followScoreboard", { scoreboard: num(s.scoreboard, 1) })
				: mode === "phase"
					? phaseLabel(t, s.phase ?? "", state)
					: t(label),
		state: active ? "on" : undefined,
	};
}

export function focusStrip(t: Translate, s: FocusSettings, state: State): StripLook {
	const channel = s.channel || "main";
	const focus = hd.bracketFocus(state, channel);
	// The side mode's key is its side's
	const current = focus?.mode === "side" ? focus.side : focus?.mode;
	const mode = (current && current in FOCUS ? current : "all") as FocusMode;
	const modeLabel = t(FOCUS[mode].label);
	const main = !focus ? t("noBracket") : focus.label || modeLabel;
	const bottom =
		mode === "tour" && focus?.steps ? t("tourStep", { step: (focus.step ?? 0) + 1, steps: focus.steps }) : main.toLowerCase() === modeLabel.toLowerCase() ? "" : modeLabel;
	return { icon: "bracket", top: channelLabel(t, channel), main, bottom };
}

export function phaseLabel(t: Translate, phase: string, state: State): string {
	return phase ? (hd.bracketPhaseName(state, phase) ?? phase) : t("pickPhase");
}

function channelLabel(t: Translate, channel: string): string {
	return channel === "main" ? t("bracket") : `${t("bracket")} · ${channel}`;
}

function validColor(value: unknown): string | undefined {
	return typeof value === "string" && /^#[0-9a-fA-F]{6}$/.test(value) ? value : undefined;
}
