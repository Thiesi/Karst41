# Karst 41 — Build Roadmap

The implementation plan: milestones, slices, dependencies, and which
model each slice is written for. Every slice has its own file in
`docs/plan/slices/` with the full specification and is filed as a GitHub
issue in this repository; the issue links the file and the file is the
source of truth. Platform work Karst 41 needs from NetBBS is in
`docs/upstream/` and filed in the NetBBS repository, never here.

---

## 1. Principles

- **Vertical first.** M1 ends with two players walking around one zone,
  shooting a drone, and seeing each other do it, through a real NetBBS door.
  Everything after that widens the world; later slices extend the
  established typed contracts without replacing the simulation/I/O boundary.
- **A slice is one PR.** It has a spec, a test list, an acceptance
  script (what a human does to see it work), and a definition of done.
  It should be doable by the named model in one focused session.
- **Content is data.** Slices that add content add files under
  `content/` and a validator test; they do not add branches to the
  engine.
- **Numbers live in the design doc.** A slice that needs to change a
  number changes `docs/design/00-game-design.md` in the same PR.
- **No slice waits for speculative upstream work.** The six original
  platform requests shipped in NetBBS v7.3.0. S31 targets released
  NetBBS >= 7.45.0 and keeps the external runner as an alternative.
  Optional BBS publication cannot weaken registered-only admission.

## 2. Milestones

| Milestone | Outcome | Slices |
|---|---|---|
| M0 Foundation | Package, content pipeline, server and client skeletons, protocol, interim service runner | S01–S05 |
| M1 Meatspace vertical | Two callers in one zone: movement, sight, chat, combat, death, NPCs, items, vendors | S06–S12 |
| M2 The Lattice | Jack in, sectors, cores, ICE, programs, interlock | S13–S15 |
| M3 Progression and economy | XP, skills, implants, drugs, salvage, fabrication, apartments, contracts | S16–S19 |
| M4 Factions and conflict | Factions, standing, Marked, relays, crews, market and bounties | S20–S23 |
| M5 World depth | Events, remaining city/Undercity/Scour content, seasons and the Blacksite, named NPCs and dialogue | S24–S27 |
| M6 Ship | Admin tooling, load test, onboarding and help, NetBBS integration, federation audit, art | S28–S33 |
| Alpha | Season 0 as the first release (owner, 2026-11-12): the first evening, the season frame, "Ninety-Nine" and the Old Works, population switches | S48, S47, S49, S50, S31 |

After M1 the game is demonstrable on a NetBBS node. After M2 it is the
game. After M4 it is worth a public release as 0.x. M5 and M6 make it
1.0.

## 3. Model labels

| Label | Meaning |
|---|---|
| **Fable** | Claude Fable 5.1. Design-heavy or ambiguous; cross-cutting judgement; anything that changes the design doc's shape. ANSI art composition (owner, 2026-11-16). |
| **Opus** | Claude Opus 5. Systems work with real design freedom inside a fixed spec: server subsystems, the renderer, the simulation. |
| **Sonnet** | Claude Sonnet. Mechanical, well-specified work: data conversion, loaders, CLIs, tests from a list, content from a sketch. |
| **Astra** | ChatGPT Astra 6. Independent second opinion: protocol and security review, balance review, spec critique before a slice is started. Not for writing slices that touch the design doc. |
| **Gemini** | Gemini via Antigravity. Bulk content generation with a long context (many zone maps or dialogue files from the gazetteer and personae docs), where the whole world bible fits in the prompt. Output goes through the validator and a Sonnet review. |
| **Human** | The user. Playtests, the look at the headline art on a real terminal, the final call on balance. |

A slice names one primary model and may name a reviewer.

## 4. Slice index

