# Karst 41 — Asset Manifest

Everything that must exist for the game to ship, grouped by kind, with
where it is authored, who is expected to make it, and which slice
consumes it. "Written" means the asset already exists as prose in
`docs/world/` and the slice converts it into the content format;
"to build" means nobody has made it yet.

Model and tool recommendations use the labels in
`docs/plan/00-roadmap.md` §3.

**Local experiment only, pending adoption.** The opening has original
terminal art in the content pack. See [the working compositions and
their sources](../experiment/art-direction.md). The PNG files in the
review notes are evidence. The door draws every cell from the public
art and the caller's own view.

A canopy illustrates the exterior of a charted, signed opening. The
rectangle inside stays off the public chart. A shop has no exit in
that rectangle or its frame. A vestibule can have one threshold on
the frame, on a signed public route shared with another door to the
same room. No apartment, hidden door or private interior qualifies.
First sight of any tile inside lifts the picture, even on recall.
The picture itself does not depend on the contents of the room.

The Halo carries a pair of pendant lamps and seven drawings at the
back tables. A zone may have one unlettered pair in a 20 by 28 strip
(20 by 20 compact), and up to eight local pictures with distinct
`scene-` IDs. Full drawings are 106 to 110 columns by 24 scanlines.
Compact versions are 55 to 72 by 12. All use at most 24 inks. Lamps
allow eight night changes, scenes twelve. Keep to fourteen labels in
total across both sizes of one scene. See the disclosure rules in
[architecture §5.5](02-architecture.md).

In a Lattice machine the alternate inks (`night`) can stand
for the lit windings. They are read from left to right with
the elapsed fraction of the operation. Only the columns with
alternate inks count. Do not put these colours on lettering
or on the moving part. The two positions of the part have
their own illustrations.

---

## 1. Lore and text (written, convert in slice S02/S27)

| Asset class | Source document | Count | Format at runtime |
|---|---|---|---|
| World bible | `docs/world/00-bible.md` | 1 | not shipped in game; canon |
| Zone atmosphere paragraphs | `01-gazetteer.md` | one per zone | `text/zone-<id>.md`, shown on first entry and in the map overview |
| Faction dossiers, recruiter pitches, rank titles, chat samples | `02-factions.md` | 8 + Freelance | `factions.json` fields and `text/faction-<id>-*.md` |
| Lattice prose, core lore, ICE descriptions | `03-lattice.md` | 30 cores, 23 ICE | `cores/*.json` lore fields, `ice.json` lore |
| NPC bios, voice notes, sample lines | `04-dramatis-personae.md` | 10 major + ~25 minor | `dialogue/<npc>.json`, `npcs.json` |
| Story arcs, season definitions, Blacksite level concepts | `05-story-arcs.md` | 3 seasons | `seasons/<n>.json`, `contracts.json` story entries |
| Wake briefing, Tin Halo script, event announcements, MOTDs | `05-story-arcs.md` | 3 + 1 + 15 + 30 | `text/wake-*.md`, `text/event-*.md`, `text/motd.txt` |
| Item descriptions | `06-catalog.md` | one per item | `items.json` description field |
| Glossary | `07-glossary.md` | 1 | in-game help `TextView` |
| Found texts | `08-found-texts.md` | 14 entries (~40 pieces) | `text/<asset-id>.md` |

## 2. Data tables (written as tables, implement in S02 and the owning slice)

| Table | Source | Consumed by |
|---|---|---|
| `tiles.json` | `03-terminal-ui.md` §1, gazetteer legend | S06 |
| `glyphs.json`, `palette.json` (3 tiers × 3 variants) | `03-terminal-ui.md` | S04 |
| `factions.json` incl. relations matrix and ranks | `00-game-design.md` §7, `02-factions.md` | S20 |
| `items.json` (weapons, armour, implants, resonance, rigs, drugs, consumables, drones, salvage, schematics, keys, passes) | `06-catalog.md` | S12, S16, S17 |
| `programs.json`, `ice.json` | `03-lattice.md` | S14 |
| `npcs.json`, behaviours, loot tables | `04-dramatis-personae.md`, gazetteer spawners | S11 |
| `contracts.json` (templates + story chains) | `00-game-design.md` §9, `02-factions.md`, `05-story-arcs.md` | S19 |
| `events.json` | `00-game-design.md` §12, `05-story-arcs.md` texts | S24 |
| `seasons/1.json` … `3.json` | `05-story-arcs.md` | S26 |
| `vendors.json` | `06-catalog.md` per-faction inventories | S12 |
| `hymns.json` (Cantor abilities) | `06-catalog.md` | S10 |
| `keymaps.json` | `03-terminal-ui.md` §5 | S04 |

