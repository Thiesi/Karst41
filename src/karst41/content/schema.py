"""Typed records for every content file (01-entities.md section 1).

Every record is a frozen dataclass. JSON keys equal the field names,
except where a field's metadata names a `key` (`class` is a Python
keyword). Closed sets are `Literal` types, so the decoder in
`formats.py` rejects any value outside them. Optional fields have
defaults; required ones do not.

These are content records only. Persistent state (01-entities.md
section 2) and live simulation state (section 3) belong to the server.
"""

from dataclasses import dataclass, field
from functools import cached_property
from typing import Any, Literal

from karst41.picture import Picture, album
from karst41.version import CONTENT_SCHEMA
from karst41.place import Theme

Tile = tuple[int, int]
"""A tile position `[x, y]`, zero-based from the top-left of the map."""

Number = int | float

# --- shared enums --------------------------------------------------------

Safety = Literal["safe", "pocket", "contested", "open"]
Relation = Literal["H", "N", "A"]
Tier = Literal["truecolor", "256", "16"]
PaletteVariant = Literal["default", "deutan", "protan"]
VoiceTag = Literal["CUST", "TEN"]
DamageType = Literal["kinetic", "energy", "chemical", "dissonance"]
TimerBasis = Literal["wall", "uptime"]
BundleStatus = Literal["active", "authoring"]

TIERS: tuple[Tier, ...] = ("truecolor", "256", "16")
VARIANTS: tuple[PaletteVariant, ...] = ("default", "deutan", "protan")


def _key(name: str) -> dict[str, str]:
    return {"key": name}


# --- terminal tables (03-terminal-ui.md sections 1 and 5) -----------------

LATTICE_EDGE_GLYPHS = tuple(f"lattice-edge-{kind}-{axis}"
    for kind in ("open", "gated", "hidden") for axis in ("h", "v"))
# Terminal UI 3 (l.589-598, #350 4a): cells by kind, core buildings and the dot field.
LATTICE_CELL_GLYPHS = ("lattice-cell", "lattice-cell-gated", "lattice-cell-hidden", "lattice-cell-uplink",
                       "lattice-cell-descent", "lattice-core-left", "lattice-core-right", "lattice-field",
                       "box2-h", "box2-v", "box2-tl", "box2-tr", "box2-bl", "box2-br",
                       # #350 4c: the floor plan's rooms and their contents.
                       "box-h", "box-v", "box-tl", "box-tr", "box-bl", "box-br",
                       "lattice-data", "lattice-control", "lattice-ice")


@dataclass(frozen=True)
class GlyphTable:
    """`glyphs.json`: the fixed glyph registry, glyph id to character."""

    glyphs: dict[str, str]
    schema: int = CONTENT_SCHEMA
    modern: dict[str, str] = field(default_factory=dict)
    """Optional substitutions keyed by CP437 fallback id (terminal UI 1)."""


@dataclass(frozen=True)
class Palette:
    """`palette.json`: role to tier to variant to colour value.

    Values are `#rrggbb` for truecolor, 0-255 for 256, 0-15 for 16
    (8-15 are drawn as bold-bright). Content never names a colour
    directly, only a role.
    """

    roles: dict[str, dict[Tier, dict[PaletteVariant, str | int]]]
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class ThemeTable:
    themes: dict[str, Theme]
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class LookRegion:
    theme: str
    rect: tuple[int, int, int, int] | None = None
    circle: tuple[int, int, int] | None = None
    """[x, y, radius in rows]; columns count half, as in the prototype."""


@dataclass(frozen=True)
class LookSign:
    at: Tile
    text: str
    role: str


@dataclass(frozen=True)
class LookMark:
    role: str
    at: Tile | None = None
    text: str = ""
    line: tuple[Tile, Tile] | None = None
    glyph: str = ""
    lamps: str = ""
    """A bank of ten lights belonging to a public tram service."""
    double: str = ""
    """A second setting of the same inlay on a two-column walking plan."""


@dataclass(frozen=True)
class Observation:
    """A detail visible from a stretch of street. First matching rectangle wins."""

    text: str
    night: str = ""
    rect: tuple[int, int, int, int] | None = None
    picture: str = ""
    """A public reverse angle on the architecture, never the occupants."""

    open_door: str = ""
    """Require a door that the current view discloses as open."""

    disabled: str = ""
    """Require a local light or display that the current view shows without power."""

    dispatch: str = ""
    """A local jack showing a Warden notice to the caller under heat."""

    after_tell: tuple[str, str] | None = None
    """A detail remembered after an exchange with a named speaker."""

    when: tuple[str, ...] = ()
    """The observer's own work and papers, read after testing the rectangle."""

    quilt: str = ""
    """A visible local object with three public rows of stitching."""

    close_up: str = ""
    """An object whose talk page follows this personal view of the street."""

    fill_blank: tuple[int, str] | None = None
    """A letter held over a space in the first line of a picture, at this offset."""
    touch: tuple[str, str, str] | None = None
    """Verb, object and what the caller feels at an otherwise idle table."""
    ask: str = ""
    """A public name to look for among the people in direct sight."""


@dataclass(frozen=True)
class Service:
    """Public platform number and a view out of each leg of the tram ride."""

    windows: tuple[str, str, str]
    platform: str = ""
    gatehouse: str = ""
    address: str = ""
    """One public address line for the ride. Silent if absent."""
    apron: str = ""
    """The public view from this platform, also on the ticket desk display."""
    notices: tuple[tuple[str, str], ...] = ()
    """Short text pairs to read on the platform. No ambient log traffic."""
    scenery: tuple[str, str, str] | None = None
    """Unlabelled views through this car's windows, in the same order as the text."""
    last_call: str = ""
    """Concourse announcement during the last ten seconds of boarding."""


@dataclass(frozen=True)
class Bystander:
    """A public appearance, shared by every NPC with this presented name."""

    detail: str
    moments: tuple[str, ...]
    night: str = ""
    stops: tuple[tuple[int, int, str], ...] = ()
    face: str = ""
    figures: tuple[str, ...] = ()
    """One public outfit, or a pose for each moment, stop and night line."""


@dataclass(frozen=True)
class StaffRound:
    """The duty sheet for a public, unarmed worker on a tram clock."""

    worker: str
    posts: tuple[tuple[str, str], ...]  # Caption and instruction, in timetable order.
    between: tuple[tuple[str, str], tuple[str, str]] | None = None
    """Pick out this public face between two personal exchanges, in direct sight."""


@dataclass(frozen=True)
class Marquee:
    """The sign faces on one public circuit and the notices they can carry."""

    terminal: str
    signs: tuple[Tile, ...]
    street: tuple[int, int, int, int]
    posters: dict[str, str]


@dataclass(frozen=True)
class Meeting:
    """A shared gesture at two adjacent public stops, only in direct sight."""

    first: tuple[str, int, int]
    second: tuple[str, int, int]
    frames: tuple[tuple[str, Picture], ...]
    answer: tuple[str, str, int, str] | None = None
    """A private substitute line in one frame, after an exchange."""


@dataclass(frozen=True)
class Pursuit:
    """One local machine in three attitudes, each a separate small packet."""

    level: Picture
    retreat: Picture
    cornered: Picture
    lost: str

    @cached_property
    def sheets(self) -> dict[str, dict[str, dict[str, Any]]]:
        return {p.id: album({p.id: p}) for p in (self.level, self.retreat, self.cornered)}


