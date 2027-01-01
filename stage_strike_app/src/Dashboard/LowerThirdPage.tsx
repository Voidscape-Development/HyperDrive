import React from "react";
import {Ban, Copy, ImagePlus, Images, Link2, Play, Plus, Square, Trash2, X} from "lucide-react";
import {toast} from "sonner";
import {dashboard, type LowerThirdCard, type LowerThirdChannel, type LowerThirdStyle} from "./api";
import {useHd} from "./stateTypes";
import {BASE_URL} from "../env";
import {EmptyState, PageBody, PageHeader, Panel} from "./ui";
import {Button} from "@/components/ui/button";
import {Input} from "@/components/ui/input";
import {Popover, PopoverContent, PopoverTrigger} from "@/components/ui/popover";
import {Select, SelectContent, SelectItem, SelectTrigger, SelectValue} from "@/components/ui/select";
import {Switch} from "@/components/ui/switch";

// What the layout fills in the text with, and what a preview shows for it
const TOKENS: Record<string, string> = {
    p1: "Player 1", p2: "Player 2", score1: "Score 1", score2: "Score 2", phase: "Phase", match: "Match",
    best_of: "Best Of", tournament: "Tournament", event: "Event", c1: "Commentator 1", c2: "Commentator 2",
};
const POSITIONS = {left: "Left", center: "Center", right: "Right"};
// A style's choices
const CHOICES = {
    fill: {background: "Background", accent: "Accent", none: "None"},
    bar: {left: "Left", bottom: "Underline", none: "None"},
    corners: {theme: "Theme", square: "Square", round: "Rounded", pill: "Pill"},
    picture: {square: "Square", squircle: "Squircle", circle: "Circle"},
    motion: {slide: "Slide", fade: "Fade", wipe: "Wipe", pop: "Pop"},
};
const CHOICE_NAMES = {fill: "Filled with", bar: "Accent bar", corners: "Corners", picture: "Picture", motion: "Animation"};
const sample = (text: string) => text.replace(/\{([\w.]+)\}/g, (_, token) => TOKENS[token] ?? token);
const nameOf = (cue: LowerThirdCard) => sample([cue.title, cue.subtitle].filter(Boolean).join(" — ")) || "No text yet";
// A lower third's own color is "" until one is picked: the picker needs one
const NO_COLOR = "#888888";

const failed = () => toast.error("Couldn't do it.");

type Field = "title" | "subtitle" | "seconds" | "name" | "style" | "font";
const FIELDS = {title: "Title", subtitle: "Subtitle", seconds: "Seconds (0: until hidden)", name: "Channel name", style: "Style name", font: "The layout's font"};

/** A text of a lower third or a channel, saved when it's done being typed */
function Text({saved, field, onSave, onFocus, disabled}: {saved: string | number; field: Field; onSave: (value: string | number) => void; onFocus?: (input: HTMLInputElement) => void; disabled?: boolean}) {
    // Not on every state update: that would undo what's being typed
    const [value, setValue] = React.useState(String(saved));
    React.useEffect(() => setValue(String(saved)), [saved]);
    const seconds = field === "seconds";
    return (
        <Input
            aria-label={FIELDS[field]}
            title={seconds ? "Seconds on screen (0: until hidden)" : undefined}
            placeholder={seconds ? undefined : FIELDS[field]}
            type={seconds ? "number" : "text"}
            min={0}
            max={600}
            disabled={disabled}
            className={seconds ? "w-20" : "min-w-32 flex-1"}
            value={value}
            onFocus={(e) => onFocus?.(e.target)}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
            onBlur={() => {
                const next = seconds ? Math.max(0, Math.floor(Number(value)) || 0) : value.trim();
                setValue(String(next));
                if (next !== saved) {
                    onSave(next);
                }
            }}
        />
    );
}

const pictureUrl = (image: string) => (/^(https?:|data:)/.test(image) ? image : `${BASE_URL}/${image}`);

/**
 * The picture library as a grid: pictures are added to it ahead of time, from
 * this device, and removed with their corner's button. With onPick, also
 * picks a lower third's picture ("" for none), current being the one it has.
 */
