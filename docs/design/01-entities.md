# Karst 41 — Entity Model

The technical mirror of `00-game-design.md`. Every persistent or simulated
thing in the game is one of the entities below. The server owns all of
them; the client only ever sees **view models** derived from them
(`02-architecture.md` §5). Slices implement entities in the order the
roadmap gives; a slice that adds a field adds it here in the same PR.

Conventions:

- IDs are strings. Content IDs (zones, items, ICE, factions) are slugs
  fixed by the content files. Instance IDs (a specific player, a dropped
  item, a spawned NPC) are `<origin>:<kind>:<n>` where `origin` is the
  node's stable identifier (§9) so that a future federation slice can merge
  two nodes' worlds without collisions.
- Times are UTC ISO-8601 strings in storage and monotonic tick counters in
  simulation.
- Every entity has `schema` (integer) so content and save migrations are
  explicit.
- **Persistent** entities live in SQLite. **Live** entities live only in
  server memory and are rebuilt from content and persistent state on
  start.

---

## 1. World and content (loaded from files)

Every content file is decoded into the typed records of
`karst41/content/schema.py`; JSON keys equal the field names below.
Unknown keys, missing required fields and values outside a closed set
fail at load with the file and, where it can be found, the line. Table
files are `{"schema": 1, "<kind>": [records]}`; one-record files
(`sectors/`, `cores/`, `dialogue/`, `seasons/`, `bundles/`) are named
after their id.

### 1.1 Zone (`zones/<id>.map` + `zones/<id>.json`)

| Field | Type | Notes |
|---|---|---|
| id | slug | `core-plaza` |
| name, district | str | |
| safety | enum | safe, pocket, contested, open |
| truce | faction id or null | the keeper faction of a truce zone, a contested zone where NPCs are never hostile from the relations matrix, any attack provokes the keeper's guards, and any attack on a player Marks the attacker (game design 5.5, 7.3); the validator rejects it on other classes; default null |
| lit | bool | a pocket-class zone that is lit: sight covers it while you stand in it (game design 5.2); default false |
| charted | bool | D1: the public region is known on arrival (terminal UI 2.3, architecture 5.5.5); default false |
| public | list of `[x, y, w, h]` | D1: the public-ground region; required when `charted`. Architecture 5.5.5 says what it may contain |
| lean | faction id or null | |
| width, height | int | 40–200, 20–100; derived from the `.map`, not written in the sidecar |
| tiles | grid of TileRef | from the `.map` legend |
| sight_radius | int | |
| sight_radius_night | int, optional | Scour zones: used 20:00–06:00 node local time |
| spawn | Tile, optional | passable preview/initial entry tile |
| sector | sector id, optional | native/portable rig's district entry; terminals may override with `params.sector` |
| layouts | list of ZoneLayout, optional | named service/event geometry variants |
| exits | list of Exit | id, tile, target zone, target tile, kind (street, door, tram, ladder, lift, gate, cable), requirement, optional alternatives and locked_text, hidden, optional relay, optional `out` (a way out of a place onto the street: drawn `»`, terminal UI 2.2; S48c3c) |
| spawners | list of Spawner | id, tile or region, npc template, count, respawn seconds, condition, poses_as (covered spawners only) |
| objects | list of ObjectSpec | id, tile, kind (door, terminal, vendor, vat, relay, cache, tram_stop, apartment_door, light, hardware, descent_console, workshop, bank, turret, camera, shutter, cable_car, pump, lift, patrol_beacon, gate, gantry, fixture), params, essential (clinic, public vat, public uplink) |
| pockets | list of Pocket | rectangles that are `pocket` safety inside a contested zone; each a Region with `lit` and `charted` (bools, default false), as for the zone. A charted pocket's rectangle joins the zone's public region, under the same checks |
| lore | list of asset ids | ambient log lines, found texts |
| instanced | bool | Blacksite levels only |

`lit` is a rule (game design 5.2), read from the zone data only, never
from a look (architecture 5.5.6). It is valid only on a zone whose
safety is `pocket` and on pocket regions; the validator rejects it
anywhere else. Once looks carry lights at eye level
(the scene track, V3), a look that lights a pocket must agree with its
`lit` flag, and the validator checks both ways. `charted` and `public`
change what callers are shown and what walks may use, so they are zone
data too, covered by the mechanics fingerprint; looks stay
presentation only.

`ZoneLayout` has `id`, `changes` (list of `{tile, tile_id}`),
`warning_tiles` (list of Tile) and `alternate_routes` (exit IDs).
Each variant must preserve access from spawn to essential services and
public outward exits. Hazard changes require warning tiles, cannot affect
safe zones or pockets, and warn for at least five seconds. Runtime
composition rechecks reachability from every physical body; an unsafe
closure waits. Layers expire independently and compose in source-ID order.
A door's optional `params.open` overrides its base tile's passability and
opacity; without it, the tile type supplies the initial state.
An object's `params.name` supplies its display name. Optional
`params.inspect_verb` is `inspect` (default) or `look at` for a
person-shaped object. It changes only the inspection hint's wording;
the selected target, input handler and other action verbs stay the same.
A `fixture` is a thing in a place that is looked at and never used, such
as a shelf. It needs `params.name` and `params.look`, one line of text
that E logs beside it in place of the name. A vat can also have
a `look` without losing its other functions.
An open, unlocked door can carry a `params.placard`. So can a
named service window (kind `vendor` with no other parameters
besides name and placard). This is one public, printable notice
of up to 140 cells. A window has no stock or access to a lease.
A worker at it retains the first chance to speak (game §5.6).
The visitor has to see the notice to read it.
A terminal's optional `params.notices` is a non-empty list of one-line
texts posted there; its services menu then leads with a Notices row that
logs each notice as one whole entry. `look` and `notices` are words, like
`name`, so the mechanics fingerprint leaves them out.
#316 G7: an object E can use may carry `params.scene`, a scene played to
the caller who presses E there: `by` (an NPC template), one-line
`opening`, `closing` and `refusal`, `picks` (each an `id`, dialogue
conditions `when`, optional `once`, and four `lines`) and a non-empty
`rotation` (each an `id` and four `lines`). E picks once: a Marked caller
gets the refusal from the nearest `by` body and no scene; otherwise the
first pick whose `when` holds (a `once` pick only until the caller has
heard its lines), else the character's next rotation entry, starting at a
fixed per-character place. The opening and closing are place lines; the
four lines alternate between the nearest two `by` bodies as zone speech;
each line waits one reading time of the line before it (03-terminal-ui
2.5). With fewer than two bodies present, E logs the name as before. The
caller moving more than one tile away, leaving, a danger or combat line,
or a body going down ends the scene and drops the rest, the closing
included. E during a scene does nothing, and the object offers that caller
no E hint while it runs. While it runs, P8 (barks, ambience and wall lines)
skips that caller; nothing skipped is spent (a wall line stays unfired, and
no cooldown or budget moves); chat, system, danger and combat lines pass. `progress['table_scenes']` keeps, per object,
the next rotation index and the `once` picks heard. Such an object may
use `inspect_verb` `sit at`. The lines are words; the speaker, conditions,
once flags and rotation order are rules in the mechanics fingerprint.

**Local experiment only.** An observation with a rectangular seat
and its own drawing can carry `touch` (verb, label, private line)
and `ask` (public bystander name). At rest with no ordinary E target,
the first applicable touch supplies E. A committed personal reply
can change the drawing and action. The action alone writes a line
to that caller. No remembered reply, reward or shared object change.

An exit requirement has `kind` (`pass`, `key`, `faction`, `member`,
`story`, `open`), `ref` and optional `standing`/`object`. Pass/key refs resolve carried
items; faction means a minimum standing; member means that exact
membership. An `open` requirement names the local zone and an actual
door/gate/shutter object; its committed open state grants that
alternative, independently of the key. Story refs name route permissions provided by the
owning story/season system, closed by default. An exit's `alternatives`
lists other complete requirements accepted instead of its primary one;
it cannot appear without a primary requirement. `locked_text` optionally
explains a refusal. These checks never consume a credential or replace
Curfew/control restrictions. Character route-permission providers are
server-owned callbacks, not client or saved-progress assertions. S26
owns `halvard-service-lift` and `shaft-cage` authorization lifetimes.
Hidden physical exits stay absent from the exit marker list. Explicit
Interact on the discovered tile can use them; auto-walking never does.

S06 preview actors use Hardline's starting attributes and derived pools
(game design 3.1–3.2: HP 130, STA 70). They are temporary bodies, not saved
characters. S07 supplies character creation and persistent state.

S18 adds `housing` on an `apartment_door`: `{class_id, room, origin,
sector, cell, doorstep, vestibule}`. The room ID resolves to a paired
`rooms/<id>.map` and `.json` blueprint. It defines a 6x4 floor grid,
local spawn and local objects (storage, apartment_safe, bed, terminal,
hardware, light). `origin` translates those positions into the containing
zone. `vestibule` is one local tile; `doorstep` is a public tile outside.
Every active anchor must resolve its class, room and sector cell and
match the commissioned zone floor. Visitors never acquire resident
permissions merely because the physical door is open.