## 3. Maps (to build; sketches exist)

| Asset | Count | Author | Slice |
|---|---|---|---|
| Zone maps `zones/<id>.map` + `.json` | ~30 (see gazetteer table) | agent-authored from the gazetteer sketches; Opus for the hub zones (Core, Vatside, Sodium Row, Tramyard), Sonnet or Gemini for the rest, human review of the four hubs | S06 (3 zones), S08 (city graph), S25 (Undercity + Scour), S26 (Blacksite level 1) |
| Sector layouts `sectors/<id>.json` with cell positions | 11 | agent-authored from `03-lattice.md` | S13 |
| Core room graphs `cores/<id>.json` | 30 | agent-authored from `03-lattice.md` | S13, S15 |
| Silt generator parameters | 1 | S14 | S14 |
| Themes `themes.json` and looks `looks/<id>.json` (entities 1.21) | one theme family per district; one look per zone | presentation lead with agents, from the bible's geography and the gazetteer; human look pass per hub | P6 (three representative zones), C1 (hub places), S25c (per district) |

Map authoring rules: a zone `.map` is a UTF-8 text grid using the legend
in `tiles.json`; a `.json` sidecar holds everything else. A map must load
under the validator; the validator checks size limits, that every exit
and object sits on a passable tile, and that every spawner region is
non-empty.

Look authoring rules (decision D3):

- **Dressing lights a place; it never gives it architecture.** A street
  that is an open rectangle stays one however it is lit. Features that
  change movement or sight (alcoves, alleys, kiosks, interiors) are
  geometry and go through the zone's layout gate; a district's looks are
  authored after its geometry is approved, never to disguise its
  absence.
- Each district has a theme family (street, interiors, alleys, light
  pools) rooted in the bible's geography and the gazetteer, with its own
  ground, light and lettering: the Core's wet slate and lamp pools,
  Vatside's white interiors and teal street, the Sink's red-black with
  half the lamps out, and so on.
- Every hub zone has a look, a theme family and at least one sign naming
  its purpose. Every exit in a dressed zone has a painted or signed
  destination within three tiles. Object names shown in HERE are
  authored labels, never ids.
- Signs and marks use the world's names only: no real or other-fiction
  names (checked against the glossary's banned list). Ambient lines
  follow the voice rules.
- Charted zones (D1) declare their `public` region by hand in the zone
  data, around public ground only (architecture 5.5.5).

## 4. ANSI art (to build)

Composed by Claude Fable (owner, 2026-11-16), under the presentation
lead's art direction. Keep every piece optional at runtime: the client
shows a text fallback if an art file is missing or too wide.

| Piece | Size | Tiers | Where shown |
|---|---|---|---|
| Title block | 80×20, 132×30 variant | truecolor/256/16 | title screen |
| Faction sigils | 8 × (22×6) | 3 | side panel on faction screens, recruiter dialogue |
| District vignettes | 7 × (55×12) | 3 | first entry to a district, map overview |
| The Ring (night sky) | 80×8 | 3 | Scour zone header art |
| Wake Hall vat | 40×14 | 3 | Wake screen |
| Dead screen | 56×10 | 3 | decant timer |
| Lattice jack-in transition | 3 frames, 55×17 | 3 | jack in/out |
| Blacksite level 1 establishing shot | 80×20 | 3 | level entry |
| Place cards, 16 colours | one per place that has one; sizes for 80x24 and larger, to be fixed with the format | 16 | the place card for 16-colour callers (UI 2.6, decision V0-1) |

The 16-colour place card's format (sizes, fallback to the text card,
validation) is fixed before any card is authored, with the scene track
(V3).

Process: the presentation lead writes a short brief for each piece
(the #68 direction, the Tin Halo target, palette roles and the
16-colour limits). Fable then composes the piece, its layout and palette
assignments, as `.ans` at each tier it ships. The engineer generates the
JSON sidecar, the loader and the fallbacks. The presentation lead
accepts each piece against its brief, from captures at every tier it
ships, 16 colours always included, and accepts its text fallback with
it, from an 80x24 capture. The owner views the four most visible pieces (title, Ring,
Wake Hall, dead screen) on a real terminal (a SyncTERM-class Telnet
client, an SSH client and the web transport, at every tier) before they
ship. That is a
look, not a hand pass, and it can send a piece back. Every piece is
checked at 16 colours.

## 5. Operator-facing (to build)

| Asset | Slice |
|---|---|
| SysOp guide `docs/ops/sysop-guide.md` (install, register, service, backup, restore, moderation, seasons) | S28, S31 |
| `deploy/netbbs-door-profile.json` preset | S31 |
| `deploy/rc.d/karst41` (NetBSD) and `deploy/systemd/karst41.service` | S05 |
| Admin CLI reference | S28 |
| Release notes per version | every release |