function Library({images, current, onPick}: {images: string[]; current?: string; onPick?: (image: string) => void}) {
    const input = React.useRef<HTMLInputElement>(null);
    const add = async (files: File[]) => {
        try {
            const added = [];
            for (const file of files) {
                added.push((await dashboard.lowerThird.addImage(file)).image);
            }
            // One added for a lower third is its picture
            if (added.length === 1) {
                onPick?.(added[0]);
            }
        } catch {
            toast.error("Couldn't add that picture (an image file, 10 MB at most).");
        }
    };
    const tile = "relative flex size-24 flex-col items-center justify-center gap-1 rounded-md border p-1.5 text-xs text-muted-foreground hover:bg-accent";
    return (
        <div className="grid max-h-80 grid-cols-4 gap-2 overflow-y-auto">
            <input
                ref={input}
                type="file"
                accept="image/*"
                multiple
                className="hidden"
                onChange={(e) => {
                    const files = [...(e.target.files ?? [])];
                    e.target.value = "";
                    add(files);
                }}
            />
            {onPick && <button type="button" className={tile} onClick={() => onPick("")}><Ban className="size-6"/>None</button>}
            {images.map((image) => {
                const name = image.split("/").pop();
                return (
                    <div key={image} className="group relative">
                        <button type="button" title={name} aria-label={name} className={`${tile} ${image === current ? "border-primary ring-1 ring-primary" : ""}`} onClick={() => onPick?.(image)}>
                            <img src={pictureUrl(image)} alt="" className="min-h-0 w-full flex-1 object-contain"/>
                            <span className="w-full truncate text-center">{name}</span>
                        </button>
                        <Button variant="secondary" size="icon-xs" className="absolute top-1 right-1 opacity-0 group-hover:opacity-100 focus-visible:opacity-100" aria-label={`Remove ${name} from the library`} title="Remove from the library" onClick={() => dashboard.lowerThird.removeImage(image).catch(failed)}>
                            <Trash2/>
                        </Button>
                    </div>
                );
            })}
            <button type="button" className={`${tile} border-dashed`} onClick={() => input.current?.click()}><ImagePlus className="size-6"/>Add Pictures</button>
        </div>
    );
}

/** A lower third's picture: click to pick one from the library, right-click for none */
function Picture({cue, images}: {cue: LowerThirdCard; images: string[]}) {
    const [open, setOpen] = React.useState(false);
    const pick = (image: string) => {
        setOpen(false);
        dashboard.lowerThird.edit(cue.id, {image}).catch(failed);
    };
    return (
        <Popover open={open} onOpenChange={setOpen}>
            <PopoverTrigger asChild>
                <Button
                    variant="outline"
                    size="icon-sm"
                    className="overflow-hidden p-0 text-muted-foreground"
                    aria-label={`Picture of ${cue.name}`}
                    title="A picture on it, from the picture library (right-click: none)"
                    onContextMenu={(e) => {
                        e.preventDefault();
                        if (cue.image) {
                            pick("");
                        }
                    }}
                >
                    {cue.image ? <img src={pictureUrl(cue.image)} alt="" className="size-full object-contain"/> : <ImagePlus/>}
                </Button>
            </PopoverTrigger>
            <PopoverContent align="start" className="w-auto"><Library images={images} current={cue.image} onPick={pick}/></PopoverContent>
        </Popover>
    );
}

function Pick<T extends string>({label, value, names, onPick}: {label: string; value: T; names: Record<T, string>; onPick: (value: T) => void}) {
    return (
        <Select value={value} onValueChange={(v) => onPick(v as T)}>
            <SelectTrigger aria-label={label} title={label} className="w-28"><SelectValue/></SelectTrigger>
            <SelectContent>
                {Object.entries<string>(names).map(([key, name]) => <SelectItem key={key} value={key}>{name}</SelectItem>)}
            </SelectContent>
        </Select>
    );
}

/** A color, "" until one is picked. Right-click: none */
function Color({label, none, value, onPick}: {label: string; none: string; value: string; onPick: (color: string) => void}) {
    return (
        <input
            type="color"
            aria-label={label}
            title={`${label} (right-click: ${none})`}
            className="size-8 cursor-pointer rounded border bg-transparent"
            style={{opacity: value ? 1 : 0.4}}
            value={value || NO_COLOR}
            onChange={(e) => e.target.value !== (value || NO_COLOR) && onPick(e.target.value)}
            onContextMenu={(e) => {
                e.preventDefault();
                onPick("");
            }}
        />
    );
}