`apartments.json` contains three class records: `{id, name,
storage_slots, core_tier, rent, key_item, core_upgrade_to, core_upgrade_price,
lock_tier, lock_upgrade_to, lock_upgrade_price, schema}`. Class IDs use
the catalog underscore form. Room blueprints are content, not new zones.

### 1.2 Tile type (`tiles.json`)

`id, char, glyph, colour, passable, cover (0–3), opaque, hazard
(damage per second, type), interaction (object kind or null), sound_line
(optional ambient log)`. `char` is the single character that stands for
the tile in `.map` files; `glyph` is a `glyphs.json` id used to draw it;
`colour` is a palette role whose per-tier values live in `palette.json`.
`movement_cost` is an optional positive integer, default 1, multiplying
the destination step's time (game 5.2). Water uses 2. Runtime layouts
select the current tile type, including its cost.

The terminal tables beside it: `glyphs.json` (`glyphs`: glyph id to one
CP437 character; optional `modern`: the same id to its modern-tier
substitution, terminal UI §1), `palette.json` (`roles`: role to tier to variant to
value) and `keymaps.json` (`actions`: action id to context and label;
`keymaps`: id, label, bindings of action id to normalised key names).

### 1.3 Sector (`sectors/<id>.json`)

`id, district, cells[]` where a cell is `id, kind (public, gated, hidden,
core_entrance, descent), pos (grid position on the sector view),
neighbours[], requirement, label, core_id (optional), lore, dialogue
(optional terminal talker ID)`. A sector also
names its public `entry` cell and `layout_size` (at most 8 by 6).
Its `trace_policy` names the district schedule; optional `trace_owner`
is the faction receiving named trace reports, not territorial ownership.

`access` optionally separates public/gated/hidden access from a functional
`core_entrance` or `descent` kind. An `uplink` names a sector, its cell and
an optional requirement; links are reciprocal and never name a file path.
Requirements are item/program IDs, or `item:<id>`, `program:<id>`, `program:<class>:<tier>`,
`faction:<id>`, `standing:<id>:<minimum>` and `event:<id>` credentials.
The server names the missing credential before changing a presence.
#316 G3: a cell may carry a `note` (one line of text) and `note_when`
(dialogue conditions), like a terminal's note. The first time a character
enters that cell (by a link move) while `note_when` holds, the note is
logged after the cell's arrival line. `cell_notes` in the character's
progress lists the notes shown (sector and cell IDs), so it never grows past
the notes the content holds; a save without it reads as none shown.
`gate_owner` is an optional faction ID for a gate. A completed Signet
may satisfy a Halvard gate's key-program requirement; it never replaces
an item, event, discovery or story requirement.

**Local experiment only.** A public cell's optional `cable` is one
inscription of up to 48 printable ASCII characters. A matching
`cable_picture` may name an existing public picture. A core can
lend it its public seal. Only the occupied, known cell in the
sector view can send the inscription. Hide it on an offline core.
These marks describe connections and workmanship. They never quote
a private room, reveal live contents or transmit a person's words
across a map.

**Local experiment only.** A sector can carry a public `gallery`
picture named `gallery-<sector id>`. The top and bottom strips
share a palette and sit one above the other in the source.
Both sizes must have a multiple of four half rows, so each strip
is a whole number of terminal rows. No lettering, overprint,
cutout or night variant. Use the picture checks and keep the ID
out of the shared album. The outer sector view supplies the pair.
The welcome, private rooms and descents do not carry it.

`core_placeholder: true` explicitly marks an unavailable entrance, with a
`planned_core` slug instead of a live `core_id`. This is declared staged
content, not a missing reference silently accepted by the loader. Normal
entrances still require a resolved core. Once the planned core is active,
validation requires replacing its placeholder. S14 activates hub cores;
future-map hardware remains staged until S25, preserving dependency order.
Core and Silt interaction remains unavailable in S13, while public movement
and jack-out remain usable by every archetype.

### 1.4 Core (`cores/<id>.json`)

`id, name, owner, owner_kind (faction, institution, neutral, npc, private,
relay, abandoned), affiliation (optional faction), trace_policy (civic,
corporate, black, street, none), tier 1–5 (0 only for the Wake
training core, which sets `training`), template, entry, hardware
(list of one or two (zone id, tile, object id, label) locations; two
only for the Shaft core that spans Shaft Head and Shaft Foot, and the
validator rejects any other multi-location core), rooms[]` where a room is
`id, label, pos [x,y], neighbours[], data[] (DataSpec), controls[]
(ControlSpec), ice[] (ICE template ids), ice_events (optional template ID
to event ID conditions), ice_patrols, descent, lore`.
`ice_patrols` optionally maps a room's defender template to a linked
closed room route including its origin. Default core patrols traverse
the linked graph without jumping an edge. Positions are
authored, unique in an 8x4 room layout; every room reaches the entry.
Listening Post alone has an authored internal descent.

Ownership is provenance, not extra faction membership. Civic Authority,
neutral enforcement and Vesper do not add joinable factions. Live relay
ownership remains separate. The private Wake has one room, no hardware
or live controls, and one nonblack Tripwire (10 integrity, damage 5).
Templates are inactive records with no cuttable hardware; instantiated
ordinary cores obey the ordinary limits. Future hardware may have an
unresolved tile only in inactive authoring records. An active hardware
reference resolves its actual object and tile; no stub map is implied.

