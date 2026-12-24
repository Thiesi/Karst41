# Sit down at Karst 41

## A first visit

Use an interactive UTF-8 terminal in the experimental worktree.
Windows Terminal works. **120 columns by 36 rows** is a good starting
point. The smallest supported window is 80 by 24. Choose a monospaced
font that has the box, arrow, block and face characters. Set the size
before starting. Keep the window that size during this visit.

From the root of this worktree, with Python 3.12 or newer, run

```powershell
python scripts/play_local.py
```

No package install, BBS setup or operator account is needed for this
route. It uses 256 colours by default. Try `--colour 16` for the
minimum or `--colour truecolor` for RGB. Give the service a few seconds
to install the city. The top-level title passes on its own.

**This visit is disposable.** The script starts the real game service,
makes a local drop file for one new caller, then runs the real door
with console input. It never advances the clock or plays a key for you.
Ctrl-X then Y leaves. The host drains the service and discards this
private city including your character. You start over next time.
The launcher runs in `.test-tmp/play-local` in this worktree. If a failed run
left it behind, first check for a live game and preserve the logs.
Only move the abandoned directory aside once its processes have
stopped. The host won't reuse it or attach to another game.

## Come back tomorrow

For a single returning visitor, use this **from the first session**.

```powershell
python scripts/play_local.py --keep
```

Use the same command in the same checkout to return. You can change
your window size and colour setting between visits. Ctrl-X then Y
ends the session. Wait for the service to close before restarting.

The city and its one local caller live in `.karst41-visit` under this
worktree. Keep that folder private. It contains service credentials.
It's excluded from Git. The disposable command never uses it. Keep
the game files unchanged while you're playing a saved visit. The
launcher recognises the files it used to install the city and
refuses to open it on a different build.

To keep a visit before removing the worktree, move the **stopped**
folder and keep a copy of the matching checkout. To start over with
a new saved visitor, move the old folder aside first. Never point
another service at this installation. Use the private NetBBS route
below for two or more players.

### F9 on Windows