@dataclass(frozen=True)
class Look:
    """Entities 1.21; no scene, place, light or disclosure policy here."""

    id: str
    theme: str
    regions: tuple[LookRegion, ...] = ()
    signs: tuple[LookSign, ...] = ()
    marks: tuple[LookMark, ...] = ()
    glints: tuple[Tile, ...] = ()
    glint_role: str | None = None
    names: dict[str, str] = field(default_factory=dict)
    ambient: tuple[str, ...] = ()
    song: tuple[str, ...] = ()
    """What resonates here during a committed Choir Surge, in pairs."""
    observations: tuple[Observation, ...] = ()
    labels: dict[str, str] = field(default_factory=dict)
    facades: tuple[tuple[int, int, str], ...] = ()
    """Upper left and picture id. Only on charted blocks of solid wall."""
    canopies: tuple[tuple[int, int, str], ...] = ()
    """Public drawing over the unknown part of a walled shop, lifted on first sight."""
    services: dict[str, Service] = field(default_factory=dict)
    ways: tuple[tuple[int, int, str, str], ...] = ()
    """Fixed entries in a public street directory, never live reports."""

    map_cell: Tile | None = None
    """Column and row on the personal connection diagram, never a game tile."""
    map_note: str = ""
    """One line from the street, read back after visiting."""
    landings: dict[str, tuple[Tile, ...]] = field(default_factory=dict)
    """Which side of a posted counter to stand on for service."""
    entrances: dict[str, tuple[Tile, ...]] = field(default_factory=dict)
    """Explicit, interchangeable public doors under the same sign."""
    familiar: tuple[tuple[int, int, str, str], ...] = ()
    """Interior signs. Show only after this caller has seen the tile."""
    counters: dict[str, str] = field(default_factory=dict)
    """Continue through a posted door to a vendor or work desk once it is in sight."""
    self_service: dict[str, str] = field(default_factory=dict)
    """Explicit directory sign to counter id. A conversation has priority elsewhere."""
    people: dict[str, Bystander] = field(default_factory=dict)
    rounds: tuple[StaffRound, ...] = ()
    marquee: Marquee | None = None
    schema: int = CONTENT_SCHEMA
    meeting: Meeting | None = None
    pendants: Picture | None = None
    """A pair of hanging lights for the outside margins of a quiet indoor plan."""
    cutaways: tuple[Picture, ...] = ()
    """Close views delivered individually, only in their observation rectangles."""
    sights: dict[str, Pursuit] = field(default_factory=dict)
    """By NPC template, only for selected machines in this street."""

    @cached_property
    def sheets(self) -> dict[str, dict[str, dict[str, Any]]]:
        # Only the immutable public drawings. No name, time or other
        # substitution can enter the plate shared by readers of this look.
        return {p.id: album({p.id: p}) for p in self.cutaways}

    @cached_property
    def lights(self) -> dict[str, dict[str, Any]]:
        return album({self.pendants.id: self.pendants}) if self.pendants else {}


KeyContext = Literal["any", "zone", "lattice"]


@dataclass(frozen=True)
class KeyAction:
    context: KeyContext
    label: str


@dataclass(frozen=True)
class Keymap:
    id: str
    label: str
    bindings: dict[str, tuple[str, ...]]
    """Action id to normalised key names."""


@dataclass(frozen=True)
class KeymapTable:
    """`keymaps.json`: the action catalogue and the shipped keymaps."""

    actions: dict[str, KeyAction]
    keymaps: tuple[Keymap, ...]
    schema: int = CONTENT_SCHEMA


# --- tiles and zones (01-entities.md sections 1.1 and 1.2) ----------------

ObjectKind = Literal[
    "door", "terminal", "vendor", "vat", "relay", "cache", "tram_stop",
    "apartment_door", "light", "hardware", "descent_console", "workshop",
    "bank", "turret", "camera", "shutter", "cable_car", "pump", "lift",
    "patrol_beacon", "gate", "gantry", "salvage_node", "salvage_field",
    "storage", "apartment_safe", "bed", "fixture",
]


@dataclass(frozen=True)
class Hazard:
    damage_per_second: Number
    type: DamageType


@dataclass(frozen=True)
class TileType:
    id: str
    char: str
    """The single character that stands for this tile in `.map` files."""
    glyph: str
    """Glyph id in `glyphs.json` used to draw it."""
    colour: str
    """Palette role."""
    passable: bool
    cover: int = 0
    opaque: bool = False
    hazard: Hazard | None = None
    interaction: ObjectKind | None = None
    sound_line: str | None = None
    schema: int = CONTENT_SCHEMA
    movement_cost: int = 1  # Game design 5.2: ordinary ground.


@dataclass(frozen=True)
class TileTable:
    """`tiles.json`."""

    tiles: tuple[TileType, ...]
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class Emote:
    id: str
    first: str
    third: str
    targeted: str
    first_targeted: str


ExitKind = Literal["street", "door", "tram", "ladder", "lift", "gate", "cable"]
RequirementKind = Literal["pass", "key", "faction", "member", "story", "open"]


@dataclass(frozen=True)
class Requirement:
    kind: RequirementKind
    ref: str
    """Item id, faction id, or server-owned story route permission."""
    standing: int | None = None
    object: str | None = None  # Local latch for an open-state credential.


@dataclass(frozen=True)
class Exit:
    id: str
    tile: Tile
    target_zone: str
    target_tile: Tile
    kind: ExitKind
    requirement: Requirement | None = None
    hidden: bool = False
    """Unmarked; explicit Interact on its tile works (game 5.6).

    Listening, programs and dialogue may point out its location. There
    is no additional per-player entitlement to a physical passage.
    """
    relay: str | None = None  # Game 7.7 optional gate/cable passage.
    alternatives: tuple[Requirement, ...] = ()  # Game 5.6: complete OR credentials.
    locked_text: str | None = None
    out: bool = False  # Entities (#265): a way out of a place onto the street, drawn `»`.


@dataclass(frozen=True)
class Region:
    """An inclusive rectangle of tiles."""

    x: int
    y: int
    w: int
    h: int

    def contains(self, tile: Tile) -> bool:
        x, y = tile
        return self.x <= x < self.x + self.w and self.y <= y < self.y + self.h

    def overlaps(self, other: "Region") -> bool:
        return (self.x < other.x + other.w and other.x < self.x + self.w
                and self.y < other.y + other.h and other.y < self.y + self.h)

    def tiles(self) -> list[Tile]:
        return [
            (x, y)
            for y in range(self.y, self.y + self.h)
            for x in range(self.x, self.x + self.w)
        ]


@dataclass(frozen=True)
class Pocket(Region):
    """Zone disclosure, not dressing. Sight's `lit` rule is deferred."""

    charted: bool = False


@dataclass(frozen=True)
class Post:
    """#319 (Row 1b, from the round-4 demo): a resident's authored place.

    Each post is a possible home. A short errand leaves the home
    claimed. A seat has a shorter hold than a standing place (§5.5).
    """

    tile: Tile
    seated: bool = False


@dataclass(frozen=True)
class Visit:
    """A temporary stop, never a spawn point (§5.5)."""

    tile: Tile
    kind: Literal["counter", "doorway", "table"]


@dataclass(frozen=True)
class Spawner:
    id: str
    npc: str
    count: int
    respawn_seconds: int
    tile: Tile | None = None
    region: Region | None = None
    condition: str | None = None
    poses_as: str | None = None
    posts: tuple[Post, ...] = ()
    visits: tuple[Visit, ...] = ()


@dataclass(frozen=True)
class HousingAnchor:
    class_id: str
    room: str
    origin: Tile
    sector: str
    cell: str
    doorstep: Tile
    vestibule: Tile


@dataclass(frozen=True)
class ObjectSpec:
    id: str
    tile: Tile
    kind: ObjectKind
    params: dict[str, object] = field(default_factory=dict)
    essential: bool = False
    """Clinics, public vats, public uplinks: no control or event may
    deny them (01-entities.md section 5)."""
    housing: HousingAnchor | None = None


@dataclass(frozen=True)
class RoomMeta:
    id: str
    spawn: Tile
    objects: tuple[ObjectSpec, ...]
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class RoomBlueprint:
    meta: RoomMeta
    grid: tuple[tuple[str, ...], ...]

    @property
    def id(self) -> str:
        return self.meta.id


@dataclass(frozen=True)
class ApartmentClass:
    id: str
    name: str
    storage_slots: int
    core_tier: int
    rent: int
    key_item: str = "key_apartment"
    core_upgrade_to: int | None = None
    core_upgrade_price: int = 0
    lock_tier: int = 1
    lock_upgrade_to: int = 3
    lock_upgrade_price: int = 800
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class TileChange:
    tile: Tile
    tile_id: str


@dataclass(frozen=True)
class ZoneLayout:
    """A named, bounded geometry variant selected by a future subsystem."""

    id: str
    changes: tuple[TileChange, ...] = ()
    warning_tiles: tuple[Tile, ...] = ()
    alternate_routes: tuple[str, ...] = ()