/** A few choices as buttons side by side, one of them picked */
function Choice<T extends string>({label, value, names, onPick}: {label: string; value: T; names: Record<T, string>; onPick: (value: T) => void}) {
    return (
        <div role="group" aria-label={label} className="flex flex-wrap gap-1">
            {Object.entries<string>(names).map(([key, name]) => (
                <Button key={key} size="sm" variant={key === value ? "default" : "outline"} aria-pressed={key === value} onClick={() => onPick(key as T)}>{name}</Button>
            ))}
        </div>
    );
}

/**
 * A lower third the way the layout shows it, as an approximation to tell the
 * styles apart: without a cue, a sample one. Small ones have only the title.
 */
function Caption({style, cue, small}: {style?: LowerThirdStyle; cue?: LowerThirdCard; small?: boolean}) {
    const background = style?.background || "#12111c";
    const accent = cue?.color || style?.accent || "#ffb800";
    const solid = style?.fill === "accent";
    const text = style?.text || (solid ? background : "#ffffff");
    const width = small ? 3 : 4;
    const bar = solid ? text : accent;
    const title = cue ? sample(cue.title || cue.subtitle) : "Player Name";
    const subtitle = cue ? sample(cue.title && cue.subtitle) : "Commentator";
    return (
        <div
            className={`flex shrink-0 rounded-md bg-[#0c0d11] ${small ? "h-10 w-28 items-center px-1.5" : "h-24 items-end p-2.5"}`}
            style={{justifyContent: small ? "center" : {left: "flex-start", center: "center", right: "flex-end"}[cue?.position ?? "left"]}}
        >
            <div
                className="flex min-w-0 items-center gap-2 px-3 py-1 font-bold"
                style={{
                    background: style?.fill === "none" ? "transparent" : solid ? accent : background,
                    color: text,
                    boxShadow: style?.bar === "bottom" ? `inset 0 -${width}px 0 ${bar}` : style?.bar === "none" ? "none" : `inset ${width}px 0 0 ${bar}`,
                    borderRadius: {theme: 3, square: 0, round: 8, pill: 999}[style?.corners ?? "theme"],
                    fontFamily: style?.font || undefined,
                }}
            >
                {!small && cue?.image && <img src={pictureUrl(cue.image)} alt="" className={`size-7 ${style?.picture === "circle" ? "rounded-full object-cover" : style?.picture === "squircle" ? "rounded-[30%] object-cover" : "object-contain"}`}/>}
                <div className="min-w-0">
                    <div className={`truncate ${small ? "text-[11px]" : "text-lg leading-tight"}`}>{title}</div>
                    {!small && subtitle && <div className="truncate text-xs" style={{color: solid ? text : accent}}>{subtitle}</div>}
                </div>
            </div>
        </div>
    );
}

/** The position, style, color and duration a channel gives the lower thirds added to it */
function Look({of, styles, edit}: {of: LowerThirdChannel; styles: Record<string, string>; edit: (changes: Partial<LowerThirdChannel>) => void}) {
    return (
        <>
            <Pick label="Position" value={of.position} names={POSITIONS} onPick={(position) => edit({position})}/>
            <Pick label="Style" value={of.style} names={styles} onPick={(style) => edit({style})}/>
            <Color label="Its own accent color" none="its style's" value={of.color} onPick={(color) => edit({color})}/>
            <Text saved={of.seconds} field="seconds" onSave={(seconds) => edit({seconds: Number(seconds)})}/>
        </>
    );
}

/** A line of a panel: what it is, then what sets it */
function Line({label, children}: {label: string; children: React.ReactNode}) {
    return (
        <div className="flex items-center gap-3 border-b py-2 last:border-0">
            <span className="w-24 shrink-0 text-[13px] font-semibold">{label}</span>
            <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">{children}</div>
        </div>
    );
}

