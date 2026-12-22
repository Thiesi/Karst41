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

At each size Noor fought the drone, tried the jack and copied the
record before signing, took the hand route, collected 200, earned
another 200 on the generated plant job, died and returned to the
precinct vat with a charge of 50. Tam passed the lesson and used
the loan terminal for the release, then collected 200. Both took
a first step from (6,5) to (7,5) before signing. Neither run
reported clipped hint rows. They confer no H1 or S25 approval.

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

### How many people are playing?

The owner's 22 December target is **five to eight simultaneous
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

#### With the final drawing changes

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

## Looking at the evidence

I checked the offline [comparison](gallery.html) twice in Edge.
The first version had 18 pairs. The current version has 33, with
64 individual files. It puts a single later walk opposite Tern and
adds two groups for sizes and for separate callers.

For the larger version I also checked image headers, captions and
links with a stand-in document in Node. The browser check initially
timed out at Windows approval. On retry all 33 pairs loaded in
offline Edge, including the two different views of the hatch.
Keyboard, buttons, switching sides, wraparound, direct links after
reload and the small-screen selector worked. I inspected the large
view, the two terminal sizes inside the bar, the two signatures and
the pair at 320 pixels. The page uses local files only.