@dataclass(frozen=True)
class ZoneMeta:
    """The `.json` sidecar of a zone, everything except the grid."""

    id: str
    name: str
    district: str
    safety: Safety
    sight_radius: int
    lean: str | None = None
    sight_radius_night: int | None = None
    exits: tuple[Exit, ...] = ()
    spawners: tuple[Spawner, ...] = ()
    objects: tuple[ObjectSpec, ...] = ()
    pockets: tuple[Pocket, ...] = ()
    lore: tuple[str, ...] = ()
    instanced: bool = False
    spawn: Tile | None = None
    layouts: tuple[ZoneLayout, ...] = ()
    sector: str | None = None
    charted: bool = False
    public: tuple[Region, ...] = ()
    moving_budget: int = 0
    schema: int = CONTENT_SCHEMA
    truce: str | None = None  # Game design 5.5/7.3: contested-zone keeper.


@dataclass(frozen=True)
class Zone:
    """A loaded zone: sidecar plus the grid of tile ids from its `.map`."""

    meta: ZoneMeta
    grid: tuple[tuple[str, ...], ...]

    @property
    def id(self) -> str:
        return self.meta.id

    @property
    def width(self) -> int:
        return len(self.grid[0]) if self.grid else 0

    @property
    def height(self) -> int:
        return len(self.grid)

    def tile_at(self, tile: Tile) -> str | None:
        x, y = tile
        if 0 <= y < self.height and 0 <= x < self.width:
            return self.grid[y][x]
        return None


# --- the Lattice (sections 1.3 to 1.6) -------------------------------------

CellKind = Literal["public", "gated", "hidden", "core_entrance", "descent"]


@dataclass(frozen=True)
class Uplink:
    sector: str
    cell: str
    requirement: str | None = None


@dataclass(frozen=True)
class Cell:
    id: str
    kind: CellKind
    pos: Tile
    """Grid position on the sector view (03-terminal-ui.md section 3)."""
    neighbours: tuple[str, ...]
    label: str
    requirement: str | None = None
    core_id: str | None = None
    lore: tuple[str, ...] = ()
    access: Literal["public", "gated", "hidden"] | None = None
    core_placeholder: bool = False
    planned_core: str | None = None
    uplink: Uplink | None = None
    gate_owner: str | None = None
    dialogue: str | None = None
    note: str = ""
    """#316 G3: a copy someone left in this cell, logged once per character on
    entering it while `note_when` (dialogue conditions) holds."""
    note_when: tuple[str, ...] = ()
    badge: str = ""
    """Short lettering on the wire. The caption always has the full label."""
    stamp: str = ""
    """The same destination in the four spaces beside an 80-column glyph."""
    cable: str = ""
    """A public inscription beneath the links when standing on this cell."""
    cable_picture: str = ""
    """Public mark beside the key, under the same conditions."""

    @property
    def access_kind(self) -> str:
        return self.access or (self.kind if self.kind in ("public", "gated", "hidden") else "public")


@dataclass(frozen=True)
class Sector:
    id: str
    district: str
    cells: tuple[Cell, ...]
    schema: int = CONTENT_SCHEMA
    entry: str | None = None
    layout_size: Tile = (8, 6)  # Game design 6.1: readable at 80x24.
    trace_policy: Literal["civic", "corporate", "black", "street", "none"] = "none"
    trace_owner: str | None = None
    theme: str | None = None
    """Presentation id; district is the fallback until sector themes land."""
    gallery: Picture | None = None
    """A pair of public views above and below the district wiring."""

    @cached_property
    def print_pair(self) -> dict[str, dict[str, Any]]:
        return album({self.gallery.id: self.gallery}) if self.gallery else {}


DataKind = Literal[
    "chits", "salvage_data", "contribution", "contract_key", "schematic", "text",
    "item", "program", "evidence",
]


@dataclass(frozen=True)
class DataSpec:
    id: str
    kind: DataKind
    respawn_seconds: int
    amount: int | None = None
    asset: str | None = None
    label: str = ""
    scope: Literal["shared", "identity", "mission"] = "shared"
    chance: Number = 1
    programs: tuple[str, ...] = ()
    cover: str = ""
    """Optional still on an owned identity text. Never grants a copy."""


ControlAction = Literal["open", "close", "disable", "enable", "toggle", "call"]
ControlScope = Literal["public", "mission", "private_vestibule", "expedition"]
ControlPermission = Literal["public", "contract", "member", "owner", "resident"]
SafetyPolicy = Literal["none", "route", "hazard"]
"""`route`: the control can close travel and must name an alternate
route. `hazard`: the control can create a hazard and may not target a
safe zone or pocket."""


@dataclass(frozen=True)
class ControlTarget:
    zone: str
    object: str


@dataclass(frozen=True)
class ControlSpec:
    id: str
    label: str
    target: ControlTarget
    action: ControlAction
    reset_seconds: int
    scope: ControlScope = "public"
    permission: ControlPermission = "public"
    safety_policy: SafetyPolicy = "none"
    owner_policy: bool = False
    warning_seconds: int = 0
    alternate_route: str | None = None
    """Exit id in the target zone that stays open while this one is shut."""
    revision: int = 1
    messages: tuple[str, ...] = ()
    """Fixed lettering on a public sign grid. Game §6.4."""
    echo: tuple[str, str] | None = None
    """After a committed switch, what the runner feels and what the street hears."""


@dataclass(frozen=True)
class Cutaway:
    """A view through the casing of a short, unguarded local circuit."""
    picture: str
    caption: str
    open_picture: str = ""
    open_caption: str = ""


@dataclass(frozen=True)
class Room:
    id: str
    neighbours: tuple[str, ...]
    data: tuple[DataSpec, ...] = ()
    controls: tuple[ControlSpec, ...] = ()
    ice: tuple[str, ...] = ()
    lore: tuple[str, ...] = ()
    label: str = ""
    pos: Tile = (0, 0)
    descent: bool = False
    ice_events: dict[str, str] = field(default_factory=dict)
    ice_patrols: dict[str, tuple[str, ...]] = field(default_factory=dict)
    exhibit: str = ""
    """An excerpt from the reader's own acquired evidence in this room."""
    cutaway: Cutaway | None = None
    insert: str = ""
    """Picture for a public second lore sheet in a floor plan."""
    drawing: str = ""
    """The room on a public plan. No occupants, contents or live state."""


@dataclass(frozen=True)
class HardwareLocation:
    zone: str
    tile: Tile | None = None
    object_id: str | None = None
    label: str = ""


@dataclass(frozen=True)
class Core:
    id: str
    name: str
    owner: str
    """Faction id or `private`."""
    tier: int
    hardware: tuple[HardwareLocation, ...]
    rooms: tuple[Room, ...]
    training: bool = False
    """The Wake training core: the only core allowed tier 0."""
    schema: int = CONTENT_SCHEMA
    template: bool = False
    owner_kind: Literal["faction", "institution", "neutral", "npc", "private", "relay", "abandoned"] = "faction"
    affiliation: str | None = None
    trace_policy: Literal["civic", "corporate", "black", "street", "none"] | None = None
    entry: str | None = None
    seal: str = ""
    """A public picture on the cabinet, with no facts about its rooms."""
    floor_plan: bool = False
    """#350 4c: the rooms' authored positions mirror a real place, so the door
    may draw them as its floor plan. An opt-in, never inferred from size."""


IceTrigger = Literal["entry", "data", "trace", "timer", "touch", "passage", "always"]
IceBehaviour = Literal["static", "roaming", "hunter"]
IceRole = Literal["gate", "alarm", "patrol", "deception", "displacement", "feedback"]
"""The readable role Inspect shows (00-game-design.md section 6.6)."""
ProgramClass = Literal["attack", "shield", "decoy", "loader", "key", "stealth", "utility"]


@dataclass(frozen=True)
class IceStats:
    tier: int
    integrity: int
    attack: Number
    meat_damage: int = 0


