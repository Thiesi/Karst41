# Karst 41 — Terminal UI

How the game looks and how it is driven, on every terminal NetBBS can
present: Telnet, SSH, and the web (xterm.js) transport, from 80×24 up.
The client (`karst41.door`) implements this document; the server sends
view models (`02-architecture.md` §5.4) and never escape sequences.

**Local experiment only, pending adoption.** In this worktree the
[illustrated street](../experiment/art-direction.md), the full plan
on demand, close conversation, body record, tram, contract pages
and Lattice diagram amend the compositions and controls below.
Read the [branch rules and limits](../experiment/adoption.md) with
this document. They leave the terminal floor and reserved corner
intact.

Across the illustrated pages the right side of the header can carry
the name on your band. Use the same name or gurney number as the
last street view, never an unfinished name in a prompt. A new
connection or a Wake without a body drops the name. The BBS handle
can appear when the band has no name. Leave out this field if the
title's first word or a safety or threat word needs the space.

P (p in vi) reads your wristband before you sign. It shows
the gurney number, a blank name, what you picked up or tried
and what would follow you into your record. You can read it
without choosing a template. Once you sign, P shows your papers.

On either page K offers the two maps from §5.1 and the three
palettes from §8. Actions select a setting directly. Show the
chosen options in words and preview the relation marks in their
actual colours. Menus keep their own controls. Esc or B goes back
one page. The server applies each choice. Before signing the
settings live on this temporary body. Signing copies them to your
record. A signed character keeps them on the next visit.

Print vi movement as `hjkl`, in keyboard order, on the ward
sign, the bottom line, Help and the wire. Keep the arrow group
in §5.1 order. Use the reader's actual keys for both routes through
Stairwell C, even before signing a job or when someone else
proposed it. The Unmoored runner gives directions in the city.
The terminal supplies the keys. Before naming, offer the band
and the map on a quiet floor. Leave work and kit until they open.

At Central Tram Hub or on Clinic Row, M then R opens the public
staff rounds. R also works from the local directory and the Hub
ticket office. Up/Down or a number selects a post. Enter starts an
ordinary walk to the address. The plan holds two headings and up
to eight stops. DUE is the current assignment. Someone may be late.
On arrival the eye line can point out a worker in sight. Comma
looks their way first. It offers the usual actions only. Take a
step away to let go of that stop.

At a signed-in caller's ticket counter, L opens the bottom
drawer from the departure board. A sole and the number under a
tongue lead to Lost property. These are private observations and
ordinary calls. The keys, the shoe and the timetable stay where
they are.

In this experiment a booth gives a closer view above the same
walking plan. An available E appears on the key line. Keep it
out of the side list while the illustration is up. Comma by a
name offers the usual look. The full plan still names the action.
At two columns per tile, whole inlays replace their compact marks.
Hanging lights use only blank margins beyond every disclosed tile,
including remembered and charted ground. Names and arrows take
precedence. Omit the lights in a tactical view.

---

## 1. Capability tiers

Determined at start from `door_info.json` (`color_depth`) and from the
caller's answer to a one-time on-screen check the first time they play
(stored in player settings; changeable in the settings menu).

| Tier | Colour | Glyphs | Notes |
|---|---|---|---|
| truecolor | 24-bit | Unicode box, block, shade, a small set of symbols | default when `color_depth` is `truecolor` |
| 256 | xterm-256 | same | default otherwise |
| 16 | basic ANSI, bold as bright | same | selectable; used by the colour-blind variants too |

There is no ASCII-glyph tier. UTF-8 is a platform guarantee. The set of
Unicode glyphs used is fixed (`content/glyphs.json`), and its CP437
column is restricted to characters that also exist in CP437, so a caller on a SyncTERM-class
Telnet client in CP437 mode, or any transcoding path, still sees the
intended shapes: box-drawing (`─│┌┐└┘├┤┬┴┼` and the double-line set),
blocks and shades (`█▓▒░▀▄`), arrows (`←↑→↓`), bullets (`•·`), card
suits (`♦♣♥♠`), and a few symbols (`§°±≡`). No emoji, no combining marks,
and a test asserts every glyph in the CP437 column round-trips through
CP437. The modern column follows the glyph tier rules below.

**Glyph tiers.** The game is built for a modern terminal and never
requires one. Glyphs come in two tiers, chosen independently of colour:

- **CP437 tier** (the set above): every caller can use it, and it is
  complete. Nothing needed to play exists only in the modern tier.
- **Modern tier**: a substitution, not a second renderer. Each
  `glyphs.json` entry may carry a modern glyph beside its CP437 glyph,
  which stays as the fallback. Layout, widths and the meaning of every
  cell are the same in both tiers; only the character drawn changes. In
  chrome that means, for example, eighth-block bars, diagonal arrows and
  rounded corners. Eye-level pictures use sextants in the modern tier
  and half-blocks in the CP437 tier.

Map rules hold in both tiers: one glyph per tile, no sub-tile detail,
and a map glyph means the same in both. A modern glyph may be a better
drawing of the same symbol, never a symbol only modern callers see, so
help, legends and advice between players work across tiers.

Detection: NetBBS cannot report which glyphs a font draws, so support is
not fully detectable. It does report the character set it converts
output to (`charset`, architecture §8.4). The first-play check shows a
test row for each glyph family the modern tier uses. The modern tier is
on by default when `color_depth` is truecolor and the caller confirms
the rows look right; everyone else gets the CP437 tier. Either can be
changed in settings.

The choice is stored per player but applies per connection, the way
colour is capped by `color_depth`. The modern tier is drawn only while
the connection is truecolor, `unicode_style` is true and `charset` is
`utf-8`; an absent `unicode_style` counts as false here. When a later
connection's transport or `color_depth` differs from the one the tier
was confirmed on, the check runs again before the modern tier is used. A
key drawn in CP437 glyphs always switches back to the CP437 tier, so a
caller who sees broken cells, settings menu included, can recover.

Every modern glyph is single width, has a CP437 fallback and appears in
the check; replay tests run in both tiers.

**Registry rules** (decision D6, 2026-10-28). A new glyph comes from
CP437's 0x80-0xFE range or from printable ASCII, so it never collides
with a control byte. The
map vocabulary (section 2.2) adds `τ` (drone), `≡` (closed or locked
door), `°` (a published patrol waypoint; `+` stays the door), the
Lattice shapes `∩ ∞ ╪` and the box joins `╤ ╧ ╟ ╢`, `▌` for half bars,
and the ground grain `∙ , ' \``. Letters on the map belong to signage
and paint only: no tile, thing or person is drawn as a letter. A
jacked-in body keeps its own shape, drawn dim, never a cover shade. Glyphs whose CP437 code is a control byte are kept, and S31 verifies
them on every transport that may send raw CP437. Each has a named
fallback from the safe range, used in the CP437 tier wherever S31 finds
the original unsafe:

| Glyph | Use | Fallback |
|---|---|---|
| `☺` | other callers | `ö` |
| `☻` | NPCs | `Ö` |
| `‼` | danger | `!` |
| `§` | Lattice terminal, descent console | `Σ` |
| `☼` | a rule light | `Φ` |
| `•` | bullets in text | `·` |
| `♦` | crew beacon, other runners | `σ` |

**Colour roles may set backgrounds** (decision D4). A theme gives the
ground and wall faces their background, and a few roles (hazard, the
current Lattice cell) use one. In 16 colours a background is one of
colours 0-7; bright colours are foreground only.

S30/S31 platform admission follows architecture 8.4: respect NetBBS's
boolean `unicode_style`, returning a clear graphic-terminal requirement
when false instead of silently overriding an ASCII preference. CP437
callers keep the same glyphs through NetBBS's UTF-8-to-CP437 transcoding;
the subprocess still emits UTF-8. This adds no plain-text display tier.

Commerce objects use the registered `$` for counters/banks and `*` for
dropped-item caches. These are object overlays, so an anchor remains
visible even when its underlying terrain is ordinary floor.

Apartment storage uses `*`, the protected safe uses `$`, and the bed
uses `b`. Interact on the bed to inspect rent, locks and core status,
read the intrusion log, surrender, leave or log out. Visitor views never
include the resident's body or drone in the private room. An apartment
key's inventory detail shows its lock tier and labels expired keys.

