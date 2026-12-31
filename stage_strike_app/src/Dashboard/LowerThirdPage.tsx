import React from "react";
import {Ban, ImagePlus, Images, Link2, Play, Plus, Square, Trash2} from "lucide-react";
import {toast} from "sonner";
import {dashboard, type LowerThirdCard, type LowerThirdChannel} from "./api";
import {useHd} from "./stateTypes";
import {BASE_URL} from "../env";
import {EmptyState, PageBody, PageHeader, Panel} from "./ui";
import {Button} from "@/components/ui/button";
import {Input} from "@/components/ui/input";
import {Popover, PopoverContent, PopoverTrigger} from "@/components/ui/popover";
import {Select, SelectContent, SelectItem, SelectTrigger, SelectValue} from "@/components/ui/select";
import {Switch} from "@/components/ui/switch";

const TOKENS = ["p1", "p2", "score1", "score2", "phase", "match", "best_of", "tournament", "event", "c1", "c2"];
const POSITIONS = {left: "Left", center: "Center", right: "Right"};
const STYLES = {default: "Card", solid: "Solid", minimal: "Text Only"};
// A lower third's own color is "" until one is picked: the picker needs one
const NO_COLOR = "#888888";

const failed = () => toast.error("Couldn't do it.");

type Field = "title" | "subtitle" | "seconds" | "name";
const FIELDS = {title: "Title", subtitle: "Subtitle", seconds: "Seconds (0: until hidden)", name: "Channel name"};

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

/** The position, style, color and duration of a lower third, or the ones a channel gives */
function Look({of, edit}: {of: LowerThirdChannel; edit: (changes: Partial<LowerThirdChannel>) => void}) {
    return (
        <>
            <Pick label="Position" value={of.position} names={POSITIONS} onPick={(position) => edit({position})}/>
            <Pick label="Style" value={of.style} names={STYLES} onPick={(style) => edit({style})}/>
            <input
                type="color"
                aria-label="Color"
                title="Its color (right-click: the layout theme's accent)"
                className="size-8 cursor-pointer rounded border bg-transparent"
                style={{opacity: of.color ? 1 : 0.4}}
                value={of.color || NO_COLOR}
                onChange={(e) => e.target.value !== (of.color || NO_COLOR) && edit({color: e.target.value})}
                onContextMenu={(e) => {
                    e.preventDefault();
                    edit({color: ""});
                }}
            />
            <Text saved={of.seconds} field="seconds" onSave={(seconds) => edit({seconds: Number(seconds)})}/>
        </>
    );
}

function Row({cue, up, channels, images, onFocus}: {cue: LowerThirdCard; up: boolean; channels: Record<string, string>; images: string[]; onFocus: (input: HTMLInputElement) => void}) {
    const edit = (changes: Partial<LowerThirdCard>) => dashboard.lowerThird.edit(cue.id, changes).catch(failed);
    return (
        <div className="flex flex-wrap items-center gap-2 border-b px-4 py-2 last:border-0">
            <Text saved={cue.title} field="title" onFocus={onFocus} onSave={(title) => edit({title: String(title)})}/>
            <Text saved={cue.subtitle} field="subtitle" onFocus={onFocus} onSave={(subtitle) => edit({subtitle: String(subtitle)})}/>
            <Picture cue={cue} images={images}/>
            {Object.keys(channels).length > 1 && <Pick label="Channel" value={cue.channel} names={channels} onPick={(channel) => edit({channel})}/>}
            <Look of={cue} edit={edit}/>
            <Switch aria-label={`${cue.name} in the loop`} title="In the loop" checked={cue.loop} onCheckedChange={(loop) => edit({loop})}/>
            <Button variant={up ? "default" : "secondary"} size="sm" className="w-16" onClick={() => dashboard.lowerThird.run("toggle", {preset: cue.id}).catch(failed)}>
                {up ? "Hide" : "Show"}
            </Button>
            <Button variant="ghost" size="icon-sm" className="text-muted-foreground" aria-label={`Delete ${cue.name}`} title="Delete" onClick={() => dashboard.lowerThird.remove(cue.id).catch(failed)}>
                <Trash2/>
            </Button>
        </div>
    );
}

