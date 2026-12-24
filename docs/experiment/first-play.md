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
The owner's handover checkout at `45447ae2` matches the game, door
and console launcher in that commit. [PR #395](handover.md) subsequently
changed crew rescue priority. For a fresh game from current source,
follow the [player guide](play.md). Leave an existing saved visit with
its original build.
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
  a new body and a trip back for your belongings. The journal helps
  you find them. On contested ground you stay behind for a minute
  when you leave the game. You may return somewhere safer. A
  curfew can close normal inbound travel to the Core.
* On a busy floor a person can stand on part of a sign. A long
  shortcut in the sidebar can end early. The action line and the
  full plan help here. I would start with the recommended size.
* The opening has an ending. Ten physical maps, two working tram
  gates at Central and one shared Block Street lobby make up part
  of the city you can reach. The other gates are visibly closed.
  There is no next story season waiting behind them.

## Before inviting regular callers

**I'd wait before opening it to five to eight regulars.**
I ran two [twelve-minute visits](audience.md#a-service-of-its-own)
per group with a separate game service on this Windows machine.
I used its rolling 99th percentile at the end of each run.
The last column times the wait from pressing an arrow to
receiving the whole picture showing a step at Central.

| Callers | First p99 | [Repeat p99](audience.md#two-more-visits) | Visible p99 |
| ---: | ---: | ---: | ---: |
| 5 | 35.5 ms | 30.6 ms | 246–250 ms |
| 8 | 42.4 ms | 41.3 ms | 252–255 ms |

1. **Responsiveness.** Five met the target on both returns.
   Other [measurements](verification.md#through-the-bbs) varied
   considerably. I want sustained mixed sessions at five and
   eight on the intended host, including arrivals and busy
   transactions, with server p99 at or below 40 ms. Sixteen
   and above test how it slows down. Keep the street life and art.
   At 132 by 50 the [door CPU estimate](verification.md#drawing-the-preserved-build)
   came close to the limit. Check the host's session allowance.
2. **Input delivery.** Arrows opened chat during some arrivals.
   Esc recovers. I [caught one right arrow](audience.md#where-the-arrow-split)
   splitting across 222.5 ms at a Windows pipe. The door treats
   Esc alone after 200 ms. [Preparing the accounts
   first](audience.md#while-people-are-joining) didn't eliminate
   the problem. Verify complete arrows and a working lone Esc
   on real connections while others join. In the Hall, two
   scripted walkers also [waited for one another](audience.md#two-more-visits)
   at a narrow doorway. Check whether people know to step
   aside. You can sign with Bea or the outfitter too.
3. **Money and privacy.** The records matched after the completed
   runs. One item sold once, the losing bidder got the money
   back, the right receipts went to the right people and a
   disconnected buyer [recovered the purchase](audience.md#one-item-seven-hands)
   after restart. Repeat those checks over a sustained session.
   Keep the same correctness requirements at every load.
   Use a fresh private installation and matched game and door.
   This branch offers no migration for an existing world.

The separate [NPC timing check](verification.md#on-the-preserved-build)
also blocked at both sizes on two attempts each. That test wakes
all ten zones for one caller with the previous renderer. I would
want both windows below 20 ms p99 at both sizes. The normal
opening using the new view passed its native check at both sizes.

The [full test run](verification.md#checking-the-pinned-game)
at review commit `777317b2` passed 5,950 tests with three
Windows skips. The tag itself had six failures. Two concerned
the tool for building a larger city and four concerned old
screen or location expectations. I fixed those on the review
branch. The game and launcher still match the tag.

See [the checks and their limits](verification.md#through-the-bbs).
The [owner decisions](adoption.md) cover the departures from the
canonical design. The [walk with spoilers](walk-nineteen.md)
separates possible future additions from this decision.
