"""Server-owned sight, memory and camera for architecture section 5.4."""

from dataclasses import dataclass, field
from copy import deepcopy
from typing import Any
from collections.abc import Callable, Mapping, Sequence

from karst41.layout import street_area
from karst41.content.loader import ContentTree
from karst41.content.schema import Tile, Zone
from karst41.server.world.actors import Actor
from karst41.server.world.sight import sees_actor, visible_tiles, sight_radius, private_visible
from karst41.server.world.zone import ZoneInstance
from karst41.server.world.safety import safety_at
from karst41.server.clock import TICK_HZ
from karst41.server.npcs.templates import relation
from karst41.server.views import presentation
from karst41.server.views import by_street, looks
from karst41.content.places import ground_only_tiles, public_tiles, wall, water, plain
from karst41.place import CHARTED_GROUND

SCROLL_MARGIN = 4  # Terminal UI section 2.
MAX_VIEW_CELLS = 4096  # Architecture 5.4: bound large-terminal snapshots.


@dataclass
class Perception:
    remembered: dict[str, dict[Tile, str]] = field(default_factory=dict)
    viewport: dict[str, int] | None = None
    grid_key: tuple[object, ...] | None = None
    grid_revision: int = 0
    last_visible: set[Tile] = field(default_factory=set)
    last_memory: dict[Tile, str] | None = None
    last_count: int = 0
    terrain_revision: int = -1
    tiles: list[list[int]] = field(default_factory=list)
    memory: list[list[int]] = field(default_factory=list)
    legend: list[dict[str, str]] = field(default_factory=list)
    dressed_legend: list[dict[str, Any]] = field(default_factory=list)
    indices: dict[str, int] = field(default_factory=dict)
    public_template: Zone | None = None
    public: set[Tile] = field(default_factory=set)
    hidden: set[Tile] = field(default_factory=set)
    ground_only: set[Tile] = field(default_factory=set)
    chart_key: tuple[object, ...] | None = None
    charted: list[list[int]] = field(default_factory=list)
    directory: tuple[str, ...] = ()  # Static, reduced public-ground sheet for the local directory.
    look_key: tuple[object, ...] | None = None
    looks: dict[str, Any] | None = None
    far_for: tuple[object, object] | None = None  # The (template, look) `far` was decided for (#318).
    far: frozenset[int] = frozenset()
    # A single snapshot for this caller's current walk, never one per street.
    packed: tuple[Zone, dict[Tile, str], str] | None = field(default=None, repr=False, compare=False)


