# First play • 01

**I'd play this one.** The shortest way to find out if Karst works
for you is to arrive with a number on your wrist, make your own way
to the bar and stay for the fourth wage. Try taking a detour someone
suggests. Go back to a person you've already done something for.
Leave the pictures and the playthrough notes until afterwards.

The local annotated tag `experiment/first-play-01` preserves
`92726e9da443586620a81e9e630c5b54697b029f`. It's on the
`experiment/living-karst` line. The review notes follow it. To
verify the tag, use `git rev-parse 'experiment/first-play-01^{commit}'`.
The game, door and console launcher still match that commit in Git.
The [Windows backup](first-play-01-windows.zip) also keeps the exact
bytes of those files as they were on disk for this visit.

## Take a seat

Use Windows Terminal, UTF-8, Python 3.12 or newer. Give it **120
columns by 36 rows** and keep the window that size while you play.
80 by 24 through 132 by 50 are represented in the review. The
default is 256 colours. No separate installation, account or node
is needed for this visit.

```powershell
Set-Location 'C:\Users\Thiesi\Local\Dev\Karst41\.worktrees\living'
python docs/experiment/windows_keys.py --keep
```

This starts a private local service and the actual door. Give it
a moment. **Ctrl-X**, then **Y** leaves. Wait for the service to
close. Repeat the command here to come back. Keep the game files
and the private `.karst41-visit` folder together. That folder holds
credentials. The launcher checks the build before reopening it.
For a separate throwaway visit, leave off `--keep`.

I recommend the [Windows input adapter](windows_keys.py) above for
F9 and shifted keys. It lives in this review checkout. It runs the
pinned launcher in the same folder and restores the console when
you leave. If you've already started with the plain launcher you
can switch between visits. Wait for one session to stop before
starting the other.

**In the tag or the backup archive**, the adapter is absent.
Use the plain launcher there.

```powershell
python scripts/play_local.py --keep
```

With the ordinary Windows console reader, F9 did nothing at the
Hall terminal. Shift-Tab and Shift-Arrows arrived without Shift.
The opening jobs can be completed without those keys. During a
guided walk **>** switches between running and walking. The native
NetBBS door uses its own input stream.

**Keep the same checkout for a save.** Rewriting line endings can
change the fingerprint, even at the same commit. For a spare copy,
extract the [archive](first-play-01-windows.zip) to a new private
directory. Change into `Karst41-first-play-01` and use the same
plain launcher. It starts fresh. The archive has no save or secrets.
Keep a stopped visit private and backed up separately. Never let
two services use the same visit.

* **@** is you. Walk with the arrows. Read the bottom line. **E**
  acts when you're in reach. **Esc** backs out. **?** shows local
  controls. **P** looks at your wrist.
* **.** walks to a mark. Wait for the arrival prompt before
  pressing **E**. **M** then **W** lists local places. **,** picks
  someone out of a crowd. **=** gives the plan more room.
* **Q** shows work and **J** inside it opens your journal.
  **Ctrl-P** lets you read back things you missed.

[More keys and local play options](play.md)

After you play, [compare eighteen scenes](gallery.html) against
the original build, or [open the individual
screens](screens.md#from-the-original-to-first-play-01).
The first two chapters and the work chapter use this exact build.
The later chapters cover size, colour, multiplayer and return
visits from earlier rounds.

## Will it carry an evening?

**One person, yes.** I took a fresh character through all four jobs,
the last decision and a return visit on this exact build. I used a
local NetBBS node and the native door for about an hour. I died, got
back, recovered what I'd left and finished with the same character.
A separate earlier walk included a full stop and restart between
calls at the two terminal sizes above. These are developer walks.
The independent first impression is still missing.

A few things can affect that first impression.

* The world keeps moving while you read. Combat can leave you with
  a new body and a short trip back for your belongings. The journal
  can help you find them. A curfew can close normal inbound travel
  to the Core. Check the gate and the order before retracing a route.
* On a busy floor a person can stand on part of a sign. A long
  shortcut in the sidebar can end early. The action line and the
  full plan help here. I would start with the recommended size.
* The opening has an ending. Ten physical maps, two working tram
  gates at Central and one shared Block Street lobby make up part
  of the city you can reach. The other gates are visibly closed.
  There is no next story season waiting behind them.

## Before inviting regular callers

**I'd wait before opening it to five to eight regulars.**
Five looks feasible here. Eight missed the 40 ms p99 goal
in every completed sample. I ran four pairs of local native
sessions. Three samples were about 85 seconds per group, one
was four minutes per group. These are server steps. They exclude
the round trip from a key to a painted terminal.

| Callers | p99 range | Samples meeting 40 ms | Steps over 40 ms | Missed tick boundaries |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 28.6–44.6 ms | 2 of 4 | 33 of 4,947 | 6 |
| 8 | 42.2–70.6 ms | 0 of 4 | 419 of 4,955 | 6 |

The [first rehearsal](connected-92726e9d.json) and the [three
repeats](native-first-play.json) used the same game and walking
routines. Both faster runs had a test timer at the BBS input pump.
I did not control other use of the host. There is no basis here
for attributing the difference to the timer.

1. **Responsiveness.** Repeat on hardware representative of the
   intended service with its own storage and the native doors.
   I want sustained mixed sessions at five and eight, including
   simultaneous arrivals and busy transactions, with p99 at or below
   40 ms and reliable movement. Keep all the street life and art.
   Sixteen and above test how it slows down. Correct accounts, trades,
   deadlines and private views still matter at that load.
2. **Input delivery.** An arrow-only walk once stopped at an
   [empty chat prompt](inn/chalk-stop.png). Esc recovers. I
   [reproduced the symptom](verification.md#right-arrow-at-central)
   by delaying part of a right arrow beyond the 200 ms deadline.
   I saw no such delay in 5,300 ordinary arrow sequences at the
   BBS output to the door. The original cause is still open.
   Check it on representative caller connections under load,
   including arrivals. I'd want arrows to stay arrows, a lone
   Esc still to leave and no unintended text to go out.
3. **Durability and isolation.** All four completed runs reported
   zero writer pauses. Eight distinct records matched after each
   restart. The [competing buyers](verification.md#a-last-item-on-the-shelf)
   test also checks payment, refunds and who sees each receipt,
   including a failed sale. Exercise competing purchases,
   disconnects, private views and recovery over the sustained run
   before trusting a shared world. Check the same money, goods and
   owners after restart and no information crossing between players.
   Use a fresh private installation and matched game and door. This
   branch offers no migration for an existing world.

The [test run on the tag](verification.md#checking-the-pinned-game)
had six failures. Two concerned the tool for building a larger
city. Four expected the old screen or an earlier location. Their
fixes on the review branch leave the playable game unchanged.

See [the checks and their limits](verification.md#through-the-bbs).
The [owner decisions](adoption.md) cover the departures from the
canonical design. The [walk with spoilers](walk-nineteen.md)
separates possible future additions from this decision.