- DataSpec: `id, label, kind (chits, salvage_data, contribution,
  contract_key, schematic, text, item, program, evidence), amount, asset,
  respawn_seconds, scope (shared, identity, mission), chance, programs[]`.
  Asset resolves the kind's item/program/text/evidence table. Shared
  reward sources use remaining server uptime and a source generation;
  mission keys and personal records have separate receipt scopes.
  Core source IDs survive room rearrangement. Mission receipts include
  the active mission ID supplied by the contracts system; a lift binds
  that ID at start and refuses a changed mission at completion.
  A contribution needs at least 3600 s uptime. The Wake record is
  nonrewarding personal text. A stale revision cannot consume a new unit.
  An item source may contain a validated program payload, learned in the
  same transfer transaction (the dead rig's Skeleton, for example).
- ControlSpec: `id, label, target (zone id, object id), action (open,
  close, disable, enable, toggle, call), reset seconds, scope (public,
mission, private_vestibule, expedition), permission, safety_policy,
owner_policy, warning seconds, alternate_route, revision`.

**Local experiment only.** A control on a street door or light
can add `echo`, two lines up to 54 printable cells each. The
first is for the person who used it, the second is a sound for
the existing zone audience. Only for immediate public or mission
switches without a warning, safety policy or message board. The
same commit that controls the effect must precede both lines.
No change to the saved effect or the physical action.

A control cannot invent arbitrary code. Its action and permission are
closed enums; safe-zone hazards, private storage access and essential
service denial fail validation. Expiry is independent of relay ownership.
Permission is `public`, `contract`, `member`, `owner` or `resident`.
`safety_policy` is `none`, `route` (may close travel; must name an
`alternate_route` exit in the target zone) or `hazard` (never in a safe
zone or pocket; at least 5 s warning). `owner_policy` is refused on
route and hazard controls, which always expire.

S15 typed object parameters bind a turret or patrol beacon to local
`spawners` IDs. Route machines bind `exits` and preserve an independent
alternate. Pumps and gantries name an authored `layout`, or a closed
`work_order_layouts` list whose choice comes from S19's frozen order.
Machines never evaluate code from content. A `locked` physical door
refuses ordinary opening; its core or an authored egress operates it.
Private delivery doors share the width-safe live door state, but never
expose resident storage through a physical interaction.


### 1.5 ICE template (`ice.json`)

`id, name, class, role (gate, alarm, patrol, deception, displacement,
feedback), tier, integrity, attack, cast_seconds, cooldown_seconds,
trigger (entry, data, trace with `trigger_trace` n, timer, touch,
passage, always), behaviour (static, roaming, hunter), black (bool),
meat_damage, counters[] (program classes), counter_label, params,
tier_stats[] (tier, integrity, attack, meat_damage), variants[] (ICE a
Surge may swap in: non-black, equal or lower tier), lore`.
Parameters are bounded scalar inputs to the named bestiary behaviour;
they cannot execute arbitrary actions. Tier stats select the applicable
Glasshouse/Hound row, not an additional bestiary class. Training uses
the private weak Tripwire variant; ordinary counts remain 23 classes.

### 1.6 Program template (`programs.json`)

`id, name, class, tier, slots, cast_seconds, cooldown_seconds, effect
(typed record), source, price, acquisition_requires, cast_requires,
trace_cost, target_class, duration, stacking_group, description`. The 35 records are
game design section 17.2; no parallel catalog aliases. Acquisition and
continued use are distinct requirements.
Requirements are `archetype:<id>`, `standing:<faction>:<amount>`,
`once_per_season`, `bound_loan` or `bound_charge`. Cooldowns use program
IDs and persistent UTC deadlines; effects and active casts use ticks.
Residual Fragment consumes one bound charge, not a permanent free cast.

`silt.json` contains typed generation rules: cell/sink min/max,
hidden_fraction (at most one fifth), and five ordered bands. Each band
has `id, name, depth, ice[] (template, minimum, maximum, route)` and
DataSpec sources. A visible continuation and riser are mandatory;
randomness changes optional routes and encounters, never exit permission.

### 1.7 Item template (`items.json`)

Shared header: `id, name, class (weapon, armour, ammo, implant,
resonance, rig, drug, consumable, drone, salvage, schematic, key, pass,
data, misc), tier, weight, base_price, secured_default (bool),
description (the catalog line, inline), stack_max, maker,
quality {kind, key}, no_vendor_sale (default false), door_key (default
false)`. The item
carries exactly the block its class names (resonance and rig use the
implant block; key, pass, data and misc carry none). Class-specific
blocks:

- weapon: `range (none for melee), damage, cooldown, accuracy, ammo,
  damage_type, heavy, melee, stamina (melee), dot {per_second, seconds},
  shock`

S10 gives melee the design's fixed 1.0 s cooldown and base accuracy 75.
The authoring schema can retain unknown timing as null; consumers must
never execute that as a zero cooldown. Ranged weapons require accuracy.
Implant slots include `head`, matching First Ear in the starter schedule.
S16 owns player drone movement and tools; S11 owns city NPCs.
Drone `control_range` preserves the catalog range. The legacy nullable
`speed` is descriptive only; `move_ms` defaults to ordinary walking
(200 ms), `effects` carries typed tool values and `hunt` allows the
marked-target pursuit command. Embedded attack blocks retain drone
weapon stats. Weapon `hits`, `targets` and `cone` retain the
catalog's multi-hit/arc/cone annotations for S10.
`requires_archetype` carries the catalog's Cantor-only weapon restriction.
- armour: `slot, armour {kinetic, energy, chemical, dissonance}, evasion,
  heavy`
- ammo: `recharge_price` (energy cells only)
- implant / resonance / rig: `slot, tolerance, effects (dict of attribute
  or derived deltas), requires (archetype, standing), rig_slots,
  portable (default false)`. Only explicit portable rigs work while
  carried; implanted rigs require surgery.
- drug: `effects, duration, crash, addiction_window, addiction_doses`
- consumable: `effects, cooldown_class`
- drone: `health, weapon or tool, speed, sight`
- salvage: `grade`
- schematic: `output item/program id, inputs (salvage grade → count),
  skill_min, single_use (default false)`

Quality is a per-template selector, default `{kind: none, key: ""}` for
older local content. Kinds are `none`, `weapon_damage`, `armour`,
`implant_effect`, `drone_damage`, and `drone_effect`. `armour` names one
nonzero resistance in `key`; effect kinds name one permitted numeric
effect. Other kinds have an empty key. Validation rejects incompatible
blocks and protected effects (permissions, slots and durations). Shipped
templates explicitly declare their policy. Game design 8.4 defines the
shared calculation; trade and storage retain the instance's quality.

`salvage.json` declares grade weights for each numbered ring, the node
and unit bounds, harvest/craft seconds and respawn uptime seconds.
Commissioned Scour zones identify their ring with a `salvage_field`
object's `ring` parameter. Live `salvage_node` objects expose grade and
remaining units. Workshop objects declare `makes`: `any`, `rigs_programs`
or `chemical_melee` (including chemical-attack drones). Future
placements remain inactive until S25; S17
acceptance geography is explicitly a fixture.

S16 adds `grades.json` records `{id, grade, title, promotion}` for all
30 grades; thresholds remain the main design 3.4 formula. Its
`skills.json` records carry `{id, name, attribute, uses {action: gain},
maximum, daily_cap}` for the twelve game 3.3 lines. Their schedules are
validated against game 3.5; temporary modifiers never alter these rows.

### 1.8 NPC template (`npcs.json`)

`id, name, faction, grade, attributes, weapon, armour, behaviours[]
(with params), dialogue (talker id or null), vendor (inventory id or null),
loot[] (item, chance, count), xp, lore, presents, cover_name`.

`presents` (optional) is the class a caller sees: `civilian`, `warden`,
`security`, `service` or `hostile` (decision D-T8). It sets the NPC's
colour, figure and NEARBY class, never its rules. A disguised NPC sets
its cover: the plainclothes Warden presents `civilian`. Without it, the
class is derived from faction and behaviour (architecture 5.5.4).
`presents` is static content; the moment a disguised NPC acts against a
caller, the reveal to that caller is runtime state of the NPC instance
(architecture 5.5.4), never written back to the template.

`cover_name` is optional unless `presents` is set, when the validator
requires a non-empty printable name. Views and speech use it while
the NPC is covered, then use `name` after that caller's reveal. It is
ordinary authored text, not a class label: the plainclothes Warden on
Sodium Row shares `Sodium regular` with the real civilians there. The
true name and faction never form the covered display name. This is
presentation data; rules continue to read the true actor and faction. A
covered template must match an uncovered template that spawns in the
same zone in every presented channel: name, class and colour role,
behaviour kinds and anchoring, offered interactions, dialogue binding, and
loot, because a death leaves a cache only if there is loot to fill it.
The validator reports a content error for a mismatch. Hidden faction
and combat rules remain independent of that presentation match.

A spawner of a covered template names the group it poses as with
`poses_as`, the id of a spawner in the same zone whose template presents
the same `cover_name` and class. A covered, unarmed NPC reacts with that
group, both ways (game 5.5). The validator refuses a
covered, unarmed spawner without `poses_as`, or one that names a spawner
in another zone or with a different name or class.

An optional explicit `health` pool and embedded `attack` weapon block
support private training actors. `training` requires both and scopes
the actor to its server-assigned owner. Ordinary NPCs default to health
from attributes and authored equipment. Game 5.5's documented creature
and machine profiles may supply explicit health and embedded attacks.
Recovery quantities live in each character start's `recovery_items`
mapping. Hymn records
list `requires_one_of` implant IDs for tiers above one.

S11 behaviours include `wander` and `hunt` as well as the original kinds.
Patrol params hold `waypoints: [[x,y], ...]` and optional `bounce`; every
spawner validates these against its own map. `anchor: true` preserves a
named service attendant during dormancy; `hostile_all: true` is an explicit
unsafe threat rather than an inference from open ground. It targets
outsiders, not NPCs bound to the same local spawner crew (game 5.5).
Embedded health and attack also support the generic maintenance drone
from design 18.
`per_player` spawners require private training templates. Canonical NPC
template IDs are hyphenated slugs (`npc-wake-drone`); item IDs retain their
existing underscore format.

Spawner slots retain absolute UTC respawn deadlines and a monotonic actor
serial in `meta.npc_state`. NPC death writes its slot deadline atomically
with corpse goods. Ordinary live NPC positions/HP rebuild on process
restart; this does not replay dead slots before their saved deadline.
Mission ownership, willingness and restraint channels are live hooks for
S19, which owns persistence and objective failure/completion receipts.

### 1.9 Faction (`factions.json`)

`id, name, short, colour (palette role), hall (zone id), vat (zone id,
tile), recruiter (npc id), relations {faction id → H/N/A}, ranks[]
(standing threshold, title), vendor inventory id, contracts[]`.
`factions.json` also holds `asymmetries`, the unordered pairs whose
relation differs by direction; it must equal the set the matrix has.

S20 uses separately commissionable `faction_sites.json` records:
`id, faction, hall, vat (optional zone/tile), vendor (optional),
recruiter_zone (optional), schema`. This separates an active faction's
identity, ranks and relations from a hall that S25 has not built yet.
Shipped physical bindings use these sites; existing direct Faction
hall/vat/vendor fields remain compatible for fixtures, with duplicate
bindings rejected. Authoring sites may name future maps. Active sites
must resolve every reference and a protected vat object. Runtime service
lookup considers only active sites. A site does not grant membership.

The Wake Hall card desk's `params.recruiters` lists faction IDs available
for admission contact; a named talker resolves through `recruiter`.

S20 uses `progress.faction_cooldown_until` (absolute UTC seconds),
`faction_respawn` (`public`/`hall`), `faction_vat` (next-decant faction),
`faction_loan` and `lattice_charges.prg_residual_fragment`. Temporary loans
never enter `known_programs`. A Sable `faction_reservation` holds
`counter, item, until`; eligibility is rechecked at purchase. Daily use
lives on BBS identity at `receipts.faction_perks`, not on a character.
`receipts.marked_kills` maps victim BBS identity to the rolling 24-hour
reward deadline. These identity changes share the owning commerce write.

Private-core `hack_log` entries retain server-only `actor`, opaque
`receipt`, and `reported` fields with the existing time/item/unit fields.
Resident views never expose the actor. Reporting writes the once-only
flag and the attributed Wardens standing in the same transaction.
Historical entries without an attribution receipt remain readable.

`Factions.standing_patch(player, changes, mode)` prepares a source-owned
standing proposal. NPC/player outcomes and cut/report vectors are
explicit; S19 ordinary rewards propagate once. `Factions.preview`
accepts a player and perk faction, returning an immutable
`EventOffer(plan_id, text)` or no announced plan. S24 owns this provider
and consumes the saved `convoy_reservation` plan ID, expiry and notice;
reads do not roll, move or commit an event. `Factions.curfew(zone)` is
false until S24 binds its committed event state. S21 freezes due rent
through `before_membership_change` before changing eligibility.

### 1.10 Contract template (`contracts.json`)

`id, faction or "vesper", type (fetch, hack, escort, clear, plant,
survey), stages[], params (ranges and pools), reward (chits range,
explicit standing deltas, xp, item pool), min_grade, crew_scaling,
story (bool), season, chain (next id), branch_group, branch (this
outcome's key in the group), permit_scope, publication_options[],
evidence_assets[] (evidence ids), unlock_conditions[]`.

A stage is `id, verb, target {kind, ...}, input, completion,
receipt_key, retry, resolution`. Receipt keys are unique across all
contracts, as is each `(branch_group, branch)`.

**Local experiment pending adoption.** A street lead names a fixed
sign and directions. A lead for a core room can also list `shortcuts`,
one public terminal per zone. Show a shortcut in place of the
street route only while the caller has that exact terminal as
the disclosed jack. The runner must still reach the room. A freight
manifest continues to name the original street.

Each stage uses one of the six verbs, a resolved target and a completion
condition. Escort includes willing mission NPCs who wait at their assigned
source positions until recruited by an accepted worker; ordinary template
wandering does not scatter them. A withdrawn worker's follow assignment
is cleared when the live roster reconciles. Clear declares lethal
or subdue resolution. Inspect, carry, interact and wait are explicit
input actions; no text parser or answer matching. A stage declares its
failure/retry state and receipt key. Story bundles declare all required
maps, NPCs, dialogue, cores, items and season IDs before activation.

Planting consumes a mission-bound supplied item after a 3 s physical or
core procedure; a core plant adds 10 trace on start wherever trace
applies. Cancellation and failed writes retain the item. A missing
physical supply can be reissued at its earlier pickup, one carried
replacement per worker. An earlier mission item lift can supply another
original worker without replaying completed objectives. Benign linked
manual releases may reopen that supply route while the active worker
lacks the required item; this grants no future or hazardous control.
Mission NPCs may use a named zone object as their spawn origin, so a
future map resolves the authored location without provisional coordinates.

S19 adds `name`, `approach_label` and optional `approaches[]` of
`id, label, stages[]`; `stages` remains the default approach. Each
alternative has its own unique stage/receipt keys and the same frozen
reward. Stages add `label`, positive `quantity` (default one) and
`seconds` (authored interruptible channel duration, default zero),
`cost` (the visible action cost), optional typed `destination` for escort,
`requires_item` (a supplied bound item consumed by plant/delivery), and
`target_pool[]` of additional typed targets. Core-room targets can name
their exact `data` record. Optional `linked_control` binds a physical
release stage to a typed core control targeting the same object; either
verified route completes that stage. Scaled NPC/item counts may
reuse a template with distinct mission-owned subjects; finite spatial
targets are selected without replacement. The completion tags are
`carried, delivered, lifted, flipped, entered, arrived, defeated, subdued, planted,
observed, compared, recorded`, matched only against verified server facts.

Contracts may carry `mission_data[]` of mission-scoped `DataSpec` records.
A `silt_data` target names `sector`, `band` and one exact record from
that contract. It never names a generated cell, room or coordinate.
Only active contract content adds these sources to a matching band;
each copy occupies a visible non-riser cell. Source sites stay stable
across layouts, while receipt custody includes the mission stage and
attempt. Cash, programs and schematic unlocks remain contract rewards.

Rewards add `programs[]` of catalog program IDs. Learning, items, chits,
standing, XP and the contract receipt share one owning transaction.
All permanent acquisition sources use the same guard and record learned
IDs in `progress.program_acquisitions[season]` with `known_programs`.
Counter purchases and data lifts include that record in their payment
or source transaction. A rejected or failed write spends no payment or
source. Contract rewards evaluate their own committed standing vector
before acquisition; a previously known program does not block the rest
of a legitimate story reward. Membership changes do not revoke learning.
Publication options can carry their own scoped `permit`, whose optional
typed `binding` identifies its actual target; a publication
branch group may omit the fixed `branch` and uses the chosen option ID.
Permits default to `audience: personal`; an authored `public` audience
publishes a fixed branch's bounded route for the node. Its accepted
instance owns one expiry shared by all its worker payouts.
Fixed branches commit on confirmed acceptance; personal publication
branches commit at the choosing participant's final action.
Contract unlock condition `receipt GROUP` requires a paid story outcome
in that branch group; merely accepting a side is not settlement. Shared
continuations can therefore require either outcome without forcing the
opposite exclusive job. An opposite-branch veteran may help another
worker with zero new payout and no changed personal choice.
Stages may declare `window_seconds` and an earlier `retry_from` stage
ID. Progress stores its committed `started_at` UTC. Only the current
stage's window runs; failure restarts the declared checkpoint and clears
its later attempt receipts, preserving earlier completed stages. The
card discloses the window before the field leg begins.
#316 G1: a stage may carry `speech` with `speech_by` (an NPC template)
and a `receipt_line`. When a commit completes the stage, the player who
completed it gets the speech as that NPC's speech (the nearest such body,
named as the caller may know it), then the receipt line as a `place` line
marked as a receipt (terminal UI 2.5), then the commit's own notices
("Objective recorded.", "Contract complete."). Each is one line. For that
player, everything after the first line (the speech, else the receipt)
is paced: each follows the one before by its reading time
(`karst41.pace`). Until the last one's reading time ends, nothing else
lands in that player's log: their other lines wait. A danger or combat
line, or a reply to the player's own key, sends the remaining lines at
once, in order, and then follows them. Other players' chat, and their crew
invitations and job proposals, are never held either, but they release
nothing: they pass through and the remaining lines keep their timing.
Every other participant gets the receipt line and the notices at once,
without the speech.
`consequence` supplies the contract card's compact operational summary.