@dataclass(frozen=True)
class IceTemplate:
    id: str
    name: str
    class_: str = field(metadata=_key("class"))
    """Bestiary class, such as `tripwire` (03-lattice.md)."""
    role: IceRole = "alarm"
    tier: int = 1
    integrity: int = 1
    attack: int = 0
    cast_seconds: Number = 0
    cooldown_seconds: Number = 0
    trigger: IceTrigger = "entry"
    trigger_trace: int | None = None
    """Threshold when `trigger` is `trace`."""
    behaviour: IceBehaviour = "static"
    black: bool = False
    meat_damage: int = 0
    counters: tuple[ProgramClass, ...] = ()
    variants: tuple[str, ...] = ()
    """ICE ids a Choir Surge may swap in: non-black, equal or lower tier
    (00-game-design.md section 12)."""
    lore: tuple[str, ...] = ()
    schema: int = CONTENT_SCHEMA
    params: dict[str, Number | str | bool] = field(default_factory=dict)
    tier_stats: tuple[IceStats, ...] = ()
    counter_label: str = ""


ProgramEffectKind = Literal[
    "damage", "area_damage", "absorb", "trace", "cast_speed", "move_speed",
    "open_gate", "stealth", "reveal", "restore", "immunity", "decoy",
    "passive", "programs_bonus",
]
ProgramTarget = Literal["self", "ice", "room", "runner", "cell", "crew"]


@dataclass(frozen=True)
class ProgramEffect:
    kind: ProgramEffectKind
    amount: Number = 0
    params: dict[str, Number | str | bool] = field(default_factory=dict)


@dataclass(frozen=True)
class ProgramTemplate:
    id: str
    name: str
    class_: ProgramClass = field(metadata=_key("class"))
    tier: int = 1
    slots: int = 1
    cast_seconds: Number | None = 0
    """None for passive programs (Ledger)."""
    cooldown_seconds: Number | None = 0
    """None for passive or single-use programs."""
    effect: ProgramEffect = field(default_factory=lambda: ProgramEffect("passive"))
    source: str = ""
    price: int = 0
    acquisition_requires: tuple[str, ...] = ()
    cast_requires: tuple[str, ...] = ()
    trace_cost: int = 0
    target_class: ProgramTarget = "self"
    duration: Number = 0
    stacking_group: str | None = None
    schema: int = CONTENT_SCHEMA
    description: str = ""


@dataclass(frozen=True)
class SiltSpawn:
    template: str
    minimum: int = 1
    maximum: int = 1
    route: Literal["optional", "patrol", "signal"] = "optional"


@dataclass(frozen=True)
class SiltBand:
    id: str
    name: str
    depth: int
    ice: tuple[SiltSpawn, ...] = ()
    data: tuple[DataSpec, ...] = ()


@dataclass(frozen=True)
class SiltRules:
    minimum_cells: int = 8
    maximum_cells: int = 20
    minimum_sinks: int = 1
    maximum_sinks: int = 3
    hidden_fraction: Number = .2
    bands: tuple[SiltBand, ...] = ()
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class CharacterStart:
    id: Literal["hardline", "ghost", "cantor", "operator"]
    items: dict[str, int]
    equipment: dict[str, str] = field(default_factory=dict)
    implants: dict[str, str] = field(default_factory=dict)
    programs: tuple[str, ...] = ()
    hymns: tuple[str, ...] = ()
    rig_slots: int = 0
    recovery_items: dict[str, int] = field(default_factory=dict)
    schema: int = CONTENT_SCHEMA
    origin: str = ""


@dataclass(frozen=True)
class Introduction:
    """The back of a card. Directions to a public post, never a live position."""
    speaker: str
    reply: str
    address: str
    invitation: str
    ink: str


@dataclass(frozen=True)
class WakeCard:
    id: str
    name: str
    pitch: str
    pitch_short: str = ""  # Required by the validator (entities 1.20, #242).
    faction: str | None = None
    schema: int = CONTENT_SCHEMA
    introduction: Introduction | None = None


# --- items (section 1.7) ---------------------------------------------------

ItemClass = Literal[
    "weapon", "armour", "ammo", "implant", "resonance", "rig", "drug",
    "consumable", "drone", "salvage", "schematic", "key", "pass", "data",
    "misc",
]
ArmourSlot = Literal["body", "head", "legs", "hands"]
ImplantSlot = Literal["eyes", "arms", "legs", "spine", "skin", "cortex", "ears", "throat", "rig", "head", "torso"]


@dataclass(frozen=True)
class DamageOverTime:
    per_second: int
    seconds: Number


@dataclass(frozen=True)
class WeaponBlock:
    damage: int
    cooldown: Number | None
    accuracy: int | None
    damage_type: DamageType
    range: int | None = None
    """None for melee."""
    ammo: str | None = None
    melee: bool = False
    heavy: bool = False
    stamina: int | None = None
    """Stamina per swing, melee only."""
    dot: DamageOverTime | None = None
    shock: int = 0
    hits: int = 1
    targets: int = 1
    cone: int = 0


@dataclass(frozen=True)
class ArmourValues:
    kinetic: int = 0
    energy: int = 0
    chemical: int = 0
    dissonance: int = 0


@dataclass(frozen=True)
class ArmourBlock:
    slot: ArmourSlot
    armour: ArmourValues
    evasion: int = 0
    heavy: bool = False


@dataclass(frozen=True)
class AmmoBlock:
    recharge_price: int | None = None
    """Chits to recharge at a terminal, energy cells only."""


@dataclass(frozen=True)
class ImplantRequires:
    archetype: str | None = None
    faction: str | None = None
    standing: int | None = None


@dataclass(frozen=True)
class ImplantBlock:
    slot: ImplantSlot
    tolerance: int
    effects: dict[str, Number] = field(default_factory=dict)
    requires: ImplantRequires | None = None
    rig_slots: int | None = None
    portable: bool = False
    """A carried terminal rig; implanted rigs require surgery (game 8.5)."""


@dataclass(frozen=True)
class GradeDefinition:
    id: str
    grade: int
    title: str
    promotion: str
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class SkillDefinition:
    id: str
    name: str
    attribute: Literal["frame", "nerve", "cortex", "resonance"]
    uses: dict[str, Number]
    maximum: int = 100
    daily_cap: Number = 2
    schema: int = CONTENT_SCHEMA
    practice: str = ""


@dataclass(frozen=True)
class DrugBlock:
    effects: dict[str, Number]
    duration: Number
    crash: dict[str, Number]
    addiction_window: Number
    addiction_doses: int = 3


@dataclass(frozen=True)
class ConsumableBlock:
    effects: dict[str, Number]
    cooldown_class: str
    use_seconds: Number = 0
    uses: int = 1


@dataclass(frozen=True)
class DroneBlock:
    health: int
    speed: Number | None
    sight: int | None
    weapon: str | None = None
    tool: str | None = None
    evasion: int = 0
    attack: WeaponBlock | None = None
    control_range: int | None = None
    effects: dict[str, Number] = field(default_factory=dict)
    move_ms: int = 200
    hunt: bool = False


@dataclass(frozen=True)
class SalvageBlock:
    grade: str


@dataclass(frozen=True)
class SchematicBlock:
    output: str
    inputs: dict[str, int]
    skill_min: int = 0
    single_use: bool = False


@dataclass(frozen=True)
class QualitySpec:
    kind: Literal["none", "weapon_damage", "armour", "implant_effect", "drone_damage", "drone_effect"] = "none"
    key: str = ""


@dataclass(frozen=True)
class SalvageRules:
    weights: dict[str, dict[str, int]]
    minimum_nodes: int = 2
    maximum_nodes: int = 6
    minimum_units: int = 1
    maximum_units: int = 6
    respawn_seconds: int = 600
    harvest_seconds: int = 2
    craft_seconds: int = 3
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class Study:
    """Three views of a delivery. A saved reply changes the last caption."""

    picture: Picture
    turns: tuple[tuple[str, str], ...]
    """An action and the result of taking it, top to bottom on the strip."""
    speaker: str
    reply: str
    invitation: str
    memory: str


