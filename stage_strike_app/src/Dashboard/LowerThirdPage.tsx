import React from "react";
import {Play, Square, Trash2} from "lucide-react";
import {toast} from "sonner";
import {dashboard, type LowerThirdCard} from "./api";
import {useHd} from "./stateTypes";
import {EmptyState, PageBody, PageHeader, Panel, useOptimistic} from "./ui";
import {Button} from "@/components/ui/button";
import {Input} from "@/components/ui/input";
import {Label} from "@/components/ui/label";
import {Switch} from "@/components/ui/switch";

const TOKENS = ["p1", "p2", "score1", "score2", "phase", "match", "best_of", "tournament", "event", "c1", "c2"];

const failed = () => toast.error("Couldn't do it.");

function PresetRow({number, preset, up}: {number: number; preset: LowerThirdCard & {name: string; loop: boolean}; up: boolean}) {
    const [loop, setLoop] = useOptimistic(preset.loop);
    return (
        <div className="flex min-h-13 items-center gap-3 border-b px-4 last:border-0">
            <Switch
                aria-label={`${preset.name} in the playlist`}
                title="In the playlist"
                checked={loop}
                onCheckedChange={(on) => {
                    setLoop(on);
                    dashboard.lowerThird.setLoop(number, on).catch(failed);
                }}
            />
            <span className="flex min-w-0 flex-1 flex-col leading-snug">
                <span className="truncate text-[13px] font-semibold">{preset.title || preset.subtitle}</span>
                {preset.title && preset.subtitle && <span className="truncate text-xs text-muted-foreground">{preset.subtitle}</span>}
            </span>
            <span className="text-xs text-muted-foreground">{preset.seconds ? `${preset.seconds} s` : "Until hidden"}</span>
            <Button variant={up ? "default" : "secondary"} size="sm" className="w-16" onClick={() => dashboard.lowerThird.run("toggle", {preset: number}).catch(failed)}>
                {up ? "Hide" : "Show"}
            </Button>
            <Button variant="ghost" size="icon-sm" className="text-muted-foreground" aria-label={`Delete ${preset.name}`} title="Delete Preset" onClick={() => dashboard.lowerThird.deletePreset(number).catch(failed)}>
                <Trash2/>
            </Button>
        </div>
    );
}

/**
 * Lower Third: a title and subtitle shown by the lower_third layout, the
 * presets, and the playlist that shows them one after the other.
 */
export default function LowerThirdPage() {
    const lowerThird = useHd((s) => s.lower_third);
    const active = lowerThird?.active ?? null;
    const presets = lowerThird?.presets ?? [];
    const playing = lowerThird?.playing ?? false;
    const [card, setCard] = React.useState<LowerThirdCard>({title: "", subtitle: "", seconds: 8});
    const [field, setField] = React.useState<"title" | "subtitle">("title");
    const empty = !card.title.trim() && !card.subtitle.trim();

    const show = (e: React.FormEvent) => {
        e.preventDefault();
        if (!empty) {
            dashboard.lowerThird.run("show", card).catch(failed);
        }
    };

    return (
        <PageBody>
            <PageHeader title="Lower Third" description="A title and subtitle on stream, through the lower_third layout.">
                <span className={active ? "text-[13px] font-semibold text-live" : "text-[13px] text-muted-foreground"}>
                    {active ? `On screen: ${[active.title, active.subtitle].filter(Boolean).join(" — ")}` : "Nothing on screen"}
                </span>
                <Button variant="secondary" disabled={!active} onClick={() => dashboard.lowerThird.run("hide").catch(failed)}>Hide</Button>
            </PageHeader>

            <div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
                <Panel title="Show a Lower Third">
                    <form onSubmit={show} className="flex flex-col gap-3">
                        {(["title", "subtitle"] as const).map((key) => (
                            <div key={key} className="flex flex-col gap-1.5">
                                <Label htmlFor={`lower-third-${key}`}>{key === "title" ? "Title" : "Subtitle"}</Label>
                                <Input id={`lower-third-${key}`} value={card[key]} onFocus={() => setField(key)} onChange={(e) => setCard({...card, [key]: e.target.value})}/>
                            </div>
                        ))}
                        <div className="flex flex-wrap gap-1.5">
                            {TOKENS.map((token) => (
                                <Button key={token} type="button" variant="outline" size="xs" className="font-mono" title="Filled in by the layout, and follows the scoreboard" onClick={() => setCard({...card, [field]: `${card[field]}{${token}}`})}>
                                    {`{${token}}`}
                                </Button>
                            ))}
                        </div>
                        <div className="flex flex-wrap items-end gap-2">
                            <div className="flex flex-col gap-1.5">
                                <Label htmlFor="lower-third-seconds">Seconds (0: until hidden)</Label>
                                <Input id="lower-third-seconds" type="number" min={0} max={600} className="w-32" value={card.seconds} onChange={(e) => setCard({...card, seconds: Math.max(0, Math.floor(Number(e.target.value)) || 0)})}/>
                            </div>
                            <Button type="submit" disabled={empty}>Show</Button>
                            <Button type="button" variant="secondary" disabled={empty} onClick={() => dashboard.lowerThird.savePreset(card).catch(() => toast.error("Couldn't save it: it may already be a preset."))}>
                                Save as Preset
                            </Button>
                        </div>
                    </form>
                </Panel>

                <Panel
                    title="Presets"
                    bodyClassName="p-0"
                    action={
                        <Button variant={playing ? "default" : "outline"} size="sm" disabled={!playing && !presets.some((p) => p.loop)} onClick={() => dashboard.lowerThird.run("playlist").catch(failed)}>
                            {playing ? <><Square/>Stop Playlist</> : <><Play/>Play Presets</>}
                        </Button>
                    }
                >
                    <p className="border-b px-4 py-3 text-xs text-muted-foreground">
                        The playlist shows the switched-on presets one after the other, each for its duration, until one is shown or hidden by hand.
                    </p>
                    {presets.length === 0
                        ? <div className="p-4"><EmptyState>No presets yet.</EmptyState></div>
                        : presets.map((preset, i) => (
                            <PresetRow
                                key={`${i}-${preset.name}`}
                                number={i + 1}
                                preset={preset}
                                up={!!active && active.title === preset.title && active.subtitle === preset.subtitle}
                            />
                        ))}
                </Panel>
            </div>
        </PageBody>
    );
}