The living city experiment adds optional `post_route` to an ordinary
timed commission. This is permission to print the addresses in the
selected route before anyone signs. The author supplies the pitch, public
illustration, consequence and a final stage receipt. A story, event,
service, choice of approaches or personal publication cannot opt in.
Publish display names from the template only. No live condition at
the stop and no name behind a cover is on sale. Draw with the very
same offer, approach and roster size as acceptance. The preview has no
side effect. The timed copy quotes the final stage on the accepted job.
It leaves Done on the ordinary cleanup schedule. It grants no permanent
story entry, evidence, goods or additional standing.

Evidence records add `question` and `next_action`; acquisition stores the
verified location and UTC observation time separately from the source's
claim. Optional source prose grants no additional progress.
`related_objective` names the contract, while optional `related_stage`
narrows acquisition to one of its stages. Claimed author/date and the
accepted job's season stay separate from the verified acquisition time.

S19 mission NPCs use stable per-instance/stage/attempt/unit IDs. Their
frozen mission roster controls sight, collision and harm independently
of later live crew changes. Ordinary outsiders cannot consume or block
these private bodies. Defeat and restraint retire the unit in the same
source write that advances the objective; escort arrival does likewise.
Saved scene checkpoints retain surviving units' positions and condition.

The delivery desk is the endpoint of an escort. In the experiment
the crew can read the remaining agreements from the committed
mission record. This grants no knowledge of the couriers' positions.
After the last pickup, mark the receiving desk. An unclaimed courier
takes precedence over asking to take the lead from a teammate.

Couriers follow a willing leader around walls with the bounded NPC
route search. They cross on foot through public exits. With the leader
in reach of the receiving station, the last steps take them to the
counter. Only the original arrival write can retire a unit and advance
the job. Walking near the counter with an agreement is insufficient.

### 1.11 Dialogue (`dialogue/<npc>.json`)

One record per talker: `id, name, faction (or null), title, lines[],
offers[], barks[], terminal, machine_mind, schema`. Existing NPC templates
bind their `dialogue` to the record ID. Terminal objects bind the same
ID in `params.dialogue`; a terminal talker needs no separate actor.
Lattice cells may bind that terminal record through `dialogue`. The
viewing presence must occupy the cell; delivery uses the Lattice colour
role. Ninety-Nine's authored lines retain their `//99` suffix.