@dataclass(frozen=True)
class ItemTemplate:
    id: str
    name: str
    class_: ItemClass = field(metadata=_key("class"))
    tier: int = 1
    weight: Number = 0
    base_price: int = 0
    secured_default: bool = False
    description: str = ""
    """Inline catalog line (04-assets.md section 1)."""
    stack_max: int = 1
    maker: str | None = None
    requires_archetype: str | None = None
    weapon: WeaponBlock | None = None
    armour: ArmourBlock | None = None
    ammo: AmmoBlock | None = None
    implant: ImplantBlock | None = None
    drug: DrugBlock | None = None
    consumable: ConsumableBlock | None = None
    drone: DroneBlock | None = None
    salvage: SalvageBlock | None = None
    schematic: SchematicBlock | None = None
    quality: QualitySpec = field(default_factory=QualitySpec)
    no_vendor_sale: bool = False
    door_key: bool = False
    schema: int = CONTENT_SCHEMA
    illustration: str = ""
    handling: str = ""
    serve: Literal["eat", "drink"] | None = None
    plate: str = ""
    """A two-size scene for a counter with just this dish on sale."""
    taste: str = ""
    """A single private line, after eating or drinking the item."""
    study: Study | None = None


ITEM_BLOCKS: dict[str, str] = {
    "weapon": "weapon",
    "armour": "armour",
    "ammo": "ammo",
    "implant": "implant",
    "resonance": "implant",
    "rig": "implant",
    "drug": "drug",
    "consumable": "consumable",
    "drone": "drone",
    "salvage": "salvage",
    "schematic": "schematic",
}
"""Item class to the name of the block it must carry. Classes not listed
(key, pass, data, misc) carry no block."""


@dataclass(frozen=True)
class HymnTemplate:
    id: str
    name: str
    kind: Literal["hymn", "dissonance"]
    tier: int
    cast_seconds: Number
    cooldown_seconds: Number
    effect: dict[str, Number | str] = field(default_factory=dict)
    description: str = ""
    requires_one_of: tuple[str, ...] = ()
    schema: int = CONTENT_SCHEMA
    refrain: tuple[str, ...] = ()
    score: str = ""


VendorTier = Literal["list", "member", "restricted"]


@dataclass(frozen=True)
class VendorStock:
    item: str
    standing: int | None = None
    factions: tuple[str, ...] = ()
    archetype: str | None = None
    price_multiplier: Number = 1
    purchase_line: str = ""
    """#316 G4: logged once to the buyer when a purchase of this entry commits:
    narration (a place line), or `purchase_by`'s speech."""
    purchase_by: str | None = None
    """#316 G4: an NPC template; the purchase line is spoken as the nearest such body."""


@dataclass(frozen=True)
class Vendor:
    id: str
    name: str
    tier: VendorTier
    stock: tuple[VendorStock, ...]
    faction: str | None = None
    zone: str | None = None
    object_id: str | None = None
    requires_factions: tuple[str, ...] = ()
    requires_archetype: str | None = None
    price_multiplier: Number = 1
    salvage_multiplier: Number = 1
    daily_rotation: bool = False
    clinic: Literal["sablier", "black"] | None = None
    relay: str | None = None
    schema: int = CONTENT_SCHEMA


# --- relays (game design 7.4/7.7) -----------------------------------------

RelayBenefitKind = Literal[
    "shaft_telemetry", "surgery_fee", "vendor_refresh", "fast_gate",
    "cable_ride", "pump_telemetry", "hymn_radius", "trace_gain",
    "fabrication_quality", "rent_and_ice", "patrol_overlay",
    "depth_contribution", "convoy_patrol", "impact_forecast",
    "salvage_grade", "long_range_telemetry",
]


@dataclass(frozen=True)
class RelayBenefit:
    kind: RelayBenefitKind
    amount: Number = 0
    district: str | None = None


@dataclass(frozen=True)
class Relay:
    id: str
    name: str
    zone: str
    terminal: str
    core: str
    tier: int
    rate: int
    vendor: str
    benefit: RelayBenefit
    requires_level: bool = False


@dataclass(frozen=True)
class RelayTable:
    relays: tuple[Relay, ...]
    schema: int = CONTENT_SCHEMA


# --- NPCs and factions (sections 1.8 and 1.9) ------------------------------

BehaviourKind = Literal["idle", "wander", "patrol", "guard", "hunt", "aggro", "flee", "vendor", "talker", "warden"]


@dataclass(frozen=True)
class Attributes:
    frame: int
    nerve: int
    cortex: int
    resonance: int
    vitals: int


@dataclass(frozen=True)
class Behaviour:
    kind: BehaviourKind
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LootEntry:
    item: str
    chance: Number
    count: int = 1


@dataclass(frozen=True)
class NpcTemplate:
    id: str
    name: str
    grade: int
    attributes: Attributes
    faction: str | None = None
    weapon: str | None = None
    armour: str | None = None
    behaviours: tuple[Behaviour, ...] = ()
    dialogue: str | None = None
    vendor: str | None = None
    loot: tuple[LootEntry, ...] = ()
    xp: int = 0
    health: int | None = None
    attack: WeaponBlock | None = None
    training: bool = False
    lore: tuple[str, ...] = ()
    schema: int = CONTENT_SCHEMA
    presents: Literal["civilian", "warden", "security", "service", "hostile"] | None = None
    cover_name: str | None = None
    drone: bool = False  # Public appearance only. Training and ownership stay separate.


@dataclass(frozen=True)
class Rank:
    standing: int
    title: str


@dataclass(frozen=True)
class VatLocation:
    zone: str
    tile: Tile


@dataclass(frozen=True)
class Faction:
    id: str
    name: str
    short: str
    colour: str
    """Palette role."""
    relations: dict[str, Relation]
    hall: str | None = None
    vat: VatLocation | None = None
    recruiter: str | None = None
    ranks: tuple[Rank, ...] = ()
    vendor: str | None = None
    contracts: tuple[str, ...] = ()
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class FactionSite:
    """A physical binding can remain authoring while its faction is live."""

    id: str
    faction: str
    hall: str
    vat: VatLocation | None = None
    vendor: str | None = None
    recruiter_zone: str | None = None
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class FactionTable:
    """`factions.json`: the factions and the declared asymmetries.

    `asymmetries` lists the unordered pairs whose relation differs by
    direction; the validator requires it to be exactly the set the
    matrix contains (00-game-design.md section 7.2).
    """

    factions: tuple[Faction, ...]
    asymmetries: tuple[tuple[str, str], ...] = ()
    schema: int = CONTENT_SCHEMA


# --- contracts, evidence, services (sections 1.10, 2.12, 2.13) -------------

ContractVerb = Literal["fetch", "hack", "escort", "clear", "plant", "survey"]
InputAction = Literal["inspect", "carry", "interact", "wait", "channel", "lift", "flip", "enter"]
TargetKind = Literal["zone_object", "zone_tile", "core_room", "core_control", "npc", "item", "cell", "silt_data"]
StandingMode = Literal["propagate", "explicit"]
PHYSICAL_TARGETS = frozenset({"zone_object", "zone_tile", "npc", "item"})
"""#334: target kinds done in the world, by hand (E)."""
WAY_LABEL_MAX = 14
"""#334: cells for a way's label, so `J <label> 3s` fits the 80x24 row."""
PermitKind = Literal["patrol_window", "maintenance_credential", "route", "recipient"]


@dataclass(frozen=True)
class StageTarget:
    kind: TargetKind
    zone: str | None = None
    object: str | None = None
    tile: Tile | None = None
    core: str | None = None
    room: str | None = None
    control: str | None = None
    npc: str | None = None
    item: str | None = None
    sector: str | None = None
    cell: str | None = None
    data: str | None = None
    band: str | None = None


