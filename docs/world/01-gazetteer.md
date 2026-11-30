# Karst 41 — Gazetteer

Every zone in Karst, the Undercity, and the Scour, with the data a content
author needs to build its map file and the flavour a writer needs to keep
it in voice. Canon is `00-bible.md` §4; the zone model is
`../design/00-game-design.md` §5. Map sizes are targets for the authored
tile file, not limits. Sight radius is the default per zone; carried
lights and stealth stance modify it per the design document.

Zone IDs are stable identifiers. Content files, exits, spawners, relays,
contracts, and the asset manifest reference them. Renaming an ID is a
migration.

## Overview

| ID | Name | District | Class | Lean | Size (w × h) |
|---|---|---|---|---|---|
| `spire-atrium` | Spire Atrium | The Spire | safe | Halvard | 60 × 30 |
| `spire-mezzanine` | Spire Mezzanine | The Spire | safe | Halvard | 50 × 24 |
| `spire-shaft-head` | Shaft Head | The Spire | contested | Halvard | 70 × 40 |
| `core-plaza` | Meridian Plaza | The Core | safe | Wardens | 90 × 40 |
| `core-tram-hub` | Central Tram Hub | The Core | safe | Kestrel / Wardens | 80 × 30 |
| `core-precinct` | Warden Precinct | The Core | safe | Wardens | 50 × 24 |
| `vatside-wake-hall` | Wake Hall | Vatside | pocket | Sablier | 40 × 20 |
| `vatside-clinics` | Clinic Row | Vatside | contested | Sablier | 80 × 34 |
| `vatside-vat-row` | Vat Row | Vatside | contested | Sablier | 90 × 36 |
| `tramyard-depots` | Ration Depots | Tramyard | contested | Kestrel | 120 × 40 |
| `tramyard-market` | Tramyard Market | Tramyard | contested | Kestrel | 80 × 36 |
| `tramyard-wall-gate` | Gate Nine | Tramyard | contested | Kestrel | 70 × 50 |
| `tramyard-wallwalk` | The Wallwalk (planned, #119) | Tramyard | contested | Kestrel | 140 × 14 |
| `tramyard-assay-floor` | The Assay Floor (planned, #119) | Tramyard | pocket | Kestrel | 40 × 20 |
| `sink-rim` | The Rim | The Sink | contested | Sable | 100 × 30 |
| `sink-terraces` | Sink Terraces | The Sink | contested | Sable | 90 × 60 |
| `sink-floor` | The Floor | The Sink | contested | Sable | 70 × 40 |
| `chapel-towers` | Cooling Towers | Chapel Ward | contested | Choir | 80 × 40 |
| `chapel-nave` | The Nave | Chapel Ward | pocket | Choir | 50 × 30 |
| `chapel-cloister` | The Cloister (planned, #119) | Chapel Ward | pocket | Choir | 50 × 30 |
| `oldworks-main` | Contractor Street | Old Works | contested | Unmoored | 110 × 34 |
| `oldworks-yards` | Fabrication Yards | Old Works | contested | Unmoored | 100 × 50 |
| `oldworks-dynamo-hall` | The Dynamo Hall (planned, #119) | Old Works | contested | Unmoored | 80 × 40 |
| `oldworks-drop` | The Drop | Old Works | pocket | Unmoored | 40 × 20 |
| `terraces-blocks` | Block Street | The Terraces | contested | neutral | 120 × 40 |
| `terraces-lobby` | Residence Lobby | The Terraces | pocket | neutral | 40 × 24 |
| `sodium-row` | Sodium Row | Sodium Row | contested | neutral (Sable-enforced) | 100 × 30 |
| `sodium-tin-halo` | The Tin Halo | Sodium Row | pocket | neutral | 44 × 22 |
| `warmwater-lamp-street` | Lamp Street (planned, #90) | Warmwater | contested | Lamp Compact | 100 × 30 |
| `warmwater-baths` | The Long Baths (planned, #90) | Warmwater | pocket | Lamp Compact | 60 × 30 |
| `warmwater-courts` | The Courts (planned, #90) | Warmwater | contested | Lamp Compact | 80 × 40 |
| `warmwater-boilerhouse` | The Boilerhouse (planned, #90) | Warmwater | contested | Lamp Compact | 70 × 40 |
| `intake-beds` | The Settling Beds (planned, #101) | The Intake | contested | Wardens | 100 × 40 |
| `intake-hall` | The Treatment Hall (planned, #101) | The Intake | pocket | Wardens | 50 × 30 |
| `intake-wellhead` | The Wellhead (planned, #101) | The Intake | contested | Wardens | 70 × 40 |
| `intake-fungal-halls` | The Fungal Halls (planned, #119) | The Intake | contested | Wardens | 80 × 36 |
| `under-service` | Service Level | Undercity | open | none | 120 × 50 |
| `under-drowned` | The Drowned Level | Undercity | open | none | 100 × 60 |
| `under-caverns` | Karst Caverns | Undercity | open | none | 150 × 80 |
| `under-outworks` | Blacksite Outworks | Undercity | open | none | 120 × 70 |
| `under-shaft-foot` | Shaft Foot | Undercity | open | none | 60 × 60 |
| `scour-landing` | The Landing | The Scour | pocket | Ferrymen | 60 × 30 |
| `scour-ring-1` | Wall Ring | The Scour | open | Kestrel / Halvard | 160 × 80 |
| `scour-ring-2` | Beacon Ring | The Scour | open | Ferrymen | 180 × 90 |
| `scour-ring-3` | Crash Ring | The Scour | open | none | 200 × 100 |
| `scour-ring-4` | Far Ring | The Scour | open | none | 200 × 100 |
| `blacksite-l1` | Blacksite Level One | The Blacksite | instanced | none | see story arcs |

Forty-seven zone templates: four of them Warmwater's, planned (#90),
four the Intake's (three planned in #101 and the Fungal Halls, planned
in #119), and the Wallwalk, the Assay Floor, the Cloister and the Dynamo
Hall, all planned
(#119).
Instancing is separate from safety;
`blacksite-l1` has open mission areas and a protected decision room.
Count the safety classes from the overview instead of a second tally.

## City plan

Where things are, seen from above. This section is the canon geography
the City Map draws (presentation plan P9, decision D-T7). It places
districts, zones and the routes between them; it does not change any
exit, rule or zone map. The layout sketches under each zone stay
proportion guides: their exit sides need not match the compass here,
though geometry revisions (S25c) may align them where that costs
nothing.

### Shape of the city

Karst sits on the plateau inside one wall: roughly round, built in
straight runs, about ten kilometres across. Gate Nine, in the east
wall, is the only gate that opens. The wall's other gates, also on
Tramyard's stretch of the wall, are sealed and are not drawn as exits.

The Spire stands at the centre, on the sealed shaft, the highest point
on the plateau. The Core is the downtown at the Spire's southern foot.
The districts ring the Core in this order, clockwise from the
north-west, with Warmwater in the north-east and the Intake last, in
the north (planned, #101):

```
                          #####################
                      #####                   #####
                   ####   beds, fungal halls      ####
                ###                                   ###
               ##          THE INTAKE                   ##
             ##                               WARMWATER   ##
            ##     VATSIDE                                 ##
          ##                                                 ##
         ##              +                    +               ##
         #                .       SPIRE                        #
        ##                                  .         TRAMYARD ##
        #                   .       o     .                     #
       ##                               .                       #] Gate Nine
       #  TERRACES            .                   .+             #
       #            + .               .       . .                #
       #                . .     .         . .                    #
       ##                   . .     . . .   . . . . . +         ##
        #                       . H . . . .                     #
        ##                  . . .       CORE       THE SINK    ##
         #                .                                    #
         ##           + .                                     ##
          ##  CHAPEL WARD                                    ##
            ##              SODIUM ROW                     ##
             ##                           OLD WORKS       ##
               ##                                       ##
                ###                                   ###
                   ####                           ####
                      #####                   #####
                          #####################

   o  the shaft   H  Central Tram Hub   + tram terminus   . tram line
   ]  Gate Nine    #  the wall
```

| District | Where | Its street neighbours |
|---|---|---|
| The Spire | centre, on the shaft | the Core (the Spire steps) |
| The Core | centre, south of the Spire | the Spire, Vatside (Sablier Boulevard), the Terraces, Sodium Row (the Neon Stair), Warmwater (the Lamp Walk), the Intake (the Cistern Walk) |
| Vatside | north-west | the Core, the Terraces, the Intake (the Filter Lane) |
| The Terraces | west | the Core, Vatside, Chapel Ward |
| Chapel Ward | south-west | the Terraces |
| Sodium Row | south, below the Core | the Core, Old Works |
| Old Works | south-east | Sodium Row, Tramyard (freight siding), the Sink (tunnel) |
| The Sink | east-south-east, against the wall | Tramyard (the Long Stair), Old Works |
| Tramyard | east, along the wall | the Sink, Old Works, Warmwater (the Steam Stair), the Scour (Gate Nine) |
| Warmwater | north-east, between the Spire and the wall | the Core (the Lamp Walk), Tramyard (the Steam Stair) |
| The Intake | north, between the Spire and the wall; planned (#101) | the Core (the Cistern Walk), Vatside (the Filter Lane) |

North of the Spire are the covered beds and fungal halls that feed the
city, and among them the Civic treatment works, the Intake (bible 3.6;
planned, #101). The covered beds around the Intake have no zone; the
City Map draws them as plain city fabric with no name. The fungal halls
beside the Settling Beds are a zone, the Fungal Halls (planned, #119).

Tramyard runs along the east wall because the wall was Kestrel's
project and the gate is Kestrel's. The Sink is a sinkhole a kilometre
across, inside the wall near the east gate, and the Caverns beneath it
reach out under the wall. Warmwater sits on the warm-water main that
runs north-east from Site Zero's geothermal plant; its baths were the
shift baths before they were anything else.

### Zone positions

Positions are on a plan of 100 by 100 units, north up, with the city's
centre at 50, 50 and the wall at a radius of 40 (one unit is about 125
metres). Each one is the zone's centre as the City Map places it. They
are schematic: they fix order and direction, not walking distance.
Zones on the same spot are stacked; the map shows a stack as one place.

| Zone | Plan x, y | Notes |
|---|---|---|
| `spire-mezzanine` | 50, 41 | top of the Spire stack |
| `spire-atrium` | 50, 41 | middle of the stack; the glass faces east, over Gate Nine |
| `spire-shaft-head` | 50, 41 | base of the stack, on the shaft collar |
| `core-plaza` | 50, 51 | |
| `core-tram-hub` | 47, 57 | south of the plaza |
| `core-precinct` | 57, 55 | south-east of the plaza |
| `vatside-wake-hall` | 30, 26 | |
| `vatside-clinics` | 35, 33 | Sablier Boulevard runs south-east to the plaza |
| `vatside-vat-row` | 27, 38 | |
| `terraces-blocks` | 28, 50 | |
| `terraces-lobby` | 22, 52 | apartment interiors are not on the map |
| `chapel-towers` | 30, 66 | |
| `chapel-nave` | 25, 71 | |
| `chapel-cloister` | 33, 70 | planned (#119); between two of the towers |
| `sodium-row` | 47, 68 | the Neon Stair climbs north to the plaza |
| `sodium-tin-halo` | 43, 72 | |
| `oldworks-main` | 62, 68 | the freight siding runs north-east to the depots |
| `oldworks-drop` | 57, 74 | hidden: drawn only once found |
| `oldworks-yards` | 68, 78 | |
| `oldworks-dynamo-hall` | 72, 73 | planned (#119); beside the Yards, at the end of the cable trench |
| `sink-rim` | 75, 56 | the north lip |
| `sink-terraces` | 78, 63 | |
| `sink-floor` | 77, 68 | |
| `tramyard-market` | 71, 47 | |
| `tramyard-depots` | 79, 43 | |
| `tramyard-wall-gate` | 88, 45 | Gate Nine, in the east wall |
| `tramyard-wallwalk` | 86, 36 | planned (#119); on top of the east wall, north of Gate Nine |
| `tramyard-assay-floor` | 88, 45 | planned (#119); in Gate Nine's blockhouse, stacked with the gate |
| `warmwater-lamp-street` | 64, 32 | planned (#90); the Lamp Walk runs south-west to the plaza |
| `warmwater-baths` | 59, 27 | planned (#90) |
| `warmwater-courts` | 69, 25 | planned (#90) |
| `warmwater-boilerhouse` | 74, 31 | planned (#90); the main goes down here, sealed |
| `intake-beds` | 42, 23 | planned (#101); the Cistern Walk runs south round the Spire's west side to the plaza; the Filter Lane runs south-west to Clinic Row |
| `intake-hall` | 50, 17 | planned (#101) |
| `intake-wellhead` | 56, 18 | planned (#101); the well shafts go down here, sealed |
| `intake-fungal-halls` | 36, 19 | planned (#119); cut into the limestone west of the Beds |

### Routes between districts

| Route | Joins | Kind |
|---|---|---|
| The Spire steps | Spire Atrium and Meridian Plaza | street |
| Sablier Boulevard | Meridian Plaza and Clinic Row | street |
| The Neon Stair | Meridian Plaza and Sodium Row | street, downhill to the Row |
| The Long Stair | Tramyard Market and the Rim | street, down to the Rim |
| The freight siding | Contractor Street and the Ration Depots | rail spur, walked |
| The rim cable cars | the Rim and the Sink Terraces | three stations |
| The tolled tunnel | the Sink Terraces and the Fabrication Yards | through the sinkhole wall |
| The Lamp Walk | Meridian Plaza and Lamp Street | street, round the Spire's east side |
| The Steam Stair | Tramyard Market and Lamp Street | street, up from the market |
| The Cistern Walk | Meridian Plaza and the Settling Beds | street, round the Spire's west side; planned (#101) |
| The Filter Lane | Clinic Row and the Settling Beds | street; planned (#101) |

Every other zone exit stays inside its district.

**Tram lines.** Kestrel's trams run six lines out from the Central Tram
Hub. Each line has one terminus and no stops between, and is named for
it:

| Line | Terminus | Runs |
|---|---|---|
| Clinic line | Clinic Row | north-west |
| Terraces line | Block Street | west |
| Chapel line | Cooling Towers | south-west |
| Rim line | the Rim | east |
| Market line | Tramyard Market | east-north-east |
| Lamp line | Lamp Street | north-east; planned (#90) |

The City Map draws each line as a straight run from the hub to its
terminus. A line crosses ground where it does not stop, so a ride
reveals nothing on the way.

### The Undercity

The Undercity is drawn as its own layer of the City Map, on the same
plan as the city above it, so a caller sees what lies under what.

| Zone | Plan x, y | Lies under | Ways up |
|---|---|---|---|
| `under-service` | 36, 58 | a long arc from Vat Row round under the Terraces and Chapel Ward to the Fabrication Yards | ladders to Vat Row and the Yards, the drain stair to the Cooling Towers |
| `under-drowned` | 58, 62 | Sodium Row and the south of the Core | none; reached from the Service Level |
| `under-outworks` | 52, 50 | the Core and the Spire, around the shaft | none |
| `under-shaft-foot` | 50, 41 | the Spire, at the bottom of the shaft | the Shaft (story-gated) |
| `under-caverns` | 77, 71 | the Sink and the south-east, reaching out under the wall | the Sump grate to the Floor |
| `blacksite-l1` | 50, 41 | below Shaft Foot | not drawn; an instance |

The Caverns' cave mouth opens outside the wall to the south-east, into
the Beacon Ring. It is a hidden link, drawn only once the caller has
found it.

### The Scour

The Scour is the third layer: the wall drawn small at its centre, the
rings around it. Each ring goes all the way round the city, but each
Scour zone is the stretch of its ring reached from Gate Nine, so all of
them lie east of the wall.

| Zone | Where |
|---|---|
| `scour-ring-1` | the Wall Ring, hugging the wall east of Gate Nine |
| `scour-landing` | east-south-east, between the Wall Ring and the Beacon Ring, at the end of the causeway |
| `scour-ring-2` | the Beacon Ring, east; the cave mouth sits in its south-east end |
| `scour-ring-3` | the Crash Ring, east |
| `scour-ring-4` | the Far Ring, east, with no outer edge drawn |

On the Scour layer, at a scale where the wall has a radius of 16 units,
the rings are 16 to 24 (Wall Ring), 24 to 32 (Beacon Ring), 32 to 41
(Crash Ring) and 41 to 50 (Far Ring). The Landing sits at 27 units from
the centre, bearing 110 degrees. The cave mouth sits at 28 units,
bearing 135 degrees.

### What the City Map may show

Geography is not a secret, but names are earned (architecture 5.5.4):

- Always drawn: the wall, Gate Nine, the shaft, the Sink's hole, the
  tram hub and its six lines, and the district outlines as unnamed
  ground.
- Named only once visited: each district, zone and tram terminus. An
  unvisited district shows as unnamed ground, and an unvisited terminus
  as a bare stop.
- Drawn only once found: hidden links (the Drop's door, the cave mouth)
  and the zones behind them. Found means the caller has passed through
  that link; visiting the zones on both sides of it is not enough.
- Never drawn: apartment interiors, the Blacksite instance, and the
  sealed gates.

## Sketch legend

Used in every layout sketch below. Sketches are proportion guides at
roughly one character per three to five tiles, not the authored map.

```
#  wall / impassable        .  floor
%  cover (value 1–3)        +  door (locked doors noted in text)
T  Lattice terminal         R  relay control terminal
>  zone exit                ~  water (slows, no cover)
!  hazard tile              $  vendor / NPC anchor
V  clone vat                L  light source (sight radius bump)
```

---

## The Spire

### `spire-atrium` — Spire Atrium

- **Class:** safe. **Lean:** Halvard. **Size:** 60 × 30. **Sight:** 14.
- **Exits:** `core-plaza` (street, the Spire steps); `spire-mezzanine`
  (lift, pass-gated: Halvard standing +10 or a visitor's pass item).
- **Relays:** none.
- **Terminals:** two public Lattice terminals, Halvard-sector cells only.
- **Vendors / anchors:** Halvard recruiter (Liaison Desk), a Sablier
  concession clinic, a Kestrel courier desk.
- **Spawners:** Halvard security (guard behaviour, escalating like
  Wardens but corporate).

The only room in Karst with a horizon. Forty metres of glass looks out
over the wall to the Scour, and past the Scour to a line where the ground
stops and the Ring begins. People come in just to stand there. Security
lets them, for a while. The floor is polished stone quarried out of the
shaft itself, and if you put your ear to it, people say, you can hear it
hum. People say a lot of things in the Atrium. Security listens to those
too.

```
##########################
#..............L.........#
#..%%..$......T..$..%%...#
#.......................+#  + lift to mezzanine
#..%%.........T.....%%...#
#.......L.......L........#
######>>>>>>>>>>>>########  > steps to core-plaza
```

### `spire-mezzanine` — Spire Mezzanine

- **Class:** safe. **Lean:** Halvard. **Size:** 50 × 24. **Sight:** 12.
- **Exits:** `spire-atrium` (lift); `spire-shaft-head` (service lift,
  locked: Halvard member or a story contract key).
- **Relays:** none.
- **Terminals:** one Halvard-member terminal (Halvard Citadel entrance,
  tier 5).
- **Vendors / anchors:** Halvard quartermaster (heavy weapons, armour),
  Halvard contract handler, Director Halvard's outer office (story
  anchor, not enterable).
- **Spawners:** Halvard security, Halvard staff (talkers).

The corporate floor. Carpet that has never seen the street, doors that
open before you touch them and refuse to open at all if the building has
decided about you. Halvard members treat it like a barracks with better
coffee. Everyone else gets a pass, a chaperone drone, and the feeling of
being measured for something.

```
########################
#.$...T....+........$..#
#......##########......#
#..%...#........#...%..#
#......#..(HQ)..#......#
#+.....##########.....+#  left + service lift down / right + lift to atrium
########################
```

### `spire-shaft-head` — Shaft Head

- **Class:** contested. **Lean:** Halvard. **Size:** 70 × 40.
  **Sight:** 8 (industrial lighting, pools of dark).
- **Exits:** `spire-mezzanine` (service lift, locked from below by a
  Spire core control); `under-shaft-foot` (the Shaft: a maintenance
  cage, story-gated, opens only during the season finale arc).
- **Relays:** **Shaft Relay** (the only relay inside the Spire; capturing
  it is a story milestone and pays Halvard-tier influence).
- **Terminals:** one hardware terminal (Shaft Head core, tier 5; its
  hardware location is in this zone).
- **Vendors / anchors:** none. A Halvard engineering crew (talkers, will
  not trade).
- **Spawners:** Halvard security (heavy), maintenance drones, and during
  Exhale events, things that came up the shaft.

Under the carpet and the coffee, the building is a plug. The shaft head
is a concrete collar thirty metres across with a cage lift bolted over
the hole, welded shut, unwelded, welded again. Halvard engineers work
here in shifts and do not talk about the shifts. The air comes up warm.
Everything metal is slightly, permanently, damp.

```
##########################
#+......%%........%%.....#  + service lift up
#...#####.......#####....#
#...#...#..!!!..#...#.T..#
#...#...#.!###!.#...#....#
#...#####..!R!..#####....#
#..........!!!...........#  ! shaft collar; R Shaft Relay on the cage
##########################
```

---

## The Core

### `core-plaza` — Meridian Plaza

- **Class:** safe. **Lean:** Wardens. **Size:** 90 × 40. **Sight:** 12.
- **Exits:** `spire-atrium` (steps); `core-tram-hub` (street);
  `core-precinct` (street); `sodium-row` (street, the Neon Stair);
  `terraces-blocks` (street); `vatside-clinics` (street, Sablier
  Boulevard); `warmwater-lamp-street` (street, the Lamp Walk);
  `intake-beds` (street, the Cistern Walk; planned, #101).
- **Relays:** none.
- **Terminals:** four public Lattice terminals (Core sector).
- **Vendors / anchors:** Kestrel bank branch, general vendor
  (consumables, ammo), Warden recruiter, Civic Authority notice board
  (contract board), Descent console (Civic).
- **Spawners:** Wardens (guard, instant response), civilians (wander,
  talkers), courier drones.

The centre of the snow globe. Neon in every colour Kestrel can source
pigment for, a fountain that has run on the same recycled water for forty
years, and the tram bells. The Ring hangs over the plaza at night like a
chandelier somebody forgot to turn off, and the Wardens under it are
polite and armed and everywhere. This is where you come to be safe, to be
seen, and to log off. Nobody has died on Meridian Plaza in nineteen years.
The Marshal keeps count.

```
##############################
#>.$.......T.......T.....$.>#  top exits: spire steps / sablier blvd
#....%%..............%%.....#
#..........L..~~..L.........#
#...........~~~~............#
#....%%.....~~~~.....%%.....#
#..T....$..........$....T...#
#>.........>.........>.....>#  bottom: tram hub / precinct / neon stair / terraces
##############################
```

### `core-tram-hub` — Central Tram Hub

- **Class:** safe. **Lean:** Kestrel / Wardens. **Size:** 80 × 30.
  **Sight:** 12.
- **Exits:** `core-plaza` (street); trams to `tramyard-market`,
  `vatside-clinics`, `terraces-blocks`, `chapel-towers`, `sink-rim`,
  `warmwater-lamp-street`
  (tram platforms; a tram departs every 90 seconds and the ride is a
  10-second transition).
- **Relays:** none.
- **Terminals:** two public terminals.
- **Vendors / anchors:** Kestrel ticket office (tram passes, courier
  service), Kestrel recruiter, a noodle counter (food consumables).
- **Spawners:** Wardens, Kestrel staff, commuters.

Five platforms under a vaulted roof that was the Site Zero rail
marshalling shed before there was a city. The trams are the same trams.
Kestrel repaints them every decade and the paint is the only thing that
changes. Departure bells, the Dispatcher's voice from speakers that were
never meant to carry a voice, and the smell of hot brakes and noodles.

```
################################
#..$.....T.....$.....T....$....#
#..............................#
#>>>>#>>>>#>>>>#>>>>#>>>>#.....#  platforms: market/clinics/terraces/chapel/sink
#..............................#
#..%%..........%%..........%%..#
######>>>>######################  > core-plaza
```

### `core-precinct` — Warden Precinct

- **Class:** safe. **Lean:** Wardens. **Size:** 50 × 24. **Sight:** 12.
- **Exits:** `core-plaza` (street).
- **Relays:** none.
- **Terminals:** one member terminal (Precinct core entrance, tier 3;
  hardware location here, in the evidence vault).
- **Vendors / anchors:** Warden quartermaster (kinetic weapons, light
  armour, restraints), Warden contract handler, Marshal Brann's office
  (story anchor), bounty desk (market board, bounties tab), holding
  cells.
- **Spawners:** Wardens (many).

Blue tile, bad lighting, good locks. The precinct is the oldest civic
building in Karst, and the Marshal's office is where the contractor town's
site superintendent sat. She kept his desk. Detainees are processed in a
room with a view of the plaza, so they can think about it. Wardens
recruit here, and they recruit people who have been in the holding cells
at least once, on the theory that it saves a step.

```
########################
#.$...........$....T..+#  + vault (hardware)
#.......%%.............#
#..######....######....#
#..#cell#....#cell#....#
#..######....######.$..#
###########>>###########  > core-plaza
```

---

## Vatside

### `vatside-wake-hall` — Wake Hall

- **Class:** pocket. **Lean:** Sablier. **Size:** 40 × 20. **Sight:** 10.
- **Exits:** `vatside-clinics` (door, the Wake door; opens after the
  tutorial or immediately for a returning character).
- **Relays:** none.
- **Terminals:** one tutorial terminal (Wake Hall cell, tier 0, one ICE).
- **Vendors / anchors:** Dr. Ilse Vantongeren (tutorial talker), the
  Wake corridor (one scripted hostile drone), the eight recruiter cards (nine once the Lamp Compact is built, planned, #90)
  on a rack.
- **Spawners:** the tutorial drone only; Sablier orderlies (talkers).
- **Vats:** the decant vats (default respawn for Freelance and Sablier
  characters).

White light, warm plastic, a floor drain. You wake on a gurney under a
number and a woman with a clipboard says your number back to you and then
asks what you would like to be called instead. Along the wall, a rack of
cards from eight organisations who would like you to work for them. Past
the cards, a corridor with a drone in it. Past the drone, a terminal.
Past the terminal, a door that opens onto the city, and the city smells
of rain that never falls.

```
####################
#VVVV..............#
#VVVV..$...........#
#..........#########
#..........#.!.....#  ! tutorial drone
#....[cards]#......T#
####################+#  + Wake door to vatside-clinics
```

### `vatside-clinics` — Clinic Row

- **Class:** contested. **Lean:** Sablier. **Size:** 80 × 34.
  **Sight:** 12.
- **Exits:** `vatside-wake-hall` (door); `core-plaza` (street, Sablier
  Boulevard); `vatside-vat-row` (street); `core-tram-hub` (tram
  platform); `intake-beds` (street, the Filter Lane; planned, #101).
- **Relays:** **Cold Chain Relay** (controls elective cold-storage capacity; member surgery benefit
  and public work orders follow game design §7.5 and §7.7).
- **Terminals:** two public terminals; one Sablier-member terminal
  (Sablier Clinical core, tier 3).
- **Vendors / anchors:** protected clinic-interior pockets contain
  Sablier main clinic (implant surgery, detox),
  Sablier recruiter, pharmacy vendor (meds, licensed drugs), Descent
  console (Sablier). The Cold Chain capture terminal stays in the
  contested street; repairs never require fighting at the clinic counter.
- **Spawners:** Sablier security (guard, slow), patients, one Warden
  patrol on a long loop.

Sablier's shop window. Clinics with their logo in cyan on white, a street
so clean that dirt looks like an accident, and the constant polite
overhead voice reminding you that your clone insurance premium is due.
People fight here, sometimes, in the alleys behind the clinics, and
Sablier security arrives afterwards to bill both parties for the repair.

```
################################
#>....$.....T........$.......>.#  top: wake hall / sablier blvd
#..######......######..######..#
#..#$...#..%%..#..$.#..#....#..#
#..######......######..######..#
#........R..............T......#
#>>>>..........................#  bottom-left: tram; right edge: vat row
##############################>#
```

### `vatside-vat-row` — Vat Row

- **Class:** contested. **Lean:** Sablier. **Size:** 90 × 36.
  **Sight:** 9.
- **Exits:** `vatside-clinics` (street); `terraces-blocks` (street);
  `under-service` (maintenance ladder behind the vat halls, unlocked).
- **Relays:** none.
- **Terminals:** one hardware terminal (Vatline core, tier 4; its controls
  include the Sablier faction vat and the cold-storage doors).
- **Vendors / anchors:** black-clinic front door (Sable-run; surgery at
  60 %); Sablier vat technicians (talkers, gossip).
- **Spawners:** Sablier security, vat-hall drones, occasionally Sable
  runners (hunt behaviour toward Sablier members).
- **Vats:** the Sablier faction vat.

Where the bodies are made. Long halls of amber tanks, each with a number
and a heartbeat on a screen, and the sound of a thousand pumps. Sablier
does not advertise Vat Row and does not have to. Behind the third hall, a
door with no logo leads to a clinic that will install anything, and the
ladder behind that goes down to where the vats drain.

```
######################################
#>..........%%............%%........>#  left: clinics / right: terraces
#..#######....#######....#######.....#
#..#VVVVV#....#VVVVV#....#VVVVV#..T..#
#..#VVVVV#....#VVVVV#....#VVVVV#.....#
#..#######....#######....#######+....#  + black clinic
#..........................!.....>...#  > ladder down (under-service)
######################################
```

---

## Tramyard

### `tramyard-depots` — Ration Depots

- **Class:** contested. **Lean:** Kestrel. **Size:** 120 × 40.
  **Sight:** 10.
- **Exits:** `tramyard-market` (street); `tramyard-wall-gate` (street);
  `oldworks-main` (freight siding); `tramyard-wallwalk` (the north
  ladder; planned, #119).
- **Relays:** **Depot Relay** (controls the ration distribution
  schedule; holders' faction vendor buy-back pools refill every 30 min).
- **Terminals:** one hardware terminal (Depot Control core, tier 2; controls the
  warehouse doors and the freight cranes).
- **Vendors / anchors:** Kestrel quartermaster (tools, drones, carrier
  frames), Kestrel contract handler (convoy contracts), impound office
  (evicted apartment contents).
- **Spawners:** Kestrel security, loader drones, freight crews,
  opportunist thieves (Sable-aligned, wander then hunt).

Warehouses the size of districts and the districts' food in them. The
depots run on a schedule the Dispatcher announces in a voice that never
changes pitch, and the cranes move to it like a slow dance. Guards here
are bored and well fed. Thieves here are hungry and fast, and the space
between the containers is where Karst's real politics gets decided,
one pallet at a time.

```
############################################
#>.....................................R...#  left: market
#..####..####..####..####..####..####......#
#..#..#..#..#..#..#..#..#..#..#..#..#..T...#
#..####..####..####..####..####..####......#
#.........%%........%%........%%.....$.....#
#>....................................$...>#  left: wall gate / right: old works siding
############################################
```

### `tramyard-market` — Tramyard Market

- **Class:** contested. **Lean:** Kestrel. **Size:** 80 × 36.
  **Sight:** 12.
- **Exits:** `tramyard-depots` (street); `core-tram-hub` (tram
  platform); `sink-rim` (street, the Long Stair down);
  `warmwater-lamp-street` (street, the Steam Stair up).
- **Relays:** none.
- **Terminals:** two public terminals (market board access).
- **Vendors / anchors:** the market: general goods, ammo, food,
  second-hand gear (rotating stock), Ferrymen salvage buyer (the one
  place inside the wall that pays for Ring-fall), Kestrel recruiter.
- **Spawners:** Kestrel security, market crowds, pickpocket NPCs
  (ambient attempts and mission targets; no passive theft from readers).

Every stall in Karst that could not afford a plaza frontage. Tarpaulin
roofs, shouted prices, a Ferrymen buyer with a set of scales and a
sawn-off, and the tram bells from the platform at the north end. The
market is the loudest place in the city and the only one where Halvard
and Sable can stand at adjacent stalls and both pretend not to notice.

```
################################
#>>>>...........................#  tram platform
#.$.$.$.$.$.$.$.$.$.$.$.$.$....#
#..............................#
#.%.$...$...$...$...$...$..%.T.#
#..............................#
#>.$.$.$.$.$.$.$.$.$.$.$.$...T.#  left: depots
###########################>####  > long stair to sink-rim
```

### `tramyard-wall-gate` — Gate Nine

- **Class:** contested. **Lean:** Kestrel. **Size:** 70 × 50.
  **Sight:** 11.
- **Exits:** `tramyard-depots` (street); `tramyard-wallwalk` (the
  gatehouse stair; planned, #119); `tramyard-assay-floor` (the assay
  door; planned, #119); `scour-landing` (the camp road);
  `scour-ring-1` (the gate:
  opens on a Kestrel schedule every 2 minutes for 60 seconds, or on a
  Gate core control, or for a convoy).
- **Relays:** **Gate Relay Nine** (controls the gate schedule; holders
  open the gate on demand and tax non-members a toll in chits).
- **Terminals:** one hardware terminal (Gatehouse East core, tier 3).
- **Vendors / anchors:** Kestrel convoy master (escort contracts),
  Halvard checkpoint (searches for contraband on the way in; Halvard
  members exempt), Ferrymen guide (Scour passage, ring maps).
- **Spawners:** Kestrel security, Halvard checkpoint troops, convoy
  crews staging, and during Ring-fall, salvage runners heading out.

The wall is eleven metres of poured concrete and Ring-fall hull plate,
and Gate Nine is a hole in it with a schedule. Inside the gate, convoy
trucks idle in a yard that used to be a park. Outside, the Scour starts
immediately, as if the wall had been drawn with a ruler. The Dispatcher
counts the gate down over the yard speakers. People who want to leave
Karst stand here and watch the count and then do not.

```
######################
#>.......%%..........#  > depots
#....$........$......#
#.......R..T.........#
#..%%..........%%....#
#....[convoy yard]...#
#..!!..........!!....#  ! checkpoint barriers
######>>>>>>##########  > the gate to scour-ring-1
```

### `tramyard-wallwalk` — The Wallwalk

- **Status:** planned (#119). Canon only until a Stage 2 slice builds it.
- **Class:** contested. **Lean:** Kestrel. **Size:** 140 × 14.
  **Sight:** 8 (daylight through the slits).
- **Exits:** `tramyard-wall-gate` (the gatehouse stair);
  `tramyard-depots` (the north ladder). The old north gatehouse on the
  walk is sealed and bricked. It is drawn as structure with a sign,
  never as an exit, and its inside is never charted.
- **Relays:** none.
- **Terminals:** one public terminal at the spotters' post (Tramyard
  sector). Wall Telemetry is a gated cell (Lattice §2 notes).
- **Vendors / anchors:** Halim Osei, Wall Marshal, on his rounds
  (contract giver: wall-watch jobs); the spotters' post, the scope rail
  where Ring-fall spotting works (design §12); emote anchors (the
  parapet, the scope rail).
- **Spawners:** the Kestrel wall watch on a long loop, freelance
  spotters (talkers; they sell readings), a Ferrymen lookout who buys
  them, and plate thieves after dark (hostile). Broken stretches of
  parapet are hazard tiles, because the wind comes through. The outer
  edge is impassable, and nothing on the walk drops a caller off the
  wall. A reading passed on, by a player or in a spotter's talk, is the
  same information with no more lead (design §12).

The wall is eleven metres of concrete and hull plate, and Kestrel roofed
the walk along its top in the Long Quiet, against Ring-fall. So the view
from up here is through slits: a hand's width of Scour, a strip of sky,
the Ring when it is night. The watch walks the length of it on a loop
and counts the slits as it goes. At the spotters' post a long scope
sits on a rail, and through it you can read a fall's streaks before
they come down. Spotters sell what they read to whoever is waiting at
the bottom of the stair. Some of them sell it twice. Halim Osei walks
the walk himself once a night and does not say why. At the north end,
the old gatehouse still has its sign, and the gate below it is concrete
to the top.

```
##################################################
#>....L.......[spotters' post]...T.....L........>#  > gatehouse stair (Gate Nine) / > north ladder (depots)
#..!!..........%%.........[sealed gatehouse]..!!.#  ! broken parapet (hazard)
##################################################
```

### `tramyard-assay-floor` — The Assay Floor

- **Status:** planned (#119). Canon only until a Stage 2 slice builds it.
- **Class:** pocket. **Lean:** Kestrel. **Size:** 40 × 20.
  **Sight:** 12.
- **Exits:** `tramyard-wall-gate` (the assay door).
- **Relays:** none.
- **Terminals:** one public terminal.
- **Vendors / anchors:** Assayer Ottla Kesk at the ledger desk (Kestrel
  contract giver: count and ledger jobs); a Ferrymen tallyman (Ferrymen
  contract giver: the same ledger, from the other side); the Kestrel
  impound counter, a Kestrel branch for market deliveries and impound
  (design §8.3); the scales (emote anchor, where traders meet).
- **Spawners:** Kestrel clerks and weighers (talkers), Ferrymen crews
  waiting for their count (talkers), a Halvard inspector who looks only
  at compute grade (talker).

A long room in the gate's own blockhouse, where Kestrel weighs
everything that comes in from the Scour. The scales are set into the
floor, big enough for a cart, and the ledger desk has three clerks and
one pen that works. Every load is weighed in by grade and by name, and
the ledger never forgets a name. The Ferrymen send a tallyman to stand
at the scales and count under his breath, because they have been
counted short since Year 3. Nobody here buys salvage. The scales only
say what it is; the buying happens in the market, or between two people
who stand at the scales long enough to trust each other. Intact pieces
are weighed like everything else, and the clerk underlines them. The
assay ledger lives in Gatehouse East. Set beside the convoy manifests,
it shows which loads went out and never came back to the scales.

```
##############################
#+..........[scales].........#  + the assay door (Gate Nine)
#..$.....................$...#  $ Ottla Kesk / $ the Ferrymen tallyman
#..[ledger desk]....%%.......#
#..T.........[impound].......#  T terminal / Kestrel impound counter
##############################
```

---

## The Sink

### `sink-rim` — The Rim

- **Class:** contested. **Lean:** Sable. **Size:** 100 × 30.
  **Sight:** 9.
- **Exits:** `tramyard-market` (the Long Stair); `core-tram-hub` (tram
  platform); `sink-terraces` (cable car, three stations along the rim;
  or a rope descent, hazard).
- **Relays:** **Cable Relay** (controls the cable cars; holders ride
  free and can hold cars for at most 30 s, followed by 120 s immunity).
- **Terminals:** two public terminals (Sink sector; the Sink's public
  cells are unusually well connected to Old Works).
- **Vendors / anchors:** rim bars, a Sable enforcer post (talkers, the
  toll), fence (buys stolen goods, no questions), Sable recruiter.
- **Spawners:** Sable enforcers (guard, aggro on Warden and Kestrel
  members), rim crowds, Warden patrols that stop exactly at the top of
  the Long Stair.

A kilometre of edge. The Rim is the lip of the sinkhole, a street of bars
and cable-car stations built where the ground still holds, and below it
the terraces go down in the dark like the inside of a throat. Sable
enforcers lean on the railings and collect a toll from anyone who looks
like they can pay it. The Wardens come as far as the stair. The Ring
lights the whole hole at night, and the cable cars swing across it like
lanterns.

```
##################################
#>>>>...........>.........$......#  tram / long stair
#..$.....%%..........%%......$...#
#..........R.......T.............#
#.T..............................#
#>>####>>#######>>#######>>#######  > cable-car stations down
#!!####!!#######!!#######!!#######  ! rope descents
```

### `sink-terraces` — Sink Terraces

- **Class:** contested. **Lean:** Sable. **Size:** 90 × 60. **Sight:** 7.
- **Exits:** `sink-rim` (cable car up, three stations); `sink-floor`
  (stairs and ladders, several); `oldworks-yards` (a tunnel through the
  sinkhole wall, Sable-tolled).
- **Relays:** none.
- **Terminals:** three semi-public terminals (Sable-run; using one
  without Sable standing +0 costs a chit fee).
- **Vendors / anchors:** the black market (weapons, illegal drugs,
  unlicensed programs, stolen schematics), black clinic (second
  location), Sable contract handler, Sable's cable car (Tomasz Reyes's
  moving office; a story anchor that appears at a random station every
  few minutes).
- **Spawners:** Sable enforcers, terrace residents, rival gang NPCs (aggro
  on everyone including Sable, in the lower terraces), places where Marked
  players may hide (not NPC spawners).
- **Vats:** the Sable faction vat, in a clinic that does not put its name
  on the door.

Shacks on shelves on shacks. The terraces were cut into the sinkhole wall
by people who had nowhere else, and the wall has been slowly deciding
whether to keep them. Cable cars stop where they stop. Every landing has
a bar, a clinic, or a stall that sells what the market upstairs will not,
and the light comes from strings of bulbs and from the Ring reflected in
the standing water at the bottom. Sable owns the Terraces the way weather
owns a hillside.

```
################################
#>>...$...%%.......$......>>...#  cable stations
#..####......####.......####...#
#....>...$.....%%.T.......$....#
#..####......####.......####...#
#.......%%...$..$....T.........#
#..####......####.......####.>.#  > tunnel to oldworks-yards
#......>.........>.........>...#  > stairs to floor
################################
```

### `sink-floor` — The Floor

- **Class:** contested. **Lean:** Sable. **Size:** 70 × 40. **Sight:** 5
  (Ring-light on water only).
- **Exits:** `sink-terraces` (stairs, ladders); `under-caverns` (the
  Sump: a drain gallery at the lowest point, unlocked, hazardous).
- **Relays:** **Sump Relay** (controls the pumps; controls authored pump
  regions; normal operation remains when neutral. Bounded work orders
  determine public or salvage drainage).
- **Terminals:** one hardware terminal (Sump core, tier 2; controls the
  pumps and the drain gallery grate).
- **Vendors / anchors:** none regular. A Ferrymen smuggler who sometimes
  camps here (buys salvage, sells ring maps).
- **Spawners:** rival gang NPCs, feral things that come up the Sump,
  Sable enforcers only during Exhale.

The bottom of the hole. Ankle-deep water over a floor nobody has seen,
the sound of the pumps when the pumps are running, and the sound of the
water rising when they are not. Things come up the drain. The Sump grate
is the only door into the Undercity that nobody guards, because nobody
who wants it guarded can hold the Floor for long.

```
######################
#>.....>.....>.......#  stairs up
#..~~......%%........#
#.~~~~........~~.....#
#..~~..R...T.~~~~....#
#........%%...~~.....#
#...~~........!!!....#  ! sump grate
##############>#######  > under-caverns
```

---

## Chapel Ward

### `chapel-towers` — Cooling Towers

- **Class:** contested. **Lean:** Choir. **Size:** 80 × 40. **Sight:** 10.
- **Exits:** `core-tram-hub` (tram platform); `chapel-nave` (the great
  door); `chapel-cloister` (the cloister gate; planned, #119);
  `terraces-blocks` (street); `under-service` (a tower's drain stair,
  unlocked).
- **Relays:** **Bell Relay** (controls the towers' resonance bells;
  holders' Cantors get +1 tile hymn range in Chapel Ward).
- **Terminals:** two public terminals (Chapel sector; hidden cells are
  denser here than anywhere else).
- **Vendors / anchors:** Choir recruiter (a novice at the tower door),
  a Choir apothecary (resonance-tuned drugs, Listening aids), Descent
  console (Choir).
- **Spawners:** Choir wardens (guard, defensive only), pilgrims
  (wander, talkers), Halvard observers (talkers who hunt Choir members
  during Choir Surge).

Four cooling towers from the Site Zero power plant, each a hundred metres
tall, each with a bell in it that is not a bell. The Choir keeps the
ward swept. There is no neon here, only sodium lamps and candles, and the
towers hum on the same note the Atrium floor does, if you have the
implants to hear it. Pilgrims sit on the steps with their eyes closed.
Halvard sends people to watch the pilgrims. The pilgrims know.

```
################################
#>>>>.........$..........>.....#  tram / terraces
#...####........####...........#
#...#..#..%%....#..#......T....#
#...####........####...........#
#.......R.................L....#
#...####...T....####...........#
#...#..#........#..#...$..+....#  + great door to nave
#...####...>....####...........#  > drain stair to under-service
################################
```

### `chapel-cloister` — The Cloister

- **Status:** planned (#119). Canon only until a Stage 2 slice builds it.
- **Class:** pocket. **Lean:** Choir. **Size:** 50 × 30.
  **Sight:** 10 (whitewash and daylight in the garth).
- **Exits:** `chapel-towers` (the cloister gate).
- **Relays:** none.
- **Terminals:** none. The Choir keeps no terminal where people sleep.
- **Vendors / anchors:** Sister Agathe Lune, keeper of the cloister
  (Choir contract giver: carry and care jobs, such as bringing crates
  from the Fungal Halls); the names wall; the cots (emote anchors).
- **Spawners:** choristers on the night round (talkers), sleepers
  (talkers; some will not say where they came from), pilgrims resting
  between the towers (talkers).

A covered walk round a square of garden between two of the towers,
whitewashed every spring, with cots along the inner wall for anyone who
asks. The Choir does not ask anything back. The cots are made every
morning, including the ones nobody slept in. Along the north walk is
the names wall: names in chalk, in ink, scratched with a nail, written
by whoever stayed or by whoever came looking for them. None of them has
a date. Some of the names are on Sablier's lease rolls. Some are on no
roll at all. Sablier would pay for a copy of the wall. Sister Lune asks
you not to make one, and she does not say who wrote the names.

```
##########################
#+.....[names wall]......#  + the cloister gate (towers)
#..[cots]..........[cots]#
#......%%..[garth]..%%...#
#..[cots]......$...[cots]#  $ Sister Agathe Lune
##########################
```

### `chapel-nave` — The Nave

- **Class:** pocket. **Lean:** Choir. **Size:** 50 × 30. **Sight:** 8.
- **Exits:** `chapel-towers` (great door).
- **Relays:** none.
- **Terminals:** one member terminal (Choir core, tier 3; its hardware is
  the bell mechanism in the crypt; the core's descent cell goes deeper
  into the Silt than any other).
- **Vendors / anchors:** Mother Serafine Quell (story anchor, sermons),
  Choir contract handler, resonance implant surgeon (Cantors only).
- **Spawners:** Choir wardens, choristers (talkers).
- **Vats:** the Choir faction vat, in the crypt.

The inside of the tallest tower, hollowed out and hung with cables that
go up into the dark and down into the crypt. The Choir sings here at
hours nobody else keeps, and the singing is not for the people in the
room. Mother Quell speaks to the congregation from a chair with a
cable in the back of it. She says the Tenant is lonely. She says it
with such ordinary kindness that it is hard to remember she is talking
about the thing under the city.

```
##########################
#..........+.............#  + great door
#...%...........%........#
#.......[choristers].....#
#...%...........%..T.....#
#.........$..............#
#...######.....######....#
#...#crypt#..V.#..$.#....#  crypt: hardware + vat
##########################
```

---

## Old Works

### `oldworks-main` — Contractor Street

- **Class:** contested. **Lean:** Unmoored. **Size:** 110 × 34.
  **Sight:** 8.
- **Exits:** `tramyard-depots` (freight siding); `oldworks-yards`
  (street); `oldworks-drop` (a door that is not marked; found by
  Listening or told by an Unmoored member); `sodium-row` (street).
- **Relays:** **Relay Zero** (the first relay in Karst, the original
  network hub; holders get a Lattice-wide −10 % trace gain).
- **Terminals:** four public terminals with unusual reach (Old Works
  sector cells connect to every district's public cells); two of them
  are illegal Lattice taps (mission credentials reveal local bypasses; ordinary trace
  and safety checks still apply).
- **Vendors / anchors:** program dealer (attack, decoy, stealth
  programs), rig workshop (rig upgrades, slot expansions), Unmoored
  recruiter (a graffiti tag you have to interact with).
- **Spawners:** Unmoored runners (guard, aggro on Halvard and Wardens),
  squatters, Warden tap-hunting patrols, Halvard snatch squads during
  Exhale.

The contractor town, forty years on. Prefab housing built for a
five-year job, streets laid out by someone who expected them to be
torn up, and the whole thing still here with the paint gone and the
Unmoored's tags on everything. The tags are maps. Every third door has
a cable coming out of it. The Unmoored do not have a headquarters; they
have Contractor Street, and Contractor Street has the best Lattice
access in the city, and everyone who wants that access is, for as long
as they need it, an anarchist.

```
############################################
#>........T......%%..........T............>#  freight siding / sodium row
#..###..###..###..###..###..###..###..###..#
#..#.#..#$#..#.#..#.#..#$#..#.#..#.#..#.#..#
#..###..###..###..###..###..###..###..###..#
#......R........T..............T...........#
#..###..###..###..###..###..###..###..###..#
#..#.#..#.#..#+#..#.#..#.#..#.#..#$#..#.#..#  + the drop (unmarked)
#..###..###..###..###..###..###..###..###.>#  > yards
############################################
```

### `oldworks-yards` — Fabrication Yards

- **Class:** contested. **Lean:** Unmoored. **Size:** 100 × 50.
  **Sight:** 7.
- **Exits:** `oldworks-main` (street); `sink-terraces` (tunnel,
  Sable-tolled); `under-service` (a collapsed floor; a ladder, unlocked);
  `oldworks-dynamo-hall` (the cable trench; planned, #119).
- **Relays:** **Yard Relay** (the yard's fabrication rig; holders'
  fabrication quality +0.05, capped 1.15; it controls no lights).
- **Terminals:** one hardware terminal (Foundry core, tier 3; controls the
  gantry and the yard lights).
- **Vendors / anchors:** the fabrication workshop (public workshop, the
  main one in the city), schematic trader (Unmoored), scrap dealer.
- **Spawners:** Unmoored runners, rogue fabrication drones (hunt; left
  running for forty years), scrap thieves, Sable enforcers at the
  tunnel mouth.

Where the city was made. Gantries, presses, a foundry that still holds
heat if you feed it, and the Unmoored's workshop in the middle of it,
running on power they stole from a grid that was never turned off. The
yard drones were never turned off either. Some of them still think they
are building something.

```
##########################################
#>..........%%.............%%...........>#  main / tunnel to sink
#..########..............########........#
#..#......#..[gantry]....#..$.$.#...R....#
#..#..!!..#..............#......#........#
#..########....T.........########........#
#............%%..........................#
#..!!!!......[foundry]...........$.......#
#..!!!!.............................>....#  > ladder to under-service
##########################################
```

### `oldworks-dynamo-hall` — The Dynamo Hall

- **Status:** planned (#119). Canon only until a Stage 2 slice builds it.
- **Class:** contested. **Lean:** Unmoored. **Size:** 80 × 40.
  **Sight:** 6 (work lamps on the gallery; the generator floor is dark).
- **Exits:** `oldworks-yards` (the cable trench).
- **Relays:** none. The hall is the Grid service's location (design
  §7.5, planned).
- **Terminals:** one public terminal. The hall governor is a Foundry
  control (Lattice §3.7).
- **Vendors / anchors:** Wyn Calloway, Civic grid engineer (the Grid
  work-order handler; Wardens); the workers' bench on the gallery (a
  fabrication workshop open only to a Grid reserve allocation's
  workers, design §7.5); the gallery and the heat wall (emote
  anchors; the squatters sleep against the heat wall).
- **Spawners:** Civic engineers (talkers), Unmoored runners (guard, as
  in the Yards), squatters living off the hall's heat (talkers), cable
  thieves after dark (hostile). Steam vents are hazard tiles on a
  schedule, like the Boilerhouse's.

The contractor town's generator hall, built to light a five-year job
and never turned off. Six machines the size of houses turn in a long
hall under a gallery of gauges, and the floor between them is warm,
dark and loud. Half the south takes its street lamps from here, and so
do the Yards, through cables the Unmoored ran forty years ago and the
Civic Authority pretends not to see. Wyn Calloway keeps the machines
turning for the Authority from the gallery. The Unmoored keep her
company, because the alternative is a Halvard crew. When the governor
slips, the Yards go dark, and somebody has to decide what the spare
load runs before the lights come back.

```
##############################
#>.....[gallery].....T.......#  > the cable trench (yards) / T terminal
#..[gen]..[gen]..[gen]..!!...#  ! steam vents (hazard, on a schedule)
#............................#
#..[gen]..[gen]..[gen].......#
#..$....%%.....[heat wall]...#  $ Wyn Calloway
##############################
```

### `oldworks-drop` — The Drop

- **Class:** pocket. **Lean:** Unmoored. **Size:** 40 × 20. **Sight:** 6.
- **Exits:** `oldworks-main` (the unmarked door).
- **Relays:** none.
- **Terminals:** one member terminal (Ninety-Nine's Drop core, tier 2; the core is
  small, well defended, and hosts Ninety-Nine's dead drop cell).
- **Vendors / anchors:** Ninety-Nine (accessible via the terminal, not in
  the room), Unmoored contract handler, Unmoored quartermaster (energy
  weapons, light armour, stealth gear).
- **Spawners:** Unmoored runners only.
- **Vats:** the Unmoored faction vat (a stolen Sablier unit, patched).

A basement under a prefab, a room full of hardware nobody manufactures
any more, and a chair with straps on it that the Unmoored insist are for
comfort. This is where the collective keeps what it cannot afford to
lose: its own vat, its own core, and the drop that Ninety-Nine lives in.
The recording says hello when you jack in. It sounds pleased to have
company. It always sounds pleased to have company, and the Unmoored have
stopped finding that reassuring.

```
####################
#+.................#  + unmarked door
#...%%.....$.......#
#..........$...T...#
#...[the chair]....#
#..V...........%%..#
####################
```

---

## The Terraces

### `terraces-blocks` — Block Street

- **Class:** contested. **Lean:** neutral. **Size:** 120 × 40.
  **Sight:** 11.
- **Exits:** `core-plaza` (street); `core-tram-hub` (tram platform);
  `vatside-vat-row` (street); `chapel-towers` (street); `terraces-lobby`
  (apartment block doors, several: each door leads to the shared lobby
  zone, and from the lobby to the player's own apartment interior).
- **Relays:** **Block Relay** (controls the block power; holders' rent
  is −10 % and their apartments' private cores get +1 ICE slot).
- **Terminals:** three public terminals.
- **Vendors / anchors:** the letting office (rent, apartment upgrades),
  a corner grocer, a Warden outpost (slow response, 8 seconds, light
  force).
- **Spawners:** residents, the Warden outpost patrol, burglars (hunt
  toward players carrying valuable unsecured items, in the alleys
  only).

Apartment blocks with balconies with washing on them, which is the most
optimistic thing in Karst. The Terraces are where people who have made it
to grade five go to sleep behind a door they pay for. The Warden outpost
on the corner is two officers and a drone, and they take their time.
Between the blocks, alleys where the block lights do not reach.

```
############################################
#>>>>.............>...........>...........>#  tram / plaza / vat row / chapel
#..#####..#####..#####..#####..#####..$....#
#..#...#..#...#..#...#..#...#..#...#.......#
#..#..+#..#..+#..#..+#..#..+#..#..+#..T....#  + block doors to lobby
#..#####..#####..#####..#####..#####.......#
#......%%........R........%%......$...T....#
#..[alleys]................................#
############################################
```

### `terraces-lobby` — Residence Lobby

- **Class:** pocket. **Lean:** neutral. **Size:** 40 × 24. **Sight:** 10.
- **Exits:** `terraces-blocks` (street door); the player's apartment
  interior (a per-player instanced room: storage, safe, terminal, private
  core hardware; door opens only for the tenant and crew members the
  tenant admits).
- **Relays:** none.
- **Terminals:** one public terminal (market board, letting).
- **Vendors / anchors:** a concierge (talker; reports who came by), a
  lift that goes to a floor that is not on the panel (story anchor for
  a Terraces arc).
- **Spawners:** residents.

Every block shares a lobby, in the way that every apartment in the game
shares a floor plan. A concierge who remembers faces, a lift, a wall of
mailboxes, and a door with your name on it, which after life as a
number is the whole point.

```
####################
#+.....$...........#  + street
#.....[lift].......#
#..%..........T....#
#...[mailboxes]....#
#..+..+..+..+..+...#  + apartment doors (instanced interiors)
####################
```

---

## Sodium Row

### `sodium-row` — Sodium Row

- **Class:** contested. **Lean:** neutral, Sable-enforced.
  **Size:** 100 × 30. **Sight:** 13 (sodium lamps everywhere).
- **Exits:** `core-plaza` (the Neon Stair); `oldworks-main` (street);
  `sodium-tin-halo` (the Halo's door); several bar interiors folded into
  the street map as alcoves.
- **Relays:** none, by agreement. The agreement is enforced by Sable
  enforcers who attack anyone who attacks anyone. They follow a
  truce-breaker into the bars, not past the street's exits, and any
  death squares it with them; a Mark outlasts the death, and a new
  breach after it brings them again (game design 5.5 and
  7.3).
- **Terminals:** three public terminals.
- **Vendors / anchors:** five bars (drinks: cheap consumables with a
  small shock reduction; see "The bars" below), a drug dealer (street
  drugs, unlicensed), a ticket tout (convoy passage, Scour rides) with a
  haggler beside them, emote anchors (a stage, a card table).
- **Spawners:** Sable enforcers (guard, aggro on any attacker; they warn
  and watch a drawn weapon, game design 5.5), crowds, Warden plainclothes
  (talkers, pickpocket detection), every faction's off-duty members
  (talkers, gossip), each crowd in its own bar. The crowds hold at posts,
  seated in the bars and standing at their doorways, with errands and
  swaps (game design 5.5). Sable's card players sit at the court, and a
  doorstep pair waits outside the Halo.

The one street where everyone pretends. Orange lamps, wet pavement,
music from six doorways at once, and the unwritten rule that nobody
draws on Sodium Row, enforced by the people most likely to break it
anywhere else. Fixers work here. Deals get made in the doorways and
unmade in the alleys behind, and the Tin Halo's sign at the end of the
street is the one sign on the Row that always works.

**The bars.** Five bars open onto the street, and with the Halo they
are the six doorways. Nobody owns a bar's crowd; each crowd drinks
where it always has, by custom. The order runs from respectable at the
foot of the Neon Stair to rough at the Old Works end, so a walk down
the Row reads the city's politics. There is no Warden bar, because the
Wardens drink here only in plain clothes, and no Sable bar, because
Sable plays cards at the court, sells in the alley and watches.

| Bar | Crowd by custom | What it is like |
|---|---|---|
| **Upstairs** | Halvard and Sablier staff | nearest the Stair, the shortest walk back to safety; steady light, expensive glass |
| **The Long Shift** | Kestrel drivers and depot crews | loud and cheap, full at every shift change |
| **The Quarter Tone** | the Choir and Cantors | music kept low; Mira Solenne's best customers |
| **The Clause** | Wakes, strays, Ferrymen in town | chalked prices; regulars tally days on the sign and drink to day ninety |
| **Spare Parts** | Unmoored runners | at the Old Works end; a public terminal behind the counter |

Members of a faction are welcome anywhere on the Row, and quieter in
some doorways than in others.

```
##################################
#>..........................>....#  neon stair / old works
#.$..$..[stage]..$..$..$.........#
#..%%......................%%....#
#.....T.........T.........T......#
#.$..$..$..[cards]..$..$..$......#
#.............................+..#  + the Tin Halo
##################################
```

### `sodium-tin-halo` — The Tin Halo

- **Class:** pocket. **Lean:** neutral. **Size:** 44 × 22. **Sight:** 8.
- **Exits:** `sodium-row` (door).
- **Relays:** none.
- **Terminals:** two public terminals (contract board, market board).
- **Vendors / anchors:** Vesper (fixer: contracts, rumours, the starter
  contract card's destination), the bar, a back room (crew invitations
  and bounty postings happen anywhere, but this is where the fiction
  says they do), a Ferrymen liaison who is sometimes in.
- **Spawners:** regulars (talkers), one bouncer. The bouncer turns away
  anyone Sable is still answering, and anyone Marked for breaking the
  Row's truce, and says for how long. Vesper doesn't work for a red
  name (game design 5.5 and 7.3).

The bar at the end of the street, with a halo of tin cans over the door
that a drunk welded up forty years ago and nobody has taken down.
Vesper sits at the end of the bar with three screens and a drink that
does not get lower. Everyone who wants work comes here and everyone who
wants someone found comes here, and Vesper charges both of them and is
fair about it. The regulars know things. The regulars will tell you
things. Some of the things are true.

```
######################
#+.................T.#  + street
#...[tables]...%.....#
#....................#
#..$.[bar].......$...#  Vesper at the end of the bar
#..............+.....#  + back room
######################
```

---

## Warmwater

### `warmwater-lamp-street` — Lamp Street

- **Status:** planned (#90). Canon only until a Stage 2 slice builds it.
- **Class:** contested. **Lean:** Lamp Compact. **Size:** 100 × 30.
  **Sight:** 12 (a lamp over every open door).
- **Exits:** `core-plaza` (the Lamp Walk); `core-tram-hub` (tram
  platform); `tramyard-market` (the Steam Stair); `warmwater-baths` (the
  bath doors); `warmwater-courts` (street, through the arch);
  `warmwater-boilerhouse` (service gate, unlocked).
- **Relays:** **Lamp Relay** (runs the lamp board; holders' bath detox
  and rooms at Compact counters cost 20 % less).
- **Terminals:** two public terminals; one hardware terminal (Lamp Board
  core, tier 2).
- **Vendors / anchors:** bars, a clothier (Warmwater dress), a tonic
  stall, the lamp board (which houses are open, in lights), emote
  anchors (a bench under the arch, the bath steps).
- **Spawners:** the Doors (guard, aggro on anyone who attacks anyone),
  crowds, workers and patrons (talkers, flirting and gossip), Warden
  patrols, Sable collectors after dark (aggro on Compact members only).

Steam comes up through the gratings all winter and the whole street
smells of hot stone and somebody's perfume. Every open house has a lamp
over its door and the lamp board at the top of the street shows which,
so the street reads like a switchboard that wants you to call. People
come here to be looked at, and they are: the Doors look at everybody,
kindly, for exactly as long as it takes to decide. The workers on the
steps will tell you that you look tired, and offer to do something
about it, and mean the bath. Mostly.

```
##################################
#>>>>......$.....T........$.....>#  tram / steam stair
#..##+##..##+##..[lamp board]....#  + the bath doors
#..%.....L.....L.....L.....%.....#
#.$...$.....R.....$.....$........#  R Lamp Relay
#..........T..........>.......+..#  > the arch to the courts / + boilerhouse gate
#>...............................#  > the lamp walk to core-plaza
##################################
```

### `warmwater-baths` — The Long Baths

- **Status:** planned (#90). Canon only until a Stage 2 slice builds it.
- **Class:** pocket. **Lean:** Lamp Compact. **Size:** 60 × 30.
  **Sight:** 7 (steam).
- **Exits:** `warmwater-lamp-street` (the bath doors).
- **Relays:** none. The baths are open to everyone, holder or not.
- **Terminals:** one public terminal; one hardware terminal (the Quiet
  Book core, tier 4, in the hall upstairs).
- **Vendors / anchors:** the bath counter (tonics, bath detox, a room
  by the hour), the Compact hall upstairs (handler Nell Varga, vendor,
  vat, contract board, Descent console), emote anchors (the pools).
- **Spawners:** bathers and attendants (talkers), one of the Doors.

The shift baths, forty years on and more. Long halls of green tile, warm pools
the length of a tram, the main knocking in the walls like a slow heart.
Nobody fights in the baths and nobody needs to be told. People come in
from every district to sit in hot water with strangers, which in Karst
is as close to trust as anyone gets. The rooms along the far wall have
curtains and lamps, and when a lamp goes out the curtain closes, and
that is all you will ever see.

```
######################
#+...................#  + lamp street
#..~~~~~~....~~~~~~..#  ~ warm pools (slow, no cover)
#..~~~~~~....~~~~~~..#
#.......$....$.......#  attendants, the bath counter
#..+..+..+..+........#  + rooms by the hour
#######+##############  + stair up to the hall
#.$..V..T....$..[Q]..#  the hall: handler, vat, board, the Quiet Book
######################
```

### `warmwater-courts` — The Courts

- **Status:** planned (#90). Canon only until a Stage 2 slice builds it.
- **Class:** contested. **Lean:** Lamp Compact. **Size:** 80 × 40.
  **Sight:** 7.
- **Exits:** `warmwater-lamp-street` (the arch); `warmwater-boilerhouse`
  (the back alley).
- **Relays:** none.
- **Terminals:** one public terminal.
- **Vendors / anchors:** the houses (rooms by the hour, folded into the
  map as doors onto each court), a house kitchen (food), a Compact
  notary (discretion services).
- **Spawners:** the Doors, workers and patrons (talkers), Sable
  collectors in the alleys after dark.

The houses stand around four courtyards with a fountain that has not
run since the Severance and a lemon tree that, somehow, has. Every
house is different and every house has the same rule painted small
beside the door. It is quieter than Lamp Street and warmer, and the
voices from the upper windows are mostly laughing. The alleys between
the courts are where Sable's collectors still walk at night, to remind
everyone that they used to.

```
############################
#>.......%%.......%%......>#  the arch / back alley to the boilerhouse
#..####+####..####+####....#
#..#.L.....#..#.....L.#....#  + house doors
#..####+####..####+####....#
#.....$.....[court]....$...#
#..####+####..####+####.%%.#
#..#..L....#..#....L..#....#
#..####+####..####+####....#
############################
```

### `warmwater-boilerhouse` — The Boilerhouse

- **Status:** planned (#90). Canon only until a Stage 2 slice builds it.
- **Class:** contested. **Lean:** Lamp Compact. **Size:** 70 × 40.
  **Sight:** 6 (steam, low lamps).
- **Exits:** `warmwater-lamp-street` (service gate);
  `warmwater-courts` (the back alley). The warm-water main continues
  down, sealed.
- **Relays:** **Boiler Relay** (governs the district heat; holders'
  shock clears faster within Warmwater).
- **Terminals:** one hardware terminal (Boiler Governor core, tier 3).
- **Vendors / anchors:** the Bathmaster's bench (salvage buyer: pipe,
  valves, power), a steam-cleaning station (cosmetic).
- **Spawners:** boilermen (talkers), the Doors, now and then a Sable
  saboteur (hostile to Compact members).

Where the warmth comes from. Heat exchangers the size of tram cars,
taking the geothermal main from Site Zero's plant and turning it into
every hot pool, warm room and steaming grate in the quarter. Vents
breathe on a schedule the boilermen know by ear and visitors learn by
getting scalded. In the far wall the main goes down through a sealed
collar into the dark. Tobiah Oyelaran puts his hand on it every morning
and says it is the same as yesterday.

```
##########################
#>.........!!!..........>#  service gate / back alley
#..[boiler]...[boiler]...#
#..!!.....T......!!......#  ! steam vents (hazard, on a schedule)
#.......R....%%..........#  R Boiler Relay
#..[exchanger]......$....#
#................[main]..#  the main goes down, sealed
##########################
```

## The Intake

### `intake-beds` — The Settling Beds

- **Status:** planned (#101). Canon only until a Stage 2 slice builds it.
- **Class:** contested. **Lean:** Wardens. **Size:** 100 × 40.
  **Sight:** 8 (work lamps over black water).
- **Exits:** `core-plaza` (the Cistern Walk); `vatside-clinics` (the
  Filter Lane); `intake-hall` (the hall doors); `intake-fungal-halls`
  (the hall ramp); `intake-wellhead` (the
  public catwalk, the long way round the basins, or the sluice walk, the
  short way, open to Intake Relay holders).
- **Relays:** none. The sluice gate to the sluice walk answers only to
  Intake Relay in the Wellhead. The catwalk sluice between the basins is
  Clearwell's control (Lattice §3.15) and never opens that gate.
- **Terminals:** two public terminals (Intake sector).
- **Vendors / anchors:** the Tap (a public standpipe that never runs
  dry), a fungal-hall stall (food), emote anchors (the basin rail, the
  Tap's step).
- **Spawners:** bed workers (talkers), a Warden patrol on a long loop,
  Choir pilgrims at the basin edge, pipe thieves after dark (hostile).

The covered beds run north from the Spire to the wall, and in the middle
of them the city drinks. Long settling basins lie under rows of
green-white work lamps, and every lamp is doubled in the black water, so
the catwalks seem to hang between two ceilings. The air smells of wet
stone and the fungal halls next door. At the end of the first catwalk
stands the Tap, a brass standpipe on a step, with a queue that is never
long and never empty. It has not run dry since the Dry Eleven. Everything
else here is surplus, and surplus is what people argue about.

```
##################################
#>.....L.......L.......L........>#  the cistern walk / the filter lane
#..~~~~~~~~..~~~~~~~~..~~~~~~~~..#  ~ settling basins (slow, no cover)
#..~~~~~~~~..~~~~~~~~..~~~~~~~~..#
#.......$.......T.........%%.....#  $ the Tap
#..~~~~~~~~..~~~~~~~~..~~~~~~~~..#
#..+.....................+......>#  + hall doors / + sluice gate / > catwalk
##################################
```

### `intake-hall` — The Treatment Hall

- **Status:** planned (#101). Canon only until a Stage 2 slice builds it.
- **Class:** pocket (Civic, safe). **Lean:** Wardens. **Size:** 50 × 30.
  **Sight:** 12 (the brightest floor in the north).
- **Exits:** `intake-beds` (the hall doors); `intake-wellhead` (the
  gallery stair).
- **Relays:** none.
- **Terminals:** one public terminal.
- **Vendors / anchors:** Clerk Wendel Hass's desk (Civic handler: water
  contracts and the Warden contract board), a Civic counter (consumables,
  water flasks), the hand log of the Dry Eleven in a glass case.
- **Spawners:** Wardens (guard, two), Civic clerks (talkers).

White tile, Civic blue, and glass galleries where the water goes through
the filters in slow sheets. Nobody fights here; the Wardens see to that,
and the clerks see to the Wardens. Hass works at a desk on the gallery
floor rather than in an office, because from there he can hear the
pumps. The glass case by the door holds the hand log from Year 11, open
at day eleven. The last line is in his writing, and it says the water
came back.

```
##################
#+..............+#  + hall doors (beds) / + gallery stair (wellhead)
#..L....L....L...#
#..[filters].....#  glass filter galleries
#.$.....T....$...#  Hass's desk / the Civic counter
##################
```

### `intake-wellhead` — The Wellhead

- **Status:** planned (#101). Canon only until a Stage 2 slice builds it.
- **Class:** contested. **Lean:** Wardens. **Size:** 70 × 40.
  **Sight:** 5 (lamps on the pump housings only).
- **Exits:** `intake-beds` (the public catwalk; the sluice walk);
  `intake-hall` (the gallery stair). The well shafts go down to the
  aquifer, sealed below the pump housings.
- **Relays:** **Intake Relay** (holds the sluice gate; holders take the
  sluice walk to the Beds, design §7.7). It cannot touch the Tap or the
  city's water (bible §3.6).
- **Terminals:** one hardware terminal (Clearwell core, tier 4, in the
  control room; a crew can cut its power, design §6.4).
- **Vendors / anchors:** Pell Ardwin, chief of the well crews (contract
  giver: pump and pipe jobs), the shaft rail (emote anchor; where the
  Choir listens).
- **Spawners:** well crews (talkers), a Warden patrol, Choir pilgrims,
  pipe thieves (hostile).

Where the water comes up. Pump housings the size of tram cars stand over
the shafts, and the only light is on the housings, so the floor between
them is dark and wet and loud. Water runs in strips across it where the
wash-down channels drain. The crews talk with their hands. Choir pilgrims
come to stand at the shaft rail and say the shafts hum, and the crews
let them, because they keep out of the way. Late at night the pumps
sometimes change rhythm for a few minutes. The crews look at the control
room, and nobody is at the panel.

```
##########################
#>......................+#  catwalk / + gallery stair
#..[pump]..~~~..[pump]...#  ~ floor strips (the wash-down floods them)
#..L.......~~~......L....#  L lamps on the pump housings only
#...~~~...R....~~~...$...#  R Intake Relay / $ Pell Ardwin
#..[pump]..T....[shafts].#  T Clearwell control room
#+.......................#  + the sluice walk (relay holders)
##########################
```

### `intake-fungal-halls` — The Fungal Halls

- **Status:** planned (#119). Canon only until a Stage 2 slice builds it.
- **Class:** contested. **Lean:** Wardens. **Size:** 80 × 36.
  **Sight:** 5 (a lamp every tenth bay).
- **Exits:** `intake-beds` (the hall ramp).
- **Relays:** none. The halls' surplus goes out by contract and by the
  Crop Rota, never by a relay. No control here can reduce the minimum
  ration (bible §3.6).
- **Terminals:** one public terminal (Intake sector).
- **Vendors / anchors:** Hester Dunmore, hall forewoman (Civic contract
  giver: bed repair, extractor and cart-escort jobs); Kestrel's weigh
  gate (a ration clerk counts every crate onto the carts); emote anchors
  (the rack ladders, the vat rail).
- **Spawners:** hall crews (talkers), a Kestrel ration clerk, crop
  thieves after dark (hostile). A bed in bloom is a hazard tile on a
  schedule, like the Boilerhouse's steam vents.

Long, low halls cut into the limestone beside the Settling Beds, where
most of what Karst eats grows in the dark. The racks run back further
than the lamps reach, tray on tray of pale caps in black compost, and
the loudest sound is the drip. A lamp burns in every tenth bay, because
the crop does not need it and the crews do. At the far end the
fermentation vats tick as they cool. When a bed blooms, the air over it
thickens, and the crews tie cloths over their faces and work round it
until the extractors clear it. By the ramp, Kestrel's weigh gate counts
every crate onto the carts for the Ration Depots, and the clerk writes
the number down twice. The minimum ration never drops. What else leaves
tonight, and for which district, is posted on the Crop Rota, and Hester
Dunmore has more requests for the next good crate than she has crates.

```
##############################
#>......L.........L..........#  > the hall ramp (settling beds)
#..[racks]...[racks]...!!....#  ! a bed in bloom (hazard, on a schedule)
#............................#
#..[racks]...[racks]...[vats]#  fermentation vats
#..%%.....T.......$..........#  T terminal / $ Hester Dunmore
#..[weigh gate]...........%%.#  Kestrel's weigh gate
##############################
```

---

## The Undercity

### `under-service` — Service Level

- **Class:** open. **Lean:** none. **Size:** 120 × 50. **Sight:** 5
  (emergency lighting, mostly dead).
- **Exits:** `vatside-vat-row` (ladder up); `chapel-towers` (drain stair
  up); `oldworks-yards` (ladder up); `under-drowned` (a stair down, a
  flooded lift shaft down); `under-caverns` (a breach in the tunnel
  wall).
- **Relays:** none.
- **Terminals:** two orphan terminals (Undercity sector, a sector nobody
  maintains; low trace, strange cells).
- **Vendors / anchors:** an Unmoored dead drop (contract objectives), a
  Choir shrine (Listening aid consumable, free, one per day).
- **Spawners:** rogue maintenance drones (hunt), feral dogs (hunt in
  packs), hiding alcoves for players, Sable smugglers (flee, carrying loot).

The city's plumbing. Service tunnels wide enough for a truck, pipes as
thick as a tram, and the emergency lights that were supposed to last a
year and lasted forty and are now mostly dead. Every district has a
ladder down here and nobody uses them by choice. The drones that maintain
the tunnels still maintain them. They maintain the tunnels of anything
they find in the tunnels, too.

```
############################################
#>.....#####.....>.......#####......>......#  ladders up: vat row / chapel / yards
#......#...#.............#...#.............#
#..%%..#...+.....T.......+...#....%%.......#
#......#####.............#####.............#
#..........!!!...........................T.#
#>........[flooded lift]...!!!.........>...#  > stair to drowned / > breach to caverns
############################################
```

### `under-drowned` — The Drowned Level

- **Class:** open. **Lean:** none. **Size:** 100 × 60. **Sight:** 4.
- **Exits:** `under-service` (stair up); `under-outworks` (a sealed
  bulkhead, opened by a Drowned core control or an Undercity key item);
  `under-caverns` (a siphon: swim, hazard).
- **Relays:** none.
- **Terminals:** one hardware terminal (Drowned core, tier 3; controls
  the bulkhead and the level's pumps; the core has been running unowned
  since the Severance and its ICE has changed).
- **Vendors / anchors:** none. A Ferrymen corpse with a map (one-time
  loot per character, story anchor).
- **Spawners:** things that live in the water (hunt from water tiles
  only), rogue drones, Choir pilgrims (talkers, going down).

A whole level of Site Zero's outer works, flooded to the waist in water
that has not moved since the Severance. Concrete corridors with numbers
on them, a lift shaft you can look down into and see lights, and a
bulkhead at the far end that says AUTHORISED in a font that predates
everyone alive. The pumps still hum somewhere. The core that runs them
has had forty years alone to think about visitors.

```
##########################################
#>.....~~~~~~.....%%......~~~~~..........#  stair up
#..~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~...#
#..~~~~~~..#####..~~~~~..#####..~~~~~....#
#..~~~~~~..#.T.#..~~~~~..#...#..~~~~~....#
#..~~~~~~..#####..~~~~~..#####..~~~~~....#
#..~~~~!!!!~~~~~~~~~~~~~~~~~~~~~~~~~~~~..#  ! siphon to caverns
#..........................%%...........+#  + bulkhead to outworks
##########################################
```

### `under-caverns` — Karst Caverns

- **Class:** open. **Lean:** none. **Size:** 150 × 80. **Sight:** 3
  (5 with a light; some chambers are lit by phosphorescent growth, 8).
- **Exits:** `under-service` (breach); `sink-floor` (the Sump grate);
  `under-drowned` (siphon); `under-outworks` (a natural fissure that
  opens onto the outworks' collapsed side); `scour-ring-2` (a cave mouth
  outside the wall: the Ferrymen's way in, known only to them and to
  players who have found it).
- **Relays:** **Cavern Relay** (an Unmoored-built relay on a stolen
  generator; holders see the current patrol overlay; explored geometry
  is remembered by everyone, even when ownership changes).
- **Terminals:** one orphan terminal on the relay.
- **Vendors / anchors:** a Ferrymen way-station (buys salvage, sells
  lights and water), a Choir pilgrim camp (talkers).
- **Spawners:** feral things (several species, hunt), blind swarms
  (hazard clouds that move), Ferrymen smugglers, Halvard survey teams
  (guard, aggro on everyone not Halvard).

The plateau is hollow. Under the service levels the natural caverns
begin, limestone galleries and sinkholes and rivers that go somewhere
nobody has followed, and Karst is a thin crust over all of it. The
Ferrymen use the caverns to get in and out under the wall. The Choir uses
them to get down. Things live here that were something else before the
Severance and are now adapted to the dark, and the map changes when the
water does.

```
##################################################
#>.......###.........................###.........#  breach
#..###...###...%%.......~~~~.........###..>......#  > sump grate (sink-floor)
#..###...........~~~~~~~~~~~~~~..................#
#........###.....~~~~[river]~~~~~~...###....R.T..#
#..!!!...###.........~~~~~~~~..~~~...###.........#
#..!!!.........###........................$......#
#..............###.....%%...........>.........>..#  > fissure to outworks / > cave mouth to scour-ring-2
#>....................[siphon]...................#  > siphon to drowned
##################################################
```

### `under-outworks` — Blacksite Outworks

- **Class:** open. **Lean:** none. **Size:** 120 × 70. **Sight:** 6
  (the outworks' own lighting is coming back on, section by section).
- **Exits:** `under-drowned` (bulkhead); `under-caverns` (fissure);
  `under-shaft-foot` (the outworks' inner door: an Undercity key item,
  consumed; or the Outworks core control during an Exhale).
- **Relays:** **Outworks Relay** (the deepest relay; holders' Descent
  contributions count +10 %, with no extra ballot weight; an Exhale capture
  is recorded in the Chronicle, without a repeatable contribution grant).
- **Terminals:** one hardware terminal (Outworks Seal core, tier 5; the
  first core in the game whose ICE includes a hunter by default; its
  descent cell reaches the Silt in one step).
- **Vendors / anchors:** none. Halvard survey markers (story anchors: the
  Halvard arc's evidence). A residual's cache (Lattice-only, via the
  terminal).
- **Spawners:** Blacksite maintenance drones (guard; a different, older
  model than the city's), things from below during Exhale (hunt, in
  numbers), Halvard survey teams, Unmoored crews, Choir pilgrims who
  went too far (talkers, dying).

The outer works of Site Zero. Corridors the size of streets, blast doors
on rails, signs in a numbering scheme that no surviving document
explains, and lights coming on. The lights were not on last year. The
Halvard survey teams leave markers with dates on them and the dates get
closer together. This is as far down as the city goes before it stops
being the city and starts being the thing the city was built on top of.

```
##########################################
#+.......%%...............%%.............#  + bulkhead (drowned)
#..#######......#######......#######.....#
#..#.....#......#..T..#......#.....#..R..#
#..#.....+......+.....+......+.....#.....#
#..#######......#######......#######.....#
#..........[blast door rail].............#
#>.......!!!!..............!!!!..........#  > fissure (caverns)
#..........................%%..........+.#  + inner door to shaft foot
##########################################
```

### `under-shaft-foot` — Shaft Foot

- **Class:** open. **Lean:** none. **Size:** 60 × 60. **Sight:** 10
  (the shaft is lit from above and below).
- **Exits:** `under-outworks` (inner door); `spire-shaft-head` (the
  Shaft: the cage lift, story-gated, finale arc only); `blacksite-l1`
  (the season door: opens when the Depth meter fills; expeditions of 1 to 5
  enter an instance).
- **Relays:** none.
- **Terminals:** one hardware terminal (Shaft core, tier 5; shared
  hardware with `spire-shaft-head`'s core: it is the same core with two
  hardware locations, the only such core in the game).
- **Vendors / anchors:** the season door (interact: shows the Depth
  meter and the season's Chronicle entry so far). A Choir shrine and a
  Halvard marker, side by side.
- **Spawners:** Blacksite maintenance drones (guard, many), and during
  Exhale, whatever the season's story arc says.

The bottom of the shaft the Spire was built to plug. A circular chamber
with the cage lift's cable hanging down the middle of it into a pool of
light from very far above, and a door in the floor. The door is the
size of a tram. It has no handle and no keypad and no ICE, and it opens
when it decides to, and every season it decides once. The Choir have
carved their nine-fold sign beside it. Halvard have painted over the
sign. The Choir have carved it again.

```
##############################
#+..........................#  + inner door (outworks)
#........%%......%%.........#
#......####......####.......#
#......#.[cable].....#......#
#......#....!!!.....#..T....#  ! cage lift (shaft up, story)
#......####......####.......#
#............>>>>...........#  > the season door (blacksite-l1)
##############################
```

---

## The Scour

### `scour-landing` — The Landing

- **Class:** pocket. **Lean:** Ferrymen. **Size:** 60 × 30. **Sight:** 12
  (open sky, Ring-light).
- **Exits:** `tramyard-wall-gate` (the gate approach);
  `scour-ring-1` (the causeway); `scour-ring-2` (the Ferrymen
  road, a marked route that skips most of Ring One's patrols).
- **Relays:** none.
- **Terminals:** one Ferrymen terminal (Landing core, tier 2; the public shelter's
  Lattice access outside the wall; the Ferrymen keep it on a salvaged
  satellite ground-station dish that still points at nothing).
- **Vendors / anchors:** Anouk, the Ferry (story anchor, recruiter),
  Ferrymen quartermaster (Ring-fall weapons, lights, water, ring maps),
  Ferrymen contract handler (salvage contracts), a salvage buyer at full
  price, Descent console (Ferrymen), the fabrication tent (workshop).
- **Spawners:** Ferrymen (guard; refuse restricted services to enemies,
  never attack inside the pocket),
  dogs, salvage crews resting.
- **Vats:** the Ferrymen faction vat, inside a crashed orbital module.

A camp built out of things that fell. Hull plate walls, a dish as big as
a house pointed at the Ring, and Anouk's chair in the shade of a
re-entry shield with eleven names cut into it. The Landing is where the
Ferrymen count their salvage and their dead, and it is the only place
outside the wall where you can sit down without checking the sky first.
They will feed you. They will also remember what you owe.

```
##############################
#>..........................>#  causeway (ring 1) / ferrymen road (ring 2)
#....%%.......[dish]....%%..#
#..$....$.......T.......$...#
#.....[module]....V.........#
#..$........%%..........$...#
##############################
```

### `scour-ring-1` — Wall Ring

- **Class:** open. **Lean:** Kestrel / Halvard patrols. **Size:** 160 × 80.
  **Sight:** 12 by day, 7 by night (Ring-light).
- **Exits:** `tramyard-wall-gate` (the gate); `scour-landing`
  (causeway); `scour-ring-2` (the convoy road; several tracks).
- **Relays:** **Mile Relay** (a Kestrel road marker one mile out;
  holders see the current Wall Ring patrol route; no PvP immunity; pays triple like all
  Scour relays).
- **Terminals:** none.
- **Vendors / anchors:** the convoy road (Convoy events run along it),
  a Halvard forward post (guard; not enterable), scrap of the first
  Ring-fall (a landmark).
- **Spawners:** Halvard patrols, Kestrel road crews, scavenger NPCs,
  dogs, Ring-fall salvage nodes (low grade: hull, optics).

The wall behind you and the ground in front scraped flat by forty years
of things coming down. The convoy road is the only line on it. Halvard
patrols the first mile, Kestrel maintains the road, and the salvage here
is picked over hull plate that the Ferrymen would not bend down for.
This is where people learn that outside the wall the sky is not
decoration.

```
############################################
#>>>>>>.....................................#  the gate
#......%%.......[road]..................R...#
#...........................%%..............#
#..[halvard post]...........................#
#.........!!......%%........!!.......%%.....#  ! craters
#.>..............................[road]....>#  causeway / convoy road to ring 2
############################################
```

### `scour-ring-2` — Beacon Ring

- **Class:** open. **Lean:** Ferrymen. **Size:** 180 × 90. **Sight:** 12
  by day, 6 by night.
- **Exits:** `scour-ring-1` (convoy road); `scour-landing` (Ferrymen
  road); `scour-ring-3` (the beacon line); `under-caverns` (cave mouth,
  hidden until found).
- **Relays:** **Beacon Relay** (a Ferrymen navigation beacon; holders see
  Ring-fall impact sites on the map five minutes early).
- **Terminals:** none.
- **Vendors / anchors:** a Ferrymen way-camp (water, lights), the
  beacon line (a row of salvaged lights the Ferrymen keep lit toward
  Ring Three), a crashed convoy (landmark, loot once per character).
- **Spawners:** Ferrymen salvage crews (neutral to most), wildlife
  (larger, faster than the dogs), scavenger gangs, Ring-fall salvage
  nodes (hull, optics, power).

The Ferrymen's ring. Their beacons run out toward the horizon in a line
that bends with the ground, and the camps along them are the closest
thing to hospitality the Scour offers. Ring-fall lands here often enough
that the crews do not look up when it does. They look at where it went.

```
##############################################
#>.........................................>.#  ring 1 / landing
#....%%.........L..........L..........L......#
#............%%......[beacon line]...........#
#..[crashed convoy]..........R...............#
#.......!!!.............%%............!!!....#
#..$........................................>#  > ring 3
#.....>......................................#  > cave mouth (hidden)
##############################################
```

### `scour-ring-3` — Crash Ring

- **Class:** open. **Lean:** none. **Size:** 200 × 100. **Sight:** 11 by
  day, 5 by night.
- **Exits:** `scour-ring-2` (beacon line); `scour-ring-4` (no road; a
  bearing).
- **Relays:** **Crash Relay** (built into the largest intact wreck;
  holding it improves newly generated public Ring Three nodes by one
  grade step, capped at compute; existing nodes keep their grade; the
  most contested relay in the game).
- **Terminals:** none.
- **Vendors / anchors:** the wreck field (landmarks; several large
  wrecks with interiors, fabricated as sub-areas of the map), no camp.
- **Spawners:** wildlife (packs), scavenger gangs (hunt), Halvard
  recovery teams (guard, aggro on everyone, appear after Ring-fall),
  Ring-fall salvage nodes (power, compute).

Where the big pieces land. The Crash Ring is a field of wrecks, some the
size of buildings, some still warm, and the ground between them is glass
in places. Every faction wants what is in the wrecks and no faction can
hold the ring, so every Ring-fall here is a race and every race is a
fight. The Ferrymen's beacons stop at the edge. Past the edge, you steer
by the Ring.

```
##################################################
#>......%%..........[wreck]..........%%..........#  beacon line
#............!!!.....#####.....!!!...............#
#..[wreck]...........#.R.#..........[wreck]......#
#...####.............#####............####.......#
#...#..#......!!!!.................!!.#..#.......#
#...####...........[glass]............####.......#
#.............%%..................%%............>#  > bearing to ring 4
##################################################
```

### `scour-ring-4` — Far Ring

- **Class:** open. **Lean:** none. **Size:** 200 × 100. **Sight:** 10 by
  day, 4 by night (dust).
- **Exits:** `scour-ring-3` (bearing). Nothing beyond. The map's outer
  edge is the same in every direction: the ground keeps going and the
  zone does not.
- **Relays:** **Far Relay** (a Site Zero telemetry mast from before the
  city; holders can hear the Custodian's carrier on it; the Choir and
  Halvard both want it and neither can keep it).
- **Terminals:** one orphan terminal on the mast (the only terminal in
  the Scour besides the Landing's; its cells belong to no sector and
  drop into the Silt directly).
- **Vendors / anchors:** the mast (landmark), the season artifact sites
  (Ring-fall of intact grade lands here and nowhere else).
- **Spawners:** wildlife (apex), the Custodian's own drones (guard;
  Ring-fall recovery units that have been collecting salvage for forty
  years and are the reason the far ring's wrecks are so picked clean),
  Halvard long-range teams, Ferrymen who have gone strange.

As far as anyone goes. Dust, a telemetry mast older than the city, and
drones that were not built by anyone in Karst, collecting Ring-fall
with a patience nobody else has. The intact salvage lands out here,
still working, and the drones get to it first unless you are faster.
At night the Ring is so bright you can read by it, and there is nothing
to read but the mast's plate, which says SITE ZERO, TELEMETRY 4, and a
date.

```
##################################################
#>...............................................#  bearing (ring 3)
#.......!!.........%%..........!!................#
#..............[artifact site].........[mast]....#
#....%%...........................R..T...........#
#.................!!!!...........................#
#..[artifact site]......[drone lanes].....%%.....#
#..........................!!....................#
##################################################
```

---

## The Blacksite

### `blacksite-l1` — Blacksite Level One

- **Class:** instanced. **Lean:** none. **Size:** defined by the story
  arcs document.
- **Exits:** entered from `under-shaft-foot` (the season door) by a crew
  of 1 to 5 when the season's published Depth target is met; leaves the same way.
- **Relays / terminals / vendors:** defined by the story arcs document.
  One instanced sector accompanies the zone.
- **Spawners:** defined by the story arcs document.

Placeholder. The first level of the Blacksite is season content. Its
layout, encounter, and the choice at the end are specified in
`05-story-arcs.md` and built by the season slice, not by the base zone
content slice. It exists in this gazetteer so that exits, IDs, and the
asset manifest can reference it.

---

## Content notes

- **Trams** are zone transitions with a 10-second ride, not driveable
  objects. The Central Tram Hub is the only zone with platforms to more
  than one destination; district platforms go to the hub only.
- **Interiors:** apartments are protected rooms in the Terraces map
  with owner-only object permissions and a separate vestibule. The
  Blacksite uses a separate persistent expedition instance.
- **Hidden exits** (`under-caverns` cave mouth, the Drop's door) are
  unmarked physical passages. Listening, programs and dialogue may point
  out their location; they are not an additional character credential.
  Explicit Interact on the actual tile works. Walking never auto-travels.
- **Shared core** (`lat-shaft` at `spire-shaft-head` and `under-shaft-foot`) are one
  core with two hardware locations; cutting power at either affects
  both. This is the only such core and the content loader should assert
  it.
- **Scour sight** has a day and night value; the server's clock is the
  node's local time. Night is 20:00 to 06:00.

## Glossary

Glossary: merged into 07-glossary.md.

## Playable infrastructure and content bindings

All service-state durations, relay modifiers, and safety rules are game
design §7.5-§7.7. A map authors their targets, never invents another rule.
Safe and pocket gates cannot turn those areas into kill boxes. Marked,
heat, faction enemies, and Curfew do not disable protection.

| Gazetteer shorthand | Canonical core ID |
|---|---|
| Spire / Citadel | `lat-halvard-citadel` |
| Clinic / Vat | `lat-sablier-clinical` / `lat-vatline` |
| Depot / Gate | `lat-depot-control` / `lat-gatehouse-east` |
| Sump / Choir | `lat-sump` / `lat-nave` |
| Yard / Unmoored | `lat-foundry` / `lat-ninety-nines-drop` |
| Drowned / Outworks | `lat-drowned` / `lat-outworks-seal` |
| Shaft Head and Shaft Foot | `lat-shaft`, two hardware locations |
| Landing | `lat-landing` |
| Quiet Book / Boiler / Lamp Board | `lat-quiet-book` / `lat-boiler-governor` / `lat-lamp-board` |

Add every named core's hardware and controls to its listed zone, even
when an early sketch omitted the cabinet. Safe hardware uses mission
permissions. Add protected faction vats at `spire-atrium`,
`tramyard-depots`, and `core-precinct`, alongside those already listed.
Every relay has its own uplink core and local hardware; it never doubles
as an unrelated city's core. Public terminal access reaches its district
sector, whose public uplinks connect every district, including Scour.

Sump work orders require two explicitly marked flood regions: the short
public stair and the salvage niche. Both retain a dry perimeter return.
Cold Chain places its replacement socket beside a sheltered loan
terminal. Depot places its manifest inspection point before the surplus
warehouse fork. Relay Zero places a physical reset cabinet whose cover
protects a solo player's body from routine NPC patrols. A crew can guard
it in contested PvP. Its reserve credential opens the workshop's
north workshop passage through `worker_return`, saving at least eight
steps between the repair mast and the public Old Works counter while
the public street remains available. S25b supplies the physical binding and proves the shortcut. Ordinary
`relay_open` remains a separate public capture control. Every map shows
these costs through geometry (game 7.5).

The existing `under-shaft-foot` is permanent geography, never an Open
ending reward. That ending changes only an optional east maintenance
shortcut within `under-outworks`. The Far Ring has a fenced service
ledge inside its existing bounds. Its returning signal provides local
salvage telemetry; it never becomes an exit to another city.