def camera(actor: Actor, zone: ZoneInstance, width: int, height: int,
           old: dict[str, int] | None, *, illustrated: bool = False) -> dict[str, int]:
    area, _ = street_area(width, height)
    w, h = min(area.width, zone.template.width), min(area.height, zone.template.height)
    # Bound unusually large negotiated terminals to the protocol's local
    # snapshot budget; usual 80x24/132x50 rectangles remain unchanged.
    h = min(h, max(1, MAX_VIEW_CELLS // w))
    if old is None or (old["w"], old["h"]) != (w, h):
        x, y = actor.x - w // 2, actor.y - h // 2
    else:
        x, y = old["x"], old["y"]
        # Illustrated streets cut to the next stretch at the same
        # four-tile margin, avoiding a full snapshot on every step.
        if actor.x - x < SCROLL_MARGIN:
            x = actor.x - (w // 2 if illustrated else SCROLL_MARGIN)
        elif actor.x - x >= w - SCROLL_MARGIN:
            x = actor.x - (w // 2 if illustrated else w - SCROLL_MARGIN - 1)
        if actor.y - y < SCROLL_MARGIN:
            y = actor.y - (h // 2 if illustrated else SCROLL_MARGIN)
        elif actor.y - y >= h - SCROLL_MARGIN:
            y = actor.y - (h // 2 if illustrated else h - SCROLL_MARGIN - 1)
    return {"x": max(0, min(zone.template.width - w, x)), "y": max(0, min(zone.template.height - h, y)), "w": w, "h": h}


def _survey(p: Perception, zone: ZoneInstance, viewport: dict[str, int],
            visible: set[Tile], memory: dict[Tile, str], key: tuple[object, ...]) -> None:
    """Only live cells and the cells that just left sight can change.

    Memory grows as we walk. Loading a new memory, changing district,
    resizing or cutting the camera starts a fresh grid. The network writer
    can still own the old arrays, so even on a one-step change copy rows.
    """
    rebuild = (p.grid_key is None or p.public_template is not zone.template
               or p.viewport != viewport or p.last_memory is not memory
               or p.last_count != len(memory))
    if not rebuild and p.grid_key == key:
        return
    left, top, w, h = (viewport[k] for k in ("x", "y", "w", "h"))
    indices = p.indices
    if rebuild:
        p.look_key = None
        recalled = [[indices[memory[x, y]] if (x, y) in memory else -1 for x in range(left, left + w)]
                    for y in range(top, top + h)]
        tiles = [[-2 if kind >= 0 else -1 for kind in row] for row in recalled]
    else:
        # On familiar ground the live edges move, but the remembered
        # grid can remain exactly the copy the last frame owns.
        recalled = p.memory
        tiles = p.tiles.copy()
        for x, y in p.last_visible - visible:
            if left <= x < left + w and top <= y < top + h:
                i = y - top
                if tiles[i] is p.tiles[i]:
                    tiles[i] = tiles[i].copy()
                tiles[i][x - left] = -2
    # On a step with the same camera and geometry the overlap already
    # has the right live tile and memory. This includes scouting feeds.
    entered = visible if rebuild or p.terrain_revision != zone.geometry_revision else visible - p.last_visible
    for tile in entered:
        # Learning one tile, even *outside* the viewport, can uncover an
        # entire sign, ring or shop. Charted plain walls are already known.
        if (p.look_key is not None and tile not in memory
                and (tile not in p.public or tile in p.ground_only or tile in p.hidden)):
            p.look_key = None
        kind = memory[tile] = zone.tile_id(tile)
        x, y = tile
        if left <= x < left + w and top <= y < top + h:
            index = indices[kind]
            i, j = y - top, x - left
            if not rebuild and tiles[i] is p.tiles[i]:
                tiles[i] = tiles[i].copy()
            tiles[i][j] = index
            if recalled[i][j] != index:
                if recalled is p.memory:
                    recalled = p.memory.copy()
                if not rebuild and recalled[i] is p.memory[i]:
                    recalled[i] = recalled[i].copy()
                recalled[i][j] = index
    p.tiles, p.memory = tiles, recalled
    p.grid_key, p.viewport, p.last_visible = key, viewport, visible
    p.last_memory, p.last_count = memory, len(memory)
    p.terrain_revision = zone.geometry_revision
    p.grid_revision += 1


def _light_signs(zone: ZoneInstance, content: ContentTree, here: Tile, visible: set[Tile],
                 result: dict[str, Any]) -> None:
    """Replace only lettering the caller can see with their own eyes.

    The static plan (including distant sign text) is cached across ticks.
    Never write today's message into that cache or an explored map.
    """
    look = content.looks[zone.id]
    board = look.marquee
    if not board or not result.get("looks"):
        return
    word, lit = looks.lit_signs(look, zone, visible)
    if not word:
        return
    signs = list(result["looks"]["signs"])
    changes = False
    for i, face in enumerate(signs):
        at = tuple(face["at"])
        if at in lit:
            signs[i] = {**face, "text": word.center(len(face["text"]))}
            changes = True
        elif at in board.signs:
            # Directions in chalk. Don't light up a second, incompatible
            # set of shop names beyond the caller's own line of sight.
            signs[i] = {**face, "role": "paint"}
    if changes:
        result["looks"] = {**result["looks"], "signs": signs}
        street = result["street"]
        # On the strip, look up. From a bar or the pit keep the room,
        # even if a large window also catches a sign outside.
        x, y, w, h = board.street
        if x <= here[0] < x+w and y <= here[1] < y+h and not street.get("personal"):
            street.pop("fill_blank", None)
            street["scene"] = board.posters[word]
            street["line"] = f'The wet street says "{word}" upside down.'


def build(actor: Actor, zone: ZoneInstance, perception: Perception, content: ContentTree,
          width: int, height: int, clock: str, night: bool, tick: int,
          scouted: set[tuple[int,int]] | None = None, scouted_actors: set[str] | None = None,
          cover_relation: Callable[[Actor, Actor, bool], str] | None = None,
          told: Mapping[str, Sequence[str]] | None = None,
          quilts: Mapping[str, tuple[int, ...]] | None = None, *, heat: int = 0,
          remembers: Callable[[tuple[str, ...]], bool] | None = None) -> dict[str, Any]:
    radius = sight_radius(actor, zone, night)
    body_visible = visible_tiles(actor, zone, radius)
    visible = body_visible | (scouted or set())
    remembered = perception.remembered.setdefault(zone.id, {})
    viewport = camera(actor, zone, width, height, perception.viewport,
                      illustrated=zone.id in content.pictures)
    glyphs = content.glyphs.glyphs if content.glyphs else {}
    if not perception.legend:
        perception.dressed_legend = []
        ids = sorted(content.tiles)
        perception.indices = {key: index for index, key in enumerate(ids)}
        perception.legend = [{"id": key, "glyph": glyphs.get(content.tiles[key].glyph, "."), "role": content.tiles[key].colour}
                             for key in ids]
        for entry in perception.legend:
            modern = content.glyphs.modern.get(content.tiles[entry["id"]].glyph) if content.glyphs else None
            if modern:
                entry["glyph_modern"] = modern
    grid_key = actor.sight_key, tuple(viewport.values()), frozenset(scouted or ())
    previous = perception.grid_revision
    _survey(perception, zone, viewport, visible, remembered, grid_key)
    actors = []
    direct: set[str] = set()
    for other in sorted(zone.actors.values(), key=lambda a: a.id):
        if other is not actor and sees_actor(actor, other, body_visible, radius):
            direct.add(other.id)
        elif other is not actor and other.id not in (scouted_actors or ()):
            continue
        elif (not private_visible(actor, other)
              or other.behaviour.get("training") and other.owner != actor.id):
            # Self and scouting don't use the ordinary sight radius.
            # Both still respect instancing and ownership.
            continue
        entry = {"id": other.id, "x": other.x, "y": other.y,
                 "glyph": glyphs.get("actor-jacked" if other.stance == "jacked" else "actor-self" if other is actor else "actor-drone" if other.kind == "drone" else "actor-npc" if other.kind == "npc" else "actor-player", "@"),
                 "role": "player_self" if other is actor else "npc_"+(other.faction or "neutral") if other.kind != "player" else "player_hostile" if other.marked else content.factions[other.faction].colour if other.faction in content.factions else "player_neutral", "stance": other.stance}
        if other is actor:
            entry["name"] = other.name
        elif other.id not in direct:
            entry["relay"] = True  # Scouting feed only. Never in front of the viewer.
        entry.update({"class": presentation.presented_class(other, actor, content),
                      "jacked": other.stance == "jacked"})
        entry["glyph_id"] = ("actor-self" if other is actor else "actor-drone" if entry["class"] == "drone"
                             else "actor-npc" if other.kind == "npc" else "actor-player")
        if other.kind == "drone" and other.stance != "jacked" and other is not actor:
            entry["glyph"] = "@"  # Current renderer's historical fallback; D6 draws later.
        entry["role"] = presentation.role(other, actor, content, entry["role"])
        actors.append(entry)
    objects = [{"id": obj.spec.id, "x": obj.spec.tile[0], "y": obj.spec.tile[1], "kind": obj.spec.kind,
                "state": {**{key: value for key, value in obj.state.items() if key not in ("actor", "serial")}, "open": obj.open, "in_use": obj.in_use, "progress": obj.progress, **obj.spec.params.get("cache_state",{})},
                "role": presentation.object_role(obj.spec.kind, obj.spec.params),
                "legacy_role": "muted" if obj.state.get("enabled") is False else "text",
                "glyph": glyphs.get("cache" if obj.spec.params.get("dropped_item") else "bank" if obj.spec.kind == "bank" else "vendor" if obj.spec.params.get("vendor") else "locked-door" if obj.open is False else obj.spec.kind if obj.spec.kind in glyphs else content.tiles[zone.tile_id(obj.spec.tile)].glyph, ".")}
               for obj in zone.objects.values() if obj.spec.tile in visible and obj.spec.kind != "salvage_field"]
    hazards = [{"scope": "geometry", "warning": max(0, layer.starts - tick) / TICK_HZ,
                "remaining": max(0, layer.expires - tick) / TICK_HZ,
                "tiles": [list(tile) for tile in layer.layout.warning_tiles if tile in visible],
                "escape": list(layer.layout.alternate_routes)} for layer in zone.layers.values()
               if any(tile in visible for tile in layer.layout.warning_tiles)]
    escapes = [ex.id for ex in zone.template.meta.exits if not ex.hidden and ex.tile in visible]
    # Architecture 5.4 (#265): `out` exit cells this view already discloses in
    # `tiles` as visible now or remembered. Never a withheld or charted-only
    # cell, never a hidden exit.
    outs = [list(ex.tile) for ex in zone.template.meta.exits
            if ex.out and not ex.hidden and (ex.tile in visible or ex.tile in remembered)
            and viewport["x"] <= ex.tile[0] < viewport["x"] + viewport["w"]
            and viewport["y"] <= ex.tile[1] < viewport["y"] + viewport["h"]]
    def nearby_relation(other: Actor) -> str:
        if presentation.covered(other, actor, content):
            return '!' if cover_relation and cover_relation(actor, other, True) == 'hostile' else '~'
        if other.behaviour.get('training') and other.behaviour.get('inert'):
            return '~'  # S48c1b: drawn, never in a fight.
        if other.marked or other.target == actor.id or other.behaviour.get('training'):
            return '!'
        if zone.template.meta.truce and other.kind != 'player':
            return '~'
        return {'H': '!', 'N': '~', 'A': '+'}[relation(content, actor.faction, other.faction)]

    nearby = [{"id": entry["id"], "name": presentation.name(zone.actors[entry["id"]], actor, content), "role": entry["role"],
               "class": entry["class"], "jacked": entry["jacked"],
               "relation": nearby_relation(zone.actors[entry['id']])}
              for entry in actors if entry["id"] != actor.id]
    nearby.sort(key=lambda entry: (entry["relation"] != "!", zone.actors[entry["id"]].kind != "player",
        (zone.actors[entry["id"]].x-actor.x)**2+(zone.actors[entry["id"]].y-actor.y)**2, entry["id"]))
    result = {"viewport": viewport, "tiles": perception.tiles, "remembered": perception.memory, "legend": perception.legend,
            "actors": actors, "objects": objects,
            "me": {"name": actor.name, "handle": actor.handle, "faction": actor.faction, "grade": None,
                   "hp": actor.health, "hp_max": actor.health_max, "sta": actor.stamina, "sta_max": actor.stamina_max,
                   "shock": actor.shock, "chits": None, "marked_until": None, "heat_until": None,
                   "zone": zone.id, "zone_name": zone.template.meta.name, "safety": safety_at(zone, actor.position),
                   "district": zone.template.meta.district,
                   "pvp": safety_at(zone, actor.position) == "open",
                   "clock": clock, "cooldowns": dict(actor.cooldowns), "effects": deepcopy(actor.effects)},
            "target": None, "nearby": nearby, "focus": None, "jack_focus": None,
            "crew": [], "event": None, "objective": None, "hazards": hazards,
            "service": None, "escape": {"routes": escapes, "action": "Ctrl-X leaves"},
            "hint": "Move: arrows  Shift: sprint  E interact  M map  ? help  Ctrl-X leave"}
    if outs:
        result["outs"] = outs  # Only when there is one, so no other view's body changes.
    if perception.public_template is not zone.template:
        perception.public_template = zone.template
        perception.directory = ()
        perception.public = public_tiles(zone.template)
        perception.hidden = {ex.tile for ex in zone.template.meta.exits if ex.hidden}
        perception.ground_only = ground_only_tiles(zone.template, content.tiles, perception.public)
        perception.chart_key = None
    public = perception.public
    if public:
        # Static template terrain only. Withheld classes share one marker;
        # a chart never publishes live state, hazards, actors or memory.
        chart_key = id(zone.template), tuple(viewport.values())
        if perception.chart_key != chart_key:
            def chart_index(tile: Tile) -> int:
                kind = content.tiles[zone.template.tile_at(tile)]
                if tile not in public or tile in perception.hidden:
                    return -1
                if tile in perception.ground_only:
                    return CHARTED_GROUND
                return perception.indices[kind.id]
            perception.charted = [[chart_index((x, y)) for x in range(viewport['x'], viewport['x'] + viewport['w'])]
                                 for y in range(viewport['y'], viewport['y'] + viewport['h'])]
            perception.chart_key = chart_key
        result['charted'] = perception.charted
    if zone.id in content.looks:
        # _survey invalidates the static mask on discovery or a fresh grid.
        # Names alone depend on *current* sight inside the viewport.
        look = content.looks[zone.id]
        look_key = id(zone.template), id(look), perception.chart_key
        if perception.look_key != look_key:
            chart = perception.charted if public else []
            known = {(viewport['x'] + x, viewport['y'] + y)
                     for y, row in enumerate(perception.tiles) for x, index in enumerate(row)
                     if index >= 0 or index == -2 and perception.memory[y][x] >= 0
                     or y < len(chart) and (chart[y][x] >= 0 or chart[y][x] == CHARTED_GROUND)}
            def known_at(tile: Tile) -> bool:
                if tile in visible or tile in remembered:
                    return True
                return tile in public and tile not in perception.hidden
            def ground_only_at(tile: Tile) -> bool:
                return tile in perception.ground_only and tile not in visible and tile not in remembered
            # A far sign is bounded by the viewport, which chart_key carries.
            # Which signs qualify is static per template and look (#318).
            if (perception.far_for is None or perception.far_for[0] is not zone.template
                    or perception.far_for[1] is not look):
                perception.far = looks.far_signs(content, zone.template, look)
                perception.far_for = zone.template, look
            perception.looks = looks.masked(content, zone.template, known, visible,
                                            known_at=known_at, ground_only_at=ground_only_at,
                                            viewport=(viewport['x'], viewport['y'], viewport['w'], viewport['h'])
                                            if public else None, far=perception.far)
            perception.look_key = look_key
        elif perception.looks is not None and previous != perception.grid_revision and look.names:
            x, y = viewport['x'], viewport['y']
            end_x, end_y = x + viewport['w'], y + viewport['h']
            here = (at for at in visible if x <= at[0] < end_x and y <= at[1] < end_y)
            names = looks.visible_names(look, zone.template, here)
            if names != perception.looks['names']:
                perception.looks = {**perception.looks, 'names': names}
        result['looks'] = perception.looks
        if zone.id in content.pictures:
            result['street'] = looks.street(content.looks[zone.id], zone.template, actor.position,
                                            night, objects, escapes, told, quilts, heat=bool(heat),
                                            remembers=remembers)
            if heat:
                result['me']['heat_seconds'] = heat
            by_street.watch(content, zone, actor, tick, nearby, result['street'], direct, told)
            if result['street'].get('sheet'):
                table = looks.under_hand(look, actor.position, told)
                if table and table.ask:
                    faces = result['street'].get('people', {})
                    for person in nearby:
                        if person['name'] == table.ask and person['id'] in faces:
                            result['street']['recognise'] = person['id']
                            break
            _light_signs(zone, content, actor.position, body_visible, result)
        # A second immutable legend keeps the no-look form byte-identical.
        # Neither the glyphs nor these material facts change as we move.
        if not perception.dressed_legend:
            perception.dressed_legend = [
                {**entry, 'wall': wall(content.tiles[entry['id']]),
                 'water': water(content.tiles[entry['id']]),
                 'plain': plain(content.tiles[entry['id']])}
                for entry in perception.legend
            ]
        result['legend'] = perception.dressed_legend
    return result