## 6. Player-facing documents (to build)

| Asset | Slice |
|---|---|
| In-game help pages (keys per context, glossary) | S30 |
| "What is this" first-run screen (written in `08-found-texts.md`) | S30 |
| README player section | S31 |

## 7. Test fixtures (to build)

| Fixture | Slice |
|---|---|
| A minimal 3-zone, 1-sector, 2-core content tree for tests (`tests/fixtures/world/`, listed below) | S02 |
| Golden protocol frames | S03 |
| Fake terminal recorder and 80×24 / 132×50 golden screens | S04 |
| Bot scripts for load | S29 |

The S02 fixture world is one complete active bundle, `fx-world`, that
validates with no problems. Engine tests build on it; tests that need a
broken world copy it into a scratch directory and change one thing.

| Kind | Contents |
|---|---|
| Zones | `fx-safe` 40×20 safe (public vat, essential; terminal; light), `fx-street` 60×24 contested (pocket 2,2 8×6; gate door, core hardware, cache, vendor; two routes to `fx-open`), `fx-open` 40×20 open (hazard tiles, water, second core's hardware) |
| Sector | `fx-sector`: five cells, one each of public, gated and hidden, and two core entrances |
| Cores | `fx-core-a` tier 1, owner `fx-alpha`, a route control that closes the `fx-street` gate with the alley as alternate route; `fx-core-b` tier 2, owner `fx-beta`, a text data drop and a Ticker |
| Factions | `fx-alpha` and `fx-beta`; one declared asymmetry (alpha sees beta as hostile, beta sees alpha as neutral) |
| Items | `wpn_kestrel_sidearm`, `ammo_9x`, `arm_wake_coverall`, `con_sablier_patch` with game design §17.1 numbers |
| ICE, programs | `ice_tripwire` (variant: `ice_ticker`), `ice_ticker`; `prg_pick`, `prg_umbrella`, `prg_skeleton` with §17.2 and §17.3 numbers |
| NPCs | `fx-thug` (hostile, spawns in `fx-street` and `fx-open`), `fx-recruiter` (talker in `fx-safe`) |
| Contract, evidence | `fx-first-job` (survey the gate, flip its control; §9.4 reward shape), evidence `fx-gate-log` |
| Event, service | `fx-flare` (hazard in `fx-open`, variant holding the gate route), service `fx-pump` with common and reserve allocations |
| Assets | text `text-fx-gate-1`, art `art-fx-sigil` |

## 8. Naming

- Asset IDs are lowercase slugs with hyphens.
- Text assets: `text-<topic>-<n>` (found texts), `zone-<zone id>`,
  `faction-<id>-pitch`, `faction-<id>-pitch-short`, `event-<id>-start|mid|end`, `npc-<id>-<line id>`.
- Art assets: `art-<name>` with `-256` and `-16` suffixes for tier
  variants, `-w132` for the wide variant.

## 9. Content that expresses the rules

Author each job as a readable physical/Lattice situation: named
hardware, visible states, an alternate route, a supplied-item source,
a progress indicator, a consequence preview and a persistent receipt.
Include both public and worker layouts for the four service nodes in
game design section 7.5. Essential paths survive every layout variant.

Evidence assets declare observation, speaker/document source, claim and
related objective separately. Writing may disagree; controls and costs
must agree. A source cannot silently change a numerical rule or identify
the Custodian/Tenant. Proper nouns belong in the world glossary.

Every active season bundle references complete maps, legal exits,
encounter records, dialogue, finale choices, Chronicle templates and
journal entries. No Season 2 or 3 placeholder is activated by a flag.
S25 supplies the ordinary city, S27 its voices, S26 the Season 1 bundle.

Presentation content expresses places, never rules (decisions D1 to D7).
A colour always has a shape or a word beside it; a sign or a pool of
light never stands in for a rule light, an exit or cover; and nothing
needed to play exists only in a look, a scene or a card. Where a rule
depends on something a look also shows (a lit pocket), the rule reads a
zone-data field and the look must agree with it (entities 1.1).

Faction sigils in prose describe emblems. Tactical markers use the fixed
CP437-compatible glyph registry, not arbitrary Unicode emblems copied
from a heading; a modern-tier glyph only redraws the same marker
(terminal UI §1). Always pair faction colour/glyph with a name or short
label. Full-screen art is optional and never delays an escape action or
covers a timed hazard. A piece too large for its rectangle uses its
smaller variant or text fallback, never clipping game state.