@dataclass(frozen=True)
class Stage:
    id: str
    verb: ContractVerb
    target: StageTarget
    input: InputAction
    completion: str
    receipt_key: str
    retry: bool = True
    resolution: Literal["lethal", "subdue"] | None = None
    """Required for `clear` stages."""
    label: str = ""
    quantity: int = 1
    target_pool: tuple[StageTarget, ...] = ()
    seconds: float = 0
    cost: str = "No fee."
    destination: StageTarget | None = None
    requires_item: str | None = None
    linked_control: StageTarget | None = None
    window_seconds: int = 0
    retry_from: str | None = None
    ways: dict[str, str] = field(default_factory=dict)
    """#334: labels for the ways shown beside the target, by key (E, J).
    The keys and seconds come from the engine; a missing label falls back
    to "by hand" (E) or "jack in" (J)."""
    speech: str = ""
    """#316 G1: a line spoken when this stage completes, as `speech_by`'s
    speech (Okafor at the envelope's hand-over)."""
    speech_by: str | None = None
    """The NPC template who speaks `speech`; the nearest such body names it."""
    by_speaker: bool = False
    """#316 stumble (a) (owner, 7500203438): E on a `speech_by` body within one
    tile performs this fetch, as E at its target does; the target keeps
    working. Vesper hands over her envelope and takes her parcel."""
    receipt_line: str = ""
    """#316 G1: narration logged when this stage completes, after `speech`
    and before the contract's own notices."""
    through_hatch: bool = False
    """At an instant pickup, the previous release feeds this shelf forward."""


@dataclass(frozen=True)
class Reward:
    chits: tuple[int, int] = (0, 0)
    standing: dict[str, int] = field(default_factory=dict)
    standing_mode: StandingMode = "propagate"
    xp: int = 0
    items: tuple[str, ...] = ()
    programs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Permit:
    kind: PermitKind
    target: str
    expiry_seconds: int
    binding: StageTarget | None = None
    audience: Literal['personal', 'public'] = 'personal'


@dataclass(frozen=True)
class PublicationOption:
    id: str
    label: str
    audience: Literal["handler", "faction", "public"]
    reward: Reward = field(default_factory=Reward)
    permit: Permit | None = None


@dataclass(frozen=True)
class ContractApproach:
    id: str
    label: str
    stages: tuple[Stage, ...]


@dataclass(frozen=True)
class StreetLead:
    """A public sign to start from. Not a second objective or a moving fix."""

    zone: str
    sign: str
    text: str
    shortcuts: dict[str, str] = field(default_factory=dict)
    """Optional zone to terminal ID. Only the currently offered jack counts."""


@dataclass(frozen=True)
class Inscription:
    """One of the lines a reader can put on their own copy."""
    id: str
    line: str
    lead: str
    reader: str = ""
    exchange: str = ""
    memory: str = ""
    address: tuple[str, str] | None = None  # Public directory and sign, never a live person.


@dataclass(frozen=True)
class Signing:
    """The giver's preferred public counter and words when signing alone."""
    zone: str
    desk: str
    where: str
    line: str
    freight: bool = False
    """The signed waybill can sponsor freight on its own public street route."""
    notes: dict[str, str] = field(default_factory=dict)
    """Handwritten on the counterfoil. Index by current stage only."""
    sealed: str = ""
    """Optional alternate picture until the assignment is complete."""
    paid: str = ""
    unpaid: str = ""
    """The giver's aside when a crewmate settles during the greeting."""


@dataclass(frozen=True)
class PersonalLine:
    """One different paragraph on a paid copy, chosen at settlement."""
    id: str
    speaker: str
    replies: tuple[str, ...]
    paragraph: int
    text: str


@dataclass(frozen=True)
class ContractTemplate:
    id: str
    giver: str = field(metadata=_key("faction"))
    """Faction id or `vesper`."""
    type: ContractVerb = "fetch"
    stages: tuple[Stage, ...] = ()
    params: dict[str, object] = field(default_factory=dict)
    reward: Reward = field(default_factory=Reward)
    min_grade: int = 0
    crew_scaling: bool = True
    story: bool = False
    season: int | None = None
    chain: str | None = None
    branch_group: str | None = None
    branch: str | None = None
    """This contract's outcome key within `branch_group`."""
    permit_scope: Permit | None = None
    publication_options: tuple[PublicationOption, ...] = ()
    evidence_assets: tuple[str, ...] = ()
    unlock_conditions: tuple[str, ...] = ()
    schema: int = CONTENT_SCHEMA
    name: str = ""
    approach_label: str = "Listed route"
    approaches: tuple[ContractApproach, ...] = ()
    service: bool = False
    """A repeatable, fixed-reward public work order, not a board job."""
    consequence: str = ""
    mission_data: tuple[DataSpec, ...] = ()
    event_only: bool = False
    """Offered only by the committed event source, never a board reroll."""
    leads: dict[str, StreetLead] = field(default_factory=dict)
    """Optional directions for a stage, by stage id."""
    pitch: tuple[str, ...] = ()
    """The giver's words on the offer, before the terms."""
    afterword: tuple[str, ...] = ()
    """Personal copy. Only a paid participant can read it or file it under Done."""
    personal_lines: tuple[PersonalLine, ...] = ()
    illustration: str = ""
    """Public drawing of the work, safe to show before acceptance."""
    inscriptions: tuple[Inscription, ...] = ()
    signing: Signing | None = None
    tallies: dict[str, tuple[str, ...]] = field(default_factory=dict)
    """Short lines for the intervening counts of a multi-target story stage."""
    post_route: bool = False
    """Publish this board job's addresses and counts before taking a slot."""


@dataclass(frozen=True)
class EvidenceRecord:
    """`evidence.json`: what a journal record shows when acquired.

    Observation, source and claim are separate fields (04-assets.md
    section 9); the source's claim is never presented as the finding.
    """

    id: str
    asset: str
    observation: str
    source: str
    claim: str
    related_objective: str | None = None
    schema: int = CONTENT_SCHEMA
    question: str = ""
    next_action: str = ""
    related_stage: str | None = None
    claimed_author: str = ""
    claimed_date: str = ""
    heading: str = ""
    cover: str = ""


EffectType = Literal[
    "hazard", "spawn_multiplier", "entry_restriction", "ice_variant",
    "salvage", "route_hold", "price_modifier", "reveal", "cache",
    "npc_spawn", "relay_pause", "heat_multiplier", "ability_magnitude",
    "key_drop", "event_contract", "convoy_route",
]


@dataclass(frozen=True)
class Effect:
    """A typed event or service effect. `zone` plus optional `region`
    scope physical effects; `sector` scopes Lattice ones."""

    type: EffectType
    zone: str | None = None
    region: Region | None = None
    sector: str | None = None
    warning_seconds: int = 0
    exits_closed: tuple[str, ...] = ()
    """For `entry_restriction` and `route_hold`: exit ids, as
    `zone/exit`, that the effect closes."""
    params: dict[str, Number | str | bool] = field(default_factory=dict)
    audience: Literal["public", "workers"] = "public"
    binding: StageTarget | None = None


@dataclass(frozen=True)
class Allocation:
    id: Literal["common", "reserve"]
    label: str
    effects: tuple[Effect, ...] = ()
    detail: str = ""


@dataclass(frozen=True)
class ServiceNodeTemplate:
    """`services.json`: an authored public service (00-game-design.md
    section 7.5). Live state is the server's `ServiceNode`."""

    id: str
    name: str
    zone: str
    core: str
    target_objects: tuple[str, ...]
    allocations: tuple[Allocation, ...]
    schema: int = CONTENT_SCHEMA
    contract: str | None = None
    normal_effects: tuple[Effect, ...] = ()
    fault_effects: tuple[Effect, ...] = ()
    safe_return: str = ""
    fault_label: str = ""


# --- dialogue (section 1.11, 04-dramatis-personae.md Part III) -------------

