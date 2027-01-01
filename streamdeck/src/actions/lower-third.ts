import { action, type KeyAction } from "@elgato/streamdeck";

import { lowerThird } from "../hyperdrive/commands.ts";
import { lowerThirdChannels, lowerThirdPresets, type State } from "../hyperdrive/state.ts";
import type { Look } from "../render/key.ts";
import { lowerThirdChannel, lowerThirdKey, lowerThirdPreset, type LowerThirdSettings, type Translate } from "../views.ts";
import { hyperdrive, t } from "../plugin-context.ts";
import { HyperDriveAction, type Item } from "./base.ts";

/**
 * Shows one of the lower thirds of HyperDrive's Lower Third tab, lit while
 * it's on screen: pressing it again hides it. Or hides them all or a
 * channel's (lit while the channel shows one), or starts and stops the
 * playlist, lit while it's on.
 */
@action({ UUID: "com.voidscape.hyperdrive.lower-third" })
export class LowerThirdAction extends HyperDriveAction<LowerThirdSettings> {
	protected key(s: LowerThirdSettings, state: State, t: Translate): Look {
		return lowerThirdKey(t, s, state);
	}

	protected async press(s: LowerThirdSettings, _held: boolean, key: KeyAction<LowerThirdSettings>): Promise<void> {
		const preset = lowerThirdPreset(s);
		await this.run(key, lowerThird(s.what === "playlist" ? "playlist" : preset === undefined ? "hide" : "toggle", { preset, channel: lowerThirdChannel(s) }));
	}

	protected override items(name: string, s: LowerThirdSettings): Item[] | undefined {
		if (name !== "lowerThirds") {
			return undefined;
		}
		// Keep what's picked even when HyperDrive doesn't know it (yet)
		const withPicked = (names: string[], picked: string | undefined) => (picked === undefined || names.includes(picked) ? names : [...names, picked]);
		const presets = withPicked(lowerThirdPresets(hyperdrive.state).map((x) => x.name), lowerThirdPreset(s));
		const channels = withPicked(lowerThirdChannels(hyperdrive.state), lowerThirdChannel(s));
		return [
			{ label: t("lowerThirdHide"), value: "hide" },
			{ label: t("lowerThirdPlaylist"), value: "playlist" },
			{ label: t("lowerThird"), children: presets.map((x) => ({ label: x, value: `preset:${x}` })) },
			{ label: t("lowerThirdHideChannel"), children: channels.map((x) => ({ label: x, value: `channel:${x}` })) },
		];
	}
}