/**
 * The channels: their names, what lower thirds added to each start with, and
 * the address of the page that shows only that channel, for OBS.
 */
function Channels({channels, up}: {channels: LowerThirdChannel[]; up: Record<string, LowerThirdCard | null>}) {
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
                        <Look of={channel} edit={edit}/>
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
 * Lower Third: the list of lower thirds the lower_third layout shows, each
 * edited in place and shown by its own button, one per channel, and the
 * loop that shows them one after the other, and the channels.
 */
export default function LowerThirdPage() {
    const lowerThird = useHd((s) => s.lower_third);
    const cues = lowerThird?.presets ?? [];
    const playing = lowerThird?.playing ?? false;
    const channels = lowerThird?.channels ?? [];
    const names = Object.fromEntries(channels.map((c) => [c.name, c.name]));
    const images = lowerThird?.images ?? [];
    const up = Object.values(lowerThird?.active ?? {}).filter((card) => !!card);
    // Where a token goes: the text last typed in
    const text = React.useRef<HTMLInputElement | null>(null);

    const insert = (token: string) => {
        const input = text.current;
        if (!input?.isConnected) {
            toast.info("Click a title or a subtitle first.");
            return;
        }
        // Through the input's own setter, so React sees the change, then saved on blur
        Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!.call(input, `${input.value}{${token}}`);
        input.dispatchEvent(new Event("input", {bubbles: true}));
        input.focus();
    };

    return (
        <PageBody>
            <PageHeader title="Lower Third" description="Titles on stream, through the lower_third layout. One can be up in each channel.">
                <span className={up.length ? "text-[13px] font-semibold text-live" : "text-[13px] text-muted-foreground"}>
                    {up.length ? `On screen: ${up.map((card) => [card.title, card.subtitle].filter(Boolean).join(" — ")).join(" · ")}` : "Nothing on screen"}
                </span>
                <Button variant={playing ? "default" : "outline"} disabled={!playing && !cues.some((cue) => cue.loop)} onClick={() => dashboard.lowerThird.run("playlist").catch(failed)}>
                    {playing ? <><Square/>Stop Loop</> : <><Play/>Play Loop</>}
                </Button>
                <Button variant="secondary" disabled={!up.length} onClick={() => dashboard.lowerThird.run("hide").catch(failed)}>Hide All</Button>
            </PageHeader>

            <Panel
                title="Lower Thirds"
                bodyClassName="p-0"
                action={
                    <div className="flex gap-2">
                        <Popover>
                            <PopoverTrigger asChild><Button size="sm" variant="outline" title="The picture library: the logos and avatars lower thirds pick from"><Images/>Pictures</Button></PopoverTrigger>
                            <PopoverContent align="end" className="w-auto"><Library images={images}/></PopoverContent>
                        </Popover>
                        <Button size="sm" onClick={() => dashboard.lowerThird.add().catch(failed)}><Plus/>Add</Button>
                    </div>
                }
            >
                <div className="flex flex-wrap items-center gap-1.5 border-b px-4 py-3">
                    <span className="mr-1 text-xs text-muted-foreground">Follows the scoreboard:</span>
                    {TOKENS.map((token) => (
                        <Button key={token} variant="outline" size="xs" className="font-mono" onMouseDown={(e) => e.preventDefault()} onClick={() => insert(token)}>
                            {`{${token}}`}
                        </Button>
                    ))}
                </div>
                {cues.length === 0
                    ? <div className="p-4"><EmptyState>No lower thirds yet. Add one, then type its title.</EmptyState></div>
                    : cues.map((cue) => <Row key={cue.id} cue={cue} up={up.some((card) => card.id === cue.id)} channels={names} images={images} onFocus={(input) => (text.current = input)}/>)}
            </Panel>

            {channels.length > 0 && <Channels channels={channels} up={lowerThird?.active ?? {}}/>}
        </PageBody>
    );
}
