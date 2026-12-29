import { action, type DialAction, type KeyAction } from "@elgato/streamdeck";

import { games, loadCommentator, refresh, scoreboard, setGame, setTournament } from "../hyperdrive/commands.ts";
import { bestOf, scoreboardTeam, type State } from "../hyperdrive/state.ts";
import type { Look, StripLook } from "../render/key.ts";
import {
	gameKey,
	loadPlayerKey,
	num,
	refreshKey,
	setInfoKey,
	setInfoStrip,
	teamOf,
	tournamentKey,
	type GameSettings,
	type LoadPlayerSettings,
	type RefreshSettings,
	type SetInfoSettings,
	type TournamentSettings,
	type Translate,
} from "../views.ts";
import { hyperdrive } from "../plugin-context.ts";
import { HyperDriveAction, type Item } from "./base.ts";

/**
 * The set's information: a best of or a phase and match (lit while it's the
 * set's), or a team on the losers side (pressed again, it's off it). On a
 * dial: turn to change the best of, push or touch to clear it.
 */
@action({ UUID: "com.voidscape.hyperdrive.set-info" })
export class SetInfoAction extends HyperDriveAction<SetInfoSettings> {
	protected key(s: SetInfoSettings, state: State, t: Translate): Look {
		return setInfoKey(t, s, state);
	}

	protected override strip(s: SetInfoSettings, state: State, t: Translate): StripLook {
		return setInfoStrip(t, s, state);
	}

	protected async press(s: SetInfoSettings, _held: boolean, key: KeyAction<SetInfoSettings>): Promise<void> {
		const sb = num(s.scoreboard, 1);
		if (s.kind === "losers") {
			const team = teamOf(s.team);
			await this.run(key, scoreboard.setInfo(sb, { losers: !scoreboardTeam(hyperdrive.state, sb, team)?.losers, team }));
		} else if (s.kind !== "phase") {
			await this.run(key, scoreboard.setInfo(sb, { "best-of": num(s.bestOf, 3) }));
		} else if (s.phase || s.match) {
			await this.run(key, scoreboard.setInfo(sb, { ...(s.phase && { phase: s.phase }), ...(s.match && { match: s.match }) }));
		} else {
			await key.showAlert();
		}
	}

	/** Best ofs are odd: 0 (none), 1, 3, 5... */
	protected override async rotate(s: SetInfoSettings, ticks: number, dial: DialAction<SetInfoSettings>): Promise<void> {
		const sb = num(s.scoreboard, 1);
		const now = bestOf(hyperdrive.state, sb);
		const next = ticks > 0 ? now + 2 - ((now + 1) % 2) : now > 1 ? now - 2 + ((now + 1) % 2) : 0;
		await this.run(dial, scoreboard.setInfo(sb, { "best-of": next }));
	}

	protected override async dialPush(s: SetInfoSettings, dial: DialAction<SetInfoSettings>): Promise<void> {
		await this.run(dial, scoreboard.setInfo(num(s.scoreboard, 1), { "best-of": 0 }));
	}

	protected override touch(s: SetInfoSettings, _hold: boolean, dial: DialAction<SetInfoSettings>): Promise<void> {
		return this.dialPush(s, dial);
	}
}

/** Gets the bracket, its sets' results, the stream queue or a scoreboard's player stats again. */
@action({ UUID: "com.voidscape.hyperdrive.refresh" })
export class RefreshAction extends HyperDriveAction<RefreshSettings> {
	protected key(s: RefreshSettings, _state: State, t: Translate): Look {
		return refreshKey(t, s);
	}

	protected async press(s: RefreshSettings, _held: boolean, key: KeyAction<RefreshSettings>): Promise<void> {
		await this.run(key, refresh(s.target ?? "bracket", num(s.scoreboard, 1)), true);
	}
}

/** Loads a player of the player database, by tag, as a scoreboard's player or a commentator. */
@action({ UUID: "com.voidscape.hyperdrive.load-player" })
export class LoadPlayerAction extends HyperDriveAction<LoadPlayerSettings> {
	protected key(s: LoadPlayerSettings, state: State, t: Translate): Look {
		return loadPlayerKey(t, s, state);
	}

	protected async press(s: LoadPlayerSettings, _held: boolean, key: KeyAction<LoadPlayerSettings>): Promise<void> {
		if (!s.tag) {
			await key.showAlert();
			return;
		}
		const player = num(s.player, 1);
		const request =
			s.who === "commentator"
				? loadCommentator(player, s.tag, s.noMains)
				: scoreboard.loadPlayer(num(s.scoreboard, 1), teamOf(s.team), player, s.tag, s.noMains);
		await this.run(key, request, true);
	}
}

/** Switches the game; lit while it's the game picked. */
@action({ UUID: "com.voidscape.hyperdrive.game" })
export class GameAction extends HyperDriveAction<GameSettings> {
	/** The games' names by codename, once asked for */
	#names: Promise<Record<string, string>> | undefined;
	#loaded: Record<string, string> = {};

	#games(): Promise<Record<string, string>> {
		return (this.#names ??= hyperdrive.fetchJson<Record<string, { name?: string }>>(games.path).then((list) => {
			if (!list) {
				// Asked again next time
				this.#names = undefined;
				return {};
			}
			this.#loaded = Object.fromEntries(Object.entries(list).map(([codename, game]) => [codename, game.name || codename]));
			this.redraw();
			return this.#loaded;
		}));
	}

	protected key(s: GameSettings, state: State, t: Translate): Look {
		if (s.game && !this.#names && hyperdrive.status === "connected") {
			void this.#games();
		}
		return gameKey(t, s, state, s.game && this.#loaded[s.game]);
	}

	protected async press(s: GameSettings, _held: boolean, key: KeyAction<GameSettings>): Promise<void> {
		if (!s.game) {
			await key.showAlert();
			return;
		}
		await this.run(key, setGame(s.game, s.mods === true), true);
	}

	protected override async items(name: string): Promise<Item[] | undefined> {
		if (name !== "games") {
			return undefined;
		}
		// The property inspector gets the games HyperDrive has now
		this.#names = undefined;
		return Object.entries(await this.#games())
			.map(([value, label]) => ({ label, value }))
			.sort((a, b) => a.label.localeCompare(b.label));
	}
}

/** Loads an event, by its URL. */
@action({ UUID: "com.voidscape.hyperdrive.tournament" })
export class TournamentAction extends HyperDriveAction<TournamentSettings> {
	protected key(s: TournamentSettings, _state: State, t: Translate): Look {
		return tournamentKey(t, s);
	}

	protected async press(s: TournamentSettings, _held: boolean, key: KeyAction<TournamentSettings>): Promise<void> {
		if (!s.url?.trim()) {
			// Without a URL the link unloads the tournament
			await key.showAlert();
			return;
		}
		await this.run(key, setTournament(s.url.trim()), true);
	}
}
