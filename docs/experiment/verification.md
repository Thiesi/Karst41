# What I exercised

Experiment based on `5e7176d5`. Local Windows development machine.
Python 3.12.10 for the game, tests and matched native stdio door.
Adjacent read-only NetBBS checkout `dcf24747` (7.45.0). I also
started the simple console route with Python 3.14.10 at 80 by 24,
tried E, V, B and movement and left with Ctrl-X and Y. It returned
zero and removed the visit.

I then used `--keep` in the same Windows console. I left the first
time while I still had a number. On returning, I took the
Halvard-Ostrom card, passed the drone and signed as Gauze, a Hardline.
I went out onto Clinic Row, gained 25 XP and quit there. On a
third launch the band read Gauze. P showed the card, template,
25 XP, 130 HP and 200 chits. I still had the way to the bar.
All three used 80 by 24. I changed the colour setting from 16 to
truecolour to 256 and stopped the service between visits.

### The Windows visit

`experiment/first-play-01` pins `92726e9d`. I compared all 987
files in the local visit fingerprint against a new detached
checkout. After converting line endings, every byte matched. On
disk 266 JSON files and three maps in the working copy had
different line endings. That matters for reopening a saved visit.
The launcher's check uses the bytes on disk. I left both the check
and the game files alone.

The [Windows backup](first-play-01-windows.zip) has exactly the
987 tracked files under `src/karst41`, the tagged console launcher
and the licence. I unpacked it into private scratch, checked every
file and matched the working copy's fingerprint. All the directories
for accounts, configuration, tokens, saves and test runs are
excluded. These are SHA-256 values.

| File or tree | Digest |
| --- | --- |
| ZIP | `f095c7083f4cae91c96525ef1a018e1650993d294be893926113d7e44a8d6f8b` |
| Local visitor build | `c540f935e82f2bd3835218e8ab947c79f840e7977d753c162bfe920d8338658e` |
| Fresh tag checkout | `48fdfc86a1b93b9d5fd5632ac4cf8c9418f7ee71cb83555149b67185d98767b7` |

I ran `python scripts/play_local.py --keep` from the extracted copy,
at 80 by 24 in 256 colours. I held on, took the Sablier card,
passed on the range and signed as Bell鉄, a Cantor. The Hall
terminal offered F9, but the key had no effect. I left with Ctrl-X
and Y and waited for the service to close. Exit 0.

For the next call I used the [optional Windows input
setting](windows_keys.py) in a copy of the review directory
beside the same launcher. The same name, card, counter, 100 HP
and 200 chits. F9 opened the Hall terminal. V showed a Choir Surge
and the planned curfew. I came back through Esc, moved with
Shift-Right, checked my papers, used **.** then **4** and Enter
to find the street door and **E** to leave. I walked and ran across
Clinic Row to the Plaza. The civic sign had the same wide name.
Ctrl-X and Y again. Exit 0.

Separately, I sent the same keys to the actual local reader and
decoder through a Windows pseudoterminal. The regular reader
lost F1, F5 and F9 and interpreted Shift-Tab and Shift-Up as
plain keys. With the optional setting, the child received the
function keys, four arrows, all four shifted arrows, Shift-Tab,
Home, End, PgUp, PgDn, Ctrl-P, Ctrl-O, Ctrl-X, Enter, É and 鉄
as intended. The original console mode was restored both after
an exception and after success. No changes to the game, native
stdio door or service. I did not test every Windows keyboard
layout, emulator shortcut or non-BMP character.

## Actual play

See the [walks](review.md) for what happened, the [comparison
screens](screens.md) for the differences and the [change
record](changes.md) for the interventions. These are my own play
sessions. I saw the terminal output and chose the keys as I went.
All used separate development data. Nobody else was asked to play.

* Before any change I created Tern on an ordinary local node.
  I walked all four commissions to payment. I also lost my way,
  made a wrong turn down a wire, shot the wrong person, died and
  came back. I looked up the letting office when I couldn't find
  it. I still had to walk there.
* After the first complete version I started over with Rill.
  I followed the consequences back to the people on Block Street.
  That trip changed the outcome of the redesign. Further new
  callers went back to the bar, the lobby, the Hub, the wire and
  the Hall on different terms.
* I also ran more than one caller at once. These were independent
  NetBBS logins to one disposable game. I saw the two bodies, used
  the same street, train, hatch and wire, checked the separate
  records, and came back across an actual service restart. I waited
  for real events. The captures use NetBBS's terminal in Edge
  rendering the stream from its Telnet door.
* [Ash and Rook](walk-nine.md) used the same native door twice
  in local stdio mode. No BBS transport on this walk. I recorded
  the two real output streams, selected cuts and processed them
  through NetBBS's xterm.js. For each cut I replayed just the
  screen in a clean terminal and checked glyphs, widths, colours
  and attributes before capture in Edge. No test accounts,
  drops, databases, keys or tokens are shipped.

* [Sill](walk-ten.md) and [Reed and Tack](walk-eleven.md) also
  used local stdio. The last two were simultaneous. All 61 and
  122 selected cuts respectively passed the same cell comparison
  and were photographed in offline Edge. The walks include the
  smaller selection I kept.

* [ace and Awl](walk-twelve.md) played together at `f5887580` on
  local NetBBS over Telnet. 80 by 24 and 132 by 50. Same fresh
  service and two native stdio doors. I kept 87 screens from
  369 marked moments checked as above. The doors closed and the
  service stopped normally. I discarded the private test node.

* [Blue and Gold](walk-thirteen.md) on `19171daa`. Two new native
  doors through local NetBBS over Telnet. 80 by 24 and 132 by 50.
  I kept 97 of 462 checked cuts. The capture helper lagged in the
  fight. I saw the death on the next read. I continued with the new
  body on the same connection. Both completed all four stories. The
  node closed normally and I discarded the test installation.

* [Plum and Mint](walk-fourteen.md) on `1d16df04`. Again local
  NetBBS over Telnet. 80 by 24 and 132 by 50. Of 548 marked
  moments I replayed 140 in the BBS terminal in Edge and kept
  43. Both finished all four jobs. One had to take the third
  a second time for pay. Both left normally. I closed the node,
  drained the service and discarded the private installation.
* [Tallow](walk-fifteen.md) on `b3043b9a`. Fresh Cantor. 52 minutes
  through four jobs and back to the bed, including the third note,
  at 120 by 36 over the private NetBBS node. I checked the text of
  325 views, opened 200 in the offline BBS terminal and kept 109.
* [Flax](walk-sixteen.md) on `5123505e`. Fresh Operator. Another
  52 minutes, including a death, all four payments and a return
  to both desks. Same size and local transport. I verified the
  text and the full frames and opened all 306 in the BBS terminal
  in offline Edge. I kept 156. The record includes selecting a
  bystander on the return to a fight and a sign with no answer.
* [Rivet](walk-seventeen.md) on `7dd941c1`. New Hardline and
  Ferrymen card. Four story jobs and one generated delivery,
  dinner, a photograph, a glove, a signature under mine and
  a trip to Vat Row. 69 minutes at 120 by 36 via the local
  node. 362 frames checked through the same two terminals,
  163 kept. I saw the doors close on a live curfew. I had
  to ask three times after a patient who was still in view.
* [Finch](walk-eighteen.md) on the files in `21e3d57c`. New
  Ghost, Choir card, both training runs, the whole round, a
  loan deck, a glove, a heated escape, death, recovery and a
  return to the bedside after all four wages. Same installation
  and account across a full stop and restart. 80 by 24 in 16
  colours to 132 by 50 in truecolour, vi throughout after the
  first look at the band. 108 and 193 marked views checked in
  the two terminals, 26 and 55 kept, including three examples
  of broken signs or names retained after the fixes.

* [inn](walk-nineteen.md) on the tagged `92726e9d`. New Ghost,
  Kestrel card, vi, 120 by 36 in 256 colours. Real clock, native
  stdio door and private NetBBS node. I went out of my way on
  staff rounds, danced, stopped at the booths, took the four
  contracts, died, collected everything, got paid and took my
  paper back to the bar. I walked back to the ward as the gates
  closed. The replay matched all 298 points I marked while
  playing. I kept 61 of them and one very short beat between
  marks. The notes explain how to see it.

## Native checks with fixtures

These are separate rehearsals. They request an actual local Telnet
login, a registered native stdio door, an installation on loopback
and ordinary player keys. They also inspect server state, use test
conditions and follow predetermined steps. Do **not** use these runs
to estimate how long a new player will take.

The S48e driver uses a fixed clock origin and contract seed to make
the generated offer reproducible. It ran the default presentation.

| Build | Cells | Tier | Check |
| --- | --- | --- | --- |
| `46f2cfb5` | 80 by 24 | 16 | Pass |
| `261cc861` | 132 by 50 | Truecolour | Pass |
| `92726e9d` | 80 by 24 | 16 | Pass |
| `92726e9d` | 132 by 50 | Truecolour | Pass |

At each size Noor fought the drone, tried the jack and copied the
record before signing, took the hand route, collected 200, earned
another 200 on the generated plant job, died and returned to the
precinct vat with a charge of 50. Tam passed the lesson and used
the loan terminal for the release, then collected 200. Both took
a first step from (6,5) to (7,5) before signing. No run
reported clipped hint rows. They confer no H1 or S25 approval.

I ran the last two checks from the detached first play tag.
Both used the default door with the same Python source as the
service. Each produced 31 captures with no reported hint cuts.
From the first screen through signing, Noor and Tam took 24.0
and 13.9 seconds at 80 columns, 22.7 and 13.7 at 132. The
payouts were the same at both sizes. Both returns after death
put Noor at (34, 19) in the precinct with 550 chits left.

### NPC and clock checks

The S11 driver uses the legacy renderer, one caller, all ten local
zones forced active in the samples, two seconds to warm and ten
seconds per measurement. The timing includes its observer. Tick
p99 at 10 ms warns, 20 ms blocks. These are service figures. They
do not time painting or sixteen active callers.

| Build | Cells | At | p50 ms | p99 ms | Result |
| --- | --- | --- | ---: | ---: | --- |
| `a270773a` | 80 by 24 | Plaza | 11.025 | 17.020 | Pass with warning |
| `a270773a` | 80 by 24 | Row | 11.733 | 17.485 | Pass with warning |
| `95cd5507` | 132 by 50 | Plaza | 10.443 | 17.668 | Pass with warning |
| `95cd5507` | 132 by 50 | Row | 13.070 | 17.921 | Pass with warning |