For this review there's another way to start the same visit from
the same worktree. It turns on [virtual terminal
input](https://learn.microsoft.com/en-us/windows/console/setconsolemode)
for the duration of the launch. Leave off `--keep` for a disposable
visit. Nothing in NetBBS changes.

```powershell
python docs/experiment/windows_keys.py --keep
```

I used this when the ordinary console ignored F9 and treated
Shift-Arrows and Shift-Tab like the plain keys. At a public terminal,
F9 then V brought up the forecasts. I could see when the gates
would close. See [the return check](verification.md#the-windows-visit)
for the exact limits. This extra file is in the review notes,
outside the tagged game and the backup.

## Your first few keys

You wake up before you have a name. The **@** is you. The drawing is
what you see when you lift your eyes. The floor beneath it is where
you can walk. Listen for the voice at your bed. Try the gurney rail
and the people in the room. Follow the painted line to the cards
and around the corner. You can try out a body before signing for it.

| Key | On the street |
| --- | --- |
| Arrows | Walk one step. |
| E | Talk, read, open or use the thing in reach. Check the bottom line. |
| , | Look at people. Left and Right change the person. |
| = | Trade the drawing for the full plan. Press again to return. |
| ? | Read the keys and symbols here. PgDn and PgUp turn the pages. |
| Esc or B | Put a page away. Esc also stops a walk. |
| . | Walk to the mark or the person you're studying. Without either, see local places. |
| > | During a guided walk, run while stamina lasts. Press again to walk. |
| M then W | Find places on this street. Choose a sign and press Enter. |
| M then R | See staff rounds at Central or on Clinic Row and walk to a post. |
| M then arrows, G | Pick a place you've visited. Walk to the first crossing. |
| G | See who's with you, invite someone or answer an invitation. |
| Q | Check your work. J inside opens the journal. D shows past work. |
| P | Look at your wristband. After signing, check your papers and the card. |
| P then K | Change your keys or colours. A arrows, V vi. 1 default, 2 deutan, 3 protan. |
| I | See what's in your pockets. On a usable item try F to choose a quick key. |
| V | Read the Choir's songbook. Check what you can sing and how long it takes. |
| F9 | At a public terminal, check notices, offers or deliveries. |
| Tab | Pick a target. Esc clears it. On a drone job in the Terraces, or after firing at a hostile, Tab stays on threats. |
| Shift-Tab | Include other people in the cycle. |
| F | Fire or strike. If you have to raise your weapon first, wait for the cue and press again. |
| X | Change your weapon. Check what's in your hand. |
| Z | As a Ghost, keep low. Press again to stop. A strike also ends it. |
| J | Use a jack. Your body stays behind. |
| Ctrl-P | Read back the latest exchange. PgUp for earlier pages, V for voices, End to catch up. |

Some controls appear only once you've signed. The street is live while
you read. Wait for the prompt at the end of a walk before pressing
**E**. Pressing early can stop you short. Walking won't take a job,
fire a shot or sign for you. If another person stands in your way,
take a step round them or wait for them to pass. When two things are
in reach, read the action line before using E. In menus, follow the
keys on that page.

Changes from P then K apply at once. Choose again to undo a change.
Esc or B takes you back one page. Your choices go on file when you
sign. Until then, leaving the game resets them. With **vi** selected,
walk with hjkl, use yubn for diagonals and hold Shift to run.
At the practice drone, **b** steps and **B** passes on the lesson.
On the street try **p** then **K** to switch back. Menus still use
arrows and printed hotkeys. In the street use **f** to fire, **i**
for kit, **m** for the map and **q** for jobs. **Ctrl-O** jacks.
Letter keys still type when you have a prompt.

If someone takes a few steps as you come over, you'll adjust your
walk while you can still see them. E speaks when you're in reach.
If they go on ahead, you can choose again.

The songbook uses Up and Down. A Cantor with the right equipment can
use Enter to sing. A number puts it on that key. Look first at what
the key does now. The first one can be your last medical patch.

On a longer trip the next crossing can take the mark. Use **.**
again to walk there. Esc clears the directions. If you have a job or
a card with its own address, **M** then **G** resumes your trip.

On the wire, arrows follow links. With vi, use **hjkl** instead.
The caption shows the time to the next stop. For a public link in
the same district you can tap one direction in the last three
tenths of a second to keep going. Esc cancels both. Wait for
arrival before you use **E**.

For work, find Vesper at the far end of the bar in the Tin Halo. It's
worth hearing what the other people in the room have to say first.
Try M, W, 8 and Enter to walk to the back booths. Use **E** on the
wood. Where you see a key by a name, **,** picks the person out.
Try talking and then go back to your seat. When Vesper owes you
money, look for **T** in the conversation. You get to see your
share before signing. **C** still opens the board.

On Block Street, try reading the back of a rent demand at the tram
stop. You can go to the supper table in the lobby. Later, look for
someone at Stairwell C who might know what you did with the peas.

If you wake up in a new body, **Q** then **J** opens the journal.
Look for Last decant. On foot try **M** then **W** for Where you
fell. You're going from memory. Someone else may have been there
first. Pick things up at the star while you can.

At Central, watch the Plaza steps after both trams leave. Look for
the porter and the collector. You can ask about the music.

With a friend, try G first. At the board A is for solo work.
C puts the job to the crew. The others can read it in Q and
sign with A or decline with X. The person who proposed it uses
S then Y to start when everyone has signed. After payment, try
Q then D to see your own copy.
On the last one, **P** turns it over. Write a line with Enter.
Try **G** there for directions if you know the way. At the other
end look for a face with **,** and take the copy over.

If you're carrying a delivery, look at its order on **Q** or select
the item in **I**. Where you see **H**, try it. Enter follows your
hand, the arrows go both ways and Esc puts it away. The seal holds.
There's time to ask someone about what you find.

## A persistent local NetBBS door

Use a private development checkout of NetBBS and a **new empty**
service install in a private location. Keep it separate from every
other server, original checkout and production node. Do this once per
build you intend to compare. The service copies its content on first
install and preserves local edits across restarts. An existing install
at the same package version can still be playing yesterday's streets.

For a Windows development install, from this worktree, use a dedicated
virtual environment. The editable install may need to download build
tools if they're absent. There are no third-party runtime packages.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
$world = Join-Path $HOME 'Karst41-private-visit'
.\.venv\Scripts\python.exe -m karst41 serve --install-dir $world --tcp
```

Choose an unused path for the first visit. Use the same one to return.
On Unix use `.venv/bin/python` and omit `--tcp`. The Windows service
binds only loopback. Keep the service window open.

In the private node, register a native stdio door per the
[door guide](../ops/door-client.md). Use this worktree's absolute venv
Python executable with arguments `-m karst41.door`, UTF-8,
`DOOR_KARST41_INSTALL_DIR` set to the absolute value of `$world`,
negotiated size (width and height zero), and the default presentation.
Omit `--local`. Log in to that node as a new ordinary caller, open the
doors menu and choose Karst 41. Keep the same BBS account to return.
A second caller on the same node joins that city.

Ctrl-X then Y returns to the BBS. Stop only your private service with
Ctrl-C in its window and wait for it to close. Leave the install intact.
See the [service guide](../ops/server-core.md) for shutdown and leases.

## Several keyboards

For a repeatable traffic check use a separate development checkout
with the two projects available locally. This is a scripted rehearsal
using the registered native door. It takes several minutes. For an
ordinary visit use the first command on this page instead.

Use a 3.12 or newer Python environment with NetBBS and its development
dependencies, and a matching door interpreter with this worktree's
current code installed, as above. The probe checks the two copies of
the source before starting. On Windows, from this worktree and in a
new PowerShell window, substitute the path to your NetBBS checkout.

```powershell
$bbs = 'C:\path\to\NetBBS'
$env:PYTHONPATH = "$bbs\src;$PWD\src;$PWD"
& "$bbs\.venv\Scripts\python.exe" -B -u -X utf8 `
    scripts/measure_connected_evening.py --door-python .venv\Scripts\python.exe
```

This uses local ports and refuses to reuse
`.test-tmp/native-evening`. Keep that directory private. It contains
the test accounts, world, node and captures. The timings are in
`traffic.json`. Read the [measurement notes](verification.md) for what
they cover. Once stopped, and after any other tests here finish, use
`python scripts/clean_scratch.py` in this disposable checkout before
repeating. That command clears **all** its test scratch. Add
`--live-replay` to the rehearsal command if you also want the test
reader to draw each caller's output on the service event loop.

### Checking the response and the sale

The review checkout also has two separate rehearsals for
[response, payment and recovery](audience.md). Use the same
disposable setup and `$bbs` as above. Run them one at a time
and let the script finish shutting down. Each refuses to reuse
its own private test directory.

```powershell
$python = "$bbs\.venv\Scripts\python.exe"
$door = ".venv\Scripts\python.exe"
& $python -B -u -X utf8 scripts/measure_connected_keys.py `
    --door-python $door --callers 8 --explain
& $python -B -u -X utf8 scripts/check_connected_market.py `
    --door-python $door --callers 8 --drop
```

* The first times a walk at Central for six minutes while other
  visitors play. `--explain` also records the service's movement
  outcomes. Results go in `.test-tmp/native-keys/keys.json`.
* The second uses the S23 funding and grade fixtures. Several
  buyers confirm against one listing. `--drop` interrupts the
  winner's connection during collection. If the item stays in
  impound the script comes back for it after restart. Results
  go in `.test-tmp/native-race/sale.json`.

To repeat at five, clean the stopped disposable checkout as above
and change `--callers` to `5`. Omit `--drop` for normal collection.
Keep the directories private. Both include accounts and service
credentials.

### Return with the service running separately

To compare hosts, run this from a fresh disposable checkout after
setting up the same two interpreters. Use the same values of
`$python` and `$door` as above. The only installation it can use is
a new one it creates in `.test-tmp/native-return`.

```powershell
& $python -B -u -X utf8 scripts/measure_connected_service.py `
    --door-python $door --callers 5
```

Allow about 20 minutes. The visitors create characters on a
private node, walk out to different parts of town and leave. The
test waits for sleepers to reach shelter. It closes the service,
starts `karst41 serve` in a separate process and brings everyone
back through the picker. It watches a twelve-minute session,
checks the returns to NetBBS and verifies identities after one
more restart. The copied terminal output and credentials in
this directory must stay private.

Look at `service.json` in that directory. Check all of the following.

* Use the final `p99_ms` in `snapshots` for the server's steady
  result. Compare with the first minute and watch for pauses.
  It is a rolling measurement over at most 6,000 steps. The
  snapshots overlap. Review how much work each caller did.
* The `walk` times in ms end on receipt of the complete frame
  showing the step. An unchanged picture has no timing. This
  test cannot tell why a particular move didn't happen.
* A successful exit checks the procedure. **It can exit
  successfully above the timing target.** Compare with 40 ms
  at both five and eight. Look for changes in balances, items
  and areas in light of what the players did.

Save the measurements. After the service has stopped, clean
that disposable checkout as above. Repeat with `--callers 8`.
Keep the first arrival and sale checks. This one starts its
walks after **all** the doors have opened and lets the local
visitor double back after the others leave the Hall. Also try
real callers joining while somebody else is walking. See the
[measured risks](audience.md#while-people-are-joining).
