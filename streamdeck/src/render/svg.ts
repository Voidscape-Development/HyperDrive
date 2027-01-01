/** Small helpers to draw the keys and touch strips as SVG. */

export const FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif";

/** The keys' colors, which are HyperDrive's: dark tiles, light text, amber for what's lit */
export const THEME = {
	window: "#14151b",
	surface: "#1c1e26",
	border: "#353a4a",
	text: "#e9eaf0",
	muted: "#9298ab",
	accent: "#ffb800",
	accentSoft: "#3a2e0c",
	off: "#5d6273",
	offBorder: "#262935",
	danger: "#e5484d",
};

export function escapeXml(text: string): string {
	return text.replace(/[<>&"']/g, (c) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&apos;" })[c]!);
}

/** An image Stream Deck takes: setImage and pixmap feedback both accept it. */
export function svgDataUrl(svg: string): string {
	return `data:image/svg+xml;base64,${Buffer.from(svg, "utf8").toString("base64")}`;
}

// Closer glyph widths of a bold sans-serif, to wrap text by
function width(value: string, size: number): number {
	let em = 0;
	for (const c of value) {
		em += "iljI.,:;'!|1 ".includes(c) ? 0.3 : "ftr-_()[]/·".includes(c) ? 0.42 : "mwMW@%—".includes(c) ? 0.9 : c >= "A" && c <= "Z" ? 0.7 : 0.6;
	}
	return em * size;
}

/**
 * Text wrapped on up to max lines of a box, at the biggest font size between
 * max and min where it fits: broken at spaces and after _ - /, which layout
 * names are full of. Text that doesn't fit at min is cut with an ellipsis.
 */
export function fitLines(value: string, box: { width: number; height: number; lines: number }, max: number, min: number): { lines: string[]; size: number } {
	const words = value.trim().match(/\S+?(?:[_\-/]+|(?=\s)|$)\s*/g) ?? [];
	for (let size = max; ; size--) {
		const lines: string[] = [];
		for (let word of words) {
			const last = lines.length - 1;
			if (last >= 0 && width((lines[last] + word).trimEnd(), size) <= box.width) {
				lines[last] += word;
				continue;
			}
			// At the smallest size, a word wider than the box is cut over lines
			while (size === min && width(word.trimEnd(), size) > box.width) {
				let fits = 1;
				while (width(word.slice(0, fits + 1), size) <= box.width) fits++;
				lines.push(word.slice(0, fits));
				word = word.slice(fits);
			}
			lines.push(word);
		}
		const count = Math.min(box.lines, Math.max(1, Math.floor(box.height / (size * LINE))));
		if (size > min && (lines.length > count || lines.some((line) => width(line.trimEnd(), size) > box.width))) {
			continue;
		}
		const kept = lines.slice(0, count).map((line) => line.trimEnd());
		if (lines.length > count) {
			let cut = kept[count - 1]!;
			while (cut && width(cut + "…", size) > box.width) cut = cut.slice(0, -1);
			kept[count - 1] = cut.trimEnd() + "…";
		}
		return { lines: kept, size };
	}
}

/** A line's height, as a share of its font size */
const LINE = 1.12;

export function text(
	value: string,
	opts: {
		x: number;
		/** The middle of the text, whatever its number of lines */
		y: number;
		width: number;
		max: number;
		min: number;
		/** More than one: wrapped, within height */
		lines?: number;
		height?: number;
		color?: string;
		weight?: number;
		anchor?: "start" | "middle" | "end";
	},
): string {
	if (!value) {
		return "";
	}
	const lines = opts.lines ?? 1;
	const fit = fitLines(value, { width: opts.width, height: opts.height ?? opts.max * LINE * lines, lines }, opts.max, opts.min);
	const top = opts.y - ((fit.lines.length - 1) * fit.size * LINE) / 2;
	return fit.lines
		.map(
			(line, i) =>
				`<text x="${opts.x}" y="${Math.round(top + i * fit.size * LINE)}" font-family="${FONT}" font-size="${fit.size}" ` +
				`font-weight="${opts.weight ?? 700}" fill="${opts.color ?? THEME.text}" text-anchor="${opts.anchor ?? "middle"}" ` +
				`dominant-baseline="central">${escapeXml(line)}</text>`,
		)
		.join("");
}