**Local experiment only, pending adoption.** An offer can carry the
caller's question, a single follow-up page, or a keepsake. A saved
`tell` can satisfy a condition on another page. Show an answer as
remembered only after a successful transaction. The lobby stitch
opt-in in game §13.4 publishes only the three counts. A control can
carry a fixed list of sign messages. Its marquee connects each plate
to one public illustration and the shopfronts to light. Keep the
chosen words in the timed effect. A talker can answer the words in
sight with `sign_reads PLATE` (write a space as an underscore). A
floor sign with `focus` requires the current E target to be that
fixture or exit, or a person in direct sight with that public
name. `after_meeting` on a sign requires the named dialogue in
the caller's own meeting record. Opening the conversation is
enough, even before signing. Neither field grants reach. See
[experimental decisions](../experiment/adoption.md).

A public terminal voice can carry a `receiver` for a Lattice call.
Use a fixed two-size view of the place the voice serves, without
fields, a cutout or people from the street. A reply with a print
takes precedence. No reach, change of address or broadcast goes
with the picture.

A street with a public tram can have one or two `rounds` entries
on its look, with up to eight stops in all. Each `worker` is an
unarmed, uncovered member of staff with dialogue and a platform
patrol. The `posts` are pairs of sign text and instructions. They
must follow the worker's visible actions at public stops, in patrol
order. A sign has its own name, distinct from the ordinary
directory. Optional `between` names two pairs of talker and reply
for recognising the worker after the first exchange and before
the second. The sheet itself knows no personal facts.

Under the same proposal, a human dialogue line or a speech line in
the Wake script can set `call_name`. The two strings stay literal.
Only the caller sees their settled name, followed by a stop, a space
and the line. An unsigned body hears just the line. Allow for all 24
cells when checking the layout. Neither a bark nor a machine speaks
the greeting. A conversation stores the same unexpanded page text in
`heard_lines` as before.

Lines are ordered records: `id, text (at most 200 characters), when[]`
(closed condition strings), `tag (CUST, TEN, or null), required`. The
first eligible line wins, subject only to game 13.4's optional opposing
voice weighting. The last line has no conditions and supplies an
unskippable fallback. Required instructions, costs, warnings and clues
must use `required: true`. Machine-mind records retain both voice tags;
their lines never resolve the identity question.

**Experimental branch.** A `tell` is a question with a durable reply.
Record only the speaker and reply keys in the character's
`progress.told`. Optionally, a terminal names three explicit
`stitches` in row order. Exactly these three tell offers must each
require all three replies to be absent. An observation can refer to
the board by local object ID (`quilt`). See game §13.4 and architecture
§5.5.4. Other experimental offer fields and their uses are recorded
in [the change log](../experiment/changes.md).

Offers are `kind (contract, vendor, service, recruit, travel, ask, tell, read,
forecast), label, hotkey, ref, when[]`, and `asks` for an ask. A **read**
offer (S48c2) opens the text assets `<ref>-1`, `<ref>-2`, ... as pages. A
**forecast** offer (#316) sells the city's next event read at the price the
vendor `ref`'s rules give, and the talker answers it with its
`forecast-plan`, `forecast-quiet` or `forecast-held` line. Hotkeys are
unique single characters; Esc/B always leaves. Showing a line or offer
grants nothing. The selected hotkey dispatches to the owning subsystem and
its live eligibility checks. Service references resolve either a work-order
node or a vendor with a clinic; both retain the owning system's normal
counter/board checks.

An **ask** offer (S44) is a question the player can put to the talker.
`asks` is the player's question (at most 200 characters, and it fits the
talk page as a line does). `ref` names one of the same talker's lines,
which holds the answer. That line is never picked by ordinary line
selection, and it cannot be the fallback line. Choosing the offer logs the
question as the caller's speech, then the talker says the answer as speech,
and the answer replaces the page's line. The offer stays listed and grants
nothing.

**Experiment.** Questions have distinct hotkeys. A public character's
`ask` or `tell` offer may set `narrated` when the answer describes
a gesture. The caller still speaks. The reply uses the same private
system log as an inspected object. A quoted line leaves the visible
log only while the whole reply is on the page, matched by its
delivery ID. The scrollback copy stays.

Barks are `text, weight (positive integer), min_interval_seconds
(positive integer, default 90)`. P8's single ambient emitter uses a
derived per-zone RNG and supplied ticks (architecture 5.5.3), emits only
with a viewer within six tiles, and suppresses the talker's barks while
anyone is interacting (game 13.4). S27 authors the records and pure
scheduler; it does not install an independent emission loop.

The closed condition set and terminal delivery are specified in
"Dialogue system notes" in `docs/world/04-dramatis-personae.md`.
The experimental `met TALKER` and `not_met TALKER` read the same set of
meetings as `first_meeting`. The speaker may refer to another encounter
on this character's record. Seeing a face, hearing a bark or having a
crew member meet someone adds nothing. On pages with mutually
exclusive options the eight-row check can split once on a named
meeting, as well as splitting on naming and one exact reply pair.
Hotkeys remain distinct across all branches.
Conditions read the viewing player's committed facts. An unset
`legal_at` means Wake regardless of grade, so `is_wake` includes Signatories. Contract stage numbers match
the engine's zero-based index. Historical choices read settled Chronicle
records; actor placement or another crew's recent outcome grants none.
Tags and internal facts never enter a client menu or journal.
Records marked `machine_mind` are scripted encounter line banks, excluded
from ordinary actor, object and cell contacts. S26 consumes each required
finale voice explicitly; first-match talker selection is not a substitute
for the two guaranteed registers.

Neutral story proposals record the server-validated `broker: vesper`.
Accepted instances retain it in their durable `runtime.broker` field.
The live Tin Halo contact and each participant's faction relation to the
giver are checked at proposal and start. Only relation H permits the
giver-standing waiver; no client flag waives prerequisites. Completed
stories can use that neutral turn-in counter without changing the
commissioning faction (game 9.1).
S26 supplies `Core.dialogue.season_facts(player)` with committed stage,
balance and Chronicle choices; the default exposes no settled outcome.

### 1.12 Event template (`events.json`)

`id, name, where (zone ids or sector ids), duration, cooldown, weight,
basis (wall or uptime), effects[] (typed), variants[] (id, effects[]),
announce (asset ids: start, mid, end), route (optional route id),
selection (all or one; default all)`.
`one` selects the actual place before commitment, as for a Ring-fall
ring; it never changes the scope when a forecast is read. Route waypoints
also reserve their physical zones.
An effect is `type (hazard, spawn_multiplier, entry_restriction,
ice_variant, salvage, route_hold, price_modifier, reveal, cache,
npc_spawn, relay_pause, heat_multiplier, ability_magnitude, key_drop,
event_contract, convoy_route), zone,
region, sector, warning_seconds, exits_closed[] ("zone/exit"), params`. Routes (`routes.json`): `id, waypoints[] (zone id,
tile), speed`, used by the Convoy event's NPC crew.

### 1.13 Season definition (`seasons/<n>.json`)

`number, title, depth_target, contribution weights, level (zone id,
sector id), phases[] (expedition checkpoint ids), finale_choices[] (id,
label, chronicle asset, balance delta, standing, condition),
finale_lines[] (text asset, tag, guaranteed; one guaranteed line per
voice), relations_override[] (faction a, faction b, value), story
contract chains[]`.

### 1.14 Text asset (`text/<id>.md` or `.txt`)

Found texts, briefing scripts, MOTDs, item descriptions. Plain text or
minimal markup the client knows how to colour.

### 1.15 Art asset (`art/<id>.ans`)

ANSI art blocks with a JSON sidecar: `width, height, min_tier, palette
variants`. See `04-assets.md`.

### 1.16 Evidence record (`evidence.json`)

`id, asset (text asset), observation, source, claim, related_objective
(contract id)`. What a journal record shows when acquired; the source's
claim is a separate field, never the finding (`04-assets.md` §9).

### 1.17 Service node template (`services.json`)

`id, name, zone, core, target_objects[] (object ids in the zone),
allocations[]` with exactly one `common` and one `reserve` allocation,
each `id, label, effects[]` (event effect records). Live state is the
`ServiceNode` of §2.13.

Relay Zero's reserve credential binds the contract-permission
`lat-relay-zero/worker_return` control to the optional
`oldworks-main/relay-zero-workers-gate` door. The ordinary public
`relay_open` keeps its relay-capture binding (game 7.5/7.7).

### 1.18 Vendor and hymn tables (`vendors.json`, `hymns.json`)

Vendor: `id, name, tier (list, member, restricted), stock[] (item,
standing), faction, zone`. Hymn: `id, name, kind (hymn, dissonance),
tier, cast_seconds, cooldown_seconds, effect, description`.

