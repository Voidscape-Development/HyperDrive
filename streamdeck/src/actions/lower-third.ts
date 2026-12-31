import { action, type KeyAction } from "@elgato/streamdeck";

import { lowerThird } from "../hyperdrive/commands.ts";
import { lowerThirdPresets, type State } from "../hyperdrive/state.ts";
import type { Look } from "../render/key.ts";
import { lowerThirdKey, lowerThirdPreset, type LowerThirdSettings, type Translate } from "../views.ts";
import { hyperdrive, t } from "../plugin-context.ts";
import { HyperDriveAction, type Item } from "./base.ts";

/**
 * Shows a lower third, a preset or what's typed in HyperDrive's Lower Third
 * tab, lit while it's on screen: pressing it again hides it. Or hides
 * whichever is up, or starts and stops the playlist, lit while it's on.
 */
@action({ UUID: "com.voidscape.hyperdrive.lower-third" })
export class LowerThirdAction extends HyperDriveAction<LowerThirdSettings> {
	protected key(s: LowerThirdSettings, state: State, t: Translate): Look {
		return lowerThirdKey(t, s, state);
	}

	protected async press(s: LowerThirdSettings, _held: boolean, key: KeyAction<LowerThirdSettings>): Promise<void> {
		await this.run(key, lowerThird(s.what === "hide" || s.what === "playlist" ? s.what : "toggle", lowerThirdPreset(s)));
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
			{ label: t("lowerThirdTyped"), value: "typed" },
			{ label: t("lowerThirdHide"), value: "hide" },
			{ label: t("lowerThirdPlaylist"), value: "playlist" },
			{ label: t("presets"), children: presets.map((x) => ({ label: x, value: `preset:${x}` })) },
		];
	}
}