Every colour in the game is a **role** (`palette.json`): `wall`, `floor`,
`cover`, `water`, `hazard`, `player_self`, `player_crew`, `player_neutral`,
`player_hostile`, `player_marked`, `npc_*`, per-faction, `ice_*`, per
channel, `hp_ok/low/critical`, and so on. Each role has a value per tier
and per palette variant (default, deutan, protan). Content never names a
colour directly.

## 2. Layout

Computed from the terminal size at start; never hard-coded. At 80×24:

```
┌ Karst · Core Plaza · safe ─────────────────────── 21:14 · Curfew in 12m ┐  1 header
│                                                        │ TARGET          │
│                                                        │ (none)          │
│                                                        │─────────────────│
│                                                        │ NEARBY          │
│               map viewport 55 × 17                     │ Vesper    fixer │
│                                                        │ Kale_9   Sable  │
│                                                        │ Mara     crew   │
│                                                        │─────────────────│
│                                                        │ CREW            │
│                                                        │ Mara  ████░ Core│
│                                                        │ Dex   ██░░░ jack│
│                                                        │─────────────────│
│                                                        │ HP  ████████░░  │
│                                                        │ STA ██████░░░░  │
│                                                        │ SHK ██░░░░░░░░  │
│                                                        │ 1,240 ch        │
│                                                        │ Halvard +12     │
├────────────────────────────────────────────────────────┴─────────────────┤
│ [zone] Vesper: You look like you need work.                              │  3 log lines
│ [sys] Ring-fall over the second ring. Ferrymen are moving.               │
│ [crew] Mara: on my way                                                   │
│ ↑↓←→ move  Tab target  F fire  E use  J jack  I inv  C chat  ? help     │  1 hint/input
└──────────────────────────────────────────────────────────────────────────┘
```

Rules:

- **Header** (1 row): district (dim), zone (bright), the safety word, then
  live facts (heat, Marked, `HUNTED`, `PvP G5+` on
  contested ground, event summary); the clock at the right.
  Lower-priority segments drop first. When the district's name equals
  the zone's, ignoring case, the district segment is left out. The zone
  name shows whole, or cut as a whole-word prefix ending in `...` that
  keeps at least its first whole word. A cut name leaves out a leading
  `The`, `A` or `An` (`The Tin Halo` cut becomes `Tin...`). That minimum
  is reserved before a notice in the header gets its share. A notice in
  the header takes the clock's place and may run along the header's
  frame line to one cell before the corner. If the notice then doesn't
  fit whole, the gap before it shrinks to one cell of the header's frame
  line, and then the notice is cut at a whole word
  with `...`; the full notice stays on the toast. The safety and threat
  words (the safety word such as `CONTESTED` or `TRUCE`, then `PvP G5+`,
  `HEAT`, `MARKED` and `HUNTED`) are never dropped; the event summary
  drops before the zone's minimum (owner, #384). The threat words come
  before the zone's minimum: if
  both can't fit, the zone's first word is cut inside itself, as
  section 6 allows for a single word too long for its field (S48c3b).
  The frame around it shows safety by line style (2.1); the sketch draws
  single lines throughout.
- **Viewport**: width = columns - 2 outer borders - 1 divider - 22
  side-panel columns. Height = rows - 2 outer border/header rows - 1
  separator - log rows - 1 hint row. Thus 55x17 at 80x24 and 107x38 at
  132x50. The sketch above is schematic; geometry follows this formula.
- **Side panel** (22 columns): the sections of 2.4, in that order.
  Sections shrink from the bottom up if the height is short; vitals
  always show.
  With a live crew, the small layout keeps one other member's health and
  location visible: the beaconed member when a beacon is set on someone
  else, otherwise the first other member. While the beaconed member is in another zone,
  the crew rows grow by one for the route row (item 6 of 2.4), taken from
  NEARBY. The route row is an optional crew row, so it drops first when
  NEARBY has no row to give; `G` opens the full leader-first roster. Hazard,
  objective and service warnings take priority over optional crew rows.
  Jacked members show integrity against their actual maximum. Private
  interiors and remote Silt rooms are redacted. A crew beacon is drawn
  above the marked member's body glyph; Marked names remain red with a
  crew plus tag.
- **Log**: 3 rows at height 24, growing to 8 at height 40 and beyond,
  in the kinds of 2.5. `Ctrl-P` opens the full scrollback as a
  `TextView`. In this experiment the illustrated door opens it on
  the newest page. Read in time order. Keep short turns together.
  Home and PgUp take you back, PgDn forward. V selects just the
  voices (entries marked as speech) or all entries again. Incoming
  lines stay in the live pane. End refreshes from the door's ring
  and opens the newest page in the current selection. The history
  has no effect on prompts, combat, delivery or replay.
- **Hint line**: contextual keys, or the active line prompt.
- Borders use box-drawing at all tiers.

The viewport is centred on the player and scrolls in whole-tile steps
when the player is within 4 tiles of an edge.