DIALOGUE_CONDITIONS: dict[str, tuple[str, ...]] = {
    "first_meeting": (),
    "met": ("TALKER",),
    "not_met": ("TALKER",),
    "grade_below": ("N",),
    "grade_at_least": ("N",),
    "is_wake": (),
    "unnamed": (),
    "named": (),
    "hurt": (),
    "reprinted": (),
    "shipped": (),
    "card": ("CARD",),
    "sign_reads": ("PLATE",),
    "standing_below": ("FACTION", "N"),
    "standing_at_least": ("FACTION", "N"),
    "member_of": ("FACTION",),
    "not_member_of": ("FACTION",),
    "enemy_of_me": (),
    "marked": (),
    "not_marked": (),
    "has_contract": ("CONTRACT",),
    "contract_stage": ("CONTRACT", "N"),
    "completed_contract": ("CONTRACT",),
    "wrote": ("CONTRACT", "INSCRIPTION"),
    "finished_contract": ("CONTRACT",),  # Everything done, paid or not.
    "no_share": ("CONTRACT",),  # A signed worker, no personal pay due on completion.
    "copied": ("CORE", "PERMANENT_TEXT"),
    "told": ("TALKER", "REPLY"),
    "not_told": ("TALKER", "REPLY"),
    "has_item": ("ITEM",),
    "season_stage": ("STAGE",),
    "chronicle_choice": ("N", "OPTION"),
    "event_active": ("EVENT",),
    "archetype": ("ARCH",),
    "balance": ("BALANCE",),
    "has_evidence": ("EVIDENCE",),
    "receipt": ("RECEIPT",),
    "service_state": ("SERVICE", "STATE"),
    "legal": (),
    "not_legal": (),
    "signatory": (),
    "not_signatory": (),
    "visits_below": ("VISITS",),  # S48c3c-2: talk-page opens before this one, N 1-9.
    # #350 4e: the caller's latest run of a core, and anyone's recent run of it.
    "core_traced": ("CORE",),
    "core_took": ("CORE", "CORE_ITEM"),  # A data or control id of that core, or `nothing`.
    "core_run_recent": ("CORE",),
    # #369 (ruling 7408115660): the caller has bought or lifted the city forecast at least once.
    "got_forecast": (),
    # #316 batch 3a (7425953356): the caller has any saved run of that core.
    "core_ran": ("CORE",),
}
"""The closed condition set and each condition's argument kinds."""

TALKER_CONDITIONS = frozenset({"first_meeting", "visits_below", "enemy_of_me", "sign_reads"})
"""#316 step 5: conditions about the talker itself, so never on a terminal note."""

SEASON_STAGES = ("open", "level_open", "finale_done")
BALANCES = ("CUST", "TEN", "EVEN")
SERVICE_STATES = ("normal", "fault", "repairing", "allocated")
ARCHETYPES = ("hardline", "ghost", "cantor", "operator")

OfferKind = Literal["contract", "vendor", "service", "recruit", "travel", "ask", "tell", "read", "forecast"]
"""`read` (S48c2): `ref` names text assets `<ref>-1`, `<ref>-2`, ...; they open as text pages.
`forecast` (#316, 7386824397): a priced read of the city's next event, sold on
the talk page; `ref` names the vendor whose price rules apply.
`tell` records a chosen exchange in personal progress under (talker, ref)."""

FORECAST_LINES = ("forecast-plan", "forecast-quiet", "forecast-held")
"""#316: a forecast seller's sale lines, in this order: a plan is committed,
the quiet read, the caller already holds the current read. Like an ask's
answer, ordinary selection never picks them."""

CHARACTER_NAME_MAX = 24  # Game design 4, cells. Also bounds private spoken greetings.


def addressed(text: str, name: str) -> str:
    """One literal, personal salutation. Neither string is a format string."""
    return f"{name}. {text}" if name else text


@dataclass(frozen=True)
class DialogueLine:
    id: str
    text: str
    when: tuple[str, ...] = ()
    tag: VoiceTag | None = None
    required: bool = False
    """Never skipped by the balance weighting (00-game-design.md 13.4)."""
    call_name: bool = False
    """In this caller's conversation only, say their name if they have signed."""


@dataclass(frozen=True)
class Keepsake:
    """A private impression of a completed exchange. It has no item value."""
    title: str
    picture: str
    caption: str


@dataclass(frozen=True)
class Offer:
    kind: OfferKind
    label: str
    hotkey: str
    ref: str
    when: tuple[str, ...] = ()
    # Entities 1.11 (S44): an `ask` offer's player question; `ref` names the
    # talker's own answer line, which ordinary selection never picks.
    asks: str = ""
    # A question the speaker can draw attention to on the street.
    invite: str = ""
    picture: str = ""
    keepsake: Keepsake | None = None
    follow: str = ""
    """One conversational turn after this speaker's named question.
    Only available on the live page. No dialogue stack or hidden keys.
    """
    narrated: bool = False
    """A public speaker's answer describes an action in the caller's log."""


@dataclass(frozen=True)
class Bark:
    text: str
    weight: int = 1
    min_interval_seconds: int = 90


@dataclass(frozen=True)
class DialogueNode:
    """`dialogue/<id>.json`: one talker."""

    id: str
    name: str
    lines: tuple[DialogueLine, ...]
    faction: str | None = None
    title: str = ""
    offers: tuple[Offer, ...] = ()
    barks: tuple[Bark, ...] = ()
    terminal: bool = False
    machine_mind: bool = False
    """Scripted machine-mind encounters need a line in each voice."""
    schema: int = CONTENT_SCHEMA
    stitches: tuple[str, ...] = ()
    """An opt-in cloth. Only these three replies contribute to public totals."""
    receiver: str = ""
    """A fixed view of a public workplace on its Lattice line."""


# --- scripts: the opening's beats (S48c2, #220 section 4) -------------------

ScriptLineKind = Literal["speech", "system", "danger", "combat", "reward"]

# The closed trigger set (technical lead, S48c2). Polled: the runner reads
# them each tick, only while the current beat waits on one. Pushed: lesson
# facts and hooks, through `Characters.lesson`.
SCRIPT_POLLED = frozenset({"region", "steps", "seconds", "target_set", "zone_entered"})
SCRIPT_PUSHED = frozenset({
    "drone_woke", "first_hit", "fired", "drone_down", "drone_skipped", "disarmed",
    "jacked_in", "ice_warned", "ice_down", "lifted", "jacked_out",
    "record_opened", "template_read", "name_prompt", "name_entered", "kit_issued", "talk_opened",
})
SCRIPT_TRIGGERS = SCRIPT_POLLED | SCRIPT_PUSHED
# Facts kept as lesson progress in the wake record (for `requires`/`unless`
# and the record's conditional lines, #220 beat 9).
LESSON_HINT_MAX = 70  # Presentation lead: 78 minus "  ? help"; a lesson hint is never cut.
HINT_ROW_MAX = 78     # The hint row at 80x24.
LESSON_FACTS = frozenset({"drone_woke", "first_hit", "fired", "jacked_in", "ice_down", "lifted"})


@dataclass(frozen=True)
class ScriptTrigger:
    """One trigger from the closed set (`server/script.TRIGGERS`).

    `region` is x, y, w, h in the script's zone; `count` is steps or
    seconds; `value` narrows a pushed fact (an archetype for
    `template_read`, a zone id for `zone_entered`).
    """

    name: str
    region: tuple[int, int, int, int] | None = None
    count: int = 0
    value: str = ""


@dataclass(frozen=True)
class ScriptLine:
    """One line. Speech is queued and paced; every other kind is said at once.

    With no `when`, a line is queued when its beat begins; otherwise it is
    queued when any of its triggers fires (once). `after` chains it `delay`
    seconds after another line is spoken; a line with both `when` and
    `after` is armed by its trigger and follows only once armed (runner
    contract fix 1, amended 2026-11-14). `requires` and
    `unless` name lesson facts (`first_hit`, `fired`, `jacked_in`,
    `drone_woke`, `lifted`) that must, or must not, have happened.
    """

    id: str
    text: str
    speaker: str = ""
    name: str = ""
    """The log name for a speaker who is not a talker (the Wake Outfitter)."""
    kind: ScriptLineKind = "speech"
    when: tuple[ScriptTrigger, ...] = ()
    after: str = ""
    delay: float = 0
    anchor: bool = False
    """Never dropped while the caller is in the hall (#220 section 4, marked with a dagger)."""
    fight: bool = False
    """May be spoken during the drone fight (6.2, 6.5)."""
    record: bool = False
    """May be spoken while the record or the name prompt is open (9.1-9.7)."""
    adjacent: bool = False
    """Said only straight after its `after` line, with no other speech
    between them; otherwise skipped (6.5 points back at 6.2's voice; #322,
    technical lead 2026-11-29)."""
    requires: tuple[str, ...] = ()
    unless: tuple[str, ...] = ()
    call_name: bool = False
    """A private line of speech can call the signed player by name."""


