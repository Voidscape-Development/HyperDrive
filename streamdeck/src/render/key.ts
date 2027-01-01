import { icon, type IconName } from "./icons.ts";
import { svgDataUrl, text, THEME } from "./svg.ts";

export type Look = {
	/** A team color, shown as a thin bar along the edge */
	color?: string;
	/** A color shown as a big dot, e.g. the color a key sets */
	swatch?: string;
	/** Small line at the top */
	top?: string;
	/** The big value (a score, a name) */
	main?: string;
	/** Small line at the bottom */
	bottom?: string;
	/** A picture (a data URL) filling the key, under the bottom line */
	image?: string;
	/** Drawn big without a main value, small in the corner with one */
	icon?: IconName;
	/** on: lit, with an amber border and fill, off: dimmed */
	state?: "on" | "off";
	/** The line the key's own label replaces, when it's given one. Not said: the top line over a main value (a score), the bottom line without one */
	name?: "top" | "main" | "bottom";
	/** HyperDrive isn't connected */
	offline?: boolean;
};

// ---------------------------------------------------------------------------
// Parts of an image

/** fg: the text, accent: the icon, muted: the small lines */
function colors(look: Look): { fg: string; accent: string; muted: string } {
	if (look.state === "off") {
		return { fg: THEME.off, accent: THEME.off, muted: THEME.off };
	}
	return { fg: THEME.text, accent: THEME.accent, muted: look.state === "on" ? THEME.accent : THEME.muted };
}

/** A tile like HyperDrive's: lit ones have its amber border and soft fill */
function background(look: Look, width: number, height: number): string {
	const [fill, stroke, line] =
		look.state === "on" ? [THEME.accentSoft, THEME.accent, 4] : look.state === "off" ? [THEME.window, THEME.offBorder, 2] : [THEME.surface, THEME.border, 2];
	return (
		`<rect width="${width}" height="${height}" fill="${THEME.window}"/>` +
		`<rect x="3" y="3" width="${width - 6}" height="${height - 6}" rx="16" fill="${fill}" stroke="${stroke}" stroke-width="${line}"/>`
	);
}

/** The team color: a bar along the bottom of a key, the left of a strip */
function accent(look: Look, width: number, height: number, side: "bottom" | "left"): string {
	if (!look.color || look.state === "off") {
		return "";
	}
	return side === "bottom"
		? `<rect x="24" y="${height - 14}" width="${width - 48}" height="6" rx="3" fill="${look.color}"/>`
		: `<rect x="10" y="22" width="6" height="${height - 44}" rx="3" fill="${look.color}"/>`;
}

function offlineBadge(size: number, x: number, y: number): string {
	return (
		`<circle cx="${x + size / 2}" cy="${y + size / 2}" r="${size / 2 + 4}" fill="${THEME.danger}"/>` +
		icon("offline", x, y, size, "#ffffff")
	);
}

// ---------------------------------------------------------------------------
// Keys

