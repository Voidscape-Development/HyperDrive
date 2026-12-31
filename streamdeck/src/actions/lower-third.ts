import { action, type KeyAction } from "@elgato/streamdeck";

import { lowerThird } from "../hyperdrive/commands.ts";
import { lowerThirdPresets, type State } from "../hyperdrive/state.ts";
import type { Look } from "../render/key.ts";
import { lowerThirdKey, lowerThirdPreset, type LowerThirdSettings, type Translate } from "../views.ts";
import { hyperdrive, t } from "../plugin-context.ts";
import { HyperDriveAction, type Item } from "./base.ts";

/**
 * Shows one of the lower thirds of HyperDrive's Lower Third tab, lit while
 * it's on screen: pressing it again hides it. Or hides them all, or starts
 * and stops the playlist, lit while it's on.
 */
@action({ UUID: "com.voidscape.hyperdrive.lower-third" })
export class LowerThirdAction extends HyperDriveAction<LowerThirdSettings> {
	protected key(s: LowerThirdSettings, state: State, t: Translate): Look {
		return lowerThirdKey(t, s, state);
	}

	protected async press(s: LowerThirdSettings, _held: boolean, key: KeyAction<LowerThirdSettings>): Promise<void> {
		const preset = lowerThirdPreset(s);
		await this.run(key, lowerThird(s.what === "playlist" ? "playlist" : preset === undefined ? "hide" : "toggle", preset));
	}

	protected override items(name: string, s: LowerThirdSettings): Item[] | undefined {
		if (name !== "lowerThirds") {
			return undefined;
		}
		const presets = lowerThirdPresets(hyperdrive.state).map((x) => x.name);
		// Keep what's picked even when HyperDrive doesn't know it (yet)
		const picked = lowerThirdPreset(s);
		if (picked !== undefined && !presets.includes(picked)) {
			presets.push(picked);
		}
		return [
			{ label: t("lowerThirdHide"), value: "hide" },
			{ label: t("lowerThirdPlaylist"), value: "playlist" },
			{ label: t("lowerThird"), children: presets.map((x) => ({ label: x, value: `preset:${x}` })) },
		];
	}
}