The driver sets up a character, checks that people move, gets two
responders without damage in the safe square, experiences pursuit
in the next street, retreats to safety, waits the full 600 seconds
and checks that it can approach again. A Sable enforcer answers a
peer on the Row. The Wardens stay out. The fixture holds the clinic
patrol's fire during approach and can move a person aside for a
fixed waypoint. The storage thread guard stays on throughout.

The four windows had maximum writer queue depths of 1, 1, 2 and
1 respectively. No paused steps or carried receipts. The 120 seconds
of detailed write capture after the last sample at each size are
outside these measurements. The 132-column door and service use
the same changes as its named commit. Only local notes and the
comparison were in progress.

#### On the preserved build

I ran S11 twice at each size on the detached tag `92726e9d`.
**No complete run passed on this machine.** I retained all
[six 100-step samples](first-play-npcs.json). The test keeps
all ten zones active for one caller. A p99 of 20 ms or more
blocks it. This is separate from the target for live groups.

| Attempt | Cells | At | p50 ms | p99 ms | Result |
| --- | --- | --- | ---: | ---: | --- |
| First | 80 by 24 | Plaza | 15.071 | 28.886 | Blocked |
| First | 132 by 50 | Plaza | 12.472 | 19.613 | Warning |
| First | 132 by 50 | Row | 16.350 | 29.421 | Blocked |
| Repeat | 80 by 24 | Plaza | 13.549 | 20.636 | Blocked |
| Repeat | 132 by 50 | Plaza | 8.955 | 16.880 | Warning |
| Repeat | 132 by 50 | Row | 14.046 | 23.489 | Blocked |

At 80 the Plaza reading stopped each run. At 132 both made it
past the Plaza. I saw two responders in the safe square with no
damage, pursuit into Clinic Row, the full ten-minute expiry
and Sable responding to a peer on the Row. The Wardens stayed
out. Both runs then stopped at the Row timing check.
No window reported a writer pause or a queue depth over one.
I left the test and both of its limits unchanged.

