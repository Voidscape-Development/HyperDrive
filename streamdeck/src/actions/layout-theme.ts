import { action, type DialAction, type KeyAction } from "@elgato/streamdeck";

import { layoutTheme } from "../hyperdrive/commands.ts";
import { layoutThemes, type State } from "../hyperdrive/state.ts";
import type { Look, StripLook } from "../render/key.ts";
import { layoutThemeKey, layoutThemeStrip, type LayoutThemeSettings, type Translate } from "../views.ts";
import { hyperdrive, t } from "../plugin-context.ts";
import { HyperDriveAction, type Item } from "./base.ts";

/**
 * Switches the layouts' theme: a given one, lit while in use, or the next or
 * previous one. On a dial: turn to switch, push or touch for the next one.
 */
@action({ UUID: "com.voidscape.hyperdrive.layout-theme" })
export class LayoutThemeAction extends HyperDriveAction<LayoutThemeSettings> {
	protected key(s: LayoutThemeSettings, state: State, t: Translate): Look {
		return layoutThemeKey(t, s, state);
	}

	protected override strip(_s: LayoutThemeSettings, state: State, t: Translate): StripLook {
		return layoutThemeStrip(t, state);
	}

	protected async press(s: LayoutThemeSettings, _held: boolean, key: KeyAction<LayoutThemeSettings>): Promise<void> {
		await this.run(key, layoutTheme(s.theme ?? "next"));
	}

	protected override async rotate(_s: LayoutThemeSettings, ticks: number, dial: DialAction<LayoutThemeSettings>): Promise<void> {
		await this.run(dial, layoutTheme(ticks > 0 ? "next" : "previous"));
	}

	protected override async dialPush(_s: LayoutThemeSettings, dial: DialAction<LayoutThemeSettings>): Promise<void> {
		await this.run(dial, layoutTheme("next"));
	}

	protected override async touch(_s: LayoutThemeSettings, _hold: boolean, dial: DialAction<LayoutThemeSettings>): Promise<void> {
		await this.run(dial, layoutTheme("next"));
	}

	protected override items(name: string, s: LayoutThemeSettings): Item[] | undefined {
		if (name !== "layoutThemes") {
			return undefined;
		}
		const themes = layoutThemes(hyperdrive.state).map((x) => ({ label: x.name, value: x.id }));
		// Keep what's picked even when HyperDrive doesn't know it (yet)
		if (s.theme && !["next", "previous"].includes(s.theme) && !themes.some((x) => x.value === s.theme)) {
			themes.push({ label: s.theme, value: s.theme });
		}
		return [
			{ label: t("nextTheme"), value: "next" },
			{ label: t("previousTheme"), value: "previous" },
			{ label: t("layoutTheme"), children: themes },
		];
	}
}