The presentation rules below are the owner's decisions D1 to D7 of
2026-10-28 (issue #68). The principle behind them: **shape is the rule,
light and colour are the place.** A tile's glyph says what it does; its
colour, its ground and the words on its walls say where you are. Nothing
decorative ever changes what a tile does, and nothing needed to play
exists only in decoration.

### 2.1 Frame and safety

Safety is shown three ways at once: the frame's line style, its colour
and a word in the header.

| Class | Frame lines | Frame colour | Header word |
|---|---|---|---|
| safe | double `═ ║` | Warden blue | SAFE |
| pocket | double | teal | POCKET |
| contested | single `─ │` | amber | CONTESTED, and `PvP G5+`; in a truce zone `CONTESTED─TRUCE─PvP G5+` |
| open | single | red | OPEN |

Truce zones. The first-arrival history adds "Nobody draws on <zone>.
<Keeper> makes sure of it." The TARGET warning reads "Firing marks you"
on a player target when firing would Mark you, and "Truce: <Keeper>
answers" on an NPC whose attack would provoke the keeper's guards.
The second drops "Truce: " when it would exceed the 21-column panel.
An NPC already hunting you, or already provoked against you, shows no
keeper warning.

An attack that Marks you logs "You break <zone>'s truce. You are Marked
for 15 min.", naming the target's zone. An attack that provokes the
keeper's guards then logs "<Keeper> is coming for you." If your body
is outside the zone it logs "<Keeper> is waiting for you on <zone>."
instead, because guards do not cross zones. These are danger lines,
and the Mark line comes first. Truce rules add no fire confirmation
and no HERE entry.

The price, the hunted state and the refusals (S44).

- **The price, as notices (2.5, experimental wording).** On a
  character's first arrival in a truce zone the discovery notice reads
  "Attacks call <Keeper>. Halo bars you. PvP marks you 15m, no work."
  It appears once. The first time in a session that TARGET shows a
  truce warning, the notice states only what applies to that target.
  Show "Marked 15m. Halo bars you. No work." beside "Firing marks you".
  Show "Attacks bring <Keeper>. Halo bars you." beside "Truce:
  <Keeper> answers". The bar turns you away. Both target lines fit the
  36-cell header at 80x24. The door reads the existing TARGET warning,
  so this needs no new field or key, and it adds no fire confirmation. A
  price notice that first lands in the header because you are threatened
  returns to the hint line when the threat ends, and its 8 seconds and
  the key press count from there, so the one-time warning is always
  seen whole.
- **`HUNTED`** shows in the header as a danger fact for as long as the
  keeper's guards are answering you, wherever you are: off the keeper's
  ground it says that going back means pursuit, and that the Halo is
  shut, as the log line "<Keeper> is waiting for you on <zone>." does.
  It sits beside `MARKED` when both apply and, like it, is never
  dropped. The view carries it as `me.hunted`, the same answer
  the Halo's refusal reads.
- **The Halo's door** refuses in the bouncer's voice and gives the
  minutes left, rounded up so it never says 0: for a Marked
  truce-breaker, 'The bouncer looks at your red name. "Not tonight. Not
  after the Row. <n> min."'; while the keeper is still answering, 'The
  bouncer doesn't move. "<Keeper>'s still asking about you. Try me in
  <n> min."' When both apply, the line belongs to whichever condition
  gives the longer time, and the Mark's line wins a tie, so after a
  death settles the answer the wording can change while the wait goes
  on.
- **Vesper** refuses a Marked player's work: 'Vesper: "Not with that
  name. Come back in <n> min."'
- **On respawn** after a death that settled the keeper's answer, a log
  line follows the vat's: "<Keeper> considers it settled.", with " The
  Mark stays." added while a Mark is still running.

Safe ground is Warden blue, not green (D4). Safe and pocket ground both
use double lines; the header word tells them apart, so colour is never
the only difference. In the Lattice the frame shows the body's safety,
never the sector's (section 3). A hit recolours
the frame for one frame; it never draws over cells.

### 2.2 Map vocabulary

Four bands of light, darkest to brightest. Each band stands out from the
one below in every theme and tier, by at least a minimum lightness step
that the first contrast test fixes (proposed: 8 per cent in 256 colours
and truecolor).

At 16 colours the bands are categorical, not numeric L* distances:
wall faces use grey 8, people use P5's bright-intensity mapping, Halvard
uses 7, and jacked bodies use 8 without reverse video. Things keep
their role colours. Sign letters sit on black; backgrounds remain 0-7.
Themes and region grounds use these same categories.

| Band | Contents | Treatment |
|---|---|---|
| Ground | floor, paving, paint, roof | the theme's background; sparse, low-contrast grain |
| Structure | wall faces, signage | the facade's background; lettering lit on it |
| Things | interactables, cover, hazards, exits | a bold fixed shape in its kind's colour on the ground |
| People | you, callers, NPCs, drones | brightest; you are reverse video |

Terrain:

| Element | Shape | 256 colours and truecolor | 16 colours |
|---|---|---|---|
| Floor | theme grain (`· ∙ , ' \``), or bare away from walls | theme background, dim grain | `·` grey on black |
| Wall face (a wall beside open ground) | blank | facade background | `█` grey |
| Roof (a wall with no open neighbour) | blank | near black | blank |
| Sign | letters on wall faces | lit lettering on the facade | letter colour on black |
| Paint | `─ │` and letters | dim paint colour on the ground | dark grey |
| Cover 1-3 | `░ ▒ ▓` | cover colour; named in HERE | same |
| Water | `≈` | water background; glints change colour, never shape | blue |
| Hazard, warned tiles | the tile's shape, `‼` in the log | amber on dark red | bright yellow, reverse |

On the experimental street, read a painted direction as a whole
while crossing it. At one tile per column, let it use the nearest
clear row of disclosed paving above or below for the crossing.
The paint can lie along a straight painted stripe. Keep a gap
between directions. Close up the space at a horizontal arrow to
fit in a pinch. Keep vertical arrows in their own column.
Keep clear of the route, objects, signs and walls. Leave the
marks in place if there is no room. An immediate threat always gets
the original field.

Sign-only `thing_sign_*` roles are checked against their wall face,
not included in the darkest-thing floor measured from theme ground.
Ordinary things keep that ground floor.
P5's generic, non-theme floor is unchanged.

Things:

| Kind | Shape | Colour family |
|---|---|---|
| Lattice terminal, descent console, relay | `§` / `Ω` | cyan |
| Vendor, bank | `$` | gold |
| Hardware | `■` | violet |
| Door inside a place / closed or locked door | `+` / `≡` | brass |
| Exit: a way out of a place, a street door included | `»` | white, with a painted or signed destination; a hidden exit is not drawn as one (below) |
| Light source (a rule light) | `☼` | warm white |
| Clone vat | `Θ` | vat green |
| Dropped cache | `*` | gold |
| Crew beacon | `♦` | crew colour |
| Published patrol waypoint | `°` | amber |

A pool of lamplight drawn by a theme is not a light source: only `☼`
objects change sight, and only they are drawn as `☼`.

**Walkable and blocked ground differ by shape.** A wall face is a blank
cell on the facade's background, so a floor tile beside a wall face
always carries grain, even in a theme whose ground is otherwise bare: a
blank cell is never walkable where a wall is near. In 16 colours wall
faces are `█`. A render test checks that no bare floor cell borders a
wall face.

**A hidden exit is always drawn as the ground around it:** no `»`, no
paint, no sign naming a destination. HERE names it only while you stand
on it (architecture 5.5.2). A later rule may show exits a caller has
found; none does yet.

People:

| Who | Shape | Colour and attribute |
|---|---|---|
| You | `@` | reverse video, always |
| Other callers | `☺` | by relation: crew, neutral, hostile, Marked |
| NPCs | `☻` | by presented class (D-T8): what you can know of them, never a hidden allegiance |
| Drones | `τ` | by relation |
| Anyone hostile to you | their shape | reverse video in their colour, never colour alone |
| A jacked-in body | its shape | dim (in 16 colours, dark grey), never reverse video; NEARBY and CREW say `jacked` |
| Your target | its shape | underlined, and named in TARGET |

Reverse video means two things only: you, and hostility. A disguised
NPC presents its cover (D-T8) until it acts against you: then you see
its true class, because it has just shown it.

On light grounds (clinic interiors) roles use their `_light` variant, so
people stay readable on white. Nothing decorative is drawn over a
person, a thing, a warned tile or your target.

### 2.3 Seen, known and charted ground

- **Seen now:** full light.
- **Known** (seen before, or charted): the same place at about 55 to 60
  per cent of its light (D2). In 256 colours the hue is kept where the
  palette can, otherwise grey at the same lightness; in 16 colours, dark
  grey with every third floor dot. Known ground never shows people,
  objects' live state or warned tiles.
- **Unknown:** blank.
- **Charted ground** (D1): a zone (or pocket) flagged `charted` in its
  zone data shows its public ground as known on arrival: the layout of safe hubs and small
  public interiors, so you know where you are before you have walked it.
  Sight still decides people and live state. Charted ground covers only
  the zone's declared public region; it never shows a hidden passage or
  a private interior, and it never becomes part of what your character
  remembers. Its disclosure terms are architecture 5.5.5.

### 2.4 The side panel

Top to bottom; a section shows only when it has something to say, except
TARGET and the pinned vitals.

1. **DANGER** (when warned): time to the hazard, the ways out.
2. **NOW** (when present): event plans and the objective's next action.
3. **HERE** (when something is in reach): what is within one step, as
   the focus contract of architecture 5.5.2 discloses it.
4. **TARGET**: name in its role colour, HP bar, range, cover in words,
   relation, warnings (Protected, Firing marks you), the weapon you would
   use. Empty: `none   Tab picks`. A drawn player shows `drawn`
   right-aligned on their name row in the warning role, and the name is
   cut first. NPC rows never show it, so a Warden, a Sable enforcer or a
   cover can't be told apart by it.
   - **Local experiment pending adoption.** A selected street
     machine can fill a gap above IN HAND. A warning takes
     precedence. Only a clear view of an undisguised hostile
     permits the picture. FLEEING and STANDS FAST take the place
     of the heading during a retreat from you and at the limit
     where it fights again. Keep the bearing at both sizes.
     The machine can leave your sight with a line in the combat
     log. Never give its new position in that line.
   - **WEAPON** (only while you are drawn) follows TARGET: the weapon's
     name with `DRAWN` right-aligned in the warning role, bold. The name
     is cut first and `DRAWN` never is. Its rows are reserved before
     NEARBY, so it survives any mix of target, crew, event and hazard. At
     132x50 a `d holsters` hint row follows. While drawn, TARGET drops
     its "the weapon you would use" line, because WEAPON shows it.
     Holstered is the normal state: no section and no word. There is no
     countdown on screen; the 2 s shows in the log line. Your map glyph
     doesn't change.
5. **NEARBY**: shape in colour (reverse when hostile), then name and
   relation tag; it shrinks first. A drawn player shows `drawn`
   right-aligned on their name row in the warning role, and the name is
   cut first. NPC rows never show it. A talker you have heard before
   carries the speech mark `"`, in `log_speech`, in the column left of
   their shape, while their page would show a line you haven't heard
   from them yet. The mark clears when their page
   opens. Barks neither set nor clear it, and a talker you have never
   heard never carries it. The legacy renderer, which has no gutter, puts
   the mark after the name, and the name gives up two cells. Marked
   talkers sort first after hostiles, and the other rows keep their
   order. Tab order, focus and focus labels don't change.
6. **CREW** (with a crew): beacon `♦`, leader `+`, health, zone. The
   beaconed member in another zone also gets a route row, `→` and the
   next zone toward them (`→ Meridian Plaza`), the zone name cut at whole
   words (section 6). There is no route row when they share your zone
   (the `♦` on the map marks them), when their location is redacted
   (private interiors, remote Silt rooms), or when no route is known
   (the server says `elsewhere`).
7. **Pinned to the bottom**: name (and handle at 132x50 if it differs
   and fits whole, section 6),
   grade, HP, STA and SHK bars, chits and the lease row. Until a Wake
   enters a name, the name row shows its gurney number (`No. 0431`), and
   the grade slot stays empty until the decant record is read. Grade 5
   and day 90 are independent (game design 3.4), so the day count stays
   on the lease row until personhood, whatever the grade. The row is the
   same at both sizes: chits keep a 9-cell field, and the lease part
   starts at panel column 10 with 12 cells. Precedence is `on the roll`,
   then `sig`, then plain; grades never fall, so `sig` never reverts to
   `day`:
   - below grade 5, before day 90: `day 12/90`, counting from 1 on the
     day of decant;
   - grade 5 or higher, before day 90: `sig 12/90`; the count stays;
   - at personhood: `on the roll`, and the count goes.

   The widest cases are `9999 ch  sig 89/90` and `9999 ch  on the roll`.
   The promotion toast introduces "sig", and help's first page names it.
   The panel shows no Signatory XP row. The target is on the record
   (`P`), which keeps it separate from the lease days as game design 3.4
   requires.

Sections are introduced by a dim rule with a label (`─ TARGET ───`); no
brackets anywhere. Bars are ten cells of `█ ▌ ░` with the digits after;
shock has a bar.

### 2.5 The log

Every line has a kind, shown by a gutter mark and a colour (D5):

| Kind | Gutter | Colour |
|---|---|---|
| place | `»` | warm |
| ambient | `·` | dim grey |
| speech | `"` | speaker lit, words white |
| combat | `*` | white |
| danger | `‼` | amber, bold |
| system | `+` | dark grey |
| reward | `√` | dim |

The kinds are architecture 5.5.3's; a line in the Lattice keeps its kind
and takes the sector's colour. Each kind has its own gutter mark, so no
kind is told apart by colour alone.

In the local experiment a fully displayed close-up can hold
your words above the reply. Quote the exact delivery, including
a private observation delivered as a system line. Keep each in
history and give the log that space back while the page is up.
Only a single unmerged entry qualifies. Leave scripts, receipts
and warnings alone. When a print would be lost on the shortest screen,
the close-up can set questions in pairs, left to right. Reserve
the whole key column on each side and a separate row for Leave.
Keep the usual list whenever it fits. The maximum remains eight
offers. Check it before and after naming and count at most one
side of a directly opposed pair of memory conditions for the same
speaker and subject. Allow for both memories being present in a save.

Keep a caller's exact line, including the two addresses on a
whisper and the first person in an emote. Show the audience on
say, shout, whisper, crew and faction speech. Colour the caller
in gold, as on the page behind Ctrl-P. The same words on another
channel are a separate line.

- **Place lines** name where you have arrived, once, on first entry.
  A job's receipt, the narration a finished job stage leaves, is a place line too; the server marks it as one.
  A purchase's narration (a stock row's `purchase_line` without a speaker, #316 G4) is a place line too.
- **Ambient lines** are a place's own voice: at most one every 60 to 120
  seconds per caller, never in combat or travel, and they can be muted
  in settings.
- Identical lines within 10 seconds coalesce (`(x13)`); reward lines
  within 5 seconds merge into one. Lines an authored script emits (such
  as the opening's record and kit lines) never merge: each stays its own
  entry. The server marks them with `script` (architecture 5.5.3), and
  the client never guesses from text or timing. A merged entry joins its
  parts with a space after a part that ends in `.`, `!`, `?` or `…`,
  optionally followed by closing quotes or brackets. It joins with `; `
  after any other part, so it never shows `.;` (S48c2).
- **Local experiment pending adoption.** Sometimes the last thing
  you hear is half a thought. If only one line of a speech would
  survive the selection below, try the two adjacent lines of that
  beat under one speaker's name. They must come from the same
  speaker and fit whole in their original order. Never displace
  another line, even for this. They remain two entries in the log
  and in scrollback.
- Danger lines never coalesce with other kinds, and no other line pushes
  a danger or combat line out of the visible log within 10 seconds.
  The protection ends early once the line's source can no longer act on
  the caller. The server says so: when it sends `me.danger_release`, every
  danger or combat line whose `at` is at or before that stamp loses this
  protection. The stamp is on the same server clock as `at`, only moves
  forward for a caller, and never unprotects a line newer than itself, so
  a new fight is protected in full. The stamp is the `at` of the released
  source's newest line, and the server sends it only when no other source
  of a danger or combat line at or before that `at`, including one with
  the same `at`, can still act on the caller. The client keeps the highest stamp it has seen on the
  connection and ignores a frame that omits the field. A new connection
  starts with none, and the server sends its current stamp again. Today
  only the opening's training
  drone sends it: once the drone is down, skipped or inert (S48c2). Real
  combat sends none and keeps its 10 seconds.
- A receipt is protected for its reading time: the larger of 4 seconds and its characters / 15 + 1 seconds, as paced speech is. While protected it keeps its rows ahead of older danger and combat lines; only the newest line, which always shows, can take them, and only when it needs them. As with danger lines, this is the presentation renderer's rule; the legacy renderer protects nothing (P12).
- **The visible log shows whole entries,** never rows of one. It is
  filled in this order:
  1. One row is reserved for the newest entry. If the newest entry is
     itself protected, it takes rows up to its full height instead (the
     whole log if it needs it), so the freshest alert is never cut to
     make room for an older one.
  2. Older protected danger and combat entries fill the remaining rows,
     newest first, each whole. One that doesn't fit whole is passed over,
     and an older protected entry that fits may still show.
  3. The newest entry takes back any rows still free, up to its full
     height.
  4. Other entries fill what is left, newest first, each whole. The fill
     stops at the first of them that doesn't fit whole, and no older
     unprotected entry shows. Protected entries are not candidates here:
     one passed over in step 2 neither shows nor stops this fill.

  The chosen entries display from the top of the log in arrival order,
  newest last, and any free rows are left blank below them. For example, in a
  four-row log holding, oldest first, a protected one-row combat line,
  a one-row line A, a three-row line B and a one-row newest line: the
  newest line and the combat line take two rows, B doesn't fit in the
  two left, and the fill stops there. The log reads `combat, newest,
  blank, blank`, and A is not shown. The newest
  entry is the only one ever shown in part: its first rows show, and the
  last of them ends with `… Ctrl-P`. Apart from protected entries and a
  cut newest entry, the visible log is always an unbroken run of the
  newest entries, with no line missing from the middle (P12, S48c3b).
  This is a deliberate trade: a tall older entry can leave blank rows
  while shorter, older lines stay hidden behind it. It stops blocking
  once newer lines fill the rows or push it past the fill, and Ctrl-P
  always reads back everything.
- **Notices** (kind `notice`: restarts, maintenance, news from the node,
  and a rule's price stated before you pay it, such as
  a truce zone's, section 2.1) are not world-log lines. A notice takes
  the hint line over key help and stays there until a key is pressed and
  at least 8 seconds have passed. It never hides a prompt or escape
  keys: while a prompt is open, or while you are threatened (a DANGER
  state, combat, a hazard), it shows in the header's right end instead,
  and returns to the hint line afterwards. Each notice also keeps one
  line in scrollback (`Ctrl-P`) and stays in help (section 10). A
  new Wake sees no node notice in its world log in the first five
  minutes; a rule's price notice still shows, because it warns before
  a cost.
- **Replies** (experiment). A transfer you just made shows for four
  seconds like your own signature. Keep the keys on a signature or
  receipt visible while the preceding confirmation is still on
  screen. A reply already in the world log appears once in Ctrl-P,
  even when the door also shows the same text in a banner. Each
  distinct action still gets an entry. Unpaired notices, refusals
  and price warnings keep their reading time. The person who turns
  work in gets a short confirmation. Other people paid on the same
  order get time to read the notice wherever they are.

### 2.6 The place card

Planned, P11: no build draws the card yet.

On first sight of a zone the map area shows the place card: district and
zone in letter-spaced capitals, the safety word and the zone's text, lit
by the place's own ground colour. It is the default way a place presents
itself (the owner's default under D8; other art modes and a larger
dashboard wait for a playtest). 16-colour callers get a drawn 16-colour
card where the place has one (assets 4), otherwise the text card.

A truce zone's card shows `CONTESTED · TRUCE` and '<Keeper> keeps the
peace here.'

- It lasts up to 8 seconds, unless you asked for it, when it stays until
  a key or a threat closes it. **Any key closes it, and that key still
  acts**: a move on the card is a move.
- It never opens while anything threatens you (a hazard, a target, a
  hostile nearby, combat, heat), and closes the moment one appears or
  you are hit.
- `A` shows it again, and closes it if it's open; whether it opens on
  entry is a setting.

### 2.7 Atmosphere: allowed and not

Allowed: static themes and regions, light pools, signage (including dead
letters), paint, water glints, place lines, ambient lines and the place
card, within the rules above.

Not allowed: animation or flicker on a timer; anything that looks like a
threat (red flashes, `‼`, reverse video) used as decoration; meaning by
colour alone; dressing over a rule tile; anything that delays input; art
that covers a timed hazard or an escape action (assets 9).

## 3. The Lattice view

Same frame; the viewport renders the sector instead of a zone. The
Lattice is drawn as linework on black (decision D7, 2026-10-28): the
grid the old engineers laid out (Lattice 1), not a map of ground.

```
│ ·     ·     ·     ·     ·     ·     ·     · │
│       ■─────■           ■                   │
│       │      \          │                   │
│     ╔═╗      ■══════════╪═════■ ♦           │
│     ║V║──────█           \                  │
│     ╚═╝      │           ▐S▌                │
│              ■ · · · · ∙                    │
│ Signal rack 11, Vatside                      │
│ ← Core uplink  → Sablier Clinical  ↓ Rack 9  │
```

- No background fills. A faint field of dots shows the grid. Cell
  positions are content (authored once per sector, not computed at
  runtime).
- Cells are `■` in the sector's light. Links are `─│/\` by kind: gated
  cells are `╪` with double-line links `═ ║`; hidden cells `∙` with
  dotted links, shown only once found; the uplink `∩`; a descent `∞`.
- Cores are buildings: `╔═╗ ║V║ ╚═╝` with the core's initial, or `▐V▌`
  when rows are tight, in the owner's colour. Initial and colour come
  from the owner the Lattice view discloses; a private core shows as
  private, never as the person or faction behind it.
- You are the reverse-video cell (`█` in the sketch). Other runners are
  `♦` beside their cell, in their relation colour.
- Below the field, a caption: where you are, then every link from your
  cell as an arrow and a name. Cells carry no `(nn)` numbers.
  In the illustrated experiment a whole cable inscription fits
  below the links and any job mark, or vanishes for that cell.
  In a spare corner the emblem sits beside the key. A full bank
  can hang it among the cut ends below the contacts. The standing
  wave takes this space back. Movement takes precedence over both
  label and emblem. Keep all links and warnings.
  The outer circuit can show a pair of pictures in the spare
  rows. A phone has a handset. The empty NEAR section can list
  the short stamps and full names if they all fit. A call or a
  runner takes precedence. Give E to the actual use at this cell.
- **Local experiment pending adoption.** The server can include
  an ordered list of local cell IDs in `objective.line` for a
  marked public building. Follow known, open public wires, one
  selectable arrow per link. Show the route on the wires and in
  the spare JOB row. An offsite line ends at a public uplink
  posted for the district. No live lookup at the far end. Leave
  the building, the crossing and each step to the player.
- The frame shows the safety of your body, never the sector's (2.1):
  that is what is at risk while you are down.
- Tab/Shift-Tab cycle defenders and runners in the same cell or room and
  instance. A selected runner shows integrity percent or PROTECTED; body
  permissions and Burn legality come from the server, never the client.
- The side panel becomes: RUNNER (integrity, trace with its threshold
  marked), BODY (the body's zone, safety word, HP, black ICE risk),
  TARGET, NOW, NEAR, RIG (slots with cooldown ticks), and inside a core
  ROOM (data, controls, ICE bars).
  Leave room for the whole safety word. Shorten Block Street to
  Block St or Block. If the street name would otherwise read
  just Row, keep the first part, such as Sodium or Clinic.
- Inside a core, the viewport shows the core's room graph the same way,
  and the current room's contents as a short list beneath it.
- In the city experiment the moving header keeps the countdown and
  Esc. Take away E until arrival. For a public link show the time an
  early arrow can wait, then the actual following stop if selected.
  The rig, job and threat rows still describe the current room.
  Offer Record on the current survey address until it clears.
  A call, entrance or district link there can have the key back
  after the inspection.
- The switch keeps its true position throughout an operation.
  In a disclosed machine cutaway, the second set of inks can
  light the windings from one end to the other. The caller's
  own release time drives them. B cancels. No self-timed frames.
  Opening the latch requires the ordinary committed effect. A
  second order on an open latch leaves it open while it runs.
  On tall terminals three solder tracks end above your current
  contact, clear of the links between rooms.
- Black ICE hits flash the whole border red for one frame at every tier.
- With a job, the hint row follows the street's rule (11): `Next:` first,
  then the E/B/J context, then whole key-help groups. While live ICE is
  in the room, the combat row keeps the hint row and JOB carries the job.
  On the district map, while the job's core is marked, one row under the
  caption names it: the building's middle row as drawn, in the mark
  style, then `<core>  marked`. It is shown whole or not at all, and never
  while you stand on that building. Where the side panel has a free row,
  JOB's action wraps at whole words to two rows (#316 stumble batch).

Core graphs use at most 8x4 authored positions; the current room's
contents sit beneath the graph rather than below seven rig slots in the
side panel. Silt bands use a compact 5x4 graph with orthogonal visible
links. A riser and sink have explicit UP/DOWN markers. Persistent danger,
body safety, cast/escape progress and the next trace consequence take
priority over optional descriptions. Every ICE shows its phase and a
counter; Liar's suspect labels never replace authoritative controls.

A door whose latch a core controls says so when tried: `Locked. The
latch runs off the <core> core.` It says `a private core` when the core
is private, and just `Locked.` when no control targets the door. A core
name that is already possessive drops the article (`runs off Sable's Back
Room core`). One template serves every door. At 80x24 it fits on one line for every core
name now shipped.

## 4. Menus and overlays

All menus are `MenuView`s drawn as a centred overlay (up to 70×20 at
80×24, larger on larger terminals), with a title bar, a column header,
rows, a cursor row in reverse video, a detail pane on the right when width
allows (≥ 100 columns) or below when it does not, and an action bar. They
follow the NetBBS §3.5 rule: opening a menu never asks a question; every
action is a hotkey; `Esc` or `B` closes without side effects.

The column header is the lowest-priority row of a menu. When the rows do
not fit the list area with it, the header is left out and its row goes
to the list; a menu whose rows fit keeps its header. A list scrolls only
when it still does not fit without the header, and the selected row is
always in view (#241).

At 80 columns the detail below the list takes the rows its text needs;
the list gives way first, then scrolls with the selected row in view.

Menus: inventory, equipment, rig, character sheet, skills and grade
points, contract board, active contracts, vendor, market, bounties, crew,
sitrep, settings (keymap, palette, log verbosity, sitrep visibility),
dialogue (the talker's line as detail, offers as hotkeys, no response
rows), apartment, bank,
workshop, descent console, chronicle, territory, help.

F8 at a physical terminal or relay opens the public territory list. E at
a relay opens its current claims, owner and influence rate. H explicitly
starts a hold; S supports the selected named claim; V opens the current
owner's member counter; X withdraws. Esc/B closes a card without starting
or withdrawing a claim. Outside the card, B leaves an active hold.
Claim cards show whole seconds so their choices do not churn at tick
frequency; the server's hold clock remains precise. Contested and Curfew
states visibly pause the timer. The ordinary hostile-zone menu timeout
still applies, and closing a card never pauses the world.

F9 beside a public terminal opens services, including terminals that also
host a contract board. E retains the existing board or jack interaction.
In services, M opens the market, O bounties, J the jack and C delivery
collection. On a terminal with posted notices, a Notices row comes first,
N reads them, and the hint says F9 notices.

In the local experiment, at the market and bounty desks E
opens the indicated service and J still jacks in (Ctrl-O on vi).
Keep the server's F9 hint near the jack, ahead of ordinary map
and inventory help when there is room.
Outside menus, M remains the map, O drone commands and C chat. The market
uses D to bid, U to buy out, L to list, M for own listings, C to collect,
K to cancel, F to filter class and S to sort. Esc/B leaves every screen
without a transfer; Y is the last step of a chosen financial action.
Listing confirmation shows the seller's net proceeds at the asking price
and optional buyout, including zero net for a one-chit sale. The 5% fee
rounds up to whole chits; it does not introduce a minimum listing price.
Bank menus also expose C for market delivery collection.

Market menus send at most 12 rows per page. Up/down and PgUp/PgDn move
the authoritative cursor across pages; the selected row and detail pane
stay together. Listing history remains stored without growing each view
frame beyond the protocol limit. The page count includes retained own
listings, so sellers can inspect earlier outcomes.

**Local experiment pending adoption.** Each service has a letter
next to its row. The terminal names the actual desk. The market
shows the caller's bank, listing count, active filter and order.
List, collect, class, sort and own listings are available on an
empty board. Show bid, buyout and cancellation only for a suitable
open listing. The transaction still checks the current terms.
Use the sale record for the item and its picture once it has
changed hands. Never identify a bounty poster or another bidder.
At confirmation keep the picture where it fits. On a listing show
duration and both net returns. On a bid or buyout show the money
already held, any further debit and the bank balance afterwards.
Offer no confirmation after the terms change. Use the short
confirmation interval for the caller's own action and keep the
receipt in history. If a separate notice needs the bottom row,
keep the applicable choices on the desk.

  A workshop lists learned schematics with carried/required salvage,
  Fabrication minimum and quality range (game design 8.4). F starts a
  craft; Esc/B returns without side effects. Physical harvesting and
  crafting expose `me.channel {label, remaining}` on the hint line,
  preserving the existing cell-buffer width rules. Inventory and
  installed-item details show quality-adjusted values from the same
  per-template selector as equipment resolution.

Overlays never stop the world. Movement keys are swallowed while a menu
is open, with one exception: on a physical talker's page, a movement key
of your keymap that neither an offer nor Back claims closes the page and
moves you in the same press, and a hit closes the page. The log keeps
scrolling and the viewport underneath keeps
updating; a menu that has been open for 60 s in a contested or open zone
closes itself with a toast.

## 5. Input

### 5.1 Keymap

Two shipped keymaps, switchable in settings and remembered per player:

| Action | Arrows keymap | Vi keymap |
|---|---|---|
| move | ↑↓←→ (diagonals: Home/End/PgUp/PgDn) | hjkl yubn |
| sprint (hold) | Shift + move | HJKL YUBN |
| target next/prev | Tab / Shift-Tab | Tab / Shift-Tab |
| fire / attack | F | f |
| draw / holster | D | d |
| interact | E | e |
| jack in/out | J | Ctrl-O |
| inventory | I | i |
| drone commands | O | o |
| character | P | p |
| rig | R | r |
| crew | G | g |
| sitrep | W | w |
| map (zone overview) | M | m |
| place card again (planned, P11) | A | a |
| contracts | Q | q |
| chat (say) | C or Enter | c or Enter |
| whisper / crew / faction | ` / T / Ctrl-F | same |
| use quick slot 1–5 | 1–5 | 1–5 |
| programs in rig slot 1–7 (Lattice) | 1–7 | 1–7 |
| help | ? | ? |

The drone panel lists packed and deployed units with their current health
and mode. `U` deploys, `R` recalls, `F` follows, `H` holds, and `T` assigns
the current target. Using a packed drone from inventory also deploys it.
An idle mode toggle grants no skill. `Esc`/`B` closes the panel.
| log scrollback | Ctrl-P | Ctrl-P |
| redraw | Ctrl-L | Ctrl-L |
| leave door | Ctrl-X then confirm key | same |

S09 also accepts Y for faction chat and Shift-L for scrollback with the
arrow keymap. The vi keymap retains Y/L as sprint movement; Ctrl-F and
Ctrl-P work in both keymaps. Sitrep's H action hides or shows your zone;
hidden callers see only hidden locations for others. The selected row's
detail pane keeps name, handle, faction, location and link state readable
when the full row does not fit at 80 columns.

The client sends normalised key names; the server maps names to intents
by the session's keymap. Rebinding is therefore a settings change, not a
client feature.

S10 adds X to cycle equipped weapons, V for abilities, and Z for Ghost
stealth in both keymaps. On the experimental street, show a Ghost
the fitted key on the rule above their name. Keep the time left
on a pursuit first and the active stance in words. The caller's
@ turns amber under stealth. Keep it reversed and use its usual
contrast rules for all other stances. A stance is never a promise
of invisibility. Only the actor gets feedback on the change and
a shot or blow that ends it.

The help label is "Draw / holster". In the arrows keymap both
`D` and `d` draw and holster, as the table's
capitals mean both cases elsewhere. In the vi keymap `d` does. S23's D
for bid is a market-screen key, so there's no clash. Draw / holster is
ignored while a menu or overlay is open (section 4), and a screen's own
`D` takes the key there.

A draw refused by the 5 s redraw cooldown (game design 5.3) shows a
toast, `Draw again in <n> s.`, rounded up so it never says 0. Pressing
again refreshes the toast in place, and it never goes into the log. It
answers the draw key, and a fire press while holstered in a truce zone,
since that press would draw.

In abilities, 1-5 binds the selected action; Enter uses it. A selected
target shows name, faction, HP percent, range, cover and relation. A hit
changes the border for one rendered frame at every tier. Down/decant
views retain the log and cannot dismiss the timer.

### 5.2 Line prompts

Chat, names, market prices, whisper targets. The hint line becomes the
prompt with a label, local echo, `Backspace`, `Ctrl-U`, `Esc` cancel,
`Enter` submit. Input is bounded (chat 200 columns, names 24). While a
line prompt is open, single-key actions are suspended; printable vi movement letters
are ordinary text. Arrow navigation cannot move the character.

### 5.3 Key decoding

- ANSI/VT arrows (`CSI A`…), SS3 variants, Home/End/PgUp/PgDn in both
  CSI-tilde and SS3 forms, F-keys, Shift-modified arrows (`CSI 1;2 A`),
  `Esc` alone with a 200 ms timeout, `Ctrl` letters, `Enter` as CR or LF or
  CRLF, `Backspace` as DEL or BS, `Tab`, and UTF-8 text.
- Drain ready input before expiring a lone `Esc`. Rendering or pipe
  backpressure can delay the timer and reader together; queued arrow
  bytes must take precedence over the elapsed framing grace.
  Preserve a successful read that finishes in the timeout's loop turn;
  consuming bytes and then losing that result cannot type a chat hotkey.
- Mouse sequences (`CSI M`, SGR) are recognised and discarded; the client
  never enables mouse reporting. Bracketed paste is recognised and its
  contents discarded.
- Unknown sequences are dropped whole, never leaked into a line prompt.

## 6. Rendering rules

- The client owns a cell buffer of the terminal size. Each frame:
  render the current view into the buffer, diff against the previous
  buffer, emit minimal cursor moves and colour changes, keep the cursor
  parked at the prompt position (visible only during a line prompt).
  In the illustrated door a large redraw (8 KiB or more) at 256
  colours or higher can group disjoint runs by colour. The price
  of an extra absolute cursor move can be a fraction of that of
  a new RGB pair. Send the shorter of the two sequences. Keep
  glyphs, attributes, cursor and last-cell protection identical.
- Never write to the last column of the last row (terminal autowrap
  hazards). Never emit a wide glyph at the last column of any row.
- Display width per NetBBS's rules: East Asian wide characters take two
  cells; combining marks are not in the glyph set but may appear in
  names and are measured as zero width; control characters never reach
  the buffer.
- Names and chat are truncated with `...` to fit; the truncation is by
  display width, not code points. A name is never cut inside a word: it
  shows whole, as a short form of whole words, or as the longest
  whole-word prefix that fits with `...`. The only exception is a single
  word too long for its field on its own, which is cut to fit and ends
  with `...`. Short forms are built from the presented name only, so a
  covered character never shortens to its real name. In the side panel
  (both sizes, 22 inner cells, one cell of right margin):
  - **HERE** keeps its glyph, the same one the map draws for what is in
    reach (an actor's presented glyph for an actor), and gives the label
    18 cells. The label
    shows whole if it fits. Otherwise it shows its last whole word before
    a trailing parenthetical, keeping the parenthetical
    (`terminal (Plaza 1)`), then that word alone, then the prefix.
  - **NEARBY and TARGET** give the name 16 cells. The name shows whole if
    it fits. Otherwise it shows its last whole word, skipping honorifics
    and initials (`Dr.`, a single letter with a dot). If two rows across
    HERE, NEARBY and TARGET whose full names differ would then read the
    same, both use the prefix. If the prefixes would still read the same,
    each shows the end of its name instead: `...` and as many whole words
    from the end as fit (`...Drone 12`, `...Drone 13`). Rows not drawn, such as NEARBY rows cut off by a
    short panel, don't count. A name with no word left to choose uses
    the prefix.
  - On an experimental street, two staff under one public name
    can carry bearings. Keep the occupation if it fits beside
    both arrows. Use the spare cell before the frame and close up
    the spaces between arrows first. A caller never gets a bearing
    by sharing someone's name. Danger takes the ordinary rows.
  - **The name row's handle** (2.4 item 7) is optional: it shows whole
    or not at all. If `name · handle` and the grade don't fit, ` · handle`
    is left out and the name and grade stay, as at 80x24. The full handle
    stays in sitrep.

  Words that are only digits or punctuation are never chosen as the
  short form. Section 11's E/J rule still keeps the first word in the
  general fitter until S48c3c; these panel and header rules apply from
  S48c3b (S48c3b).
- A `view` message forces a full redraw; `Ctrl-L` clears and redraws.
- Frame rate is bounded by view revisions: the client renders when a
  view or delta arrives, at most 10 times per second, and coalesces if it
  falls behind (it renders the latest state, not every intermediate one).
- On exit: reset colours, show cursor, clear the screen, print one line
  ("Karst keeps your place."), so NetBBS's menu redraws cleanly.

## 7. Screens outside play

- **Title screen**: an ANSI art block (`art/title.ans`, with 256- and
  16-colour variants) and the tagline, then the character summary or the
  Wake entry. Minimum size check happens here: below 80×24 the client
  prints the requirement and exits.
- **Wake**: a sequence of `TextView`s and one `MenuView` (archetype) with
  a name line prompt, then the zone view of the Wake Hall.
- **Dead**: a full-screen `TextView` with the decant timer and a line of
  Sablier boilerplate; any key after the timer.
- **Disconnected**: "The city is dark right now." with the reconnect
  countdown.
- **Banned**: fixed text, any key exits.

## 8. Colour-blind and low-contrast variants

- `deutan` and `protan` palette variants remap faction hues and the
  hostile/neutral/crew roles to a blue/orange/white axis and add a
  one-character relation tag after names in the nearby list (`!` hostile,
  `~` neutral, `+` crew) that is always present at every tier anyway.
- No information is conveyed by colour alone: safety class also appears
  as a word in the header and as the frame's line style, hostility as
  reverse video and a relation tag, danger as `‼` and the DANGER
  heading, seen and known ground as light and the absence of people,
  crew as `♦` and `+`, ICE class as a label, HP as a bar plus digits on
  the character sheet.
- Every role added by the presentation rules (section 2) has deutan and
  protan values; red-green pairs (the open frame, the HP bar, hostile on
  a light ground) shift to magenta, blue and orange.
- The 16-colour tier uses backgrounds 0-7 only (section 1), reverse video
  for emphasis, and keeps the floor dot so walkable ground stays
  readable on black.
- People are readable on every ground, white interiors included (2.2).

## 9. Sound

None. Terminal bell is never emitted.

## 10. Help

`?` opens a `TextView` of the current context's keys (zone, Lattice,
menu) followed by the full keymap. In a zone its first page is **This
screen**: the keys in use there and a legend of the shapes in view. The
legend is built only from drawn cells, under the names HERE and NEARBY
use, so a hidden exit, a covered NPC's true name, or anything out of
sight never appears in it. Every entry gives glyph and word, never colour
alone. The page fits one 80x24 screen, keys come from the caller's
keymap, and the existing pages follow unchanged. Its legend names the
lease mark with only the one line that matches the caller's state, in
2.4's precedence and with the caller's own count (game design 3.4):
under lease, `day 1/90  Under lease: day 1 of 90. No renting or joining
yet`; at grade 5, `sig 12/90  Signatory: you may rent and join`; at
personhood, `on the roll  Your name is on the civic roll`. The numbers
shown here are examples (S48c3c). If the legend
would not fit, it lists the shapes nearest the caller first and ends
with a `+n more` line, and the full legend follows on the next page;
page 1 never scrolls. Every menu's action bar
is its own help. The first three sessions of a new character show a
one-line hint on the hint line for the next useful key until the player
uses it; the hint system is server-driven (`hint` in the view).

On the experimental display the first help page on the Lattice
is a live switchboard. Give the point of contact and the body's
location, its safety and HP. Show what integrity and trace mean,
then the keys for the links at hand, the rig and the way back.
Leave the current log visible. Don't uncover the other side of a
lie, the next sector or a room the player hasn't found. Use the
same edges and labels as the diagram. Leave Help if you come off
the wire. Esc or B closes the page without changing anything.
Keep the full bindings behind it, the chosen set first.

Help also keeps the node's operator notices (restarts, maintenance,
news), newest first. They are shown on the hint line when they arrive
(2.5) and never enter the world log.

## 11. Playable information, journals and decisions

**Local experiment only, pending adoption.** The doctor can call
the character by name in a private conversation and in the parting
speech after signing. The delay before another voice includes the
words that particular caller heard. Count the greeting in the
smallest window even on the way out of the Hall.

At Central the flaps, two banks of ten lights on the concourse
floor and the Dispatcher use the same public board as the gates.
Each lit block is one second left once the flaps read LAST CALL.
A broken line means HOLD. Use red in the default palette and
magenta in the deutan and protan variants. These are marks on
already known floor beneath people, signs, destinations and danger.
Only one call at a time. In the last ten seconds of two services give the
first half to Two and the second to Three. With a hold, only the
other speaks. The call is a caption, absent when reading a notice,
studying someone or being personally addressed. It puts nothing
in the log. On reaching the nominal departure a new arrival sees
the next bookable car. A passenger waiting on a hold still sees
the car they chose.

After one shot in the private range, replace the loan instructions
with the return key and the last result in words beside the marks.
On a deep screen let paper feed out above the map. Print the same
pattern and a key on the name band, alongside owner, card and
signature. Nothing about the lesson requires a high score.

A caller can type a short local route while the service is changing
pages. Allow at most two seconds for the whole run. From a closed
conversation, M opens the map. W opens the list of places. R on either
of those pages goes to the duty sheet. A number chooses one of the
listed rows, Enter asks to walk there, and > can quicken the walk.
The door waits for each corresponding view from the same street,
including the selected row and position. Ordinary menu revisions
still apply. No other keys are held. Changing direction, cutting
to another view, opening a prompt or losing sync drops the run.

At a public terminal, show F9 when the service advertises it.
When E, J and F9 all apply to the same desk on a lesson row, say
its name once if room is short. Use the actual keys in both maps. When
a passer-by takes E, keep the separate jack and services keys. Fit
short names and a single space before losing the help reminder.
On Vantongeren's card put the bound walk key beside the address
when there is a route. Retire the walk reminder on reaching the
mark or in danger. Keep focus in the side panel. The counter keys
take precedence over the walk at a public desk.

G on the map selects a visited destination. When a personal route
can borrow the address row, name the destination and the next
crossing. Show the normal walk key until the crossing is in reach.
M, G still works when an errand or job has the address row.
Show the caller's walk key and the M, G alternative on the city
route. Keep a card in the pocket while a paid job has the address
row. The errand can resume when that job no longer needs it.

First-visit reminders can have a short form. Resolve the caller's
keys on both. Use the short form if the live actions at a public
desk would otherwise disappear. A reminder may temporarily borrow
the address line. The mark keeps its route.

G lists crewmates once, including the caller, with room for an invitation.
The larger layout
shows five places. A guard reading refers to the person beside you.
The work board keeps solo and crew signatures distinct. C proposes
crew work. It cannot turn into a solo start. Signatures, missing
names, risk, rates and helper terms go on the same paper. A worker
can decline a pending paper with X. Once everyone signs, only the
proposer can start it with S and the final Y.
For a single visit to a room, tell the crew before signing how to
guard the first runner's body. Name a missing wage privately on
completion. The giver can tell the difference on the pay sheet.
On hand-in tell the unpaid worker when the story can be taken
again. A helper who already earned it has no second claim.
On a physical conversation page, T can also show the personal pay
sheet for a single finished, signed order from that giver. Only
offer the key with a share due, a free row and a free key. The
work board still opens with C. Recheck the contact and the board
action. Open the same terms with the same Y and Esc/B as at the
board. Never collect a wage with T.

For posted routes, list only counters that exist in the installation.
When no such counter is here, lead back to the giver's own desk if
there is one. The Tin Halo can also settle the work. On a street
outside an uncharted shop direct the walker to the signed door.
The directory can take a caller through that door to a vendor or
work desk once the counter is in sight.
For a crew, report an agreed lead and the remaining number or the
receiving desk. A change of lead tells the previous leader. A signed
pickup with no public receipt can announce the parcel to the crew
without sending anyone the private words. Use the committed record
in each case. An unsuccessful key neither queues a takeover nor
claims a copy.
For a job in a core room, mark a named local alternative to the
posted jack when the directory already lists it. This is a fixed
address only. The caller still has to get close and use the jack.

Follow the same job or numbered offer across insertions and removals.
The number alone is not an identity. On a posted offer that is
already going round, C can show the crew proposal without signing it.
N on a current opening job switches back to the pitch. Show a paid
worker's own slip on settlement if looking at that job at the
counter. Leave other pages alone. Q then D selects the latest paid
story copy. Q then J opens on the latest dated paper the caller holds,
including a newly filed record, copy, print or decant bill. Keep the
order on the shelf. N there still goes to the last print. Keep the
current page under the thumb if a new record comes in while reading.

The contract column must fit the whole page the service sent.
At 100 through 109 columns lend up to five cells of the job list
to the paper. Keep its 50 cells and the page boundary on both
renderers.

On a timed posting show the solo draw, personal rate and time through
turn-in. A crew proposal prints the corresponding multiset of stops
for that many workers. Show each address once per stage with its count.
The terms stay on the last key. A repeat posting of the same type can
have a different draw. Only the exact same offer is the same paper.
N recalls the request on the current job. On collection a paid worker
can read their own receipt on the spot and in Done while it lasts.
Leave the priority of the last paid story unchanged. A reader who did
no work can still submit a crew's claim without being promised pay.

Number the slips in posting order, including repeated draws. Keep
the order while the reader is at the desk. On opening a board
with no personal work, start at available work past a quiet repair
notice. Show a count against the unit at its stop. A running
service has no fault or wage to claim. Put each repair's two keys
beside its result. A reservation lasts up to ten minutes, ending
no later than the regular repair. Show the selected result and
time remaining once work is under way or finished.

The default play screen answers four questions without scrollback:
what is dangerous now, what action advances the job, what it costs,
and how to leave. Vitals and safety remain visible when an objective or
hazard compresses the nearby list. Warning timers use a word and digits,
not colour or a one-frame flash alone. Menus do not pause the world;
show body safety and provide the current escape action while jacked in.
If a public record is already in this caller's journal, show its
short copy beside the guarded files in that room. At minimum size
the paper can take the place of the reader. Keep all fees, risks
and action keys ahead of the picture. Closing that menu and
retreating take separate keys.

`Q`/`q` opens contracts and its journal tab. The journal separates
**Observed**, **Source says**, **Open question**, and **Next action**.
A record is acquired by inspection, not by reading every prose page.
Inspection shows operational controls before optional source text; a
player can execute the whole job using labels, target markers and
progress bars. No parser, quiz or correct conversation answer exists.

At 80 columns the contract menu shows one selected list row and expands
the operational card below it. Up/down selects another record;
`[`/`]` pages long detail. At 132 columns the list and detail sit beside
each other. A confirmation remains bound to its chosen card even if new
proposals arrive. A private/public turn-in shows its actual reward,
publication audience, scoped effect and duration before the final `Y`.
At 80 columns the objective uses the bottom hint line: what to do,
where, and which way. Its cost is the cost of the action the player is
about to take, so it shows only beside the target: each way's key
carries its seconds and any real cost (shock, a trace note, a fee),
and only when non-zero (`E by hand 5s  J loan terminal 3s`). Away from
the target the row carries no cost; the Q card keeps the full cost
text. Service state uses the header. Vitals, current danger and
escape keep their normal positions. The Q panel separates active jobs,
completed jobs and acquired records. A published patrol adds a visible
journal entry only while its local telemetry permission is active.

The hint row keeps this priority: an active prompt or notice, then a
channel line by itself, then the active objective (beside its target,
with its ways and costs), then E/J context, then remaining whole
key-help groups. Help comes first among those remaining groups when it
fits. This applies at both widths.
When E and J select the same target with the same verb, show one `E/J`
group (`E/Ctrl-O` in vi). Drop the J alias first if only E fits. Distinct
targets or verbs keep separate groups.
Do not append a generic `E act` group; Q keeps its job-panel help.
While holstered in a truce zone, the fire group reads `F draws` (`f
draws` in vi), because the first press draws (game design 5.3).
Shorten E/J labels first, keeping at least one whole word of each name
and never cutting a key or verb. The word kept is the name's last whole
word before any trailing parenthetical, skipping words that are only
digits or punctuation: `Public terminal (Plaza 1)` becomes `terminal`,
`Dr. Vantongeren` becomes `Vantongeren`, and `Locker 7` becomes `Locker`.
If no such word is left, the label stays whole. If two shortened labels
on the row would read the same, both stay whole. If the shortened labels
still cannot fit, drop J, then E. The general fitter and the lesson-hint
row both follow this rule (architecture 5.5).
Only then shorten the objective's text at whole words; keep `Next:`,
its verb and the route arrow, and keep each shown way's key, seconds
and cost together. This uses the existing hint row, not a new panel.

A lesson hint or an errand line takes the objective slot. A lesson hint
shows until its key has been used once, then never again for that
character. Keep the hint, the `E`/`J` context and `? help` together.
The city experiment also keeps the services and route cues above.
Each errand line declares a short form. Try it at 80x24 before
losing the `E`/`J` context, so the `E` label outlives the full address.

Work-order panels show reservation owner, stage, supplied item, target,
public/worker allocation, recipients and expiry. The reserving player's
choice is visible before others join. Expired or stale choices refresh
the panel and consume nothing. Route changes appear in the map and
header; costs appear before the player commits the action.

The Silt panel labels the repeating signal and sampling window, counts
the channel, marks a known riser and shows Sweeper warning/escape. A
Chorister may speak during this procedure; its prose is optional.

The finale has a safe decision room. Each participant receives their
own options, standing deltas, name-publication scope, ballot status and
settlement explanation. A leader cannot select another player's choice.
The name field edits only the choosing player's displayed name and only
where that choice calls for it. The Chronicle labels expedition report,
personal choice and settled public result separately, including dissent.

Human acceptance: finish the first job, a pump repair, a Silt survey and
a solo finale at 80x24 using the compact labels without opening a lore
page; then read the records and check that they deepen the same events.
Repeat with a wide handle and all colour tiers. These remain required
playtests, not a claim that the design has already been played.


### S20 faction presentation

Recruitment shows all eight standings and titles before actions (nine once the Lamp Compact is built, planned, #90). Join
and leave require a final chosen confirmation; Esc/B cancels. At 80x24
membership requirements, card distinction and cooldown remain visible.
Attending's visited vat choices use their own list with one select action.

Faction colour roles style member glyphs, target/nearby names and faction
chat. Marked overrides member colour with the existing red
`player_hostile` role; the `!` relation tag preserves meaning without
colour. Sitrep retains the existing Name/Handle/Faction/Zone/Link cells,
then adds Rank and a server-authored Marked/Heat countdown. Selected-row
detail keeps status and rank readable at 80 columns. Inspector telemetry
reveals only an actively Marked body's current zone, never coordinates;
existing scoped Hound reports retain their separate exact-location rule.
