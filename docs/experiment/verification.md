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
  rendering the stream from its Telnet door. No test accounts,
  drops, databases, keys or tokens are shipped.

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

## Size and framing

With the five Block Street porches there are 360 drawings. In the
populated welcome check, including the header, I measured 253,850
bytes on Python 3.12.10 and 253,846 on 3.14.10. This leaves 8,294
and 8,298 bytes within 256 KiB. Only 102 and 106 bytes beyond the
required 8 KiB reserve. The expanded public album has only 1,616
bytes free under the separate 512 KiB limit. Do not add a
neighbourhood to this pack without rethinking distribution. No
increase to either limit is part of the experiment.

## Looking at the evidence

I checked the offline [comparison](gallery.html) in Edge. Eighteen
pairs at the same terminal size, original resolution links, keyboard
and pointer selection, a direct link after reload, large and small
layouts down to 320 CSS pixels. The browser only reads local files.
The pictures have already been drawn by the game.