@dataclass(frozen=True)
class ScriptHint:
    """A lesson hint for the objective slot (terminal UI 11, at most 70 cells).

    Shown, in order, once `after` (a lesson fact) holds, until `key` (a
    keymap action) has been used once, or `until` (a fact) holds; then
    never again for that character. `{action}` names a key from the
    caller's keymap.
    """

    text: str
    key: str = ""
    after: str = ""
    until: str = ""


@dataclass(frozen=True)
class ScriptBeat:
    id: str
    lines: tuple[ScriptLine, ...] = ()
    next: tuple[ScriptTrigger, ...] = ()
    """The beat ends when any of these fires; the next beat begins."""
    hints: tuple[ScriptHint, ...] = ()


@dataclass(frozen=True)
class RecordDetail:
    """The decant record's conditional last line per template (#220 beat 9)."""

    archetype: str
    text: str
    requires: tuple[str, ...] = ()


@dataclass(frozen=True)
class Errand:
    """The errand line in the hint row's objective slot, per zone (#220 beat 10)."""

    zone: str
    text: str
    short: str
    target: str | None = None
    """#334: the zone the errand leads to. Marks its way with the same
    route search as job guidance; the text stays presentation-only."""
    counter: str | None = None
    """A public fixture at the end of the errand, not a person's live position."""


@dataclass(frozen=True)
class OnceHint:
    """A one-time hint row, kept as a per-character flag, not runner state."""

    id: str
    text: str
    zone: str = ""
    steps: int = 0
    seconds: int = 0
    short: str = ""


@dataclass(frozen=True)
class HallSign:
    """A short, persistent direction on the opening floor."""
    region: Region
    heading: str
    lines: tuple[str, ...]
    when: tuple[Literal["unnamed", "issued", "cards", "practice", "personal", "armed",
                        "punched", "down", "passed", "copied", "unread_sheet"], ...] = ()
    after_tell: tuple[str, str] | None = None
    focus: str = ""
    """Require the current E choice by fixture or exit ID, or visible public name."""
    ask: str = ""
    """Which public face to show first if already in sight."""
    after_meeting: str = ""
    """Require a conversation in this caller's own meeting record."""


@dataclass(frozen=True)
class Script:
    """`scripts/<id>.json`: the opening's beats (#220 section 4)."""

    id: str
    zone: str
    beats: tuple[ScriptBeat, ...]
    details: tuple[RecordDetail, ...] = ()
    errands: tuple[Errand, ...] = ()
    hints: tuple[OnceHint, ...] = ()
    late_card: str = ""
    """Caller-only narration when a card is taken after the record."""
    signs: tuple[HallSign, ...] = ()
    schema: int = CONTENT_SCHEMA


def script_speaker(npcs: dict[str, NpcTemplate], speaker: str) -> str | None:
    """#317: a scripted speaker's label is its NPC's display name, the one
    name every NPC template with that dialogue shares; None when no NPC has
    it or two disagree (the validator rejects both)."""
    names = {npc.name for npc in npcs.values() if npc.dialogue == speaker}
    return next(iter(names)) if len(names) == 1 else None


# --- walls: a voice in the walls (S48d, S48 part 5) --------------------------

# The closed trigger set (technical lead, S48d rulings, 2026-11-19).
WallTriggerName = Literal["bump", "idle", "region", "zone_entered", "jack_in", "jack_out", "death_decant"]


@dataclass(frozen=True)
class WallTrigger:
    """`bump` N blocked moves into terrain in a row; `idle` S seconds with no
    input; `region` standing in any of `rects` (x, y, w, h in the line's one
    zone); `zone_entered` within 30 s of arriving; `jack_in`, `jack_out` and
    `death_decant` on every occurrence (once per character comes from the line)."""

    name: WallTriggerName
    count: int = 0
    rects: tuple[tuple[int, int, int, int], ...] = ()


@dataclass(frozen=True)
class WallLine:
    """One unattributed line, at most once per character. No speaker, ever:
    the reader rejects a `speaker` or `name` key. `answer`, when set, follows
    as a second entry and the two are fitted whole as a pair. `zones` empty
    means any zone. `<name>` is the only token: the caller's character name."""

    id: str
    trigger: WallTrigger
    text: str
    zones: tuple[str, ...] = ()
    answer: str = ""


@dataclass(frozen=True)
class WallVoice:
    """`walls.json`: the layer's lines, the off switch and the per-evening cap.

    Not a mechanics-fingerprint input: it moves no tile, exit, object or rule.
    """

    enabled: bool = False
    per_evening: int = 3
    """Lines per evening, where an evening is one login (carried across a reconnect)."""
    lines: tuple[WallLine, ...] = ()
    schema: int = CONTENT_SCHEMA


# --- events, routes, seasons (sections 1.12, 1.13, 2.14, 2.15) -------------


@dataclass(frozen=True)
class Announce:
    start: str | None = None
    mid: str | None = None
    end: str | None = None


@dataclass(frozen=True)
class EventVariant:
    id: str
    effects: tuple[Effect, ...]


@dataclass(frozen=True)
class EventTemplate:
    id: str
    name: str
    where: tuple[str, ...]
    """Zone or sector ids."""
    duration_seconds: int
    cooldown_seconds: int
    weight: int
    basis: TimerBasis = "wall"
    effects: tuple[Effect, ...] = ()
    variants: tuple[EventVariant, ...] = ()
    announce: Announce = field(default_factory=Announce)
    route: str | None = None
    selection: Literal['all', 'one'] = 'all'
    """Reserve all listed places, or choose one place before publication."""
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class Waypoint:
    zone: str
    tile: Tile


@dataclass(frozen=True)
class Route:
    id: str
    waypoints: tuple[Waypoint, ...]
    speed: Number
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class FinaleChoice:
    id: str
    label: str
    chronicle: str
    """Text asset id."""
    balance_delta: int
    standing: dict[str, int] = field(default_factory=dict)
    condition: str | None = None


@dataclass(frozen=True)
class FinaleLine:
    text: str
    """Text asset id."""
    tag: VoiceTag
    guaranteed: bool = True


@dataclass(frozen=True)
class SeasonLevel:
    zone: str
    sector: str


@dataclass(frozen=True)
class RelationOverride:
    a: str
    b: str
    value: Relation


@dataclass(frozen=True)
class SeasonDefinition:
    number: int
    title: str
    depth_target: int
    contribution_weights: dict[str, int]
    level: SeasonLevel
    phases: tuple[str, ...]
    """Expedition checkpoint ids, in order."""
    finale_choices: tuple[FinaleChoice, ...]
    finale_lines: tuple[FinaleLine, ...] = ()
    relations_override: tuple[RelationOverride, ...] = ()
    story_chains: tuple[str, ...] = ()
    schema: int = CONTENT_SCHEMA


# --- assets (sections 1.14 and 1.15) ----------------------------------------


@dataclass(frozen=True)
class TextAsset:
    id: str
    body: str
    format: Literal["md", "txt"]


@dataclass(frozen=True)
class ArtMeta:
    """The JSON sidecar of an `.ans` art block."""

    width: int
    height: int
    min_tier: Tier = "16"
    variants: tuple[str, ...] = ()
    """Art asset ids of the tier or width variants."""
    schema: int = CONTENT_SCHEMA


@dataclass(frozen=True)
class ArtAsset:
    id: str
    meta: ArtMeta
    data: bytes


# --- bundles (02-architecture.md section 15.3) ------------------------------

BUNDLE_KINDS = (
    "zones", "sectors", "cores", "items", "programs", "ice", "npcs",
    "factions", "faction_sites", "contracts", "events", "routes", "seasons", "dialogue",
    "text", "art", "evidence", "services", "vendors", "hymns", "starts", "wake_cards", "emotes", "relays",
)


@dataclass(frozen=True)
class Bundle:
    """`bundles/<id>.json`: a named set of content with a status.

    Content no bundle lists is base content and always active. An
    `authoring` bundle may hold unresolved references; nothing active
    may reference into it, and an active bundle may depend only on
    active bundles.
    """

    id: str
    status: BundleStatus
    members: dict[str, tuple[str, ...]]
    depends: tuple[str, ...] = ()
    schema: int = CONTENT_SCHEMA
