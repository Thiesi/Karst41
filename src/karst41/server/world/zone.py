"""Zone state and composable geometry (architecture 6.1 and 15.2)."""

from collections import deque
from dataclasses import dataclass, field
from collections.abc import Callable, Set
from typing import Any
import random

from karst41.content.schema import ObjectSpec, Tile, TileType, Zone, ZoneLayout
from karst41.server.world.actors import Actor
from karst41.server.clock import TICK_HZ

DOOR_KINDS = ("door", "apartment_door", "shutter", "gate")

MIN_HAZARD_WARNING_TICKS = 5 * TICK_HZ  # Game design 7.7 / entity controls.


@dataclass
class ObjectState:
    spec: ObjectSpec
    open: bool | None = None
    in_use: str | None = None
    progress: int = 0
    state: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class GeometryLayer:
    source: str
    layout: ZoneLayout
    starts: int
    expires: int


@dataclass
class ZoneInstance:
    template: Zone
    tiles: dict[str, TileType]
    seed: int
    tick: int = 0
    actors: dict[str, Actor] = field(default_factory=dict)
    objects: dict[str, ObjectState] = field(default_factory=dict)
    caches: dict[str, object] = field(default_factory=dict)
    salvage_nodes: dict[str, object] = field(default_factory=dict)
    listeners: set[str] = field(default_factory=set)
    layers: dict[str, GeometryLayer] = field(default_factory=dict)
    geometry: dict[Tile, str] = field(default_factory=dict)
    revision: int = 0
    entry_policy: Callable[[Actor | None, Tile], bool] = field(default=lambda actor, tile: True, repr=False)
    # None identifies public ground allowed to every actor. Actor policies
    # may additionally admit private floors; they cannot deny public ground.
    position_update: Callable[[Actor], None] = field(default=lambda actor: None, repr=False)
    escape_origin: Callable[[Actor], Tile] = field(default=lambda actor: actor.position, repr=False)
    geometry_revision: int = 0
    # #194: Spawners.location's per-region cache of statically passable ground, held
    # on the instance so a rebuilt instance always starts cold.
    # Spawners._ground: per spawner, up to GROUND_STATES (map state, ground) entries (#277, C4).
    spawn_ground: dict[str, list[tuple[Any, ...]]] = field(default_factory=dict, repr=False, compare=False)
    # #318: reachable()'s (template, landings, tiles), held on the instance (no module state).
    reach: tuple[Zone, frozenset[Tile], frozenset[Tile]] | None = field(default=None, repr=False, compare=False)
    rng: random.Random = field(init=False, repr=False)
    doors: dict[Tile, ObjectState] = field(init=False, repr=False)
    _opaque_rows: tuple[int, ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self.objects = {spec.id: ObjectState(spec, spec.params.get("open", self.tiles[self.template.tile_at(spec.tile)].passable) if spec.kind in DOOR_KINDS else None)
                        for spec in self.template.meta.objects}
        self.doors = {obj.spec.tile: obj for obj in self.objects.values() if obj.spec.kind in DOOR_KINDS}
        # Bit x of row y says the template blocks light at (x, y).
        self._opaque_rows = tuple(sum(1 << x for x, key in enumerate(row) if self.tiles[key].opaque)
                                  for row in self.template.grid)

    @property
    def id(self) -> str:
        return self.template.id

    @property
    def dormant(self) -> bool:
        return not self.listeners and not self.layers

    def wake(self, tick: int) -> int:
        if tick < self.tick:
            raise ValueError("zone ticks cannot go backwards")
        elapsed = tick - self.tick
        self.tick = tick
        return elapsed

    def activate(self, listener: str, tick: int) -> int:
        elapsed = self.wake(tick) if not self.listeners else 0
        self.listeners.add(listener)
        return elapsed

    def deactivate(self, listener: str, tick: int) -> None:
        self.listeners.discard(listener)
        if not self.listeners:
            self.wake(tick)

    def adjacent_objects(self, at: Tile) -> list[ObjectState]:
        """Underfoot and the eight neighbours in current registry order.

        Include covered, empty and locked objects. The caller still decides
        access and priority. A drop can change the answer between two keys.
        """
        x, y = at
        left, right, top, bottom = x-1, x+1, y-1, y+1
        return [obj for obj in self.objects.values()
                if left <= obj.spec.tile[0] <= right and top <= obj.spec.tile[1] <= bottom]

    def adjacent_actors(self, at: Tile) -> list[Actor]:
        """The same square, including the occupant and private actors."""
        x, y = at
        left, right, top, bottom = x-1, x+1, y-1, y+1
        return [actor for actor in self.actors.values()
                if left <= actor.x <= right and top <= actor.y <= bottom]

    def safety_at(self, tile: Tile) -> str:
        meta = self.template.meta
        return "pocket" if any(region.contains(tile) for region in meta.pockets) else meta.safety

    def allows_hostile(self, tile: Tile) -> bool:
        return self.safety_at(tile) not in ("safe", "pocket")

    def tile_id(self, tile: Tile) -> str | None:
        return self.geometry.get(tile, self.template.tile_at(tile))

    def can_enter(self, actor: Actor | None, tile: Tile) -> bool:
        return self.passable(tile) and self.entry_policy(actor, tile)

    def passable(self, tile: Tile, grid: dict[Tile, str] | None = None) -> bool:
        effective = grid if grid is not None else self.geometry
        key = effective.get(tile, self.template.tile_at(tile))
        if key not in self.tiles:
            return False
        if tile in effective:
            return self.tiles[key].passable
        door = self.doors.get(tile)
        return door.open is True if door is not None else self.tiles[key].passable

    def remembers_truly(self, cells: dict[Tile, str]) -> bool:
        """#326: remembered terrain still describes this map.

        Memory records `tile_id`, which is the template's tile or, under a
        geometry layer, the layer's tile. Layers come from the zone's
        declared layouts, except an event hazard, which paints its sites with
        a hazard tile on the spot (`event_world.py`, review 7260650636), so a
        remembered hazard tile is transient and still true. Door, shutter and
        lockdown controls change a door's state, not its tile. Any other
        cell means the map changed since it was seen, so the caller drops
        the zone's whole memory: half an old corridor is worse than none
        (technical lead, #326).
        """
        layouts: dict[Tile, set[str]] = {}
        for layout in self.template.meta.layouts:
            for change in layout.changes:
                layouts.setdefault(change.tile, set()).add(change.tile_id)

        def true(tile: Tile, key: str) -> bool:
            if self.template.tile_at(tile) == key or key in layouts.get(tile, ()):
                return True
            kind = self.tiles.get(key)
            return kind is not None and kind.hazard is not None
        return all(true(tile, key) for tile, key in cells.items())

    def reachable(self, landings: frozenset[Tile] = frozenset()) -> frozenset[Tile]:
        """#318: the floor a walk can reach from the spawn, an exit or a landing.

        Walking terrain of the template only: geometry layers are temporary
        and live door state is not the map. A door counts as walkable unless
        it is `locked` and not open: an apartment or Lattice-controlled door
        can still be opened by someone, a locked one without a latch cannot.
        A saved tile outside this set is stranded, so login recovers it
        through the spawn. Cached on the instance per template and landings.
        """
        cached = self.reach
        if cached is not None and cached[0] is self.template and cached[1] == landings:
            return cached[2]
        template = self.template
        doors = {spec.tile: spec for spec in template.meta.objects if spec.kind in DOOR_KINDS}

        def walkable(tile: Tile) -> bool:
            key = template.tile_at(tile)
            if key is None or key not in self.tiles:
                return False
            spec = doors.get(tile)
            if spec is not None:
                return not (spec.params.get('locked') and not spec.params.get('open'))
            return self.tiles[key].passable

        seeds = {ex.tile for ex in template.meta.exits} | set(landings)
        if template.meta.spawn is not None:
            seeds.add(template.meta.spawn)
        seen = {tile for tile in seeds if walkable(tile)}
        pending = deque(seen)
        while pending:
            x, y = pending.popleft()
            for tile in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
                if tile not in seen and walkable(tile):
                    seen.add(tile)
                    pending.append(tile)
        result = frozenset(seen)
        self.reach = template, landings, result
        return result

    def opaque(self, tile: Tile) -> bool:
        if not (0 <= tile[0] < self.template.width and 0 <= tile[1] < self.template.height):
            return True
        if tile in self.geometry:
            return self.tiles[self.geometry[tile]].opaque
        door = self.doors.get(tile)
        return door.open is False if door is not None else bool(self._opaque_rows[tile[1]] & (1 << tile[0]))

    def barrier_rows(self) -> tuple[int, ...]:
        """Opaque cells for one field of view. Never retain across a latch or a layer change."""
        if not self.geometry and not self.doors:
            return self._opaque_rows
        walls = list(self._opaque_rows)
        # Only doors and geometry can disagree with the template.
        # Consult opaque() even where a layer covers a door.
        for tile in self.doors.keys() | self.geometry.keys():
            x, y = tile
            if 0 <= x < self.template.width and 0 <= y < self.template.height:
                if self.opaque(tile):
                    walls[y] |= 1 << x
                else:
                    walls[y] &= ~(1 << x)
        return tuple(walls)

    def barriers(self) -> Set[Tile]:
        """Expand the current barriers for callers that need individual cells."""
        return {(x, y) for y, row in enumerate(self.barrier_rows())
                for x in range(row.bit_length()) if row & (1 << x)}

    def set_door(self, object_id: str, opened: bool) -> bool:
        obj = self.objects[object_id]
        if obj.spec.kind not in DOOR_KINDS:
            raise ValueError("object is not a door")
        if not opened and any(a.position == obj.spec.tile for a in self.actors.values()):
            return False
        if obj.open != opened:
            before = obj.open
            obj.open = opened
            if not self.safe_geometry(self.geometry):
                obj.open = before
                return False
            self.geometry_revision += 1
            self.revision += 1
        return True

    def safe_geometry(self, grid: dict[Tile, str]) -> bool:
        """Every composed state keeps essential services and escape reachable."""
        for tile, key in grid.items():
            if self.template.tile_at(tile) is None or key not in self.tiles:
                return False
            if self.tiles[key].hazard and not self.allows_hostile(tile):
                return False
        if any(not self.passable(actor.position, grid) for actor in self.actors.values()):
            return False
        starts: list[tuple[Actor | None, Tile]] = (
            [(None, self.template.meta.spawn)] if self.template.meta.spawn is not None else [])
        starts += [(actor, self.escape_origin(actor)) for actor in self.actors.values()]
        required = {obj.spec.tile for obj in self.objects.values() if obj.spec.essential}
        required.update(ex.tile for ex in self.template.meta.exits if not ex.hidden and ex.requirement is None)
        public: set[Tile] = set()
        for actor, start in starts:
            if not self.passable(start, grid):
                return False
            # Once public services share a component, every actor starting
            # there has the same escape. Do not flood the city per caller.
            if actor is not None and start in public:
                continue
            seen = {start}
            pending = deque([start])
            while pending:
                x, y = pending.popleft()
                for tile in ((x + 1, y), (x, y + 1), (x - 1, y), (x, y - 1)):
                    key = grid.get(tile, self.template.tile_at(tile))
                    if (tile not in seen and self.passable(tile, grid)
                            and self.entry_policy(actor, tile) and not self.tiles[key].hazard):
                        seen.add(tile)
                        pending.append(tile)
            if not required <= seen:
                return False
            if actor is None:
                public = seen
        return True

    def schedule_layout(self, source: str, layout_id: str, tick: int, duration: int, warning: int = 0) -> None:
        layout = next((item for item in self.template.meta.layouts if item.id == layout_id), None)
        if layout is None or duration <= 0 or warning < 0:
            raise ValueError("invalid layout change")
        # Game design 7.7 / control contract: hazardous geometry warns 5 s.
        if any(self.tiles[change.tile_id].hazard for change in layout.changes) and warning < MIN_HAZARD_WARNING_TICKS:
            raise ValueError("hazards require at least five seconds warning")
        self.layers[source] = GeometryLayer(source, layout, tick + warning, tick + warning + duration)
        self.revision += 1

    def compose(self, tick: int) -> None:
        expired = [key for key, layer in self.layers.items() if tick >= layer.expires]
        for key in expired:
            del self.layers[key]
        grid: dict[Tile, str] = {}
        for source, layer in sorted(self.layers.items()):
            if layer.starts <= tick:
                grid.update({change.tile: change.tile_id for change in layer.layout.changes})
        if grid != self.geometry:
            if not self.safe_geometry(grid):
                # Admit layers in stable source order. A conflicting closure
                # stays pending, rather than retaining a now-expired layer.
                grid = {}
                for tile, key in self.geometry.items():
                    if any(a.position == tile for a in self.actors.values()) and not self.passable(tile, {}):
                        grid[tile] = key
                for source, layer in sorted(self.layers.items()):
                    if layer.starts <= tick:
                        proposal = {**grid, **{change.tile: change.tile_id for change in layer.layout.changes}}
                        if self.safe_geometry(proposal):
                            grid = proposal
            if grid != self.geometry and self.safe_geometry(grid):
                self.geometry = grid
                self.geometry_revision += 1
                self.revision += 1
        if expired:
            self.revision += 1
