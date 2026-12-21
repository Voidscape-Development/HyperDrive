import {AlertTriangle} from "lucide-react";
import {Alert, AlertDescription, AlertTitle} from "@/components/ui/alert";

/*
 * Why the reporting pages can't do their job right now, if they can't.
 */

const MESSAGES: Record<string, [string, string]> = {
    NO_TOURNAMENT: ["No tournament loaded", "Load a Start.GG event in HyperDrive (or from the dashboard's sidebar) to report its sets."],
    NOT_STARTGG: ["Not a Start.GG event", "Reporting from the web pages only works with Start.GG events."],
    STATIONS_DISABLED: ["Reporting stations are off", "Turn them on in HyperDrive's Settings › Web Reporting."],
    OFFLINE: ["No connection to production", "This page keeps trying. Notify a tournament organizer if it stays like this."],
};

export function ReportingNotice({error, data}: {
    error: {code: string; message: string} | null;
    data?: {error?: string; hasToken?: boolean} | null;
}) {
    let notice: [string, string] | null = null;
    if (error) {
        notice = MESSAGES[error.code] ?? ["Couldn't get the sets", error.message];
    } else if (data?.error) {
        notice = ["Start.GG couldn't be reached", `${data.error}. The sets shown may be out of date.`];
    } else if (data && data.hasToken === false) {
        notice = ["No Start.GG API token", "Set one in HyperDrive's Settings › API Keys, from an account that's an admin of the tournament, to report sets."];
    }
    if (!notice) {
        return null;
    }
    return (
        <Alert className="border-warning/50">
            <AlertTriangle className="text-warning"/>
            <AlertTitle>{notice[0]}</AlertTitle>
            <AlertDescription>{notice[1]}</AlertDescription>
        </Alert>
    );
}