/** The lower third picked: what it looks like, and everything it's made of */
function CueEditor({cue, styles, channels, images, onStyle}: {cue: LowerThirdCard; styles: LowerThirdStyle[]; channels: Record<string, string>; images: string[]; onStyle: (id: string) => void}) {
    const edit = (changes: Partial<LowerThirdCard>) => dashboard.lowerThird.edit(cue.id, changes).catch(failed);
    // Where a token goes: the text last typed in, the title until then
    const [field, setField] = React.useState<"title" | "subtitle">("title");
    return (
        <>
            <Caption style={styles.find((style) => style.id === cue.style)} cue={cue}/>
            <div>
                <Line label="Title"><Text saved={cue.title} field="title" onFocus={() => setField("title")} onSave={(title) => edit({title: String(title)})}/></Line>
                <Line label="Subtitle"><Text saved={cue.subtitle} field="subtitle" onFocus={() => setField("subtitle")} onSave={(subtitle) => edit({subtitle: String(subtitle)})}/></Line>
                <Line label="Live data">
                    {Object.entries(TOKENS).map(([token, name]) => (
                        <Button key={token} variant="outline" size="xs" title={`Adds {${token}} to the ${field}: it follows the scoreboard`} onClick={() => edit({[field]: `${cue[field]}{${token}}`})}>{name}</Button>
                    ))}
                </Line>
                <Line label="Picture"><Picture cue={cue} images={images}/></Line>
                <Line label="Style">
                    <Pick label="Style" value={cue.style} names={Object.fromEntries(styles.map((style) => [style.id, style.name]))} onPick={(style) => edit({style})}/>
                    <Button variant="link" size="sm" onClick={() => onStyle(cue.style)}>Edit this style</Button>
                </Line>
                <Line label="Channel"><Pick label="Channel" value={cue.channel} names={channels} onPick={(channel) => edit({channel})}/></Line>
                <Line label="Position"><Choice label="Position" value={cue.position} names={POSITIONS} onPick={(position) => edit({position})}/></Line>
                <Line label="Color"><Color label="Its own accent color" none="its style's" value={cue.color} onPick={(color) => edit({color})}/></Line>
                <Line label="On screen"><Text saved={cue.seconds} field="seconds" onSave={(seconds) => edit({seconds: Number(seconds)})}/><span className="text-xs text-muted-foreground">seconds, 0: until hidden</span></Line>
                <Line label="In the loop"><Switch aria-label="In the loop" checked={cue.loop} onCheckedChange={(loop) => edit({loop})}/></Line>
            </div>
        </>
    );
}

/** The style picked. A built-in one stays as it is: a change makes a copy, which onCopy is given */
function StyleEditor({style, used, onCopy}: {style: LowerThirdStyle; used: number; onCopy: (id: string) => void}) {
    const edit = (changes: Partial<LowerThirdStyle>) => dashboard.lowerThird.editStyle(style.id, changes).then((done) => onCopy(done.style), failed);
    return (
        <>
            <Caption style={style}/>
            {style.builtin && <p className="rounded-md border px-3 py-2 text-xs text-muted-foreground">Built-in styles stay as they are. Change any option and HyperDrive makes your own copy.</p>}
            <div>
                <Line label="Name"><Text saved={style.name} field="style" onSave={(name) => name && edit({name: String(name)})}/></Line>
                <Line label={CHOICE_NAMES.fill}><Choice label={CHOICE_NAMES.fill} value={style.fill} names={CHOICES.fill} onPick={(fill) => edit({fill})}/></Line>
                {(["background", "accent", "text"] as const).map((key) => (
                    <Line key={key} label={key[0].toUpperCase() + key.slice(1)}><Color label={`Its ${key} color`} none="the layout theme's" value={style[key]} onPick={(color) => edit({[key]: color})}/></Line>
                ))}
                <Line label={CHOICE_NAMES.bar}><Choice label={CHOICE_NAMES.bar} value={style.bar} names={CHOICES.bar} onPick={(bar) => edit({bar})}/></Line>
                <Line label={CHOICE_NAMES.corners}><Choice label={CHOICE_NAMES.corners} value={style.corners} names={CHOICES.corners} onPick={(corners) => edit({corners})}/></Line>
                <Line label="Font"><Text saved={style.font} field="font" onSave={(font) => edit({font: String(font)})}/></Line>
                <Line label={CHOICE_NAMES.picture}><Choice label={CHOICE_NAMES.picture} value={style.picture} names={CHOICES.picture} onPick={(picture) => edit({picture})}/></Line>
                <Line label={CHOICE_NAMES.motion}><Choice label={CHOICE_NAMES.motion} value={style.motion} names={CHOICES.motion} onPick={(motion) => edit({motion})}/></Line>
            </div>
            <p className="text-xs text-muted-foreground">{used ? `Used by ${used} lower third${used > 1 ? "s" : ""}. They change with it.` : "Not used by any lower third yet."} A font is one installed on the computer OBS runs on.</p>
        </>
    );
}

