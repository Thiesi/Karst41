# Karst 41 handover • 24 December 2026

## Source integration after the handover

The owner subsequently requested a push and merge. See
[PR #395](https://github.com/Thiesi/Karst41/pull/395) for the reviewed
revision, test results and merge status. The owner assigned the
implementer technical review for this PR only, with disclosure.
This is source integration. S25 layout acceptance, public opening,
deployment and installed-world migration
([#394](https://github.com/Thiesi/Karst41/issues/394)) remain separate.

Use the [player guide](play.md) in a clean checkout for a new visit.
The original checkout, local tag and backup below preserve First Play 01.
Keep that checkout at the old build if you have a saved visit there.
The launcher checks the game files before reopening a visit.

The native crew test caught a real conflict on Clinic Row. With a
crewmate down beside you, E could open a patient's conversation while
the five seconds ran out. An eligible rescue now takes priority over
that conversation. The prompt and key use the same choice. The
patient is available again after the lift. The original timing,
eligibility checks and open menus stand.

Two signatures can put a solo and a crew copy of the same job on
the board. Vesper used to quote the stage of one and the wages of
the other. A new greeting follows the furthest live step, preferring
a payable copy at a tie. An open greeting stays with that signature.
If the other copy pays first, Vesper can point out the blank wage
line. Neither the reward nor the rule for earning it changed.

The acceptance scripts now follow the current signs, paperwork,
warnings, targeting keys and receipts. They exercise declining a
freight form under curfew, a pending cancellation losing to a bid,
and which bank transfer was cancelled. The visibility benchmark pins
the revised plaza. The water and interlock fixtures use a clear test
tile and a name that fits the city diagram. No timing limit changed.
The walk-away test chooses a clear neighbouring tile before pressing
one arrow. The apartment trip checks both callers have the right
boarding prompt before either tries to get on the tram. Both tests
keep the other people in the street.

The P6 validation comparison runs the whole current shipment as
`shipped`. Its two historical cases retain all 15 pinned files.
Overwriting today's palette and three maps with the P6b input broke
388 references and checks, including new signs and directory entries.
Those cases now use the companion data from `5e7176d5`. The report
names the earlier shipment, records the original crowd binding and
lists three shorter decant lines needed by today's 42-cell schema.
The same three validator passes, ordered diagnostic comparison and
three-second CPU limit apply to every case. The camera comparison
uses its own input as before.

## Original local handover at `45447ae2`

**Paused at the owner's request.** The opening is ready for the
owner's private playthrough. Hold a regular five-to-eight-player
opening. Wait for the owner to resume work. The next useful input is
what they noticed, missed or wanted to do on their first visit.

All local checks have finished. The disposable QA worktree and test
worlds were removed. The playable worktree remains. Nothing was pushed,
merged or deployed. There is no outstanding job to monitor.

## Find the build

| Reference | What it preserves |
| --- | --- |
| `experiment/living-karst` | Local review branch based on `5e7176d5`. |
| `experiment/first-play-01` | Annotated local tag at `92726e9da443586620a81e9e630c5b54697b029f`. Keep it fixed. |
| `777317b2` | Complete suite on the review fixes. Same game and launcher as the tag. |
| `95abf2fb` | Final verification record before this handover. Only documentation and readings followed the suite. |

From PowerShell in the existing checkout, check for changes before
doing anything with the files.

```powershell
Set-Location 'C:\Users\Thiesi\Local\Dev\Karst41\.worktrees\living'
git status --short --branch
git log -1 --oneline
git rev-parse 'experiment/first-play-01^{commit}'
git diff --exit-code experiment/first-play-01 HEAD -- src scripts/play_local.py
```

At handover the last comparison was empty. Preserve later work if
anything differs. Keep the candidate available for the owner's save.
Use a separate local worktree for changes after resumption. Read
[AGENTS.md](../../AGENTS.md) there. Keep the experiment local unless
the owner changes the scope.

## Sit down as a player

In Windows Terminal at **120 × 36**, UTF-8, Python 3.12 or newer,
run from the directory above.

```powershell
python docs/experiment/windows_keys.py --keep
```

This input adapter preserves F9 and shifted keys. It runs the tagged
launcher. Ctrl-X then Y leaves. Wait for shutdown before launching
again. Omit `--keep` for a disposable visit. The [first-play
guide](first-play.md) gives the controls without revealing the ending.

Leave any existing `.karst41-visit` and active visit alone. The folder
holds credentials. Keep a stopped save with its exact game files.
Even changed line endings can invalidate the launcher's fingerprint.
The [Windows backup](first-play-01-windows.zip) matches all 989
packaged files byte for byte. It contains no save or adapter. Use
`python scripts/play_local.py --keep` in the extracted directory.
See [archive verification](verification.md#the-windows-visit).

## What is finished

The [design studies](art-direction.md) led to a view of the street
above a playable plan. People, prices, lights and departures come
from the game. Danger gives the floor more space. The Lattice shows
connections and keeps the body's location visible. The [second
pass](review.md) gave people reasons to remember a visit, made the
ration puzzle discoverable and changed the aftermath of the fight.
See [the change record](changes.md) and [decisions for
adoption](adoption.md) for the departures from earlier specifications.

On the tagged game a fresh character finished all four jobs, died,
recovered their belongings, made the last choice and went back to the
ward through a private native NetBBS door. This was a developer walk.
The [diary](walk-nineteen.md) and [comparison gallery](gallery.html)
contain spoilers. The [screen index](screens.md) identifies builds,
callers and sizes. The first 18 pairs compare the original and the
candidate at the same size.

The [verification record](verification.md#checking-the-pinned-game)
keeps the six failures on the tag visible. The review branch corrected
a larger-city generator and stale test expectations. **5,950 passed,
three Windows skips** on Python 3.12.10. Native opening checks passed
at 80 × 24 and 132 × 50. All 54 illustrated walking combinations
passed their drawing and update-size checks.

## Where to resume

1. **Read the owner's play notes first.** Distinguish things they
   couldn't discover from things they tried that failed. Reproduce
   issues with ordinary controls and fresh private data.
2. **Check input during overlapping arrivals.** A right arrow arrived
   in parts 222.5 ms apart at a Windows pipe. The door recognises Esc
   alone after 200 ms. Two callers also reached Say with accounts
   already prepared. Check [both observations](audience.md#while-people-are-joining)
   on real caller connections. Require intact arrows and a reliable
   lone Esc. In Wake Hall also try two people going opposite ways at
   the narrow corridor. The scripted wait there is a separate issue.
3. **Repeat on representative hardware.** Follow the [private host
   procedure](play.md#return-with-the-service-running-separately) and
   the [arrival and sale checks](play.md#checking-the-response-and-the-sale).
   Recreate the test interpreters from the guide. The old proof
   environment was disposable. The separate service ended two
   twelve-minute visits at 35.5 and 30.6 ms p99 for five, 42.4 and
   41.3 ms for eight. Earlier runs varied more. Look for sustained
   40 ms or better at both loads with arrivals and transactions.
   Sixteen and above are stress cases. Preserve the art and street life.
4. **Keep the other limits visible.** The [all-zone NPC check](verification.md#on-the-preserved-build)
   missed its separate 20 ms gate at both sizes. The [largest terminal](verification.md#drawing-the-preserved-build)
   came close to the estimated door CPU allowance. Keep existing
   checks intact. Record any proposed change for independent review.
5. **Protect accounts and goods at every load.** The interrupted
   purchase, private receipts, refund and single delivery survived
   restart in the [market rehearsals](audience.md#one-item-seven-hands).
   Repeat under sustained traffic. Use fresh installations with
   matched game and door. Existing worlds need a migration plan.

Further story or art ideas are in the [last walk's closing
notes](walk-nineteen.md#what-id-try-another-evening). They are
optional and separate from the readiness decision.
