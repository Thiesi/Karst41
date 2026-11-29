# S48 — The first evening: one whole evening of the real game

**Status:** planned (filed 2026-11-12; the owner merges the filing)
**Primary model:** Claude Opus 5.5 (the engineer) · **Lines and staging:** creative lead · **Layout and acceptance:** presentation lead · **Reviewer:** automated review, technical lead
**Depends on:** S44 (both PRs), P8 (the emitter for part 5), P12 (merged; the danger and fit rules part 5 tests against), the canon PR #219 (the Wake's new step order) and the opening design #220 · **Lands before:** S47 (S47 may start once this slice's PR merges; it doesn't wait for the H1 or novice sessions) · **Gate:** this slice's build is the **H1 session**
**Issue:** https://github.com/Thiesi/Karst41/issues/217

Canon: game design §4 (the Wake) and §9 (Vesper's first thing), the
bible, and plan 03 §10.3 (the H1 criteria). The Wake's step order
changes in #219, the canon PR that records the owner's 2026-11-12
decisions. The opening's staging is the approved design in #220
(`docs/design/proposals/first-ten-minutes.md`). This slice builds
against both and doesn't start before both merge.

**Geometry.** This slice changes no geometry: no wall, door or room
moves, in the Wake Hall or anywhere else. #220 meets "one obvious way
on" without moving a wall. If the evening needs a geometry change, it
becomes a finding for the technical lead, not part of this slice. Layout
belongs to S25c and its owner approval, which this slice doesn't grant.
Where this file and canon differ, canon wins.

## Why

An independent review on 2026-11-12 found that nobody has played one
complete evening of the actual game. S01–S24 merged in four days, and
every playtest since has been on the Row demo branch. On 2026-11-12 the
owner decided:
- this evening comes before S47;
- it is the H1 session;
- the novice tester plays it alone, so it includes a staged opening;
- the new presentation becomes the only renderer, in two steps, and
  this slice is step one;
- the Tenant's voice is tried here, as a small optional layer.

## Goal

A fresh caller, alone, plays one evening on `main` through NetBBS:
1. wake;
2. reach the Row;
3. take Vesper's first job and finish it both ways: by hand, and by
   jacking in;
4. get paid;
5. take one generated job;
6. die once;
7. log out.

They understand what to do at each step without being told. The owner
plays it first, then the novice. Everything after this slice is
re-ranked from what those two sessions show.

**Rule of the slice:** fix only what stops the evening or confuses a
first-time player. Add no new systems. Anything bigger becomes a finding
for the re-rank, not scope creep.

## Scope

### 1. The evening path

- Walk the path above on `main` and fix whatever breaks or dead-ends it.
  Include #216, the empty briefing page.
- Every hint line on the path fits at 80x24 (no cut-off `...` in a hint).
- Every symbol a first-time player has to use on the path can be
  identified on screen: a label, a look line, or the context line.
- The path works at 80x24 and 132x50, in all three colour tiers.

### 2. The opening as a scene

Game design §4, as amended by the canon PR:
- **You wake first.** The first screen is the vat room, and you can
  move.
- **Vantongeren speaks a line or two at a time,** in the log, while you
  move. The briefing texts are kept; they are staged, not rewritten,
  except where the voice pass changes them.
- **The room has one obvious way on.**
- **The archetype choice comes after** the drone and the terminal have
  shown what fighting and jacking in are.
- **The briefing pages get paragraph breaks** and use the frame's width.
- The Wake still completes in five minutes, and every lesson can still
  be skipped (§4).

The creative lead owns the lines and the staging. The presentation lead
owns the layout and accepts it from captures. Their voice pass also
removes rulings from the briefing and login lines. "Grade five can clear
the lease early" no longer holds under the calendar-only lease.

### 3. The new presentation by default (step one of two)

- The door client starts in the new presentation (`door/present/`) for
  every caller. Today it starts there only when
  `DOOR_KARST41_PRESENTATION=1` (`door/client.py:48`).
- The old renderer stays available as a fallback for this slice only,
  through the existing per-launch environment variable:
  `DOOR_KARST41_PRESENTATION=0` in the door's launch configuration
  turns the new presentation off. The values `0`, `false`, `off` and
  `no` (any case) select the old renderer, so an operator who used a
  falsy value to keep the old screens keeps them. Any other value, or
  none, gives the new one. Nothing is written to the caller's terminal
  about it (AGENTS §4). No input key and no protocol field.
  The setting goes in the operator docs, along with a release note for
  SysOps that the default changed, so the owner, the novice or an
  operator can switch back if they hit a screen the coverage list
  missed. The release note says plainly that an unset or `1` value now
  means the new presentation. The operator-docs edit also fixes
  `docs/ops/p5-client-foundations.md`, which still names the old
  `DOOR_BLACKSITE_PRESENTATION`.
- **List every screen the new presentation doesn't cover**, such as
  menus, the market, apartments or the Lattice view. Fix the ones on the
  evening path. List the rest in the PR for step two.
- Step two is a separate cleanup PR after the owner has played: delete
  the old renderer and its captures. It is not part of this slice. When
  it deletes the old renderer, each NetBBS acceptance script that S48a
  pinned to the old renderer (every script that names none) is either
  moved to the new renderer or retired under #229, decided script by
  script (technical lead, S48a).

### 4. The hub cast is switched on

- **Owner decision:** merging this filing approves switching the hub
  cast on in this slice, ahead of plan 03's P4/P8/S25c sequence for
  speaker placement (the Row proposal's Q6). Talkers go only on existing
  walkable tiles. A talker whose spot S25c later moves is re-placed in
  S25c, and that's accepted. (Should the owner want the cast kept
  dormant, they say so before merging and this part is removed first.)
- Switch on the named talkers in `s27-cast.json` who stand in the ten
  built areas: place them and switch them to active, so the Wake Hall
  orderlies and the hub people speak.
- Content only. Each one passes the S42 reach rules and the P12 fit
  checks. A talker who would need new geometry or a new system stays
  dormant and is listed.

### 5. A voice in the walls (optional layer)

- About 30 trigger-and-line pairs in the Wake Hall and on the Row,
  through P8's emitter. Examples: walking into a wall three times,
  standing idle, the first death, the first jack-in.
- The creative lead writes the lines.
- **Unattributed:** no speaker name. The Custodian may answer now and
  then. The mystery stays unresolved, as the bible requires.
- **Rare by design:**
  - each line fires at most once per character;
  - a caller gets at most a few lines per evening, using P8's budget;
  - the layer is never suppressed in a way that hides danger.
- One content switch turns the whole layer off, so it can be removed
  after the playtest with no code change.

### Open items this slice must settle

The slice proposes each of these in its PR, and the technical lead rules
on it:
- **Skipping the terminal (from #219's review).** The decant record is
  the one required step before the street, but the terminal lesson that
  lifts it can be skipped. Say where a caller who skips reaches the
  record. It still opens only on a key the caller presses.
- **Reserved names (from #219's review).** Existing characters whose
  normalised name matches `No.` followed by digits: either they keep it,
  or they're asked to rename at next login. Gurney numbers are checked
  against names already taken. This goes together with the #221
  migration.
- **A redial in the middle of the drone fight (from #220's review).**
  Say whether a half-won fight restarts the drone or counts as skipped.
  Either way, the training pistol is never left equipped with no drone.
- **The S24 empty focus and the cache beside the exit (#211).** Fix them
  if the evening path meets them.

### CI while this slice is open

S47, the fix for S11 commit-stall failures, now lands after this slice.
Until it does, the owner's S11 rule applies to this branch as to any
other: the technical lead may rule a failure that is shown to be a
commit stall non-blocking, reported in batches, and every other failure
blocks. Once the S11 20 ms/10 ms gate lands, it applies here too. The
ordering was weighed against these stalls on 2026-11-12: the owner put
the first evening first.

### Delivery: the PR split (technical lead, 2026-11-13)

The slice lands as a series of PRs, in this order. Each one stacks on
the one before it and merges main in. The H1 gate stays on the last one.

- **S48a** (#235, merged): the new presentation by default (part 3).
- **S48b** (#237, merged): the hub cast outside the Wake Hall (part 4).
- **S48c1a** (#241): the body before the record. This covers the unread
  body, the card table and the record at the street door.
- **S48c1b**: the lessons. This covers the training terminal and the
  drone and pistol beat. Once a character has a template, the drone is
  inert (creative lead's beat, technical lead's mechanics).
- **S48c2**: the opening's script. This covers the runner, the hint row,
  staging and the #220 §4.12 text.
- **S48c3**, panel and paint, in three PRs (technical lead, 2026-11-15):
  - **S48c3a** (#259, merged): #249 and the beat-6 drone B (movement
    wins; literal B skips), the opening runner's per-connection cleanup,
    and the crew notice held until the first non-pocket zone (#254).
  - **S48c3b**, fit and log rules: the log fill stops at the first
    misfit (#256); names never cut inside a word in the header, HERE,
    NEARBY and TARGET, the header stutter, and the name row's handle
    shown whole or not at all (#261); the short recruiter pitches
    (#242); the lease row and no Signatory XP row (#236); the door-side
    signal for the in-hall Ctrl-P hint. Canon: terminal UI 2, 2.5 and 6.
  - **S48c3c**, hall paint and focus: the `»` door glyph, the §2.4 panel
    rows, help page 1, the painted floor line and marks; the orderlies;
    focus_hint on section 11's short form. This is the one P3 digest
    change, which needs the owner's approval.
- **S48d**: a voice in the walls (part 5).
- **S48e**: the walk and the native evidence. This build is the H1
  session.

## Out of scope

- Season 0's maps (Contractor Street, The Drop) and the Ninety-Nine
  chain: a later slice.
- The population switches, the calendar lease and the Signatory grant:
  the canon PR and their own slices.
- S45 and S46 (the Row's drawn weapon, posts and crowds).
- New systems of any kind.

## Tests

- **A headless walk** of the whole evening path through the production
  Core. It fails if any step dead-ends.
- **Every briefing page shows text,** at both sizes (#216).
- **Opening:**
  - movement works on the first screen;
  - the archetype is chosen after the drone and terminal lessons;
  - every lesson can be skipped;
  - the Wake completes in five minutes on the walk.
- **The new presentation is the default,** and
  `0`/`false`/`off`/`no` restore the old one, any other value or none
  keeps the new one, and nothing reaches the caller's terminal.
- **Voice:**
  - each trigger fires once per character;
  - the per-evening cap holds;
  - the off switch silences the layer;
  - it never pushes a danger line out of view (P8 and P12 rules).
- Hint-line fit and symbol labels along the path.

## Definition of done

Roadmap §7, plus native evidence through NetBBS at 80x24 and 132x50, in
all three tiers, of the whole evening. The presentation lead accepts it
from the captures, against plan 03 §10.3.

Then the owner plays it alone. **This is the H1 session.** H1 is granted
or withheld by the owner alone, after playing. It isn't granted by this
slice, its tests, its captures or any review. The S25 layout approval is
not part of this slice and isn't granted by it.

After the owner, the novice plays it alone, and the technical lead
re-ranks the plan from both sessions' findings.

## Implementation notes (PR #235, S48a)

- **The new presentation is the default.**
  - `door/client.py` `presentation_on()`: `DOOR_KARST41_PRESENTATION` set
    to `0`, `false`, `off` or `no` (any case) keeps the old renderer. Any
    other value, or none, gives the new presentation.
  - It reads the operator environment once per launch. It writes nothing
    to the caller's terminal, with no input key and no protocol field.
  - The setting and a SysOp release note are in `docs/ops/door-client.md`
    and `docs/ops/release-notes.md`. `docs/ops/p5-client-foundations.md`
    no longer names the old `DOOR_BLACKSITE_PRESENTATION` as the switch.
- **Acceptance scripts keep their renderer.** NativeProbe passes
  `DOOR_KARST41_PRESENTATION=0` when a script names no renderer. It
  records the renderer that ran in `native-client.json`, and as
  `renderer_ran` in each `result.json` or `*-results.json` (stamped after
  the probe's cleanup; a half-written file is skipped). The six scripts that launch the
  door themselves (S04, S06, S07, S08, S09, S12) set `0` explicitly.
  S48e's evidence runs on the default.
- **#216.** A briefing page could hold only the blank line after the last
  paragraph. Briefing pages are now filled by whole paragraphs, measured
  at the old renderer's narrower width so both renderers fit. A paragraph
  moves to the next page rather than break mid-sentence, and no page
  starts with, ends with or is only blank lines. Briefing bodies carry
  `flow: true`, and the presentation re-wraps each paragraph to the
  frame's width. The old renderer draws the lines as sent.
- **Hint fit and symbol labels** along the path move to S48e, where the
  headless walk of the evening finds them.

## Implementation notes (PR #237, S48b)

- **Switched on:** 12 talkers outside the Wake Hall, moved from `s27-cast`
  into the new active bundle `s48-hub-cast`. The rest of `s27-cast` stays
  authoring and unchanged:
  - Core Precinct: Amsel, Brann (beside her `marshal-office` door marker;
    the office isn't built) and Lindgren;
  - Meridian Plaza: Quaye and Ranke;
  - Central Tram Hub: Achterberg;
  - Block Street: Ivey and Marsh;
  - Clinic Row: Vane;
  - Sodium Row: Solenne;
  - The Tin Halo: Dolf and Vesper.
- **Placement.** Each stands on an existing walkable tile beside their
  counter or desk, on a one-tile `talker` spawner, and answers E from one
  step away (S42 reach). Lindgren and Vesper are their counters' existing
  NPCs, now named for them.
- **Vesper.** Vesper's talk page wins E over her vendor counter. A Marked
  caller gets the counter's refusal; a hunted caller in the Halo gets the
  bouncer's line, with no page and no meeting recorded. Each offer
  re-checks at dispatch.
- **Dormant until S48c:** the Wake Hall talkers (Okafor, Vantongeren) and
  the orderlies, because S48c restages the hall and its P3 changes land
  there once. The four Wake Hall door recruiters (Achebe-Roux, Kettle,
  Vance, Vael) stay dormant, per the creative lead.
- **Held back:** Season 1 lines and offers that reference authoring
  content, and Brann's finale and Curfew bark. The validator rejects active
  content that references authoring content, and a test pins that. S26
  restores them when Season 1 content goes active. The source is
  `src/karst41/content/dialogue/<talker>.json` as of `b96051c`:
  - Amsel: lines `record-war-s1-4-line`, `record-war-s1-3-book`,
    `record-war-s1-2-curfew`, `record-war-s1-1-stairwell` and `work`, plus
    the Work board offer (`war-s1-1-stairwell`).
  - Brann: lines `record-war-s1-4-line`, `record-war-s1-3-book`,
    `record-war-s1-2-curfew`, `record-war-s1-1-stairwell` and `finale`, the
    Work board offer (`war-s1-1-stairwell`), and her bark ("Curfew drills
    at oh-four-hundred…").
  - Marsh: line `work` and the Work board offer (`war-s1-1-stairwell`).
  - Vane: lines `record-sab-s1-4-batch`, `record-sab-s1-3-dreaming`,
    `record-sab-s1-2-provenance`, `record-sab-s1-1-retrieval` and `work`,
    plus the Work board offer (`sab-s1-1-retrieval`).
- **New lines:** the creative lead's fillers for Vane, Ranke and Solenne,
  and three fixes to Vesper's record.
- **P3:** the interaction digest is unchanged from main (10,704 cases,
  same sha256).
- **S43 output pin:** six scenes (precinct, blocks and clinics, idle and
  walk) now have the new talker posts in view, so their frame and body
  hashes are re-pinned in `docs/ops/captures/s43/content-repins.json`. The
  actor traces, inputs and moves are unchanged. By the technical lead's
  ruling, content may re-pin frame and body only; the test rejects a
  re-pin of anything else.
- **Acceptance:** Ranke stands at (34,7), off the S09 walk row. S19 opens
  Vesper's board from her talk page's "Work board" offer, the S42 order.

## Implementation notes (PR #241, S48c1a)

The body before the record (#220; game design 4 and 17, canon #238). No
lessons yet (c1b) and no new lines (c2).

- **You wake in the hall.** A caller with no character gets an unread
  body at once: gurney name `No. nnnn`, no template, 4 in every attribute
  (HP and STA follow from `rules.character`), no chits. The gurney serial
  is taken on waking and kept in the identity's wake record, so a redial
  is the same number and the same player id.
- **Nothing about an unread body is stored.** It lives in `players` so
  every engine finds it, but `Characters.queue` never saves or deletes it
  (write guard 1), and Commerce refuses it in `ready`, `propose`,
  `settle` and `can_commit` (write guard 2). Disconnecting drops the body;
  only the wake record (serial, tile, card, lessons, meetings) is kept.
- **The record opens on a key the caller presses** (beat 7): E at the
  street door or at the outfitter. The training terminal stays J-only.
  Any route to the street refuses an unread body and opens the record.
  Esc closes the record and the hall goes on.
- **Reading the record promotes the body in place:** same player id,
  actor and tile; HP and STA set to the template's maximums (canon #238).
  The creation commit runs first, as before; until it lands the caller
  sees "saving".
- **Rulings applied:** a redial while saving waits for that commit; a
  failed commit returns to the name with the reason, keeping one body;
  a Wake saved in a menu resumes in the hall.
- **Recruiter cards are taken at the table** (E at the cards), once per
  identity and only in the Wake Hall (technical lead). Before the record
  the card is held in the wake record and applied at creation; afterwards
  it settles with the same standing by an ordinary save. An identity that
  has taken one gets the table's ordinary recruiter menu, and keeps that
  state after deletion. `identity["wake_card"]` holds it; `""` is "none
  yet". **Ruling (technical lead):** a pre-S48 identity with a stored
  character counts as having taken its card, because its Wake had the
  card menu. There is no "already taken" line; the recruiter menu is the
  table's ordinary answer. The late taker's narration is c2's.
- **Interim, until c2:** the briefing pages are no longer shown as
  screens. Slice §2 moves Vantongeren's lines into the log while you move,
  which is c2's staging; `wake.briefing` and #216's paging stay for it.
- **Writer table.** The PR body maps the 38 writers reachable from the hall,
  checked against this code. Several of the planning table's holds (drone
  outcome, lift, hit, jacked and jacked out, meetings) are c1b's or not yet
  built; in c1a those writers are suppressed by the write guards or
  unreachable. The check found and fixed two leaks: an unread body could
  start a delete, and a refused death patched another effect. The second fix
  is interim, because c1b's direct core entry closes that route. A chat
  report may name an unread body (technical lead): it is moderation, and the
  report row needs no character row.
- **Panel:** an unread body sends no grade, so the panel shows name and
  bars only. The terminal UI §2.4 panel (gurney number, empty grade slot,
  lease row) is presentation work for the S48 panel pass.

## Implementation notes (PR #TBD, S48c1b)

The lessons on the provisional body (#220 beats 6-9; game design 17).
Lines and hints stay c2.

- **The hall training pistol** (`wpn_hall_training_pistol`, Kestrel
  sidearm numbers, no ammo, no price) is held in `Combat.training_arms`,
  never in inventory or equipment. It is in hand while the training
  drone is up and goes when the drone is down or skipped, out of range,
  out of the hall, or on disconnect. Firing it consumes and settles
  nothing. Equipment is never touched, so a character's own weapon comes
  back the moment it goes and no save can hold it (canon #238, clause 2).
- **Lesson facts** go through `Characters.lesson`: an unread body's into
  the wake record, applied at creation; a character's into the existing
  `progress` keys. `lesson_hook` is for c2.
- **The training terminal enters its own core directly** (#220 item 6);
  B in that core leaves the Lattice. An unread body that disconnects in
  the core leaves at once (there is no body to orphan).
- **Lift for an unread body (technical lead, Q1):** settles nothing when
  it happens; records `lessons.lifted` and logs 8.6; idempotent (a second
  lift writes and logs nothing); applied at creation as the identity
  receipt and `lattice_records`, with no run grant. Coming back after the
  lift opens the record (beat 9).
- **Disconnect mid-drone (technical lead, Q3): the lesson stays open.**
  This replaces the earlier ruling that it counts as skipped. The drone
  and pistol go before anything is saved; a redial starts the lesson
  fresh, and the fact written is the win, not a skip.
- **The drone wakes only for an unread body** (creative lead, beat (a);
  technical lead, mechanics). For any character with a template, by any
  route, it never wakes: no ring trigger, no line (6.7 is only for the
  opening's skip) and no `wake_combat` write. A skipper who read the
  record at the door and a winner who comes back both cross the ring and
  nothing happens. A drone that is already up when its owner becomes a
  character stays drawn as `τ` but inert: no Tab target, no hit either
  way, no B skip, and `~` in NEARBY rather than `!`, under its own name
  (presentation lead); if it was the target, TARGET clears to
  `none   Tab picks` on that frame. It goes when its
  owner moves out of range or leaves the hall, and does not come back.
  The redial ruling stands for unread bodies.
- **The drone holds fire while its target's record or name prompt is
  open** (technical lead), and resumes when it closes.
- **Record read mid-fight** (technical lead): the drone goes inert, the
  pistol is reeled back, and `wake_combat = "skipped"` is held in the wake
  record and applied at creation. Esc instead closes the record and the
  fight resumes unchanged. c2 carries the line: only 6.8 plays in that
  case (creative lead). Every key that opens the record (street door,
  outfitter, training terminal) is outside the drone's range in today's
  hall, so this guards later layouts; the tests open the record directly.
- **Replay trigger:** deferred to #239 (technical lead, Q2). With the
  ruling above the drone never wakes for a finished character, so #239
  decides whether any replay exists and how.
- **Lift for a character (Q4):** unchanged, identity-scoped.
- **Write guards, call-site test** (technical lead, review 6873460059 on
  #241): `tests/characters/test_s48c1b_write_guards.py` walks the server
  source for every `queue(...)` and `commerce.settle(...)` call, every
  direct outbox write, every write into the live identity store, every
  live identity accessor that is not only read or copied, and every
  clone-debt write. It fails when a site appears or disappears without
  its table changing, and each entry says why it is safe for an unread
  body. `Characters.recover` now returns at once for an unread body.
- **Acceptance `return_to`** may stay for stable starts. It is no longer
  needed for safety: a created character no longer wakes the drone.
- **Known gaps, filled in c2:** the core entry line that says B leaves,
  and the pistol's item description (the creative lead's wording).

## Implementation notes (PR #TBD, S48c2)

The opening's script and lines (#220 section 4), on the technical lead's
runner contract with the creative lead's fixes.

- **Runner** (`server/script.Opening`, content `scripts/wake-opening.json`):
  one per caller, for the opening only. Speech is paced: after one of the
  script's own lines, the next waits max(4 s, characters/15 + 1 s) of that
  line's spoken text, with no advance key; a line chained to it keeps its
  authored delay when the two fit the 80x24 log together in both renderers
  (#321 ruling); after any other source's line, 4 s (#317, owner's finding
  of 2026-11-28 in #316, replacing the flat 4 s). The validator holds every
  scripted line to two log rows at 80x24 in both renderers, and a beat's
  `seconds` timer to at least its lines' paces (#321; beat 1 is now 20 s).
- **Owed anchors** (amendment 4, extended by the owner 2026-11-29, #321):
  once the record opens, every anchor from a beat before it that is still
  owed (6.2, 3.1, 3.3) speaks first, under the record, so it is heard
  before the hall door opens. This replaces the fifth amendment's "other
  owed anchors follow 9.9", under which a newcomer who walked out as the
  door opened lost 3.3. The kit still waits for any owed anchor (fifth
  amendment); none is left by then, so 9.10 keeps its 2.5 s after 9.9.
- **Opening follow-up** (#316; creative lead's pick (a), technical lead
  2026-11-29):
  - the record beat's lines already queued or chained survive begin()'s
    drop when the-door begins and the hall drop, and finish in order
    and pace, outside the hall if need be; nothing new triggers outside;
  - outside the hall, `holds_speech` holds P8 barks until the last
    survivor has spoken (walls are already silent while the runner is
    live);
  - a prompt whose action is done is skipped: 9.1/9.2 after
    `template_read`, 9.7 after `name_entered` (`DONE_AFTER`), and any
    line whose `unless` fact has become known (7.2, `jacked_in`);
  - 6.2 waits for `drone_down`, `drone_skipped` or `disarmed`; 6.5 is an
    anchor; a chain in progress finishes before a later beat's lines,
    and a line of the ending beat waiting behind it is kept (`kept`);
  - a `fight` line counts as one only while
    `training_drone_can_act`;
  - arriving in a new zone with survivors waiting, they move back
    together so the first is due the arrival paragraph's pace after the
    arrival (`Opening.arrived`; S25b's whole-paragraph check);
  - **#322 option (b)** (technical lead and creative lead, 2026-11-29):
    owed anchors (2.1, 3.1, 3.3, 6.2, 6.5) and 10.1, the record's tail,
    survive the hall exit too (`survives`), labelled "<display name>
    (hall)" outside (`say`); the validator holds that form to two rows
    at 80x24 (3.3 trimmed by the creative lead). 7.1 gains `unless:
    jacked_in`, is stale once the record is open (`stale`), and is
    dropped at the exit; 10.2 is stale outside; 6.5 is `adjacent`, said
    only straight after 6.2 (`apart`);
  - **the bound** (technical lead, 2026-11-29, on the #322 head reviews):
    outside the hall `holds_speech` holds only while the head survivor
    is not gated (`quiet(pace=False)`); survivors are dropped
    `SURVIVOR_SECONDS` (120) after the exit and on a resume outside the
    hall; such losses are player-gated;
  - **owner decision, 2026-11-29:** under the record the template answer
    (9.3-9.6) and then 9.7 go ahead of owed anchors, which follow in
    beat order (`Opening.order`), then 9.8.
  It is quiet while a target is set, an ICE is warned, a menu is
  open, jacked in, or in P8's 10 s danger hold. `fight` lines (6.2, 6.5)
  and `record` lines (9.1-9.7, the outfitter) are the two exceptions.
  System, danger, combat and reward lines come at once. Anchors (1.1, 2.1,
  3.1, 3.3, 6.2, 6.5, 10.1) are never dropped in the hall; leaving the
  hall drops every waiting line except the survivors above (#322). Everything is caller-only and replays like
  any log line. On resume, waiting non-anchors are dropped.
- **P8:** the runner bypasses `admit()`; each script line sets
  `session.voice_tick`, so barks and ambience stay quiet behind it and a
  P8 line counts toward the 4 s gap. S48d's wall lines go through
  `admit()`. Corrected in S48d: they are not quiet during the opening by
  construction, because the opening has gaps longer than P8's 20 s. S48d
  adds an explicit rule instead (no wall line while the caller's runner is
  live), and #258 makes `admit()` refuse barks while a script speech line
  is due.
- **Cost:** polling (position, steps, seconds, target) runs only while the
  current beat waits on a polled trigger; otherwise the runner is purely
  pushed. Figures for 1 and 3 callers are in the PR
  (`scripts/measure_s48c2_cost.py`).
- **Lifetime:** ends when Vesper's talk page first opens, or on a detach
  after the record once the hall is left. The errand and the one-time
  rows (the Clinic Row shift hint, the Ctrl-P read-back) are per-character
  flags, not runner state. A veteran decanting after a death never starts
  one.
- **Engine drone strings** stay for a drone with no live script (#239, or
  a direct spawn) and are silent when the script owns the drone.
- **Hint row** (terminal UI 11, presentation lead): the lesson hint, then
  the E/J context, then `? help`. Too wide: the errand's short form, then
  the context's short form, then no context, then no `? help`; the hint
  itself is never cut. The validator holds every lesson hint to 70 cells
  in every keymap.
- **Staging:** Okafor at (35,18), two tiles off every door-adjacent tile;
  Vantongeren behind her desk at (13,6). E on Okafor opens the record for
  an unread body. Vantongeren's Season 1 lines and Work board are held
  (`dialogue/vantongeren.json` at 81d754f: `record-sab-s1-1..4`, the
  `sab-s1-1-retrieval` offer) for S26 to restore, like S48b's.
- **Text (#220 4.12):** briefing screens 2 and 3 as canon #240 moves them;
  the Hardline sentence; the hall's arrival line cut to its first
  sentence (the rest stays as lore); "Hall terminal", "Wake Outfitter";
  the training core enters with 8.1, 8.2 and "B takes you back up to it." (creative lead); the characters.py toast
  stays removed. The equality test with 05-story-arcs passes once #240 is
  on main.
- **Speaker names** in the log are the speaking NPC's display name
  ("Dr. Ilse Vantongeren", "Nurse Bea Okafor"): a speaker resolves to the
  NPC templates whose `dialogue` it is, and the validator rejects a speaker
  with no single display name. The script's own `speakers` map is gone
  (#317, #316 item 7, replacing the mocks' short forms).
- **Ctrl-P read-back:** c2 ships the stated fallback (once on Clinic Row
  after the shift hint). The in-hall trigger ("the first time a spoken
  line is cut or pushed out of view") is a door-side signal; the
  technical lead deferred it to S48c3b (fit and log rules, already door-side
  work). A deferral, not a dropped beat.
- **Template reward lines** (creative lead): after 9.10, Hardline's vest,
  Cantor's First Ear (with Steady) and Operator's Mule, named from the
  item; Ghost's rig is in the body and gets none.
- **Dialogue before the record:** talking needs `Commerce.present` (in
  the body, free to act); everything that writes still needs `ready`.

## Implementation notes (PR #271, S48e)

### Edge cases (technical lead's rulings on the S48e walk)

- **Talk-page actions reach through the talker** (finding 1, technical
  lead, 2026-11-19, option B; game design 3.x lets a caller talk from one
  tile away and never asks for the counter as well). A Work board, Trade or
  service chosen on a talk page opened in person passes reach when the
  caller is within one tile of the talker or of the counter. It resolves to
  the counter bound to that talker in the same zone (the offer's vendor
  object, or the giver's `contract_handler`; one beside the caller first,
  else the one nearest the talker). Through the talker it reaches only
  their own counter: a bound counter more than two tiles from where the
  talker stands is refused with the usual copy, so the Halo contract board
  at (38,3), which also names Vesper as handler, is never opened from her
  talk page (technical lead, 2026-11-20). The validator holds every
  talker spawned beside a bound counter within two tiles of it on each
  tile of its spawn, so the dormant talkers cannot ship out of reach.
  The menu it opens stays in reach while
  the caller stays on the tile they chose it from, so a talker wandering
  off mid-trade cuts nobody off. Only the distance check changed: Marked,
  resident-only access, the unread body, lattice contacts and commerce
  contention refuse as before, and using a counter directly is unchanged.
  The reach lives in `Commerce.reach`, beside the menus, not on them, so
  no menu record and no P3 digest moved. It ends when its menu closes, on
  disconnect, and on the first tick the caller is off that tile, even if
  they come back to it. Talkers bound to a counter today: Vesper (Tin
  Halo) and Lindgren (Precinct quartermaster).
- **A stage at the talker's counter is done from their board** (finding
  2, technical lead, 2026-11-19, option A). On a board opened through a
  talk page's reach, a job whose current stage the caller holds at that
  talker's own counter gets a board action (E), and the board opens with
  the cursor on that job. It is the same contract action on the same code
  path, with its reach taken from the grant while the caller stays on its
  tile; Marked, the roster, residents-only access and the stage order are
  unchanged, and a board used at the counter itself shows no such action.
  The word is the presentation lead's, by stage and the same at 80x24 and
  132x50: a delivery "hand over", a pickup "take", a survey "inspect", a
  plant "plant"; other stages get no board action. So a caller who talks
  to Vesper from (8,13) hands the parcel over and turns the job in without
  moving.