/**
 * The channels: their names, what lower thirds added to each start with, and
 * the address of the page that shows only that channel, for OBS.
 */
function Channels({channels, styles, up}: {channels: LowerThirdChannel[]; styles: Record<string, string>; up: Record<string, LowerThirdCard | null>}) {
    const set = (next: LowerThirdChannel[]) => dashboard.lowerThird.setChannels(next).catch(failed);
    const add = () => {
        const number = [...Array(channels.length + 2).keys()].find((n) => n > 1 && !channels.some((c) => c.name === `channel ${n}`));
        set([...channels, {...channels[0], name: `channel ${number}`}]);
    };
    return (
        <Panel title="Channels" bodyClassName="p-0" action={<Button size="sm" variant="outline" onClick={add}><Plus/>Add a Channel</Button>}>
            <p className="border-b px-4 py-3 text-xs text-muted-foreground">
                One lower third can be up in each channel. A channel has what lower thirds added to it start with, and its own page to add to OBS,
                which shows only that channel; the layout&apos;s plain page shows them all.
            </p>
            {channels.map((channel, i) => {
                const edit = (changes: Partial<LowerThirdChannel>) => set(channels.map((c, at) => (at === i ? {...c, ...changes} : c)));
                const url = `${BASE_URL}/layout/lower_third/index.html?channel=${encodeURIComponent(channel.name)}`;
                return (
                    <div key={i} className="flex flex-wrap items-center gap-2 border-b px-4 py-2 last:border-0">
                        {/* main is the one links use when they name none */}
                        <Text saved={channel.name} field="name" disabled={i === 0} onSave={(name) => name && edit({name: String(name)})}/>
                        <Look of={channel} styles={styles} edit={edit}/>
                        <Button variant="outline" size="sm" title={url} onClick={() => navigator.clipboard.writeText(url).then(() => toast.success("Copied. Add it to OBS as a browser source."), failed)}>
                            <Link2/>Copy Page Link
                        </Button>
                        <Button variant="secondary" size="sm" className="w-16" disabled={!up[channel.name]} onClick={() => dashboard.lowerThird.run("hide", {channel: channel.name}).catch(failed)}>
                            Hide
                        </Button>
                        <Button variant="ghost" size="icon-sm" className="text-muted-foreground" disabled={i === 0} aria-label={`Delete ${channel.name}`} title="Delete (its lower thirds move to main)" onClick={() => set(channels.filter((_, at) => at !== i))}>
                            <Trash2/>
                        </Button>
                    </div>
                );
            })}
        </Panel>
    );
}

/**
 * Lower Third: the lower thirds the lower_third layout shows, as a list where
 * each is shown by its own button and the one picked is edited in the panel
 * next to it; the styles they pick their look from; the loop that shows them
 * one after the other; and the channels, one lower third up in each.
 */
