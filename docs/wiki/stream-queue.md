# Stream queue

The [Stream Queue](hyperdrive://open/stream-queue) tab lists the sets coming up on each
stream, shows when each one should start, and can load the next one onto the scoreboard
when a set ends.

It needs a Start.GG event (see [Tournaments](tournaments.md)).

## Streams

Streams in Start.GG's stream queue are added automatically (turn off **Add Start.GG's
streams automatically**, in the ⚙ menu, to pick them yourself). **+** adds a stream by hand:
type its name, e.g. the Twitch channel. A stream with the same name as one in Start.GG's
stream queue gets its queue. A tab's ✕ removes its stream.

For each stream:

| Option | What it does |
| - | - |
| **Scoreboard** | The scoreboard showing this stream's sets |
| **Load Next Set** | Loads the queue's next set into that scoreboard now |

**After a Set**, at the top, is what happens when the set on a stream's scoreboard is over
(reported, or finished on Start.GG): *Do nothing*, *Ask to Load the Next Set* (the default)
or *Load the next set*.

## The queue

Each set shows its station, its status (*In progress*, *Called*, *Finished*, or *On stream*
for the set on the stream's scoreboard) and when it **Starts**: an estimate, from how long
the event's last sets took. Double-click a set to load it; drag sets to reorder them.

The buttons under the queue:

| Button | What it does |
| - | - |
| **Load into Scoreboard** | Loads the selected set into the stream's scoreboard |
| **▲**, **▼** | Moves the set up or down |
| **Remove** | Takes the set out of this queue (Start.GG's queue isn't changed) |
| **Add set…** | Adds a set of the event |
| **Add custom…** | Adds a set that isn't on Start.GG, e.g. an exhibition |
| **Reset** | Back to Start.GG's queue, undoing the changes made here |

Right-click a set for **Load into Scoreboard**, **Move to the Top** and **Remove**.

Changes made here only change HyperDrive's queue, not Start.GG's.

### Calling sets and assigning streams on Start.GG

With a Start.GG API token from an admin of the tournament (in
[Settings › API keys](hyperdrive://open/settings/api-keys)), right-click a set and open
**On Start.GG** to:

- **Call the Set**, which notifies the players.
- **Assign to** the stream, or **Assign to Station**.
- **Update the Streams and Stations** from Start.GG.

## Updating

The queues update by themselves; **Update Every** sets how often (15 seconds by default).
The button before it, **Update the Queues Now**, updates them immediately.

## Layouts

- `stream_queue/index.html`: the next sets of the stream linked to the layout's scoreboard.
- `stream_queue/index-multistream.html`: every stream's queue.
- `stream_queue/index-stations.html`: a station's queue.
- `stream_queue/next_match.html`, `stream_queue_simple/`: just the next set.

`layout/stream_queue/readme.md` explains which queue each one shows and its options.
