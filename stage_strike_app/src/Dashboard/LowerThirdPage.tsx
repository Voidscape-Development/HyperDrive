import React from "react";
import {ImagePlus, Play, Plus, Square, Trash2} from "lucide-react";
import {toast} from "sonner";
import {dashboard, type LowerThirdCard} from "./api";
import {useHd} from "./stateTypes";
import {BASE_URL} from "../env";
import {EmptyState, PageBody, PageHeader, Panel} from "./ui";
import {Button} from "@/components/ui/button";
import {Input} from "@/components/ui/input";
import {Select, SelectContent, SelectItem, SelectTrigger, SelectValue} from "@/components/ui/select";
import {Switch} from "@/components/ui/switch";

const TOKENS = ["p1", "p2", "score1", "score2", "phase", "match", "best_of", "tournament", "event", "c1", "c2"];
const POSITIONS = {left: "Left", center: "Center", right: "Right"};
const STYLES = {default: "Card", solid: "Solid", minimal: "Text Only"};
// A lower third's own color is "" until one is picked: the picker needs one
const NO_COLOR = "#888888";

const failed = () => toast.error("Couldn't do it.");

/** A text of a lower third, saved when it's done being typed */
function Text({cue, field, onFocus}: {cue: LowerThirdCard; field: "title" | "subtitle" | "seconds"; onFocus?: (input: HTMLInputElement) => void}) {
    // Not on every state update: that would undo what's being typed
    const saved = String(cue[field]);
    const [value, setValue] = React.useState(saved);
    React.useEffect(() => setValue(saved), [saved]);
    const seconds = field === "seconds";
    return (
        <Input
            aria-label={seconds ? "Seconds (0: until hidden)" : field === "title" ? "Title" : "Subtitle"}
            title={seconds ? "Seconds on screen (0: until hidden)" : undefined}
            placeholder={seconds ? undefined : field === "title" ? "Title" : "Subtitle"}
            type={seconds ? "number" : "text"}
            min={0}
            max={600}
            className={seconds ? "w-20" : "min-w-32 flex-1"}
            value={value}
            onFocus={(e) => onFocus?.(e.target)}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && e.currentTarget.blur()}
            onBlur={() => {
                const next = seconds ? Math.max(0, Math.floor(Number(value)) || 0) : value.trim();
                if (next !== cue[field]) {
                    dashboard.lowerThird.edit(cue.id, {[field]: next}).catch(failed);
                }
            }}
        />
    );
}

/** A lower third's picture: click to send one from this device, right-click for none */
function Picture({cue}: {cue: LowerThirdCard}) {
    const input = React.useRef<HTMLInputElement>(null);
    const src = /^(https?:|data:)/.test(cue.image) ? cue.image : `${BASE_URL}/${cue.image}`;
    return (
        <>
            <input
                ref={input}
                type="file"
                accept="image/*"
                className="hidden"
                onChange={(e) => {
                    const file = e.target.files?.[0];
                    e.target.value = "";
                    if (file) {
                        dashboard.lowerThird.setImage(cue.id, file).catch(() => toast.error("Couldn't use that picture (10 MB at most)."));
                    }
                }}
            />
            <Button
                variant="outline"
                size="icon-sm"
                className="overflow-hidden p-0 text-muted-foreground"
                aria-label={`Picture of ${cue.name}`}
                title="A picture on it: a logo, an avatar (right-click: none)"
                onClick={() => input.current?.click()}
                onContextMenu={(e) => {
                    e.preventDefault();
                    if (cue.image) {
                        dashboard.lowerThird.edit(cue.id, {image: ""}).catch(failed);
                    }
                }}
            >
                {cue.image ? <img src={src} alt="" className="size-full object-contain"/> : <ImagePlus/>}
            </Button>
        </>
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

function Row({cue, up, channels, onFocus}: {cue: LowerThirdCard; up: boolean; channels: Record<string, string>; onFocus: (input: HTMLInputElement) => void}) {
    const edit = (changes: Partial<LowerThirdCard>) => dashboard.lowerThird.edit(cue.id, changes).catch(failed);
    return (
        <div className="flex flex-wrap items-center gap-2 border-b px-4 py-2 last:border-0">
            <Text cue={cue} field="title" onFocus={onFocus}/>
            <Text cue={cue} field="subtitle" onFocus={onFocus}/>
            <Picture cue={cue}/>
            {Object.keys(channels).length > 1 && <Pick label="Channel" value={cue.channel} names={channels} onPick={(channel) => edit({channel})}/>}
            <Pick label="Position" value={cue.position} names={POSITIONS} onPick={(position) => edit({position})}/>
            <Pick label="Style" value={cue.style} names={STYLES} onPick={(style) => edit({style})}/>
            <input
                type="color"
                aria-label="Color"
                title="Its color (right-click: the layout theme's accent)"
                className="size-8 cursor-pointer rounded border bg-transparent"
                style={{opacity: cue.color ? 1 : 0.4}}
                value={cue.color || NO_COLOR}
                onChange={(e) => e.target.value !== (cue.color || NO_COLOR) && edit({color: e.target.value})}
                onContextMenu={(e) => {
                    e.preventDefault();
                    edit({color: ""});
                }}
            />
            <Text cue={cue} field="seconds"/>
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
 * Lower Third: the list of lower thirds the lower_third layout shows, each
 * edited in place and shown by its own button, one per channel, and the
 * loop that shows them one after the other. The channels are set in
 * HyperDrive's settings.
 */
export default function LowerThirdPage() {
    const lowerThird = useHd((s) => s.lower_third);
    const cues = lowerThird?.presets ?? [];
    const playing = lowerThird?.playing ?? false;
    const channels = Object.fromEntries((lowerThird?.channels ?? []).map((c) => [c.name, c.name]));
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
                action={<Button size="sm" onClick={() => dashboard.lowerThird.add().catch(failed)}><Plus/>Add</Button>}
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
                    : cues.map((cue) => <Row key={cue.id} cue={cue} up={up.some((card) => card.id === cue.id)} channels={channels} onFocus={(input) => (text.current = input)}/>)}
            </Panel>
        </PageBody>
    );
}