Every slice is filed as an issue in this repository whose number equals
the slice number (S07 is issue #7). The tracking epic is issue #34.

Dependencies are hard: a slice cannot start until its dependencies are
merged. Authoring may use S02 formats early; validation and activation wait
for every listed engine/content dependency. Milestones group deliverables,
not a numeric execution order. Cross-milestone dependencies are explicit.

| ID | Title | Model | Depends on |
|---|---|---|---|
| S01 | Repository skeleton, package layout, CI, test harness conventions | Sonnet | — |
| S02 | Content formats, loaders, validator, test fixture world | Opus | S01 |
| S03 | Server core: socket, framing, hello/auth, sessions, tick loop, event bus, persistence layer | Opus | S01, S02 |
| S04 | Door client core: door_info, connect, terminal, key decoder, cell-buffer renderer, tiers, reconnect | Opus | S01 |
| S05 | Interim service runner, admin CLI skeleton, deploy templates | Sonnet | S03 |
| S06 | Zones: map loading, movement, sight, multi-player presence, ZoneView | Opus | S02, S03, S04 |
| S07 | Characters: the Wake, archetypes, attributes, skills, persistence | Opus | S06 |
| S08 | City graph: exits, transitions, safety classes, pockets, the Core and Vatside and Sodium Row maps | Sonnet | S06 |
| S09 | Chat and log: channels, prompts, emotes, sitrep, ignore/report | Sonnet | S06 |
| S10 | Combat v1: targeting, weapons, cooldowns, cover, damage, shock, down/dead, clone vats, corpse caches, hymns | Opus | S07, S08, S12 |
| S11 | NPCs v1: templates, spawners, behaviours, aggro by relations, Wardens | Opus | S10 |
| S12 | Items, inventory, equipment, vendors, bank, currency | Sonnet | S07 |
| S13 | Lattice: sectors, cells, jack in/out, presences, LatticeView, sector layouts | Opus | S07, S08, S12 |
| S14 | ICE and programs: cores, rooms, encounters, trace, black ICE, the Silt generator | Opus | S13, S10 |
| S15 | Interlock: controls, hardware, cut-power, private cores, core ownership | Opus | S14, S11 |
| S16 | Progression: XP, grades, grade points, skill-by-use, implants and surgery, drugs and dependencies | Opus | S10, S12, S14 |
| S17 | Salvage and fabrication, Ring-fall salvage nodes, schematics, workshops | Sonnet | S12, S15, S16 |
| S18 | Apartments: rent, storage, safe, private core tier, eviction, impound | Sonnet | S12, S15, S16 |
| S19 | Contracts: template engine, six types, boards, crew scaling, story chains, Vesper | Opus | S11, S14, S15, S16, S22 |
| S20 | Factions: membership, standing, relations, Marked, Warden heat, ranks and perks, faction chat | Opus | S11, S12, S16 |
| S21 | Relays and territory: capture rules, influence, buffs, relay vendors, season tally | Opus | S20, S15, S17, S18, S22 |
| S22 | Crews: invite/leave/kick, crew chat and panel, beacon, loot modes, shared XP | Sonnet | S09, S10, S13, S16 |
| S23 | Market and bounties: listings, bids, fees, bounty rules | Sonnet | S12, S18, S20, S21 |
| S24 | World events engine and the five events | Opus | S11, S14, S17, S19, S21 |
| S25 | Undercity and Scour content: all remaining zone maps, spawners, salvage rings | Gemini or Sonnet, Sonnet review | S08, S11, S14, S17, S21, S24 |
| S26 | Seasons: Depth meter, descent consoles, leaderboards, the Chronicle, Blacksite level 1 (instanced zone and sector), for Season 1 on S49's season frame | Opus, Fable for the level design review | S21, S19, S24, S25, S27, S22, S49 |
| S27 | Dialogue and named NPCs: dialogue engine, all major and minor NPC files, ambient logs | Sonnet engine, Gemini or Sonnet content | S19, S20, S24 |
| S28 | Operator tooling: full admin CLI, moderation, backup/restore, migrations, audit, SysOp guide | Sonnet | S05, S16, S23; S49 and S50 for part A (alpha), S26 for part B |
| S29 | Load and latency: bot client, 16-bot hour, profiling, delta compaction if needed | Opus | S15, S22, S24; S49 for part A (alpha), S26 for part B |
| S30 | Onboarding and help: hint system, help pages, first-run screen, session-limit UX, colour-blind palettes, settings | Sonnet | S07, S09, S13, S19 |
| S31 | NetBBS >= 7.45 integration: supervised preset, guest-safe admission, install guide, packaging, first release (Season 0, the alpha) | Sonnet | S48, S47, S49, S50, S28, S29, S32 (part A), S30, S33 |
| S32 | Federation readiness audit (design only): origin/authority invariants, protocol reservations, a written bridge design against NetBBS #168 | Fable, Astra review | S21; S49 for part A (alpha), S26 for part B |
| S33 | ANSI art pack: title, sigils, vignettes, the Ring, Wake Hall, dead screen, transitions | Fable composition, Opus loader; owner's look at the four headline pieces | S04 |
| S34 | Lasting crews: persistent rosters, offline invitations, notes, handoffs (planned, #125) | Codex | S22, S19, S23 |
| S35 | The away report: persisted public records and the login screen (planned, #125) | Codex | S34 |
| S36 | Tags: one short public mark per character (planned, #125) | Codex | S08, S09, P6 |
| S37 | Dead drops: addressed item stacks and Kestrel returns (planned, #125) | Codex | S23, S35 |
| S38 | Truce zones: Sodium Row keeps the peace (done, #142, PR #159) | Codex | S11, S20, #126 (P6b) |
| S39 | Exit underfoot: a door on your tile outranks an adjacent talker or vendor for E (done, #155, PR #167) | Codex | P3, #126 (P6b) |
| S40 | Tick gate: identify the character-write stall and retain its evidence and design (done, #158, PR #166) | Codex | S11 |
| S41 | Doors ignore frames they don't know (done, #173, PR #181) | Codex | none |
| S42 | Talkers stay in reach, and the talk page lets you go (done, #182, PR #188) | Codex | S38, S39, A9 |
| R1 | The game is called Karst 41: rename the code and its names (done, #190, PR #193) | Codex | canon rename PR |
| S43 | Tick headroom: cheaper sight and grid rebuilds (done, #194, PR #199) | Codex | S11, S40 |
| S44 | The Row's truce rules: hunted, the Halo's refusal, settling the debt, pursuit (done, #207, PRs #214 and #215) | Claude Opus 5.5 | S38, S42; P12 for parts 5–6 only |
| S47 | Off-loop storage writer: database saves never stall a tick (done, #212, PR #274) | Claude Opus 5.5 | S40, S43, S44, S48 |
| S48 | The first evening: one whole evening of the real game, the H1 session (planned, #217) | Claude Opus 5.5 | S44, P8, P12, #219, #220 |
| S49 | Season 0, the alpha: the season frame, "Ninety-Nine" and the Old Works (planned, #232) | Claude Opus 5.5 | S48, S47, S25a, S25b |
| S50 | Population switches: features open as the node grows (planned, #233) | Claude Opus 5.5 | S49 |

Reviews: before S03, S04, and S14 start, an **Astra** critique pass over
the relevant spec sections is recommended (protocol, renderer, hacking
model). Before S10 and S16 land, an **Astra** or **Fable** balance read
of the numbers against the catalog.

Presentation integration (adopted 2026-10-28, D-T1): the
[integration plan](03-presentation-integration.md) adds slices P0 to
P11, C1 and V1 to V3, splits S25 into S25a, S25b and S25c, and adds the
human gates H1 to H5 and PT1. Its §7.2 sequence and §14 decisions
govern the order of S25 to S33 where they differ from §5 below. Slice
files are filed as their dependencies come close: P0, P1, S25a and S25b
first, then P2 to P4 once P1 merged.

## 5. Suggested order for one developer at a time

This chain is the original single-developer order. From S26 on it is
superseded by the alpha order below (2026-11-12): S26 comes after the
first release, not before S28 and S31.

S01 -> S02 -> S03 -> S04 -> S05 -> S06 -> S07 -> S08 -> S09 -> S12 -> S10 ->
S11 -> S13 -> S14 -> S15 -> S16 -> S17 -> S18 -> S20 -> S22 -> S19 -> S21 ->
S23 -> S24 -> S25 -> S27 -> S26 -> S28 -> S30 -> S29 -> S33 -> S32 -> S31

S34 -> S35 -> S36 -> S37 follow the owner's timing of 2026-10-31: after
H1, beside C1 and S25c.

The alpha (owner, 2026-11-12): S48 (the first evening, H1) -> S47 -> S49
(Season 0) -> S50 (population switches) -> S28, S29 and S32 part A, with
S30 and S33 -> S31's first release. S28, S29 and S32 are split into part A (the alpha,
which depends on S49) and part B (Season 1, which depends on S26), each
named in its header. S26 follows the alpha as Season 1's content
arrives.

## 6. Parallel planning

[Issue #56 platform catch-up](01-netbbs-platform.md) owns the verified
NetBBS v7.33 facts and S21/S26/S28-S33 follow-ups. It changes no slice
dependencies and does not delay S17. S30/S31 still need runtime work for
unlimited sessions, API/character-preference admission and the primary
service preset. BBS announcements are optional and disabled under the
registered-only default; no guest identity workaround is assumed.

The dependency table is authoritative for scheduling. The client can
advance after S04 while simulation work proceeds; content can be drafted
against S02's manifests. No drafted bundle activates until its references
and consuming engine slices have landed. S25 completes 24 remaining
ordinary maps; S27 completes voices.

The first release is **Season 0, the alpha** (owner, 2026-11-12; game
design §13.6):
- **Places:** the hubs already built, plus the maps "Ninety-Nine" needs:
  `oldworks-main` (Contractor Street, 110x34) and `oldworks-drop` (The
  Drop, 40x20), with their Lattice cells and cores.
- **Story:** one chain, the Unmoored's "Ninety-Nine". The season ends
  when step 5 opens `shaft-door-east`.
- **Factions and relays:** below every population threshold, three
  factions accept members (Sablier, the Wardens, the Unmoored) and three
  relays are contested (Cold Chain, Block, Relay Zero).
- **Not in Season 0:** no Depth meter and no expeditions.
- **Ships only when its maps exist**, after the owner's H3 layout
  approval for them, and after any H2/H3 gate that the technical lead
  rules applies to the Lattice content S49 activates (S31).
- **Slices:** S49 builds Season 0 and the season frame, and S50 builds
  the population switches. S31's first release ships them, after S48 (H1)
  and S47.

S26 then integrates the full Season 1 bundle on S49's frame: Depth,
consoles, expeditions, all eight chains and the solo and multiplayer
finales. "Ninety-Nine" carries into Season 1 as its entry chain. Other
chains and districts arrive as content after the alpha.

## 7. Definition of done for any slice

S12 retains S08's ten-zone hub and stages future-zone vendor/bank
definitions. S25 owns their real anchors and activation, and must run
the deferred Tramyard rifle-purchase acceptance from its explicit S12
handoff checklist. S12's live acceptance uses canonical hub vendors.

S13 supplies explicit district core placeholders. S14 activates real hub
hardware and stages future-map cores; S25 anchors and activates those
ordinary cores and all sixteen canonical relay instances. A complete
34-map city cannot retain district core placeholders. Private apartment
and seasonal instances remain owned by their respective slices.

S16 validates owned-item Reflex Arm surgery at the shipped Sablier
clinic. S25 owns its actual Spire vendor purchase and the real Sink
black-clinic walk, at both terminal sizes through NetBBS. The S16 loan
does not satisfy those geography and acquisition checks; the S25 slice
retains them alongside the earlier vendor/core activation gates.

- The slice file's acceptance script passes on a real terminal at 80×24
  and at one larger size, through a NetBBS node for anything caller-
  facing (a local NetBBS checkout is fine).
- `pytest` green, including the content validator.
- Design doc numbers unchanged, or changed in the same PR with the
  reason in the PR description.
- Docs updated: `AGENTS.md` if a convention changed, the SysOp guide if
  an operator-facing behaviour changed, the slice file marked done with
  the PR number.
- No new runtime dependency.
- A technical review decision record at the final head recommends
  merge (`docs/plan/04-technical-review.md`), and every human gate the
  slice names has been granted by the owner.

## 8. Lore/design integration gates

The lore review governs each owning implementation. Completed slices
retain their recorded PR status; outstanding gates remain below. S19 owns evidence, action receipts and four service work orders;
S24 owns committed forecasts and composed event effects; S26 owns
persistent expeditions, individual ballots and one public settlement.
Entity and UI schemas are specified before these consumers start.

Seasons 2 and 3 have consistent world/rule treatments but need separately
planned complete content bundles after Season 1 acceptance. No missing
bundle is entered by setting a flag. A future implementation must measure
first-job clarity, solo/crew pacing, decision comprehension, cover and
counterplay, and the earning curve. Automated determinism and safety
checks establish correctness, not whether the game is enjoyable.