export default function LowerThirdPage() {
    const lowerThird = useHd((s) => s.lower_third);
    const cues = lowerThird?.presets ?? [];
    const playing = lowerThird?.playing ?? false;
    const channels = lowerThird?.channels ?? [];
    const styles = lowerThird?.styles ?? [];
    const names = Object.fromEntries(channels.map((c) => [c.name, c.name]));
    const images = lowerThird?.images ?? [];
    const active = lowerThird?.active ?? {};
    const up = Object.values(active).filter((card) => !!card);
    const isUp = (cue: LowerThirdCard) => up.some((card) => card.id === cue.id);
    // What the page shows: the list or the styles, the channel the list is narrowed to, and the ones picked
    const [view, setView] = React.useState<"cues" | "styles">("cues");
    const [filter, setFilter] = React.useState<string | null>(null);
    const [open, setOpen] = React.useState(true);
    const [picked, setPicked] = React.useState("");
    const [pickedStyle, setPickedStyle] = React.useState("default");
    const [quick, setQuick] = React.useState("");
    // The lower third the style picked was opened from: it gets the copy of a built-in one that's changed
    const [styleFor, setStyleFor] = React.useState("");
    const cue = cues.find((each) => each.id === picked) ?? cues[0];
    const style = styles.find((each) => each.id === pickedStyle) ?? styles[0];
    const channel = channels.find((each) => each.name === filter) ?? channels[0];
    const styleOf = (each: LowerThirdCard) => styles.find((s) => s.id === each.style);
    const show = (id: string, to: "cues" | "styles" = view, from = "") => {
        (to === "cues" ? setPicked : setPickedStyle)(id);
        setStyleFor(from);
        setView(to);
        setOpen(true);
    };
    const add = (card: Partial<LowerThirdCard>) => dashboard.lowerThird.add(card).then((done) => show(done.presets[done.presets.length - 1].id, "cues"), failed);
    const addStyle = (from: Partial<LowerThirdStyle> = {}) => dashboard.lowerThird.addStyle(from).then((done) => show(done.style, "styles"), failed);
    const showQuick = () => {
        if (quick.trim() && channel) {
            const {name, ...look} = channel;
            dashboard.lowerThird.run("show", {...look, title: quick.trim(), channel: name, seconds: look.seconds || 8}).then(() => setQuick(""), failed);
        }
    };
    const editing = view === "styles" ? style : cue;

    return (
        <PageBody>
            <PageHeader title="Lower Third" description="Captions on stream, through the lower_third layout. One can be up in each channel.">
                <span className={up.length ? "text-[13px] font-semibold text-live" : "text-[13px] text-muted-foreground"}>
                    {up.length ? `On air: ${up.map((card) => sample(card.title || card.subtitle)).join(" · ")}` : "Nothing on air"}
                </span>
                <Button variant={playing ? "default" : "outline"} disabled={!playing && !cues.some((each) => each.loop)} onClick={() => dashboard.lowerThird.run("playlist").catch(failed)}>
                    {playing ? <><Square/>Stop Loop</> : <><Play/>Play Loop</>}
                </Button>
                <Button variant="secondary" disabled={!up.length} onClick={() => dashboard.lowerThird.run("hide").catch(failed)}>Hide All</Button>
            </PageHeader>

            <div className="flex flex-wrap items-start gap-4">
                <Panel
                    className="min-w-0 flex-[999_1_26rem]"
                    bodyClassName="p-0"
                    title={<Choice label="View" value={view} names={{cues: "Lower Thirds", styles: "Styles"}} onPick={(to) => show(to === "cues" ? picked : pickedStyle, to)}/>}
                    action={
                        <div className="flex gap-2">
                            <Popover>
                                <PopoverTrigger asChild><Button size="sm" variant="outline" title="The picture library: the logos and avatars lower thirds pick from"><Images/>Pictures</Button></PopoverTrigger>
                                <PopoverContent align="end" className="w-auto"><Library images={images}/></PopoverContent>
                            </Popover>
                            {view === "cues"
                                ? <Button size="sm" onClick={() => add({channel: channel?.name})}><Plus/>New</Button>
                                : <Button size="sm" onClick={() => addStyle()}><Plus/>New Style</Button>}
                        </div>
                    }
                >
                    {view === "cues" ? (
                        <>
                            <div className="flex flex-wrap items-center gap-1.5 border-b px-4 py-3">
                                {[null, ...channels.map((c) => c.name)].map((name) => (
                                    <Button key={name ?? ""} size="sm" variant={name === filter ? "default" : "outline"} aria-pressed={name === filter} className="rounded-full" onClick={() => setFilter(name)}>
                                        {name && <span className={`size-2 rounded-full ${active[name] ? "bg-live" : "bg-muted-foreground/40"}`}/>}
                                        {name ?? "All"}
                                        <span className="opacity-70">{cues.filter((each) => !name || each.channel === name).length}</span>
                                    </Button>
                                ))}
                                <Input aria-label="Quick text" placeholder="Quick text: Enter shows it" title="Shows a text once, in the channel picked, without adding it to the list" className="min-w-40 flex-1" value={quick} onChange={(e) => setQuick(e.target.value)} onKeyDown={(e) => e.key === "Enter" && showQuick()}/>
                            </div>
                            {cues.length === 0 && <div className="p-4"><EmptyState>No lower thirds yet. Make one, then type its title.</EmptyState></div>}
                            {cues.filter((each) => !filter || each.channel === filter).map((each) => (
                                <div key={each.id} className={`flex items-center gap-3 border-b px-4 py-2 last:border-0 ${isUp(each) ? "bg-primary/15" : open && each === cue ? "bg-accent" : ""}`}>
                                    <button type="button" aria-label={`Edit ${nameOf(each)}`} className="flex min-w-0 flex-1 items-center gap-3 text-left" onClick={() => show(each.id)}>
                                        <Caption style={styleOf(each)} cue={each} small/>
                                        <span className="min-w-0">
                                            <span className="block truncate text-[13px] font-semibold">{nameOf(each)}</span>
                                            <span className="block truncate text-xs text-muted-foreground">
                                                {[isUp(each) && "On air", each.channel, styleOf(each)?.name, each.seconds ? `${each.seconds} s` : "Until hidden", each.loop && "Loop"].filter(Boolean).join("  ·  ")}
                                            </span>
                                        </span>
                                    </button>
                                    <Button variant={isUp(each) ? "default" : "secondary"} size="sm" className="w-16" onClick={() => dashboard.lowerThird.run("toggle", {preset: each.id}).catch(failed)}>
                                        {isUp(each) ? "Hide" : "Show"}
                                    </Button>
                                </div>
                            ))}
                        </>
                    ) : (
                        <div className="grid grid-cols-[repeat(auto-fill,minmax(11rem,1fr))] gap-3 p-4">
                            {styles.map((each) => (
                                <button key={each.id} type="button" className={`flex flex-col gap-2 rounded-lg border p-2 text-left ${open && each === style ? "border-primary bg-primary/15" : "hover:bg-accent"}`} onClick={() => show(each.id)}>
                                    <Caption style={each}/>
                                    <span className="flex items-center gap-2 text-[13px] font-semibold"><span className="min-w-0 flex-1 truncate">{each.name}</span><span className="text-xs font-normal text-muted-foreground">{each.builtin ? "Built-in" : "Yours"}</span></span>
                                </button>
                            ))}
                        </div>
                    )}
                </Panel>

                {open && editing && (
                    <Panel
                        className="min-w-0 flex-[1_1_22rem]"
                        bodyClassName="flex flex-col gap-3"
                        title={<span className="block truncate">{view === "cues" ? nameOf(cue) : style.name}</span>}
                        action={
                            <div className="flex items-center gap-2">
                                <span className="text-[11px] font-bold whitespace-nowrap text-muted-foreground">{view === "styles" ? (style.builtin ? "BUILT-IN" : "YOURS") : isUp(cue) ? "ON AIR" : "OFF AIR"}</span>
                                <Button variant="ghost" size="icon-sm" aria-label="Close the editor" title="Close (pick one to edit it)" onClick={() => setOpen(false)}><X/></Button>
                            </div>
                        }
                    >
                        {view === "cues"
                            ? <CueEditor key={cue.id} cue={cue} styles={styles} channels={names} images={images} onStyle={(id) => show(id, "styles", cue.id)}/>
                            : <StyleEditor key={style.id} style={style} used={cues.filter((each) => each.style === style.id).length} onCopy={(id) => {
                                if (id !== style.id && styleFor) dashboard.lowerThird.edit(styleFor, {style: id}).catch(failed);
                                setPickedStyle(id);
                            }}/>}
                        <div className="flex flex-wrap gap-2">
                            {view === "cues" ? (
                                <>
                                    <Button variant="ghost" size="sm" className="text-muted-foreground" onClick={() => dashboard.lowerThird.remove(cue.id).catch(failed)}><Trash2/>Delete</Button>
                                    <span className="flex-1"/>
                                    <Button variant="outline" size="sm" onClick={() => add({...cue, id: undefined})}><Copy/>Duplicate</Button>
                                    <Button size="sm" className="w-20" variant={isUp(cue) ? "default" : "secondary"} onClick={() => dashboard.lowerThird.run("toggle", {preset: cue.id}).catch(failed)}>{isUp(cue) ? "Hide" : "Show"}</Button>
                                </>
                            ) : (
                                <>
                                    <Button variant="ghost" size="sm" className="text-muted-foreground" disabled={style.builtin} onClick={() => dashboard.lowerThird.removeStyle(style.id).catch(failed)}><Trash2/>Delete</Button>
                                    <span className="flex-1"/>
                                    <Button variant="outline" size="sm" onClick={() => addStyle({...style, name: `${style.name} Copy`})}><Copy/>Duplicate</Button>
                                </>
                            )}
                        </div>
                    </Panel>
                )}
            </div>

            {channels.length > 0 && <Channels channels={channels} styles={Object.fromEntries(styles.map((each) => [each.id, each.name]))} up={active}/>}
        </PageBody>
    );
}