In the local experiment a hymn can also carry a `refrain` and
`score`. Both or neither. Two nonblank lines of at most 38 cells
give the call and its answer. The tune is 16 places on a five-line
staff. Use 1 for the bottom line, 5 for the top, 0 for a rest.
At least one note. The page carries only the chosen tune. It has
no bearing on timing, strength or access.

S12 vendor records also name `object_id`, optional acquisition faction
and archetype gates, price/salvage multipliers, and daily rotation. Stock
rows can narrow faction/archetype access and set a price multiplier.
Program stock refers to `programs.json`; physical stock refers to items.
#316 G4: a stock row may carry `purchase_line` (one line of text) and
`purchase_by` (an NPC template). When a purchase of that row commits, the
buyer alone gets the line once, after the purchase's own line: as
`purchase_by`'s speech (the nearest such body, named as the buyer may
know it), or, without `purchase_by`, as narration (a place line). A
refused or failed purchase logs nothing. The line is a reply to the
buyer's own key, so it is not paced.
S16 adds optional `clinic: sablier | black`. This declares surgery at the
vendor's actual local counter; only Sablier offers detox. Clinic purchase
and installation use the clinic's disclosed 8.5 tariff, while ordinary
counter purchases remain carried, uninstalled items.
Before S20, existing S07 recruiter IDs identify pricing affiliations and
grant no faction membership. An authoring-bundle vendor never opens a
counter. S25 owns activation of the staged `s25-commerce` members.

### 1.19 Bundle (`bundles/<id>.json`)

`id, status (active, authoring), depends[] (bundle ids), members {kind →
ids}`. Content no bundle lists is base content and always active. A
record in an `authoring` bundle may hold unresolved references; active
content may reference only content that exists and is itself active,
and an active bundle depends only on active bundles.

### 1.20 Character starts and recruiter cards

`starts.json`: `id` (archetype), `items` (template ID to quantity),
`equipment` and `implants` (slot to granted template), `programs`, `hymns`,
`rig_slots`. The validator resolves all grants and rejects equipment that
the start does not grant. These records carry no equipment or combat
execution; the consuming slices supply those systems.