/** A 144x144 key image. */
export function renderKey(look: Look): string {
	const size = 144;
	const { fg, accent: lit, muted } = colors(look);
	const parts: string[] = [background(look, size, size)];
	// The team color's bar takes the bottom
	const lift = look.color && look.state !== "off" ? 6 : 0;

	if (look.image) {
		// xlink:href, which Stream Deck's renderer reads
		parts.push(`<image x="0" y="0" width="${size}" height="${size}" xlink:href="${look.image}"/>`);
		parts.push(`<rect x="0" y="92" width="${size}" height="52" fill="#000000" opacity="0.72"/>`);
		parts.push(text(look.top ?? "", { x: 72, y: 16, width: 124, max: 18, min: 12, color: "#ffffff", weight: 600 }));
		parts.push(text(look.bottom ?? "", { x: 72, y: 117, width: 132, max: 22, min: 14, lines: 2, height: 46, color: "#ffffff" }));
	} else if (look.main) {
		// The icon next to the top line, unless that line needs its room
		const top = { y: 24, max: 18, min: 13, color: muted, weight: 600 };
		const beside = look.icon ? text(look.top ?? "", { ...top, x: 86, width: 92 }) : "…";
		parts.push(beside.includes("…") ? text(look.top ?? "", { ...top, x: 72, width: 120 }) : icon(look.icon!, 14, 13, 22, lit) + beside);
		// The value: big when short (a score), on up to three lines when long (a name)
		const bottom = look.bottom ? 28 : 0;
		const height = 94 - bottom - lift;
		parts.push(text(look.main, { x: 72, y: 40 + height / 2, width: 124, max: 60, min: 15, lines: 3, height, color: fg }));
		parts.push(text(look.bottom ?? "", { x: 72, y: 120 - lift, width: 120, max: 18, min: 13, color: muted, weight: 600 }));
	} else {
		parts.push(text(look.top ?? "", { x: 72, y: 22, width: 120, max: 17, min: 13, color: muted, weight: 600 }));
		const y = look.top ? 36 : 24;
		if (look.swatch) {
			parts.push(`<circle cx="72" cy="${y + 22}" r="21" fill="${look.swatch}" stroke="${fg}" stroke-width="2"/>`);
		} else if (look.icon) {
			parts.push(icon(look.icon, 50, y, 44, lit));
		}
		const top = y + 50;
		const height = 136 - lift - top;
		parts.push(text(look.bottom ?? "", { x: 72, y: top + height / 2, width: 124, max: 22, min: 14, lines: 2, height, color: fg }));
	}
	parts.push(accent(look, size, size, "bottom"));
	if (look.image && look.state === "on") {
		// The picture covers the tile: its border again, over it
		parts.push(`<rect x="3" y="3" width="${size - 6}" height="${size - 6}" rx="16" fill="none" stroke="${THEME.accent}" stroke-width="4"/>`);
	}

	let body = parts.join("");
	if (look.offline) {
		body = `<g opacity="0.35">${body}</g>${offlineBadge(26, 108, 10)}`;
	}
	const xlink = look.image ? ' xmlns:xlink="http://www.w3.org/1999/xlink"' : "";
	return `<svg xmlns="http://www.w3.org/2000/svg"${xlink} width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">${body}</svg>`;
}

// ---------------------------------------------------------------------------
// Touch strips

export type StripLook = Look & {
	/** A gauge along the bottom, e.g. stocks left */
	bar?: { value: number; max: number };
};

/** A 200x100 touch strip image, for one dial. */
export function renderStrip(look: StripLook): string {
	const width = 200;
	const height = 100;
	const { fg, accent: lit, muted } = colors(look);
	const parts: string[] = [background(look, width, height)];
	// The team color's bar takes the left
	const left = look.color && look.state !== "off" ? 24 : 14;

	if (look.swatch) {
		parts.push(`<circle cx="${left + 9}" cy="20" r="9" fill="${look.swatch}" stroke="${fg}" stroke-width="1.5"/>`);
	} else if (look.icon) {
		parts.push(icon(look.icon, left, 11, 18, lit));
	}
	const x = look.icon || look.swatch ? left + 26 : left;
	parts.push(text(look.top ?? "", { x, y: 20, width: 186 - x, max: 16, min: 12, color: muted, weight: 600, anchor: "start" }));
	const room = look.bottom || look.bar ? 38 : 56;
	parts.push(text(look.main ?? "", { x: 93 + left / 2, y: 34 + room / 2, width: 186 - left, max: room > 38 ? 36 : 30, min: 14, lines: 2, height: room, color: fg }));
	parts.push(text(look.bottom ?? "", { x: 100, y: look.bar ? 79 : 83, width: 172, max: 15, min: 12, color: muted, weight: 600 }));

	if (look.bar && look.bar.max > 0) {
		const share = Math.max(0, Math.min(1, look.bar.value / look.bar.max));
		parts.push(`<rect x="16" y="89" width="168" height="4" rx="2" fill="${muted}" opacity="0.4"/>`);
		parts.push(`<rect x="16" y="89" width="${(168 * share).toFixed(1)}" height="4" rx="2" fill="${lit}"/>`);
	}
	parts.push(accent(look, width, height, "left"));

	let body = parts.join("");
	if (look.offline) {
		body = `<g opacity="0.35">${body}</g>${offlineBadge(20, 168, 10)}`;
	}
	return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">${body}</svg>`;
}

// ---------------------------------------------------------------------------
// Data URLs

export const keyImage = (look: Look): string => svgDataUrl(renderKey(look));
export const stripImage = (look: StripLook): string => svgDataUrl(renderStrip(look));