The [scripted opening](#native-checks-with-fixtures) uses the
current renderer. It passed at both sizes on that same tag. The
[caller measurements](audience.md) are more useful for judging
what it feels like to move. The S11 failure still needs to be
accounted for before adoption.

### How many people are playing?

The owner's initial target is **five to eight simultaneous
players**. Use 40 ms p99 as a goal for that audience. Keep the
sixteen-player trial as a stress test. Taking longer there calls
for examining queueing and recovery. No concurrency level permits
dropped transactions, lost simulation steps or leaking another
caller's state. No art, pedestrians or interaction has a cheaper
mode for a busy street.

### Six busy streets

The [reproduction script](../../scripts/measure_first_evening.py)
runs from the root of the checkout under test. Pass `--callers 5` or `--callers 8`
for the initial audience. Invoke the same file
from each tree, with `--size 80x24` or `--size 132x50`. Use the
interpreter that runs the tests. I used 3.12.10. Earlier development
runs also printed the output time and counts, separately.

Sixteen fresh Hardlines on six streets, eight requests to move per
tick. Twenty steps to warm, then 300 measured without waiting. The
clock surrounds the headless step including the view. The harness
settles writes in memory and acknowledges every view. No storage
latency, socket, final encoding or terminal time in these numbers.

| Tree | Cells | Moves | p50 ms | p95 ms | p99 ms | Max ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `5e7176d5` | 80 by 24 | 2,100 | 137.764 | 161.518 | 167.652 | 178.165 |
| `500071a3` | 80 by 24 | 2,090 | 102.510 | 117.129 | 122.232 | 138.053 |
| `7abbcfd8` | 80 by 24 | 2,090 | 85.951 | 97.922 | 102.248 | 123.210 |
| `fd237dff` | 80 by 24 | 2,090 | 81.568 | 98.507 | 105.559 | 108.469 |
| `f5887580` | 80 by 24 | 2,090 | 71.479 | 84.670 | 92.615 | 101.031 |
| `5e7176d5` | 132 by 50 | 2,100 | 194.105 | 225.272 | 256.471 | 272.913 |
| `500071a3` | 132 by 50 | 2,090 | 113.824 | 126.921 | 132.442 | 141.430 |
| `7abbcfd8` | 132 by 50 | 2,090 | 95.933 | 107.118 | 110.300 | 114.530 |
| `fd237dff` | 132 by 50 | 2,090 | 95.201 | 110.378 | 116.943 | 118.278 |
| `f5887580` | 132 by 50 | 2,090 | 81.434 | 93.748 | 100.524 | 105.180 |

The experimental builds agreed on positions and health at every
step (digest starts `7077359413a03253815f`). The **entire encoded
stream** also matched at each size, including 3,003 deltas and no
full view replacements. Frame digests start `521e1a414bfb6d30d23c`
and `08790f2f549a6e709c93`. Later writing can change the stream.
The original tree has different streets and different traffic.

At **sixteen** some steps cost more than the 100 ms tick. Treat
these numbers as comparisons on one development host. I would
require a representative mixed load with real connections and
durable writes before putting sixteen callers on a server. The
S29 hour remains outstanding.

### Five and eight first

I repeated the same walk with five, eight and sixteen people after
playing the two sides of the Ledger. All are entering movement
every other step, staggered by one tick. At five there are five
different streets. At eight or sixteen there are six. All at the
same screen size within each run. Milliseconds per step.

| Build | People | Cells | p50 | p95 | p99 | Max |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `ab4b8df3` | 5 | 80 × 24 | 27.542 | 32.843 | 35.298 | 40.843 |
| `ab4b8df3` | 5 | 132 × 50 | 31.084 | 36.282 | 39.539 | 40.920 |
| `ab4b8df3` | 8 | 80 × 24 | 40.689 | 47.799 | 51.106 | 54.201 |
| `ab4b8df3` | 8 | 132 × 50 | 45.681 | 51.688 | 54.149 | 58.766 |
| `ab4b8df3` | 16 | 80 × 24 | 78.910 | 89.337 | 93.212 | 98.912 |
| `ab4b8df3` | 16 | 132 × 50 | 87.144 | 99.136 | 105.780 | 117.840 |
| `34de2a56` | 5 | 80 × 24 | 23.933 | 28.485 | 31.406 | 34.077 |
| `34de2a56` | 5 | 132 × 50 | 25.082 | 31.086 | 32.434 | 35.702 |
| `34de2a56` | 8 | 80 × 24 | 31.211 | 40.638 | 42.907 | 45.935 |
| `34de2a56` | 8 | 132 × 50 | 37.938 | 45.635 | 48.578 | 53.620 |
| `34de2a56` | 16 | 80 × 24 | 65.081 | 77.781 | 85.178 | 87.661 |
| `34de2a56` | 16 | 132 × 50 | 76.213 | 264.954 | 369.469 | 408.833 |
| `43d0811d` | 5 | 80 × 24 | 23.034 | 27.796 | 30.034 | 31.895 |
| `43d0811d` | 5 | 132 × 50 | 24.390 | 30.648 | 32.617 | 34.100 |
| `43d0811d` | 8 | 80 × 24 | 35.336 | 41.816 | 43.904 | 44.449 |
| `43d0811d` | 8 | 132 × 50 | 35.956 | 42.010 | 45.633 | 47.333 |
| `43d0811d` | 16 | 80 × 24 | 66.187 | 76.844 | 80.026 | 82.218 |
| `43d0811d` | 16 | 132 × 50 | 67.881 | 82.640 | 86.910 | 89.163 |

All three sets produced the **same bytes** for each case. I
compared the full frame and movement digests, the latter including
health. The [six results](busy-streets.json) include sizes and
moves per caller. The comparison ends before putting a voice in
the station. Changes in writing and in what the street shows can
change the bytes.

Five fit the 40 ms goal in these runs. Eight moving continuously
still exceeded it. The long tail at sixteen on `34de2a56` was real
in that sample. It did not repeat on `43d0811d`. I have no basis
for attributing that difference to the changes in the code.

* Check just the usable nearby terminals. Still ask what is locked,
  in reach and on this body. Retain the same order of precedence.
* Hold an unchanged memory grid. Copy before the first change so
  an earlier view can still go to an output queue.
* Check the private and training actors on the direct and the
  scouting paths. Look up a cover separately for each viewer.
* When a handful of cells change, their values cost the same in
  the two encodings. Sometimes counting brackets, commas, paths
  and untouched cells suffices to prove a patch strictly smaller.
  Measure in full on doubt. A separate local comparison matched
  12,000 edits or unchanged pairs and 1,715 frame decisions.

After adding the station voice I repeated the six cases before and
after tightening lookups for the nine adjacent or occupied squares
and keeping lengths for unchanged survey rows in the same private
view. All six pairs still matched in frames, steps and health.
All 261 selected checks passed, including the interaction matrix,
view differences, market race, exits and apartments.

| Build | People | Cells | p50 | p95 | p99 | Max |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `1d16df04` | 5 | 80 × 24 | 21.786 | 26.094 | 27.326 | 29.378 |
| `1d16df04` | 5 | 132 × 50 | 23.028 | 26.784 | 28.670 | 30.508 |
| `1d16df04` | 8 | 80 × 24 | 32.562 | 36.892 | 39.210 | 40.897 |
| `1d16df04` | 8 | 132 × 50 | 34.034 | 39.523 | 42.119 | 44.848 |
| `1d16df04` | 16 | 80 × 24 | 60.614 | 70.674 | 74.860 | 87.248 |
| `1d16df04` | 16 | 132 × 50 | 62.346 | 73.816 | 81.276 | 97.728 |

### Sight at the door

After supper and the new paperwork I compared two more sets.
At `f7df11ab` the service checks sight in rows. Close a door
and the wall stops the same rays from either side. The current
light, stance and disclosure rules still apply.

| Build | People | Cells | p50 | p95 | p99 | Max |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `28ff9dab` | 5 | 80 × 24 | 22.294 | 27.019 | 27.878 | 29.277 |
| `28ff9dab` | 5 | 132 × 50 | 22.494 | 27.705 | 29.901 | 33.775 |
| `28ff9dab` | 8 | 80 × 24 | 33.725 | 39.341 | 41.570 | 43.299 |
| `28ff9dab` | 8 | 132 × 50 | 35.215 | 40.707 | 42.979 | 46.059 |
| `28ff9dab` | 16 | 80 × 24 | 62.577 | 73.083 | 75.435 | 80.932 |
| `28ff9dab` | 16 | 132 × 50 | 63.876 | 74.584 | 79.569 | 84.475 |
| `f7df11ab` | 5 | 80 × 24 | 21.490 | 25.899 | 27.160 | 38.916 |
| `f7df11ab` | 5 | 132 × 50 | 22.061 | 26.345 | 28.723 | 36.350 |
| `f7df11ab` | 8 | 80 × 24 | 33.041 | 37.954 | 39.436 | 40.814 |
| `f7df11ab` | 8 | 132 × 50 | 33.430 | 38.462 | 40.562 | 47.654 |
| `f7df11ab` | 16 | 80 × 24 | 61.121 | 70.152 | 73.115 | 77.134 |
| `f7df11ab` | 16 | 132 × 50 | 62.599 | 70.811 | 74.891 | 85.913 |

I compared all six pairs against one another across the change.
Same positions, health, encoded frames and sizes, including the
order of changes. All 109 selected checks passed, including
the private apartments, interlocks and market race. A separate
walk through the calculations used 720 fields of view across
the ten maps, with doors and changes to the floor. All 94,224
visible cells agreed with the independent reference.

### Survey rows and the frame limit

On the same busy walk I tried carrying forward the size of an
edited row when only integers changed. The service counts the
changed digits. It can measure the rest of the small fields
together. Edits like a number becoming a Boolean need a recount.

| Build | People | Cells | p50 | p95 | p99 | Max |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| `0734c5bc` | 5 | 80 × 24 | 20.987 | 25.076 | 26.717 | 27.038 |
| `0734c5bc` | 5 | 132 × 50 | 37.789 | 72.767 | 83.605 | 97.927 |
| `0734c5bc` | 8 | 80 × 24 | 32.576 | 37.474 | 39.486 | 46.723 |
| `0734c5bc` | 8 | 132 × 50 | 33.390 | 37.098 | 40.404 | 40.661 |
| `0734c5bc` | 16 | 80 × 24 | 58.784 | 69.003 | 71.652 | 77.038 |
| `0734c5bc` | 16 | 132 × 50 | 62.173 | 71.298 | 75.688 | 77.215 |
| `repeat` | 8 | 132 × 50 | 32.910 | 38.253 | 40.098 | 40.753 |
| `repeat` | 5 | 132 × 50 | 22.089 | 26.098 | 27.389 | 31.551 |
| `repeat 2` | 5 | 132 × 50 | 20.938 | 25.631 | 27.430 | 29.365 |
| `repeat 2` | 8 | 132 × 50 | 31.945 | 37.378 | 39.446 | 63.884 |

These too matched `f7df11ab` in frames, steps and health. Five
had a long slow stretch on the larger screen. I ran it again,
first after eight and then before eight. All three sets of
readings are here. The reason for that stretch is unknown.
Eight on that screen is close to the target, either side of it
on repeat. At sixteen I would expect the delay to be perceptible.
I'm keeping that figure as a stress reading. There is no reduction
in the city, its people or their activity at any of these counts.

I also tried 12,000 pairs of values including 11,755 edits,
1,715 frame decisions and 2,400 successive grid publications.
In the last group I refused occasional writes and changed scope.
The changes, frame choices and 256 KiB boundary agreed with
the separate encoder. This check is local. The committed tests
also exercise mixed types, escaped keys and nonfinite numbers.

### The supper guest and the walking record

I replayed all twenty S43 cases on `916083f2` and `0734c5bc`.
The first build reproduced the previous references. Inputs,
successful moves and the caller's position and health at every
step matched across the change. Twelve cases were identical
in both measured hashes. I checked the rest frame by frame.

* Central has a different line through the barriers. In Wake Hall
  another stripe leaves the cards. The Halo has new fittings,
  lamps and numbered booths. Only the appearance fields changed
  in these six cases. All the transmitted updates still matched.
* In the lobby there's a new sign at the table. The other change
  in the view is the residents. The extra inhabitant changes
  their positions over time, the order in which the caller
  sees them and the revisions. I ran both cases again with
  the new host omitted in a local fixture. Every measured
  update matched. Replacing just the sign then gave the same
  100 full views as before.

I've changed eight full view digests and two update digests in
[the experiment](street-views.json). Nobody's route, health or
input count can be overridden there. The S43 files in operations
remain unchanged.

### What each key does

At `9d1fd627` the service keeps the eighteen pairs of handlers that
it installed. It still asks them about each caller in turn. The
person behind the counter can leave while I decide. A body can
sign for a name and come back with new rights. Neither answer
can go in a cache.

The interaction recorder now asks the service to bind again
after wrapping the handlers. The full decision and disclosure checks still
apply. At 132 columns the vi prompt test now looks for both
lowercase keys. The previous comparison used the default map for
both. All 308 focused checks passed, including signing in place,
the shared purchase, private cores, chat, queue handling and the
11,528 cases of the matrix.

I ran the 300-step walk again with five and eight people and kept
sixteen for stress. Each cell below gives p99 and the maximum in ms.
The first trial was before naming the binding method for the test
recorder. In the repeat I took the four smaller groups in reverse
order. I leave the slow stretches in the table.

| People | Size | `54d2e6b7` | First trial | Reverse | `9d1fd627` |
| ---: | --- | ---: | ---: | ---: | ---: |
| 5 | 80 × 24 | 22.817 / 23.976 | 160.251 / 352.043 | 18.667 / 22.040 | 24.023 / 27.386 |
| 5 | 132 × 50 | 24.754 / 28.813 | 19.976 / 23.546 | 16.015 / 17.302 | 21.472 / 25.780 |
| 8 | 80 × 24 | 41.039 / 45.370 | 22.272 / 24.693 | 26.852 / 29.487 | 40.315 / 58.001 |
| 8 | 132 × 50 | 38.586 / 39.925 | 28.323 / 32.560 | 73.540 / 91.161 | 37.013 / 43.850 |
| 16 | 80 × 24 | 50.223 / 55.410 | 54.426 / 56.705 | – | 74.026 / 78.141 |
| 16 | 132 × 50 | 86.197 / 90.222 | 66.544 / 85.189 | – | 61.123 / 93.705 |

Every trace, frame digest, move count, full and incremental view
count and update byte count matched the first build for that case.
The times varied even in the same build. Timing the binding work
alone on a five-person world, twelve lists of eighteen bindings
took about 0.26 ms to build and 0.002–0.005 ms to copy, medians
over 120 repetitions. No choice or handler ran inside that timing.
It saves a little work. It can't account for the differences above.

I also logged collections over six more walks in one interpreter.
A 56.002 ms step with eight at 132 included a 36.610 ms full
collection. Other steps over 40 ms had none. I have no explanation
for the 352 ms step on the earlier run. The city still runs at
full detail throughout.

### Through the BBS

I also [ran the native door](play.md#several-keyboards) with five
and then eight callers in as many zones, on a private NetBBS node
using Telnet. This is a scripted rehearsal, separate from the
walks above. The service and writer run in real time. No clock jumps by
the driver, fixtures in the street, or moving an obstruction out
of somebody's way. The driver looks at the service to choose
arrows to reach a starting spot. Everybody wakes, walks, signs
and goes out by key. The BBS node and the proof reader
share the service event loop in this setup. Each stdio door runs
in its own process.

I let arrivals settle, took about 85 seconds of readings, brought
three more people in and repeated. They use different sizes, colours
and key intervals. There's time to read, look at papers, walk,
talk and try the wire. A moving person can change who answers.
The script checks player count and identity at the end of
each window. The readings exclude the walks to get there.

| Build | Extra screen copy | People | Steps | p50 ms | p95 ms | p99 ms | Max ms | Over 40 | Gaps |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `a5b31afc` | live | 5 | 842 | 14.335 | 23.371 | 29.626 | 41.201 | 1 | 11 |
| `a5b31afc` | live | 8 | 837 | 24.256 | 36.438 | 46.859 | 95.527 | 29 | 17 |
| `71e30585` | live | 5 | 846 | 14.185 | 23.289 | 29.036 | 51.460 | 1 | 6 |
| `71e30585` | live | 8 | 847 | 24.202 | 36.964 | 44.808 | 58.839 | 26 | 6 |
| `71e30585` | later | 5 | 850 | 14.196 | 22.244 | 28.477 | 37.366 | 0 | 0 |
| `71e30585` | later | 8 | 853 | 23.755 | 35.610 | 46.201 | 59.800 | 20 | 0 |
| `900f39ac` | later | 5 | 852 | 14.526 | 22.991 | 28.321 | 35.749 | 0 | 0 |
| `900f39ac` | later | 8 | 853 | 24.385 | 36.833 | 46.778 | 72.277 | 21 | 0 |
| `1d16df04` | later | 5 | 850 | 13.316 | 20.811 | 26.912 | 33.844 | 0 | 0 |
| `1d16df04` | later | 8 | 853 | 22.394 | 34.627 | 42.832 | 65.812 | 20 | 0 |
| `9d1fd627` | later | 5 | 854 | 13.207 | 29.471 | 45.024 | 76.805 | 13 | 2 |
| `9d1fd627` | later | 8 | 851 | 25.219 | 54.252 | 79.828 | 113.492 | 149 | 2 |
| `92726e9d` | later | 5 | 847 | 20.613 | 34.811 | 43.671 | 64.031 | 18 | 4 |
| `92726e9d` | later | 8 | 848 | 32.225 | 55.755 | 70.599 | 85.826 | 202 | 4 |
| `92726e9d` | probe 85 | 5 | 851 | 14.448 | 20.950 | 28.583 | 34.389 | 0 | 0 |
| `92726e9d` | probe 85 | 8 | 853 | 23.374 | 35.076 | 42.240 | 56.543 | 14 | 0 |
| `92726e9d` | probe 240 | 5 | 2400 | 14.945 | 22.544 | 28.894 | 38.817 | 0 | 0 |
| `92726e9d` | probe 240 | 8 | 2403 | 23.693 | 34.994 | 44.201 | 64.588 | 52 | 0 |
| `92726e9d` | stock 85 | 5 | 849 | 21.494 | 33.898 | 44.559 | 58.881 | 15 | 2 |
| `92726e9d` | stock 85 | 8 | 851 | 29.785 | 52.377 | 67.767 | 82.330 | 151 | 2 |

* The service measures stepping, including preparing views and
  character writes. There is also work to get the input, encode and
  carry output, draw and save. These figures cannot tell you how
  long a key takes to appear on a caller's screen.
* A gap counts successive steps whose clock numbers differ by
  more than one. The service runs at ten steps per second and can
  miss a boundary. The writer reported zero paused ticks in these
  windows. Counting pauses alone would miss this problem.
* On the first build the I/O driver waited up to another 50 ms
  after doing work. On `71e30585` the real clock can wake it
  sooner, at the next boundary. It still yields to sockets and
  listens for the writer. Tests also cover manual time, slow work
  and a paused simulation.
* The remaining twelve gaps in that live run coincided with
  59–101 ms each of drawing extra proof screens in the same event
  loop. With **later** selected, every door still draws, transmits and has
  its output read as usual. The test reader interprets its own
  copy of the ANSI bytes after stopping. Both options are in
  [the script](../../scripts/measure_connected_evening.py).
  The first three runs used development versions of it.
* On `900f39ac` five met 40 ms. Eight missed it at p99.
  All eight returned to NetBBS. After closing and restarting I compared
  the names and eight distinct accounts, zone, tile, chits on
  hand and in the bank, XP, inventory IDs, people met, replies
  and visited streets. All matched. The
  [report](connected.json) leaves out account IDs and choices.
* At `1d16df04` both runs again had no gaps or pauses. All
  eight records matched after the restart. Five met the target.
  At eight, one step in about 43 went over 40 ms. The windows
  contain ordinary play at different cadences. They don't
  cover a pile-up at a contested door.
* At `9d1fd627` I saw two late boundaries in each group. At
  eight, 149 of 851 steps exceeded 40 ms. The longest interval
  between input checks was 226.608 ms. The writer reported no
  pauses. All eight callers left normally. I checked the records
  again on restart. [Both samples](connected-9d1fd627.json)
  missed the p99 goal. The host, BBS, accounts, trips and
  walking routines were the same as in the earlier trials. I
  did not control other use of the machine.

* On the [pinned game](first-play.md), the first attempt failed
  before the first window. Chalk got as far as (15, 4) on Clinic
  Row. The driver was walking to (77, 2) with arrows. The [stalled
  terminal](inn/chalk-stop.png) shows an empty Say prompt.
  The driver never pressed Enter to submit anything. The walk
  timed out at 120 seconds. No time
  from that attempt is included in the table.
* I replayed the failed caller's output and checked the decoder
  separately. Feed Esc and flush it at 199 ms. The following
  `[` and `C` can still make a right arrow. Flush at 200 ms
  or later, then send the same bytes. Esc, bracket and C arrive
  separately. C on the street opens chat. That's one possible
  explanation. The recording doesn't establish how the original
  keystroke arrived or where any delay happened.
* On a fresh node with the same files, [all eight
  returned](connected-92726e9d.json) and their records matched
  on restart. The two windows took 85.08 and 85.20 seconds.
  Each had four jumps of two clock ticks and no writer pauses.
  The longest intervals between input checks were 248.243 and
  214.022 ms. Five and eight both missed the p99 goal. At
  eight almost one step in four took more than 40 ms.

Keep the one-hour load exercise separate. This is a sample from
one development machine including a local BBS, with the three
supported colour tiers in use together. It can't certify long
runs, power failure recovery or a remote caller's connection.

### Right Arrow at Central

I set up a separate loopback diagnostic with the unmodified
`92726e9d` checkout and the same NetBBS revision. It uses the
same proof accounts and paths as the traffic check. I timed
the BBS writes of Esc, left bracket and the final arrow byte
at the input pump. The timer wraps the test endpoint in memory
and calls its original write. No change to either codebase on
disk. Only intervals, counts and synthetic seat numbers enter
the results. These are BBS write times, upstream of the door.

A new Chalk walked to Central at 80 by 24. I deliberately split
a right arrow on the caller side, with the delay after Esc. Each
successful move was followed by a step back to the same spot.
When the chat line appeared I dismissed it with a lone Esc
without submitting text.

| Key | Measured gap to bracket | Result |
| --- | ---: | --- |
| Together | 0.022 ms | Stayed at (22, 23), no prompt |
| Split | 82.680 ms | Moved right |
| Split | 362.579 ms | Empty chat prompt |
| Together | 0.103 ms | Moved right |
| Split | 107.660 ms | Moved right |
| Split | 431.013 ms | Empty chat prompt |
| Together | 0.110 ms | Moved right |

The first input came just after the walk. I didn't record enough
about movement readiness or traffic to explain the stationary
result. All 246 arrows in that admission reached the bracket
within 0.690 ms. Delaying the bracket long enough can reproduce
the symptom through the real native path even with one seat.
That does not establish the cause of the original stall.
Esc alone has a 200 ms deadline under UI §5.3. Extending it
indefinitely would make the key you need to leave unreliable.

I repeated the mixed rehearsal twice, timing writes but adding no
delays. First with the stock 85-second sample length, then with
240 seconds per group. The [measurements](native-first-play.json)
separate joining from the timed part. Each admission includes the
walk to the street or counter.

| Seconds per group | Arrow sequences | Longest gap to bracket | Longest gap to arrow letter |
| ---: | ---: | ---: | ---: |
| 85 | 2,059 | 1.928 ms | 1.963 ms |
| 240 | 3,241 | 1.704 ms | 1.740 ms |

The count includes arrivals. None of the 5,300 sequences took
200 ms between the first two writes. The synchronous setup of
each synthetic account took between 158.829 and 317.049 ms on
the same loop. I saw no such delay inside a measured arrow.
I had measured the BBS queue. A later [trace at the Windows
pipe](audience.md#where-the-arrow-split) caught a delay of
222.504 ms on the same right arrow the queue handled in
0.146 ms. Test account creation occupied that gap.

Both repeats sustained all the seats. No missing tick boundaries
in the timed windows, no reported writer pauses, all eight people
back in the BBS at the end and eight matching records on restart.
The longer eight-person sample exceeded 40 ms on 52 of 2,403
steps. Over that sample the longest interval between input checks
was 190.730 ms. These are local results with short periods to
read. The rehearsal is a mix of walking and activity at a
counter. Several people stayed on the same tile.

I also repeated the stock 85-second rehearsal from the detached
tag with the timing wrapper removed. All three of these later
runs deferred the extra replay until after shutdown. The last
one returned to 44.559 ms p99 at five, 67.767 ms at eight.
Two tick boundaries missed in each window. No writer pauses.
Both records and accounts matched for all eight on restart.
I ran these traffic samples with the test suite stopped.
The variation across runs is much larger than the apparent
benefit of many individual code changes.

I saw a second unexpected chat prompt during the approach to a
market desk. The service had it pending before the driver's next
movement. See the [five- and eight-person
rehearsals](audience.md) for this and the separate measurements
from key press to a complete frame in the caller's hands.

I later saw a stall at [the Windows pipe](audience.md#where-the-arrow-split)
on a right arrow while a test account was being created. I
[reproduced it with accounts already in place](audience.md#while-people-are-joining).
The longer [return visits](audience.md#a-service-of-its-own)
put the game service in a separate process.

### A last item on the shelf

In the [market race](../../tests/server/test_market_rush.py)
four, seven or fifteen buyers use the same old listing from real
desks. All confirm at once in the deterministic harness. The
assertions cover the winner, seller, unsuccessful buyers, one fee,
the old bidder's returned money, the item and the separate caller
views. At eight I also failed the first attempted sale. The next
buyer could still complete it. I checked the committed balances
after reopening the store. A slow step does not give a second
person the purchase.

I also ran [a live counterpart](audience.md#one-item-seven-hands)
at five and eight desks on the pinned build. It checks the amounts
on the actual terminal, several confirmations without retries,
a lost connection and collection after restarting the service.
The [record](first-play-field.json) gives the observed outcomes
and distinguishes the stopped attempt. I used separate local
helpers for the first trials and for the disconnected caller's
return. The [combined check](../../scripts/check_connected_market.py)
and [movement check](../../scripts/measure_connected_keys.py)
are on the review branch.

### Drawing a moving street

Run the [walking check](../../scripts/measure_illustrated_walk.py)
with the same interpreter as the tests. With no arguments this
exercises all 54 combinations of six places, three sizes and three
colour tiers. Each one uses the project's V1 caller, a full redraw
and forty steps, five per simulated second. Published NPCs remain
in play. The delays here are in the door. They exclude the game,
connection, terminal emulator and transport.

For the activity test use e.g.

```powershell
python scripts/measure_illustrated_walk.py --size 120x36 --tier 256 --mix 60
```

This samples each of four activities for a real minute, then
estimates an hour with V1's provisional weights. Ten minutes
walking in the Halo, twenty walking on the Row, fifteen standing
with a few steps, fifteen in local help. Both walks have pictures.
The CPU meter includes the caller's receive, key, update and render
methods. At 120 by 36 in 256 colours I measured 177.27 CPU seconds
per weighted hour on `cc1d175d`. The target is 120.

I first tried (3,3) on Clinic Row and (47,21) at Meridian. Only
34 and 28 steps respectively went through. The fixed eight-tile
routes in the script use (14,3) and (11,6). The minute at (12,11)
on Sodium Row went well until tick 427, when a pedestrian got in
the way. Only 292 of 299 steps. Keep that route for the short
walk. The longer one runs from (10,13). In both tests a missed
step on a walk fails the run. Keep the same starts for comparisons.

#### Changing a skyline

The costly crossing was at the bank in the Plaza. At 132 by 50
in truecolour one update cost 23,192 bytes of which 19,198 were
colour commands. Stepping from (16,6) to (17,6) changed both the
skyline and the nearest face. Three of the original 54 cases
exceeded the 16 KiB check. `cc1d175d` sends some large cuts in
colour order. The worst crossing fell to 15,004 bytes. All 54
then fit that check. The single Hub redraw at 132 by 50 in 256
colours took 113.59 ms, over the 100 ms check. The slowest p95
for movement was 39.58 ms.

I replayed 694 combinations of picture, size and lighting at
each of 256 colours and truecolour, in succession. Every glyph,
attribute, ink and final pen matched. In NetBBS's own terminal
I also compared three Plaza frames at 132 by 50. All 6,600 cells
agreed in each. Complete redraws gave identical PNGs. Between
the old and new **moving** frames I measured 0, 119 and 121
different pixels out of 1,436,600 in one sample. These were at
edges. Even the old method differed from a full redraw, by up to
149 pixels. I would compare cells and inspect the actual terminal
before treating a difference in a PNG as lost content.

#### After changing the emitter

On `effe3f47` the same 54 walks took 2,160 successful steps.
Every case passed the 16 KiB delta and 100 ms p95 drawing checks.
Each line below covers three colour tiers and six places. Times
are milliseconds. Take the worst value in each column, even
where the slowest place was different. The rate includes the
first redraw and rounds 80 simulated ticks down from 8.08 to
eight seconds.

| Cells | Steps | Full B | Delta B | KiB/s | Full | Delta p95 | Delta max | Failed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 80 by 24 | 720 | 10,263 | 6,681 | 10.77 | 18.20 | 10.43 | 61.27 | 0 |
| 120 by 36 | 720 | 23,923 | 13,168 | 21.55 | 41.54 | 19.67 | 31.72 | 0 |
| 132 by 50 | 720 | 38,482 | 15,004 | 27.61 | 57.59 | 23.29 | 81.41 | 0 |

I also compared individual outputs with `9fa66255`. The two
runs agreed byte for byte, including the cursor motions. Across
54 first paints and 2,682 updates I counted 5,404,857 bytes.
The combined digest of the per-walk checks starts
`2521a8616e90bf81`. The sum of measured door CPU on the
plain walks went from 41.83 to 22.23 seconds. There was no
change to the number of people or what the player could see.

For each of these three activity runs, both one-minute walks
took all 299 requested steps. The first four numbers after
the colour setting are CPU seconds per minute of that activity.
The last column is the estimate for an hour. Use the unrounded
figures from the script for the calculation.

| Cells | Tier | Halo | Row | Standing | Help | Weighted hour |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 80 by 24 | 16 | 2.125 | 2.344 | 0.297 | 0.188 | 75.39 |
| 120 by 36 | 256 | 3.000 | 3.015 | 0.453 | 0.203 | 100.14 |
| 132 by 50 | truecolor | 3.640 | 3.094 | 0.594 | 0.328 | 112.10 |

These are local estimates. They do not measure key delay at
the far end of an SSH or web connection, cold starts, time
under a platform CPU limit, or the cost of a long evening
in a fight. A single whole redraw can exceed 32 KiB. No
claim here about all combinations of fast cuts, the 20 ms
input target during painting or the non-picture 5 ms target
in [architecture §11](../design/02-architecture.md).

#### Drawing the preserved build

On the review checkout `777317b2` I ran the same [six walks
and activity checks](first-play-door.json) again. The client
files match the tag. I kept game tests and native rehearsals
stopped. Input to the timing script went through the normal
illustrated presentation with NPCs active.

All 54 combinations made 40 moves each. Each passed both the
16 KiB movement update and 100 ms p95 drawing checks. As
above, take the largest figure in each column at that size.
The two byte columns measure terminal output.

| Cells | Steps | Full B | Delta B | Full ms | Delta p95 ms | Delta max ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 80 by 24 | 720 | 11,856 | 6,815 | 19.57 | 9.08 | 76.23 |
| 120 by 36 | 720 | 23,480 | 11,717 | 38.34 | 17.71 | 77.15 |
| 132 by 50 | 720 | 35,911 | 13,366 | 95.42 | 21.03 | 63.21 |

Each activity below ran for a real minute. All ten longer
walks finished all 299 steps. The first large result was so
close to the 120 CPU second target that I repeated the two
larger sizes. Same machine and settings. The last column
estimates a weighted hour with the same V1 mix as above.

| Cells | Tier | Halo | Row | Standing | Help | Weighted hour |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 80 by 24 | 16 | 2.702 | 2.422 | 0.266 | 0.219 | 82.73 |
| 120 by 36 | 256 | 3.531 | 3.266 | 0.484 | 0.219 | 111.17 |
| 132 by 50 | truecolor | 4.141 | 3.328 | 0.578 | 0.219 | 119.92 |
| 132 by 50 | truecolor | 4.078 | 3.141 | 0.500 | 0.281 | 115.31 |
| 120 by 36 | 256 | 3.859 | 3.188 | 0.453 | 0.234 | 112.65 |

I would verify the available CPU and session limit on the
intended host, particularly for a large terminal. These
are single door estimates. See the [separate game
service](audience.md#two-more-visits) for server response.

## Full runs along the way

The test command in the worktree uses the repository's fixed scratch
directory. I ran it with the Python 3.12.10 interpreter above.

```powershell
python -B -m pytest --basetemp=.test-tmp/pytest -q --tb=short
```

Failures during development count as failures. The figures below
cover complete runs. Three tests were skipped on each. A focussed
replay helped separate broken behaviour, tests that needed stronger
fixtures and intentional changes to the screens.

| Build | Passed | Failed | Errors | What needed attention |
| --- | ---: | ---: | ---: | --- |
| `5e7176d5` | 4,843 | 1 | 0 | Timeout delivering a stop during startup. |
| `7746fe16` | 4,920 | 244 | 0 | Early changes to the city and the door. |
| `f1317090` | 5,265 | 4 | 10 | Integration with the new streets and fixtures. |
| `4d340197` | 5,274 | 35 | 0 | Including visual references. |
| `b6aad354` | 5,329 | 5 | 0 | Clinic fixture, Block Street arrival, interaction comparison and a short toast. |
| `2ee9b3fc` | 5,432 | 6 | 10 | Card wrap, routes, shared geometry, extra lines and the relay fixture. |
| `f9469364` | 5,495 | 7 | 0 | F9 on three Plaza pictures and four keyboard checks. |
| `f5887580` | 5,611 | 3 | 0 | A bounty panel, the escort's saved stage and leaving an uplink during a survey. |
| `19171daa` | 5,641 | 2 | 0 | Vesper's repeat greeting and the Clinic board's initial cursor. |
| `92726e9d` | 5,944 | 6 | 0 | Letting office in the authoring tool twice, radio, uplink twice, Ivey. |
| `777317b2` | 5,950 | 0 | 0 | Full repeat on the review branch with the same game and launcher. |

* `6c26fdcb` handled the startup case. The test kept its two seconds.
* The [change record](changes.md) covers the street and action
  comparisons. It distinguishes the drawings from actual changes
  such as the two desk controls.
* The test relay that closes a shared lobby must also take down
  its five signs. I also checked all the additional replies from
  Mrs. Oduya, moved the wide-text calculation back into the shared
  layout and compared the Unmoored card in all three colour tiers.
  It now keeps the hyphen and full stop in the correct places.
* I checked the Plaza screens one row at a time. Only row 23 of the
  two 80-column views and row 49 of the 132-column view changed.
  At the hatch both sets of controls still give both times. F9
  now displaces the kit reminder when the line fills.
* At `ee18dcfe` I replaced two test stand-ins with the actual
  target panel and the actual escort progress, including the way
  the game identifies a unit. The tests still require a body
  without a name to stay off the bounty board and an unseen
  courier in another district to keep its location private.
* The third failure involved a real conflict. At the Spire uplink
  the key for recording the stop started a trip. A second key in
  transit could no longer inspect a cell, including the next stop
  the test had set up. At `5b2eb1b0` recording comes first. The
  test keeps all three stops, the failed write and a second press
  at every stop. It now checks a failed write on the link too,
  both journeys, the receiver and the key to cancel. All 500
  selected checks passed on that build, including the new bar,
  ward, ticket office and movement tests.
* At the chair, Vesper now asks for the shelf or the parcel
  according to the stage. Test the greeting before work and the
  one after collection separately. In the 11,528 cases for input
  focus, only the nine approaches to one Clinic desk on two
  transports changed. The first job was one line below the
  service report. I still check the entire old digest after
  putting only those 18 cursors back in a copy. The new digest
  covers the full set too. All 636 selected cases passed at
  `4ad00dda`. All 171 in the later set at `a5b31afc` passed,
  including the market race, Warden disclosure, tram signals and
  wire equivalence.

### After walking in step

* Where the clinic path reaches the turn for Sodium Row I
  reproduced the last-step stop from Plum and Mint. Two adjacent
  starts taken in both orders, with and without residents, one
  walker starting up to two ticks before or after the other.
  Both arrived in 11 of 20 cases before. With the new allowance
  to give way they arrived in all 20. All 142 selected checks
  passed, including interruptions and a blocked path.
* From `c10e2683` through `e85563ce` I ran overlapping selections.
  120 passed for settlement and talk, 437 for the slip, range,
  dialogue and related systems, 173 for fitting and combat, 161
  for the book data and 245 for the playable scores, kit and
  combat. Finally 138 for portraits, street, notices, public
  actions and counters. Those numbers do not add up to a suite.
* I also used the in-process keyboard and terminal to check the
  last statement and hymn selection at five sizes. I drew sample
  pages through NetBBS's terminal offline, including 24 kit and
  songbook pictures. The portrait studies compared the three
  tiers and several ways of mixing the colours at the minimum.
  These were development checks. Only the walks use the ordinary
  player route from the door.

### From the signature to the booths

Overlapping checks through `83cb6990`, before another fresh walk.

* The return trip from the signed order exposed two dialogue
  assertions on the narrow screen. 237 passed. Both sentences
  survived but broke in the middle. Keeping the last sentence
  together where there is room gave 295 passes in the wider check.
  270 passed for the new Q pages and related work, 408 for the
  deliveries, memories and related systems. I tested crew and solo
  receipts separately. On the basic palette I also checked 274
  recordings for letters and significant symbols in their own
  background colour. No matches.
* The meeting at Central had six failures and 689 passes. A moving
  worker could cover a departure light, a platform test still had
  the old collector's round and a question now broke over two
  lines. I kept occupied squares clear, followed both the early
  stop and the actual walk to the steps, and checked the whole
  question across lines. 155 passed on the next focused run.
* 202 passed on ink, pictures and the terminal. The new booth
  checks started with 411 passes and one failure. The directory
  test lacked the eighth service. I added the actual E target
  to that real walk with moving residents. 19 passed including
  all three tables. An additional check of the side column first
  failed because I forced a full draw and then ran its clock
  backwards. I used the settled caller instead. 128 passed.
* I also drew the new pages offline through NetBBS's terminal,
  checking the text on 32 delivery, 32 station and 32 booth
  screens against the in-process terminal. These are development
  views. They do not stand in for walking the route.

An early plan flashed the whole room between seats and cost
17,673 bytes on one step. I extended the pictures up to the
dividers. A second walk, including leaving the bench to the north,
still cost 17,364. Sharing ink and holding the side column steady
kept all six walks below 16 KiB. Each is 80 moves on the displayed
plan, with three server ticks per move. The second version of each
seeds the replies to the three regulars. Every move succeeded.

| Terminal | Largest move in bytes | After talking |
|---|---:|---:|
| 80×24, 16 | 3,156 | 3,312 |
| 120×36, 256 | 11,137 | 11,180 |
| 132×50, true colour | 15,837 | 15,875 |

Largest server delta here was 4,295 bytes. This exercises the
thresholds between illustrations. It is a different walk from the
54 combinations above.

### After the third note

Focused reruns overlap. These are counts of checks within each run.

* Waking and naming had six old references and 139 passes. On a
  finished character the card now offers P once taken. I compared
  both reference sizes and the colours at all three depths. There
  were two fewer letters and hence two more padding cells. All
  six are in the next 68 passes. The range, nurse and walking
  checks passed 69 after I accounted for stopping a walk.
* Meeting and desk checks passed 114, then 111 with the drawings.
  I looked at 27 ward studies through the BBS terminal. The
  narration test reached for a delivery ID on an unrelated log
  line. Four failed, 70 passed. With the lookup confined to lines
  with an ID, and a negative check for invalid speakers, 75 passed.
* The longer song and booth run passed 186. An older assertion
  about the forecast lacked the wire in Three. I added both the
  line and its condition. 128 passed on the next run. Four street
  references differed. `35ec7338` had changed how the terminal
  paints a two-colour cell. Comparing all six presented frames
  found **586** half blocks turned over with both colours exchanged,
  and **148** unused foregrounds on blank cells. All other glyphs,
  colours and attributes matched. The basic palette was unchanged.
  I updated just those four pairs. All twelve street references
  passed again without the update flag in the journal run.
* 131 passed there. The exact list of Stair C replies lacked
  the string loop. Another 77 passed with the loop included, which
  exposed the same omission from the test's list of recorded
  answers. I checked the text and the kind separately. All 20
  journal and stair checks passed, including the old greeting set.

* In a check of eight different pay slips, six new assertions read
  into the art column between lines of text. 71 passed. I checked
  every paragraph down the paper column itself on 48 rendered
  screens. I shortened the last line to keep the word "zero"
  together with the thought before it. The revised tests check
  every word, the worker and the payment at six sizes. There was
  one more discrepancy in the tests. The standing bonus uses
  nonbreaking spaces before wrapping. I accounted for that on the
  expected side too. All 77 checks passed, including settlement
  after a failed payment, two versions of the same receipt and
  the archived copy after another conversation.

### At the switchboard

* On the public job line, 156 passed and 11 failed at first.
  Four checks still advertised an entrance at an inspection.
  Another counted the empty line below JOB. Six compared the old
  permanent invitation to enter across eleven sectors. I updated
  those specific expectations. The six baseline cases ran with
  the update flag. Against `ead24c4b`, I checked the 22 texts
  and 66 style files, 281,160 cells at 80 by 24 and 132 by 50
  in all three palettes. Only the key hint changed. Its ink and
  padding still match. Then 167 passed without the update flag,
  including the journey from Sodium Row to the Ledger and checks
  on gates, private addresses and changes on the far side.
* 85 passed with the district prints, including validation, a
  song taking precedence and the existing circuit references.
  I tried the walk on a fixture through the real views at 80 by
  24 in 16 colours, 120 by 36 in 256, and 132 by 50 in true
  colour. At six stops each, I tried bare margins, contacts like
  locks and the open version. At the small size I closed up the
  long banks to get a complete top picture. I checked the result
  again with the phone list in NetBBS's terminal in offline Edge.
  The final group of phone, routing and related checks passed
  131 of 131. These counts overlap.

### From the street and down the wire

* The first group with drone pictures passed 15 checks. One
  failed because the simulation correctly rebuilt sight after
  I had reduced it in a fixture. I put the watcher at the edge
  of normal sight. That test passed, including the other caller
  on the street. I checked nine views in the offline BBS terminal
  at the three sizes above and repeated them with the weapon
  under the picture. I compared the compact heading, the little
  red foot and the full view of the damaged machine.
* The wider run passed 157 with two failures. I had passed a
  sentence to a single-character width function in the validator.
  I fixed the measurement and added tests at 66 and 68 cells.
  The two failures and the 16 checks of the sights all passed,
  including the final order of rows in the panel.
* On the latch, 75 passed with two failures. My checks looked
  for the answer in the replay ring while the game was still
  giving the receipt its reading time. I followed the actual
  delivery through the end of that interval. Both cases passed.
  These include a second live order at the same hatch. At the
  Ledger I checked failure to commit and then a successful retry.
  No message for a failed switch and separate answers on success.

### The name you give the desk

* I put the last name or gurney number received from the service
  across the top of the illustrated pages. The unsigned name on
  the page below can still change. In tests I used a wide name,
  left a Wake, and made every warning appear at once. The long
  name made way for them at the small size.
* The first group passed 317 checks and failed six. All six were
  the older P5 illustrations of the Core, still showing the old
  plugs, margins and the invitation to use E without an action.
  The example starts on the wire without a street view and keeps
  the BBS name. I updated these six alone. I compared 25,560
  cells with the files in `cbf8c355`, including attributes and
  colours. Changes were confined to unlettered block work at the
  contacts and in the margins, plus the key line. All labels,
  the runner, the side panel, the header and the three lower
  rows of the field were unchanged. I checked the small 16-colour
  and large true colour illustrations in the offline BBS terminal.
  All 323 name, Wake, header, firing and screen checks passed
  together on the repeat.

### After Flax

These groups overlap. I kept the original expectations on safety,
who may act and what a small terminal has to show.

* After the shots at Ivey, 380 clearance, combat, validation and
  story checks passed. This includes two people on the same street,
  each end of the firing line and loss of the order. The service
  window and target tests passed 31 checks. I watched Ivey get
  clear and come back to two visitors in the simulation. The
  opening, window, focus, dialogue and content group passed 370.
* For supper I checked both choices, the return, a failed write
  and a second visitor. Two initial assertions expected one long
  line on a short terminal. The words were all there on two lines.
  I checked the separate phrases. All seven then passed. A tram
  caption was over the content limit and I shortened it. The
  396 checks of routes, cast, pictures, journal and validation
  passed. I reviewed the two replies and the different prints
  in the offline BBS terminal at 80, 120 and 132 columns.
* At the booths I let the Clause regular turn up at a seat and
  compared a chosen table with standing there by chance. The
  200 checks include the older 11,528 cases for E. At Vesper's
  counter I compared both paths to payment on all four jobs,
  solo and in a crew. The 19 pay checks passed. In a wider run
  451 passed and two failed. My revision of the drone lead had
  changed the explicit warning on the small signed slip. I put
  the words back with the new instructions. All 74 in the repeat
  set, including both failures, passed.
* I tried the bill after a merge, an interrupted save and a second
  person's visit. An early test stood the two visitors on top of
  one another. The street refused it. With room on both sides of
  the cache the three transfer tests passed. I saved the fall to
  SQLite, reloaded in the vat, made a pickup and checked the bill
  against inventory and cache after a fresh read from storage.
  The timer kept the same page actionable at five sizes. A pickup
  changed that page. An older bill had no made-up count.
* With that change 175 passed and two failed. At the complaints
  desk the spoken words "second cup" broke across two lines on
  the 80-column screen. After I moved the clue earlier in the
  sentence, 33 passed, including the bill and restart. One then
  failed at the same break on "Two saucers" at the end of the
  same visit. The clerk now puts the saucers first. All 21
  clinic and dialogue checks passed. The assertions still
  require the whole phrase at the narrowest size.
* At the signing I checked both sides of Y with actual replies,
  including P on the last pay sheet. Ctrl-P shows two separate
  records of the same words while the live strip can count two.
  I checked repeat pickups, a second worker, an interrupted save
  and replay. My first assertion counted the whole screen. It
  failed at both sizes because the live strip was visible below
  the history. With both regions checked separately, all 41 in
  the next set passed. In a wider group 360 passed, six failed
  and 32 couldn't set up.
* All 32 needed a private housing map. The S18 fixture removes
  the hall's public signs. The new note pointing to Nurse Okafor
  still named one. I removed just that optional address in the
  fixture, keeping the person and the exchange. One crew check
  expected silence after the report. An unpaid worker now also
  gets the reason. The check requires both messages once in
  order, behind what that worker was already hearing. The
  84 checks of timing, recovery, work and housing passed.
* Five P8 screens had changed. Across the four pictures in 256
  or full colour, 1,926 cells have different encodings. I
  compared upper and lower colours, attributes and lettering.
  The visible change was in the fifth picture at 132 by 50
  in 16 colours. Thirteen formerly black cells now show the
  shading in a portrait. After updating these five references
  the 128 checks of pictures, notices, cells and log passed.

### The second stripe

* I enabled `KARST41_VIEW_EQUIVALENCE=1` for a wider check. The
  first 158 tests had 48 failures. All 48 reported differences
  in screen references on the approach to the desk or to the
  street. I collected comparisons separately to see past the
  first difference in each test. Of 357 pictures, 128 differed.
  Three more checks described the old junction at the end of
  the desk. The new one joins a second line from the north.
* I read the changed text and compared the two painted halves
  of each cell and its attributes. 34,075 changed encodings,
  3,397 visibly different cells. That includes letters and
  changed pictures. I put all 128 frames through the terminal
  and photographed them in the offline BBS terminal. I looked
  particularly at the bed and desk, the masked speaker, a
  cramped encounter, the Ledger doors and the bar.
* The S211 and S38 truce changes were equivalent paint. In
  S301 the signed caller uses their chosen name, doors say
  what E does and B backs out of an action while choosing.
  In the S48 screens the second stripe leads down from the
  desk, the hint points right from there, shadows show up
  in 16 colours, the orderly has a face, there's a number
  before signing and the booths have numbers and lights.
  The junction test now requires both stripes, including the
  stem from row 6 through 14. See `7dd941c1` for the precise
  252 glyph and style files and the test.
* The normal comparison with the same environment setting,
  including the view checks, contacts and S43 output, passed
  all **392** checks in 593.91 seconds. No change to a timing
  or traffic limit.

### After Rivet

* Walking over to the patient got within reach 36 times out
  of 36, against zero on the earlier build. Same seed, steps
  and sizes. 83 tests of walking, contacts and related rules
  passed. The patient can still leave.
* 80 passed on supper and neighbours. The 75 quiet frames and
  88 moving ones in the comparison matched across the change.
  I checked the strokes and attributes of 12 supper views in the
  terminal fixture and read them in the offline BBS terminal.
* The ward changes initially failed 12 comparisons, then one
  after correcting the appearance of the street. That exposed
  the missing drawing on the cover of Help. The next 113 checks
  had two failures on the continuous line in the legend. I
  separated door trim from street marking. The 15 focused
  checks passed. See the [changes](changes.md) for what moved.
  I checked 42 cuts of the ward and 24 at the door, day and
  night, on the three terminals.
* 278 tests on the glass, cups, portraits, dialogue, jobs and
  ward passed. I read the doctor at 16, 256 and truecolour,
  with the mirror in all three positions. 39 final fixture
  views through the offline BBS terminal. The position beside
  Ilse at (14,6) is outside the delivery area. In the first
  test the second courier stopped there and the work correctly
  stayed open. Both sides of the actual desk work. I checked
  that a failed save leaves the mirror alone, that a bystander
  doesn't get the choice or drawing and that one person can
  keep the second card, cup and reflection. 11 glass tests
  passed with that last combination included.
* At the desk and beds I compared 186 frames, found 34 changes
  confined to the side panel and read all 34 pairs through the
  offline BBS terminal. Bearings on 27, desk on six, two long
  names and an extra landmark on one. I checked every changed
  cell and attribute before replacing the 34 pairs of text and
  style references. Six crops of the smallest portrait went
  through both 16 and 256 colours. 279 tests with the view
  comparison on passed in 391.25 s.
* The vi sights told me F. Two presses left 50 rounds.
  Two presses of f used one. After the change both cases
  still work with arrows, small f in vi. I checked the first
  draw, wait, next press, ammunition and hit in all four
  trials. I corrected two errors in my own tests, trying to
  redraw too soon and trying to read the firing lesson before
  Tab. 557 passed with view comparison, 166 pictured, no
  reference differences. I tried both maps through Help on
  eight sizes, including four intermediate heights at 80.
* On the platform I also tried Q, I, M, P, G, V, J, Tab,
  comma and Ctrl-P. The last line of Help said Esc cancelled
  the ride. I stayed in the queue. After the correction Help
  said I'd return to the queue. I pressed Esc and did. A
  separate check followed a hold in Help from 86 to 116
  seconds, the doors closing, the window coming up and ten
  seconds left in the log. 190 tests passed in 365.81 s.
  Through the offline BBS terminal I checked 54 street and
  fight views and 72 more from the beds, range and tram.
* I put the same 27 log entries through the door at 80 × 24,
  120 × 36 and 132 × 50 before and after the change. These
  were four stops on Sodium Row using the interaction fixtures.
  I checked the deliveries byte for byte. At 80 columns I went
  from the first of five pages to the last of four on Ctrl-P.
  I could read the question and the answer together. I checked
  24 screens in the BBS terminal including a later whisper
  and a danger line.
  In a three-player check both parties saw the correct
  addresses and the bystander saw only the public words.
  A reader kept the same exchange while 500 later entries
  came in and the window grew. My first assertion also tried
  to find the small frame's right border in the larger one.
  I fixed the comparison to use the exact spoken line. All
  319 checks passed in 190.62 s with view comparison enabled.

### Choices on the band

The first run gave me 221 passes and one failure. The write
inventory caught the new save in Characters.input. I checked the
caller and queue guards and added the site to the inventory. The
first test of changing keys on the older display was also still
at the name prompt. P and K went into the name. I changed the
test to finish signing through the actual door.

I checked 43 reference screens with 220 passing tests. Six had
changed. The new P entry on the first Help page moves Ctrl-P
down one line. Only those two lines changed, 248 cells in the
encoding and 240 visible, from the beds and near the street door.
I checked the differences at 80 × 24 in both 16 and 256 colours
and at 132 × 50 in 256, then changed those six screen references
and their six sets of attributes.

I also tried the controls on the small, middle and large
terminals at 16, 256 and RGB respectively. I ran 43 views
through NetBBS's terminal after fixing a day that started at
zero and putting the active choices under the samples. The
unsigned body used to see a key for kit. I gave it Tab and
the band instead, and tried those views again. At the name
prompt all four vi diagonals still type. The checks include
old revisions, another caller, quick closes and a restart.
With view comparisons enabled the broader run passed 656 tests
in 975.54 s. I repeated 98 checks after changing the unsigned
examples. All passed in 155.72 s.

### After Finch

I asked two crew members on different keys about their route,
rode a public link with each map, read the first sign and tried
it on the wire. The first two failures were useful. I had
looked at the early walking lesson while testing the later
quiet floor. I now check both. In Vesper's two-column offer
a unit had wrapped under the line. I shortened the text to keep
both keys with their prices in seconds. I drew 16 examples at
three sizes through NetBBS's terminal. At 80 columns I checked
the next page too. An Operator's extra rate can put the route
there. The arrow still leaves the vi player where they stand.

After the corrections, 204 passed and seven differed. The
assertion for the unnamed body expected kit, jobs and a record.
I changed the two illustrated lines in that test, keeping the
legacy expectations and the lesson. The other six differences
were in captures. I compared 134 screens across 100 passing
test cases with mismatches recorded separately. On just the
six affected screens (80 by 24 and 132 by 50 at all three
tiers), all 159 changed cells fell on the quiet key line after
moving once. 147 visible changes. I replaced just those six
pairs of references. All nine affected tests passed in 27.68 s.

### The switch at Stairwell C

I watched three contacts, the menu, three moments in
a release, a cancellation, the wait for commit and the
open hatch. Ten frames in sequence at 80, 120 and 132
columns, in 16, 256 and truecolour respectively. Repeated
after fitting the leads at 132. I checked the differences
on the terminal, then the screens in offline Edge. The
middle and short screens keep the copper without the extra
leads. No use of the reserved corner. The first run of
the circuit, pictures, travel and first job tests passed
88 cases in 114.00 s. After fitting the three leads and
checking the space around each contact, all 88 passed
in 118.61 s.

### Help at the practice jack

I opened and closed Help in thirteen places and states with
the real room views. They included the exchange, the first
live wire, a spent guard, a threatened room in the Ledger,
an action in progress and the service label on the stairs.
I checked the repaints at 80, 120 and 132 columns, in 16,
256 and truecolour, then viewed the captures in NetBBS's
terminal in offline Edge. The first set used the same saved
messages under two keymaps. On the second I only included
the messages with matching bindings. Ctrl-O clipped the
warning about interrupts at 80 in the first attempt.
I cut the line and replaced the unhelpful empty list of
directions in the lesson with the next step.

I ran the Lattice views, Help, main display, wire and
telephone checks together. 270 passed. The intent cost test
failed. That run overlapped other work on the host.
The measured difference was 401.08 microseconds against the
unchanged 250 allowance. With just that test and ten new
switchboard tests all 11 passed in 11.08 s. I repeated
the comparison three times in a separate process with
the same measure (minimum of five batches of 200), once
in reverse order. Built minus stubbed in microseconds was
127.75, 97.63 and 19.47. I left the limit alone. The extra
tests also check a sweep and a false plate, a nested Wake,
a hit, a completed link, changed size, both keymaps, the
safety word and leaving the page without sending a key.

### Keeping low

I put two separate callers on Clinic Row at (25, 3) and
(27, 3), then at (25, 3) and (32, 3). I pressed z, Z and z
on the Ghost's vi keys. The other player could still see
the Ghost from two steps. At seven they lost the Ghost in
both NEARBY and the diagram. Only the Ghost saw the new
key and the lines in the log. I checked the heat timer
with the stance still showing. Raising the
baton kept the stance. The first strike ended it.

I drew 17 views at each of the three usual sizes and
colour tiers and checked in offline Edge. The first set
of 20 tests passed in 49.67 s. I changed the wrist line
to avoid suggesting you give your band up, shortened the
key label and added a check for the heat timer.
All 20 passed again in 55.18 s.

I then ran all 13 files containing the terminal baseline tests,
with view equivalence checks enabled. The first targeted check
on sign and stance tests found 12 outdated pictures among
74 cases. The wider audit visited 186 pictures. I compared
each cell and its attributes. 69 of these pictures had the new
key and no other difference. Exactly 759 cells of the horizontal
rule became ` Z stealth ` in the expected ink and background.
I refreshed those 69 pairs of text and style files. The other
117 pictures matched.

While collecting those differences 402 tests passed and the
separate mechanics fingerprint failed. I compared every field.
The only change besides the checksum was the written notice
on Block Street at (103, 10). RENT DISPUTES points to Ivey and
asks you to keep the carbon. It is an object parameter. I kept
that field under test and updated the experimental fingerprint
from `816e8228` to `53d098ac`. The whole recorded walk matched.

### What is under your boots

I put two bodies through directions at five crossings on
Sodium Row, Clinic Row, Meridian Plaza and Block Street. Hiding
the words left arrows without destinations. Moving them down
went through a bench. Always moving up put the arrow into
Upstairs at the end of NEON STAIR. In the last set I checked
the actual street and door at 80×24 ANSI, 120×36 in 256 colours
and 132×50 in true colour. Two directions can now fit at once in
the Plaza. The camera still omits words cut by its edge.

A regression test crosses and clears the same sign, erases
one disclosed cell, checks both bodies and the arrow into
Upstairs and verifies every terminal repaint at all three sizes.
The staged crossings use the headless server with other traffic
held out. The original gaps turned up during Finch's walk.
With the refreshed references, 76 tests passed in 183.44 s.
That includes the mechanics fingerprint, the two views of a
Ghost, far signs, roof checks and the street captures.

### Seats at the table

I tried three arrangements against the view from (44, 13) on
Sodium Row, then checked the same panel standing at (52, 20).
The working version reads “Card player” in both rows and all
three sizes. I checked six final screens in the offline NetBBS
terminal. The smaller panel keeps the E action, the relation at
the right edge and the direction to the seat eleven places away.
A fixture puts another caller with the same name on the panel
beside these two. Only the two staff get the bearings.
All 78 checks passed in 242.05 s including observations,
card scenes, orderly directions, beacons and objectives.

### A balance that needs no footstep

On `ce18eb2e` I counted why the door gets a new view. In a
60-tick sample (6 seconds), the combat loop advanced the zone
revision 5,760 times, even with all eight callers idle. With
everyone moving, 172 of 480 rebuilt views were unchanged.
I tried omitting only the unconditional increment in a local
comparison. It avoided 104 rebuilds with staggered movement
and 155 at rest. In each pair the complete wire bytes matched.
In a separate test the waltz, including your third beat, also
landed on the same ticks with the ordinary Hub population.

But isolate one listener in the Halo. Change just the money
on hand. Without that increment I saw **200** on the screen
for six more ticks after the balance was **201**. In the next
test I signalled the character facts and let the combat clock
run out as well. The stale balance persisted for five ticks
and the end of combat was late. A change of the street's
observation period finally refreshed both. I injected the change
to isolate the display. The test issues no payment.

I rejected that shortcut. The regression test in
`tests/server/test_view_refresh_guards.py` checks the cash
and the combat state every step through the real door model.
All ten checks there and in the waltz tests passed in 47.86 s.

### Checking the same footfall twice

At `ce18eb2e` I ran the same 300 steps at each size with five,
eight and sixteen people. The frames, moves, view counts, delta
counts, delta bytes and path digests all matched `9d1fd627` and
the input comparison before it. The times were very different.
These are wall milliseconds at p99, with no other test running.

| People | 80 by 24 | 132 by 50 |
| ---: | ---: | ---: |
| 5 | 84.288 | 72.889 |
| 8 | 140.954 | 200.269 |
| 16 | 225.601 | 172.828 |

I repeated the large eight-person run with a collection callback.
Same frames. This time p99 was 59.818 ms. Six young generation
collections spent 6.02 ms in all, away from the slowest steps.
That leaves most of the variation unexplained.

I then ran **two worlds** side by side in one process. One with
the old methods, one with the new time, light and relay lookups.
Each took the same 20 warm-up and 300 measured steps. I varied
which went first in a repeating ABBA order, reversed for the
other size. I compared the actual encoded messages, positions,
HP, stamina, shock and targets after every step. Exact match,
1,537 measured frames in each world at each size.

| Eight people | Mean ms | p50 | p95 | p99 | Max |
| --- | ---: | ---: | ---: | ---: | ---: |
| 80 by 24 before | 44.774 | 42.352 | 64.968 | 88.184 | 103.118 |
| 80 by 24 trial | 42.798 | 40.425 | 60.945 | 75.505 | 170.169 |
| 132 by 50 before | 43.230 | 40.904 | 69.578 | 84.620 | 88.703 |
| 132 by 50 trial | 40.870 | 38.843 | 67.367 | 78.684 | 87.535 |

The median paired saving was 1.982 ms at 80 and 1.436 ms at 132.
By ratio, 5.08% and 4.77%. The change helped on 191 and 185
of the 300 steps. The worst single small-screen step got slower.
These timings miss 40 ms. The same threshold remains in place.
Sixteen is a stress case.

The extra Warden regression checks the provocation and heat
timers in all four combinations of live and just expired.
It checks both the target and a second Wake standing nearby.
It passed in 6.36 s. The separate sweep of NPCs, truce,
lighting, relays, focus, market traffic and refresh guards passed
all 387 checks in 1,287.76 s. Both runs enabled the additional
view comparisons with `KARST41_VIEW_EQUIVALENCE=1`.

### Checking the pinned game

I ran the full suite in a new detached checkout of the annotated
tag. Python loaded Karst from that checkout. 9,226.22 seconds.
Six failures, three skips. On Windows this host lacks asyncio
Unix sockets and the account could not create the links needed
for two cleanup checks. The six red cases on the tag stay in
the table. The follow-up commits change the following things.

* **Two authoring failures.** The ten-map playable preview
  validated. In the 34-map authoring exercise the letting office
  had both the paper for a shut window and the service that takes
  over when it opens. The validator correctly rejected that.
  `f93ae5fc` removes the paper in the generator when it assigns
  the new service. I added checks on both sides. Comparing all
  835 files against the failing fixture, the only difference was
  that one field. I built again from those generated files.
  All bytes the same. Both copies of the ten-map game validated.
* **One Ferrymen reading.** The words telling you which way to go
  spanned two lines beside a portrait at 80 columns. Flattening
  the whole terminal put part of a radio in the middle.
  `dff35c42` reads the whole reply in its own column above the
  log. Both orders of the visits passed on replay.
* **Two early turns.** The test expected an uplink action at
  Upstairs Line. This stop has no uplink. `2379c991` keeps the
  timing, destination and log checks, asks for the local controls
  there, and takes the runner back to the real Core uplink via
  a second pair of links. I checked the prompt was absent on
  the way and available on arrival. E started the crossing at
  80 by 24 and 132 by 50.
* **One appointment.** The earlier placement check still expected
  Ivey at (103, 9) after `ae50cdca` moved the public post one tile
  west. `e75fd6e3` corrects that position. I replayed the approaches
  to all ten people, by their actual names and with E in reach.
  The other tests of the empty window, a second visitor, the
  power controls and the return to work still apply.

No runtime files, playable maps, balance or acceptance thresholds
changed in these four commits.

I then ran the **whole suite** on a detached copy of
`777317b285ae7e499f9937da3432c407f8cf2e8f`. I checked the import
path in that worktree and used Python 3.12.10 on Windows.
The separate visits and timing probes were stopped.

```powershell
python -B -m pytest -q -rs --basetemp=.test-tmp/pytest --tb=short
```

**5,950 passed, 3 skipped, no failures or errors in 7,795.40 s.**
Windows lacked asyncio Unix sockets. Two scratch tests need
permission to make symlinks. Those are the same three skips as
on the tag. I checked the entire `src` tree and
`scripts/play_local.py` against the pinned commit with
`git diff --exit-code`. Both matched. This result covers the
review fixes. It does not erase the six failures on the tag or
the [separate timing failures](#on-the-preserved-build).

### The same walks on the candidate

I repeated the six headless walks with the candidate game at
`e68eb12d` on this branch. Their moves, views, deltas, delta
bytes, frame digests and path digests all matched the earlier
`54d2e6b7` readings. The [300 steps per
case](first-play-steps.json) produced these p99 times in ms.

| People | 80 by 24 | 132 by 50 |
| --- | ---: | ---: |
| 5 | 30.073 | 35.359 |
| 8 | 53.882 | 45.755 |
| 16 | 83.740 | 97.581 |

This is a fixed movement exercise. The [separate game
service](audience.md#two-more-visits) and visible movement
readings are closer to play. Both approaches found the goal
of 40 ms attainable here at five and missed it at eight.
Sixteen measures slowdown under stress. I left the artwork,
crowds, content and earlier thresholds alone.

## Size and framing

With the five Block Street porches there were 360 drawings. In
the populated welcome check, including the header, I measured
253,850 bytes on Python 3.12.10 and 253,846 on 3.14.10. Only
102 and 106 bytes beyond the required 8 KiB reserve.

With the enamel cup there are **361**. Larger pictures now get
a second compression attempt with a short history. Keep it only
if smaller. Same decoder. On the same check, 253,510 and
253,506 bytes, leaving 442 and 446 beyond the reserve. I checked
the trip back to the original pictures. With the new drawing
there are just **366 bytes** free in the expanded public album
under the separate 512 KiB limit. Do not add a neighbourhood to
this pack without rethinking distribution. No increase to either
limit is part of the experiment.

After opening the roof at Central, 253,746 and 253,742 bytes
respectively. Both albums unpacked intact. The reserve survives
by **206** bytes on 3.12.10 and **210** on 3.14.10. Expanded
headroom remains 366. The 202 selected tests of navigation,
pictures, clocks, lamps and terminal presentation passed.

After changing the two basic inks behind Dolf, 253,755 and
253,751 bytes. That leaves **197** and **201** beyond the
reserve, still 366 in the expanded album.
The three booths and the loose pages in the hands left those
numbers unchanged on both interpreters. Both albums unpacked
intact.

For supper I moved the lift cage and two Vat Row pictures to
their local views. Against `7b844d43` I compared 97,128 cells
across 126 combinations of light, viewport and colour depth,
including colours and attributes. They matched. At the point
of use the three pictures alone take 1,608, 1,073 and 794
bytes. After adding the host and two private prints I checked
the actual welcome and decoded every drawing in it again.

| Python | Public pictures | Frame bytes | Above the 8 KiB reserve | Expanded spare |
| --- | ---: | ---: | ---: | ---: |
| 3.12.10 | 361 | 253,102 | 850 | 6,263 |
| 3.14.10 | 361 | 253,098 | 854 | 6,263 |

With the glasses on Ilse the two frames measure 253,159
and 253,155 bytes. That leaves **793** and **797** beyond
the reserve, and 6,263 expanded. I loaded and decoded both.
There are 19 local pictures now. The door costs 1,354 bytes,
the lamp 981, the sky 1,216 and the reflection 1,217. These
four only travel with the view that needs one.

With the second set of inks on the switch, I round-tripped
all 361 shared and 19 local pictures again. 253,199 and
253,195 bytes on the same two interpreters. That leaves
753 and 757 beyond the required 8 KiB. Expanded space
stays at 6,263.

Future scenes still need to travel locally. There is little
room for another general addition.

## Looking at the evidence

I checked the offline [comparison](gallery.html) in Edge.
The first version had 18 pairs. The next had 33, with 64
individual files. It put a single later walk opposite Tern and
added two groups for sizes and for separate callers.

For the larger version I also checked image headers, captions and
links with a stand-in document in Node. The browser check initially
timed out at Windows approval. On retry all 33 pairs loaded in
offline Edge, including the two different views of the hatch.
Keyboard, buttons, switching sides, wraparound, direct links after
reload and the small-screen selector worked. I inspected the large
view, the two terminal sizes inside the bar, the two signatures and
the pair at 320 pixels. The page uses local files only.

After adding four pairs for Plum and Mint I repeated both the
Node and Edge checks. All 37 pairs, 72 distinct images. I read
the new comparison of two stitches on the same quilt at 1440
pixels and checked the two views of the hatch at 320 pixels.

I put Rivet opposite Tern and added ten pairs from three
separate solo sessions. **47 pairs, 94 distinct screens**. I
checked every link, caption, toggle and image size again in
Node. All 47 loaded in offline Edge. I also used the narrow
selector, keys, buttons, side-by-side modes and direct links
after reload. I checked the first and last spreads at 1,440
pixels and the two versions of Sodium Row at 390.

For Finch I compared the complete set of **53 pairs** in
offline Edge, including the switch between 80 and 132 columns.
I checked the new chapter at 320 and 1,440 pixels wide,
the street at 390 and the station after reload at 1,060.
The viewer loaded only local files. I checked the image
dimensions and contents separately. 106 distinct PNGs. The
local links in these notes all resolved, including the three
links to whole folders of captures.

On first play 01 the first eighteen scenes now compare the
original to the tagged game. I checked the eighteen files against
the individual captures of [inn's walk](walk-nineteen.md). Both
Sodium Row shots are the view from the Neon Stair. At the Ledger
both players have reached Ration Records. I reran all 53 pairs
in offline Edge, checked the paths and the labels for both sides
and looked at the Halo at 1,440 pixels and Sodium Row at 390.
The set still has 106 distinct images.