`wake_cards.json`: `id` (card ID), `name`, `pitch` (text asset),
`pitch_short` (text asset), optional `faction` (the actual faction ID;
old fixtures default to the card ID). `pitch_short` is the recruiter's
own short speech, not `pitch` cut down. The server chooses between them
when it builds the card menu's detail, from the frame size it already
has: `pitch` when it fits the card detail area, otherwise `pitch_short`.
No protocol field is added. A resize re-renders the menu and chooses
again, with nothing saved. Neither text is ever cut on screen.
"Fits" means that the text, wrapped at the card detail width, takes no
more lines than the card detail area has rows. Both values come from
`layout.py`, the one source for the server, the renderer and the
validator. At 80 columns the detail width is 66. The validator rejects
a card that has no `pitch_short`, whose `pitch_short` does not fit the
card detail area at 80x24, or whose `pitch` does not fit it at 132x50.
Every shipped card and fixture gains a `pitch_short` in the same change
(#242).
The `red-sable` card maps to `sable`. Existing standing under a card-only
alias moves once to its faction key, combining and clamping at -100/100.
The eight introductions (nine once the Lamp Compact is built, planned, #90) set standing, not membership. They do not
activate incomplete faction content or handlers.

### 1.21 Themes and looks (`themes.json`, `looks/<zone-id>.json`)

The presentation layer (decision D3, 2026-10-28): how places look. It is
presentation only; what a caller may be shown without sight (`charted`,
`public`) is zone data (1.1). No rule reads it (architecture 5.5.6),
and removing every look changes no rule and no non-presentation view
field.

`themes.json` maps a theme id to `{ground_bg, ground_fg, texture,
wall_bg, wall_fg, luma, pattern}`: palette roles for the ground and wall
faces, the ground grain (`texture`, characters picked per tile by a
stable hash; a space is bare ground), `luma` (`dark` or `light`; light
grounds use `_light` people roles) and `pattern` (`grain` or `rings`).
A theme has values per tier through its roles; content never names a
colour directly.

A look, one per zone, keyed by zone id:

| Field | Type | Notes |
|---|---|---|
| theme | theme id | the zone's base theme |
| regions | list of `{theme, rect}` or `{theme, circle}` | areas lit differently: a lamp pool, an alley; later regions win |
| signs | list of `{at, text, role}` | lettering on wall faces, left to right from `at`; every letter on a wall tile |
| marks | list of `{role, at, text}` or `{role, line, glyph}` | paint on plain floor: words, lane lines, arrows |
| glints | list of Tile | water cells that catch the light (`glint_role`); on water only |
| names | tile id to text | what a tile is here (`cover-2`: `barrels`), used by HERE |
| ambient | list of text | the place's ambient lines (UI 2.5; voice rules apply) |

**Local experiment only.** A look's optional `sights` maps an
undisguised street drone template to three distinct public drawings
and one short `lost` line. The line fits 66 printable cells. Each
of `level`, `retreat` and `cornered` is an unlettered `sight-`
picture in two sizes, 20 by 8 and 20 by 4, with up to 24 inks.
The current target can supply one drawing to this viewer. No new
actor attribute, clock or saved state.

Places (named parts of a zone with a fixed camera) and scenes (lights
and set pieces at eye level) are drafts for the scene track (V3, issue
#68) and not part of this record yet.

Validator rules: every theme and role exists; region shapes are one of
`rect` or `circle`; signs stay on wall tiles and use dressing letters
only; marks lie on plain floor; glints lie on water; no look glyph is a
rule glyph (UI 2.2); 16-colour backgrounds are 0-7; ambient lines follow
the voice rules (no em-dash, at most 200 characters, no real or
other-fiction names).

A space in a floor mark must not border a wall in the four cardinal
directions: UI 2.2 forces grain there. The validator names the offending
space cell; non-space letters beside walls and spaces away from walls
remain legal.

---

## 2. Persistent state (SQLite)

### 2.1 Player

| Field | Notes |
|---|---|
| id | `<origin>:player:<n>` |
| bbs_user_id, bbs_handle | from `door_info.json`; user id is the identity key, handle is display |
| name | character name |
| archetype | |
| attributes {frame, nerve, cortex, resonance, vitals} | |
| skills {12 lines} | |
| grade, xp | |
| health, stamina, shock | saved at logout |
| chits_hand, chits_bank | |
| faction, standing {faction id → int}, marked_until, warden_heat_until | |
| truce_marked_until, keeper_answer {keeper, zone, until} | a truce-breaking Mark's own expiry, and a truce keeper's stored answer behind `hunted` (S44, game design 5.5 and 7.3); UTC, survive restart, any death clears the answer |
| zone, tile, facing | last position; sleeper rule applied at logout |
| implants {slot → item instance id} | |
| equipment {slots} | |
| inventory[] | item instance ids; `secured` flags |
| rig {slots[] → program ids} | |
| drugs_active[], dependencies[] | |
| apartment_id | nullable |
| crew_id | live only, not persisted; persisted once lasting crews (game design §10.1, planned, #125) are built |
| settings | keymap variant, palette, sitrep visibility, log verbosity |
| stats | kills, deaths, runs, contributions, relays; per season |
| clone_debt, recovery_kit_id, listened_enabled | debt survives decant; calibration is reversible |
| created_at, last_seen_at, legal_at | legal_at is stamped once, when 90 calendar days have passed since the identity's first_decanted_at, with the value first_decanted_at + 90 days even if first observed later (for example at the next login); it is never pre-computed and has no grade shortcut (game design §3.4). Signatory is derived (grade ≥ 5), not stored. Renting and joining check `grade ≥ 5 or legal_at is not None`. A legal_at already stamped under the old grade 5 rule stays: legal status is never removed (bible §8.1). |
| name_key | NFC-normalized Unicode casefold; unique per origin |
| progress | unspent points, learned programs/hymns, seen zones, compressed terrain memory, offline timestamp |

The identity record, keyed by BBS user ID within the world's origin,
stores `first_decanted_at`, `legal_at`, receipts, carried clone debt and
resumable Wake progress. Character deletion removes its items and row,
and retains this record. Lease days use the identity's first decant;
character `created_at` is its own creation time. The world setting
`character_cap` defaults to one; raising it exposes an owned-character
selection menu on login. Only one body per identity is connected at once.

**Local experiment only, pending adoption.** New answers, the order
of prints, writing on paid slips and freight signatures live with
the character in `progress`. A position in the order list cannot
grant a print. A paper shown from a copy requires the original
source and the character's copy record. These facts are private.
The account's ninety-day clock is independent.

A story contract may have ordered `personal_lines`. Each has an ID, a
speaker, a list of that speaker's recorded replies, a paragraph number
(counting from one) and a replacement line. At payment the first match
for this worker goes into `progress.pay_lines`, one line ID per story
job. Reading a paid slip looks up that ID on that job. Older slips or
missing lines use the original words. No other reader gets this line
through the claim or the proposal.

Remembered terrain stores a visibility bitmap (20,000 bits for a 200x100
zone), a tile-ID legend and the last-seen indices, compressed together in
a base64 blob in `progress`. It retains old terrain rather than revealing
current hidden geometry. A changed map extent invalidates its old bitmap.

### 2.2 Item instance

`id, template, owner (player id, cache id, apartment id, vendor id, or
null for world drop), quality (0.85–1.15), ammo, charges, secured, stack,
created_at`.

S16 adds optional integer `health` for a drone's current condition. New
drone instances start at their template maximum; old records without the
field represent unused hardware. Deployment removes the same owned item
from carried inventory and records its actor in `progress.drones` with
zone, tile, mode and target. Recall restores that instance with its
current health and quality. Item JSON stores the additive field without
a SQLite column migration. Destruction removes the item and deployment
record together; destroying equipment does not defeat its controller
for PvP XP.

S18 adds `key_for` (nullable tenancy ID) and `key_tier` (0 for non-keys,
1-3 for an issued apartment key). Only the server issues these fields;
the generic `key_apartment` template has fixed quality and no resale.
They persist in item JSON without a column migration. A key grants no
resident identity, storage, safe, bed, terminal or bank permission.

`bound` defaults false. Recovery and service-job producers set it for
goods that cannot be sold, dropped, transferred or fabricated. S12
enforces the transfer boundary; S10/S19 own those grants. SQLite world
items also carry optional `mission` (instance ID) and `mission_stage`
(stage/attempt). These supplies never merge across jobs. Only their
own objective can consume them; withdrawal, expiry and a completed
turn-in remove obsolete supplies and inventory references together.
The fields stay in the existing item JSON; there is no schema migration.

SQLite world
schema 3 adds `vendor_budgets` (counter ID, UTC hour, remaining chits)
and `caches` (zone, tile, item IDs, expiry); item ownership and player
balances commit with these records in one transaction.

S10 adds cache victim/killer IDs and a first-recovery deadline. Clone
charge, identity debt and item transfer settle in that same transaction.
`progress.combat` holds durable down/dead phase and a UTC deadline;
combat cooldowns and temporary effects keep UTC expiries for reconnect
and restart. A zero stack is permitted only for an exhausted rechargeable
ammo container; the container remains carried until refilled or removed.

### 2.3 Apartment

`id, owner player id, zone, door object id, rent_paid_until, storage[] (item
instance ids), safe_chits, core_tier, last_hacked_at, hack_log[],
theft_receipts[], vestibule_access_until`.

S18 joins these fields to S15's existing `meta.interlock_state.apartments`
record (`resident`, `tier`, `door`, `hardware`, `light`, `sector`, `cell`).
It adds `class_id, unit, lapsed_since, lock_tier, safe_chits` and a unique
tenancy ID; a later resident never inherits an earlier private core.
`housing_serial` never reuses tenancy IDs. `unit_hacks[unit]` retains the
physical apartment's rolling theft watermark across surrender and
signing. `vestibule_access_until` maps visitor player IDs to UTC
deadlines. Invoices contain `{due, amount}`; `invoice` freezes the next
unpaid quote, and `last_invoice` records the most recent paid quote.
`impounds` are protected per-player item receipts with a per-item fee and
free chits. Rental payment, item ownership, safe, core and eviction state
commit in the same commerce transaction. Game design 8.7 defines stored
protection and carried protection as separate destination capacities.
Ownership strings are `apartment:<tenancy>` and `impound:<player>`;
`impounds[player]` holds `{items: {item_id: {fee}}, chits}`. S23 appends
fee-free market deliveries using the same proposal and item instances.
Character deletion releases its lease, core and impounded goods through
resumable cleanup after the deletion is durable.

### 2.4 Relay state

`relays_state` is atomic meta beside the interlock and player records.
It contains ownership rows (`relay id, faction or null, captured_at,
captured_by, paid_until, ownership history`), faction influence/treasury
with integer fractional remainders, rolling identity/relay capture
receipts, positive daily-share identity receipts, and committed capture
facts. A capture fact records its season, actual holder, verified
participants, paid participants, old/new faction and UTC completion.
An administrative ownership edit creates no individual capture fact.

Live claims contain an original holder, faction, explicit supporting
runners, elapsed unpaused ticks and completed core-opening facts. Claims
are physical channels, aborted by restart; offline time cannot complete
them. A `relay_open` procedure carries its original claim ID through the
durable interlock write. Successful runner facts survive disconnect for
that claim. Live crew membership never substitutes for this roster.

### 2.5 Faction state

`faction id, treasury, influence (season), depth_contributed (season)`.

### 2.6 Market

`listing id, seller, item instance, price, buyout, expires_at, bids[]`;
`bounty id, poster, target player id, chits, expires_at, claimed_by`.

Listings retain status, creation/closure times, the winning player and
sale price, plus an immutable item snapshot for historical details.
Bids retain their listing, bidder, amount, time and held/outbid/refunded/
won status; only the current held bid is escrowed. Serial allocation,
changed market rows, bank patches, item ownership, personal impound and Kestrel
treasury commit in one commerce source transaction. A failed source
publishes none of them. Closed rows make expiry and death claims
idempotent across restart. Market fees increase treasury, not influence.

Purchased market deliveries carry `source: market` on the
existing fee-zero impound entry. An accessible terminal can collect
those entries; the Kestrel bank retains its existing full impound access.
No second collection store is introduced. Item instance IDs, quality,
ammo, charges and drone condition survive every transition.
Unsold returns restore the seller's inventory, accepting any resulting
overweight state instead of creating free permanent storage.

Confirmed retirement first commits auction cancellation, bid releases,
and refunds of bounties posted by or targeting that character. Its own
market items return to its inventory before deletion, so a crash between
the release and deletion keeps them recoverable. Other participants'
escrow is refunded once. The existing character deletion then proceeds.

### 2.7 Contracts

`contract instance id, template, player or crew, params (resolved),
progress, state (offered, active, complete, failed, turned_in),
expires_at, frozen_roster[], branch_group, stage_receipts[], permits[],
publication, reward_receipt`. One claim per eligible identity, atomically.
Story jobs have no overall expiry; bounded field steps may be retried.

S19 records each accepted participant's character/BBS identity, grade,
archetype and reward/helper role. Each resolved stage retains its target
quotas, attempt number and distinct subject/action receipts. Retries keep
the accepted terms and completed earlier stages; stale attempt facts
cannot advance a replacement actor. Withdrawal is personal. Claim,
branch and completed-template receipts survive restart; a previously
rewarded helper cannot earn another story payout through a new crew.

### 2.8 Season and chronicle

`season number, started_at, depth_target, depth, level_open_since,
status (active, settled, archived), contribution_receipts[], ended_at,
leaderboard snapshot, settlement_id, winning_choice or null,
balance_before, balance_after, public_modifiers[]`.

`Ballot`: `origin, bbs_user_id, season, expedition_id, choice,
consenting_name or null, accepted_at, reward_receipt`. Unique on origin,
BBS identity and season, independent of character and crew changes.

`ChronicleEntry`: `season, kind (expedition, vote, settlement), source,
asset_id, rendered_text, at, settlement_id`. Expedition accounts are
attributed reports; only settlement changes public routes and balance.

### 2.9 Core state

`core id, offline_until, controls {control id → state, reset_at},
data {data id → generation, remaining uptime, receipt, availability},
owner_faction (from relay)`. Street locks are identity/core UTC deadlines,
distinct from global offline state. Shared source availability, reward
and receipt commit in one storage transaction. Persist Silt descent
nonces before publication and contribution source uptime across restart.

S15 persists interlock records in world meta: independent control effects
with source core/control/revision, initiating player, start and UTC reset
deadlines; live owner assignments; per-core offline deadlines; per-platform
hold/immunity deadlines; and apartment storage IDs, the shared rolling
24-hour theft receipt, and at most 20 dated intrusion records. A flip,
power cut or theft commits before publication. Cuts save all affected
players' shock with the offline deadline; theft saves the transferred unit
with its apartment receipt. Rebuild composes surviving layers against
current content rather than restoring an old zone snapshot. An expired
layer cannot erase an event or another controller's newer layer.


### 2.10 Admin

`bans (bbs user id, reason, until)`, `mutes`, `audit log (actor, action,
target, at)`, `reports (reporter, target, text, at)`.

### 2.11 World meta

`schema version, origin id, created_at, season pointer, event cooldowns,
rng seeds per zone, balance (-3..+3), committed_event_plans[],
next_event_roll_at, season_modifiers[]`.

### 2.12 Evidence and receipts

`JournalRecord`: `player, evidence_id, observed_at, location,
observation, source, claim, confidence_label, related_objective,
publication_state`. Confidence labels describe source status, never an
omniscient truth score. Journals hold no unseen maps or private ballots.

**Experiment.** A character can keep one `progress.journal_latest`
pair of page ID and UTC timestamp. Save it with the most recent print
or personal text copy. On opening the book, compare that page with
the dates on the character's evidence and last decant bill. This
chooses an initial page among the papers already in the book. Ignore
a missing page. Older saves need no migration.

`ActionReceipt`: `id, identity, scope, action_key, accepted_revision,
result, rewards, committed_at`. A uniqueness constraint covers branch,
contribution, theft, daily perk and settlement claims. Retry returns the
same result. Journal, reward and authoritative state commit together.

### 2.13 Work order and service node

`ServiceNode`: `id, zone, core, target_objects[], state (normal, fault,
repairing, allocated), revision, next_fault_uptime, fault_expires,
order_id, allocation, allocation_expires, authored_route_variants[]`.

`WorkOrder`: `id, service_node, roster[], reserved_until, stage,
supplied_bound_items[], completed_actions[], allocation_vote,
reward_receipts[]`. The reserving player chooses the disclosed
allocation; the frozen roster sees it before accepting and shares the
reward. Explicit withdrawal of the whole roster releases the reservation.
A disconnect preserves progress until the original UTC deadline. No
inventory supplies or money may be consumed twice on an interrupted step.

`ServiceNodeTemplate.contract` names a repeatable `service` contract:
neither story nor crew-scaled, outside the three generated-job slots.
Its accepted offer carries the reservation deadline. `normal_effects`
and `fault_effects` are separate from the two allocation effect sets.
Effects declare `audience: public|workers`; changed public geometry is
visible to everyone, while reserved cache access, credentials and worker
discounts remain scoped to the frozen roster. Each layer retains its
owner, so service expiry cannot undo an event or independent control.
Allocations add `detail`; services add `safe_return` and `fault_label`
for the consent card. A reveal/credential effect uses its typed `binding`
for the actual core control. Published patrols read the current local
NPC/ICE route, never player locations or an independent simulation roll.
Ordinary service geometry is the authored base map; fault/allocation
layers own only their bounded changes.

`VendorBudget` retains `spent` independently of its current
`limit` and nonnegative `remaining`. Storage joins `vendor_budget_state`
meta to the existing budget rows in the owning commerce transaction.
Legacy rows derive ordinary spending from their remaining balance;
there is no SQL column or schema-version change.
`refilled_at` records the last consumed UTC boundary: ordinarily an hour,
or a half-hour while Depot's holder supplies the counter's faction. Losing
that benefit cannot refill an already consumed boundary. Service cap
changes retain spending independently of this schedule.

### 2.14 Expedition

`id, season, roster[], origin_instance, seed, checkpoint, phase,
completed_objectives[], decision_receipts[], empty_since, status`.
Roster locks at entry. Ordinary crew leadership never changes it.
Checkpoint recovery rebuilds mission hazards and places participants at
safe entry; it does not replay rewards. The FIFO entry queue is live,
while admitted expeditions and personal decisions are persistent.

### 2.15 Committed event plan

`id, template, where, announced_at, starts_at, ends_at, seed,
variant_ids[], state (planned, active, complete, cancelled), revision,
cancel_reason, reward_receipts[], milestones[], allocations, forced`.
`allocations` retains seeded sites and source bindings; `milestones`
records warning/midpoint delivery separately from reward receipts.
Event-only contract templates have `event_only: true`. Their committed
offers carry `event_plan`; acceptance freezes that source and the event
objective deadline into the instance. Completion starts the ordinary
one-hour turn-in window. Ordinary board rolls exclude these templates.
Distinct BBS identities can accept the same public event offer; a saved
Route Master reservation never removes it from another caller's board.
Forecasts read this record, never an
independent random roll. Persist both planned and active schedules.
Timers declare wall-time or uptime basis per game design section 12;
restart reconciles expired effects before sessions receive a view.

---

## 3. Live simulation state (memory only)

### 3.1 Actor

The common base for players, NPCs, and drones in a zone.

`id, kind (player, npc, drone), zone, x, y, facing, health, stamina,
shock, cooldowns {key → until tick}, effects[] (buff/debuff with expiry),
target id, stance (normal, stealth, jacked, down, dead, sleeper), faction,
marked, visible_to (computed), behaviour state (NPCs), owner (drones)`.

### 3.2 Zone instance

`zone id (+ instance suffix for Blacksite), actors {}, objects {} with
live state (door open, terminal in use, relay progress), caches {},
salvage nodes {}, event effects[], rng, tick, listeners (session ids)`.

### 3.3 Presence (a jacked-in runner)

`player id, sector, cell, core (nullable), room (nullable), instance,
integrity, trace, rig slots with cooldowns, effects[], visible_to,
cast, escape, hit serial, NPC-risk consent`. Disconnected nonpublic
presences retain their exact physical actor through bounded escape;
reconnect must not create or move a second body. Maintenance shutdown
preserves durable player/source state without inventing feedback hits.

### 3.4 Core instance

`core id, rooms with live ICE instances {id, template, integrity, state,
target}, data taken flags, control states, presences[]`.

### 3.5 Silt instance

`id, participant presence IDs[], seed, graph, depth, residual
encounters, contributions found, chorister_phase, scan_cooldowns`.
A solo descent has one participant. Joining crew members must enter the
same instance through its entrance; remote beacons do not grant sight.

### 3.6 Session

`session id, player id, transport info from door_info (width, height,
colour depth, node name), subscribed zone or sector, input queue, last
input tick, rate counters, pending prompts, view revision`.

### 3.7 Crew

`id, leader, members[], invites[], loot mode, beacon target, chat`.

S22 IDs carry a per-service-boot namespace, supplied by the owning
adapter, so a later crew cannot inherit a prior live ID. S22 stores the
live member tuple in joining order; promotion changes only the leader.
Invitations hold `id, inviter, target, crew_id, until_tick`.
An uncrewed inviter has no crew record until one invite is accepted.
A beacon records both its Operator and its target, so either leaving
clears it. A frozen per-drop offer holds its roster, assigned character,
mode, ten-second deadline and rotation version. Only a committed drop
advances that version; a rejected storage write cannot consume a turn.
These drop entitlements do not persist live social crew membership or
replace an expedition's independent, durable consenting roster.

Lasting crews (game design §10.1, planned, #125) replace this live-only
record once built: the crew gains a persisted `name`, members with join
times and last-login times, offline invitations with an absolute UTC
expiry instead of `until_tick`, up to 20 notes, and handoff offers with
their escrowed items and paused job expiry. Until then this section
stands.

Cache offers retain the victim's independent recovery right and use an
absolute UTC deadline when persisted. Shared core-data offers key on the
stable source unit and generation, not the current menu or crew mode.
Identity/mission data stays personal. Recipient XP and identity caps join
the source transaction through secondary player/identity patches; only
after a successful commit may a crew XP line be published.

### 3.8 Event instance

`committed_plan_id, template, started_at, ends_at, where, state,
effect_layers[], warning_deadlines`. No fresh random schedule on restart.

---

## 4. Derived view models (server → client)

Defined precisely in `02-architecture.md` §5. Summary of shapes:

- `ZoneView`: viewport rectangle, visible tiles (glyph id per cell),
  visible actors (id, glyph, colour role, name if targeted or in crew,
  stance), visible objects, own status block, target block, nearby list,
  crew list, event banner.
- `LatticeView`: sector cell graph in view range, presences, own
  integrity and trace, rig slots with cooldowns, current room contents
  (data, controls, ICE with integrity bars).
- `MenuView`: a modal list or form (inventory, vendor, market, contract
  board, character sheet, crew, sitrep, settings, dialogue).
- `LogLine`: channel, text, colour role, timestamp.
- `Prompt`: single-key or line prompt with label.

---

## 5. Invariants a test suite must hold

- A player has exactly one physical actor while connected and at most
  one Lattice presence. Jacking leaves the physical actor at its terminal;
  it never duplicates, moves or deletes that body.
- Chits never go negative; banked chits are untouched by death.
- Secured inventory never appears in a corpse cache.
- Every control in every core resolves to an existing zone object at
  content load, and every core's hardware tile is a `hardware` object.
- Every exit resolves to an existing target zone and passable tile.
- Every faction relation is defined for every pair, and the intended
  asymmetries are exactly the ones listed in the faction data file.
- Every text and art asset referenced by content exists at load.
- Entity IDs carry the origin prefix; two worlds with different origins
  have disjoint instance ID spaces.

- Safe-body harm checks apply at action acceptance and effect delivery,
  with indirect actions attributed to their initiator. Risky NPC-core
  black ICE uses the explicit opt-in exception, never player damage.
- Every completed objective, contribution and ballot has one receipt;
  resends, death, reconnect and a different crew cannot duplicate it.
- Essential clinic, public uplink and outward escape remain reachable in
  every control, service and event state, including stacked modifiers.
- Expiry, ownership and season layers do not overwrite each other's
  baseline. No apartment control exposes storage or impounded items.
- A season settlement runs once; a tie applies no world or balance delta.
