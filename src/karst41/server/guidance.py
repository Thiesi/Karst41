"""#334: job guidance. Every step says what, where and which way.

The presentation lead's spec (#316 7245182632), with the technical lead's
rulings (#316 7245343043):

- **place:** the target zone's display name, left out while the holder is
  in it;
- **route:** the next zone toward the target, by the crew beacon's search
  (canon terminal UI 2.4 item 6), which never takes a hidden exit. There is
  no route in the target's zone, or when no route is known;
- **marks:** tiles in the holder's zone: the target while the holder is in
  its zone, otherwise the exits toward the route's next zone;
- **beside:** whether the holder stands beside the target, where the stage's
  ways replace the place.

Rule 5 (visibility), one test per clause: the holder sees a job's target
object and its route exits; a person is marked only while in sight; a
target in a private interior is routed only as far as its door; hidden
exits are never marked or routed.
"""

from collections import deque
from dataclasses import dataclass, field
from typing import Any

from karst41.content.loader import ContentTree
from karst41.content.schema import Tile
from karst41.server.world.zone import DOOR_KINDS


def first_hop(content: ContentTree, source: str, destination: str) -> str | None:
    """The zone after `source` on a shortest route to `destination`, or None.

    A breadth-first search over the zones' exits, in their written order,
    that never takes a hidden exit (canon terminal UI 2.4 item 6). It is the
    crew beacon's search, shared so the two can never disagree.
    """
    queue: deque[tuple[str, str | None]] = deque([(source, None)])
    seen = {source}
    while queue:
        zone, first = queue.popleft()
        template = content.zones.get(zone)
        if not template:
            continue
        for ex in template.meta.exits:
            if ex.hidden or ex.target_zone in seen or ex.target_zone not in content.zones:
                continue
            hop = first or ex.target_zone
            if ex.target_zone == destination:
                return hop
            seen.add(ex.target_zone)
            queue.append((ex.target_zone, hop))
    return None


@dataclass(frozen=True)
class Guide:
    place: str = ''
    route: str = ''
    marks: tuple[Tile, ...] = field(default_factory=tuple)
    beside: bool = False
    here: bool = False  # The holder is in the target's zone.
    glyphs: tuple[str | None, ...] = field(default_factory=tuple)
    """#316 batch 3a (2a): each mark's static glyph (`static_glyph`), or None."""

    def mark_list(self) -> list[list[Any]]:
        """`[x, y]`, or `[x, y, glyph]` when the mark has a static glyph."""
        glyphs = self.glyphs or (None,)*len(self.marks)
        return [[*tile, glyph] if glyph else list(tile) for tile, glyph in zip(self.marks, glyphs)]

    def payload(self) -> dict[str, Any]:
        return {'place': self.place, 'route': self.route, 'marks': self.mark_list()}


def static_glyph(world: Any, zone_id: str, tile: Tile) -> str | None:
    """#316 batch 3a, item 2a: what the view draws for the thing on a marked
    tile at rest, from static content only (technical lead, #316 7427834469).

    Never live state (open or closed, an occupant, a hazard phase), so a mark
    on unseen ground discloses no more than a chart may (architecture 2.3).
    A way out (`out`) is `»`; a door-kind object its closed `+`; another
    object its kind's glyph; else the template grid's tile glyph. Plain floor
    has none: the mark never shows a ground character.
    """
    content = world.content
    zone = world.zones.get(zone_id)
    if zone is None:
        return None
    tile = (int(tile[0]), int(tile[1]))
    found = static_index(content, zone).get(tile)
    if found:
        return found
    tile_id = zone.template.tile_at(tile)
    if tile_id is None or tile_id == 'floor' or tile_id not in content.tiles:
        return None
    glyphs = content.glyphs.glyphs if content.glyphs else {}
    return glyphs.get(content.tiles[tile_id].glyph)


def static_index(content: ContentTree, zone: Any) -> dict[Tile, str]:
    """`{tile: glyph}` for a zone's ways out and static objects (2a).

    Built once per zone template, lazily, from the template's own object
    specs, the housing specs installed with it (`apartment_unit`) and its
    `out` exits; rebuilt when the template or the glyph table is replaced
    (housing install, a content reload). Runtime objects (a dropped cache, a
    salvage field) are never read: their glyph would be live state on unseen
    ground (technical lead, #374). A way out wins over an object on its tile.
    """
    glyphs = content.glyphs.glyphs if content.glyphs else {}
    cached = zone.__dict__.get('_static_glyphs')
    if cached is not None and cached[0] is zone.template and cached[1] is glyphs:
        return cached[2]
    specs = [*zone.template.meta.objects,
             *(obj.spec for obj in zone.objects.values() if obj.spec.params.get('apartment_unit'))]
    index: dict[Tile, str] = {}
    for spec in specs:
        key = ('door' if spec.kind in DOOR_KINDS else 'bank' if spec.kind == 'bank'
               else 'vendor' if spec.params.get('vendor') else spec.kind)
        if key in glyphs:
            index.setdefault((int(spec.tile[0]), int(spec.tile[1])), glyphs[key])
    for ex in zone.template.meta.exits:
        if ex.out and not ex.hidden:
            index[(int(ex.tile[0]), int(ex.tile[1]))] = glyphs.get('exit', '»')
    zone.__dict__['_static_glyphs'] = (zone.template, glyphs, index)
    return index


def marked(world: Any, zone_id: str, marks: tuple[Tile, ...], **fields: Any) -> 'Guide':
    """A Guide whose marks in `zone_id` carry their static glyphs."""
    return Guide(marks=marks, glyphs=tuple(static_glyph(world, zone_id, tile) for tile in marks), **fields)


def private_door(world: Any, zone_id: str, tile: Tile) -> Tile | None:
    """The door of the private interior holding `tile`, if any (game 8.7)."""
    zone = world.zones[zone_id]
    for obj in zone.objects.values():
        anchor = obj.spec.housing
        if anchor is None:
            continue
        room = world.content.rooms.get(anchor.room)
        if room is None:
            continue
        x0, y0 = anchor.origin
        if x0 <= tile[0] < x0 + len(room.grid[0]) and y0 <= tile[1] < y0 + len(room.grid):
            return obj.spec.tile
    return None


def guide(world: Any, actor: Any, target_zone: str | None, target_tile: Tile | None, *,
          person: bool = False, seen: bool = True) -> Guide:
    """Where `actor` is told to go for a target at `target_zone`/`target_tile`.

    `person` marks a target that is a person: it is marked only while `seen`
    (in the holder's sight, as NEARBY decides). Everything else the holder
    is entitled to see: the target object and the route exits (rule 5).
    """
    content = world.content
    if not target_zone or target_zone not in content.zones or not actor or not actor.zone:
        return Guide()
    if actor.zone != target_zone:
        hop = first_hop(content, actor.zone, target_zone)
        if hop is None:
            return Guide(place=content.zones[target_zone].meta.name)
        exits = tuple(sorted({tuple(ex.tile) for ex in world.zones[actor.zone].template.meta.exits
                              if ex.target_zone == hop and not ex.hidden}))
        return marked(world, actor.zone, exits, place=content.zones[target_zone].meta.name, route=content.zones[hop].meta.name)
    if target_tile is None or person and not seen:
        return Guide(here=True)
    zone = world.zones[target_zone]
    if not zone.entry_policy(actor, target_tile):
        door = private_door(world, target_zone, target_tile)
        return marked(world, target_zone, (door,) if door else (), here=True)
    beside = max(abs(actor.x - target_tile[0]), abs(actor.y - target_tile[1])) <= 1
    if person:  # Marked only while in sight, so it's drawn anyway: no glyph (2a).
        return Guide(here=True, marks=(tuple(target_tile),), beside=beside)
    return marked(world, target_zone, (tuple(target_tile),), here=True, beside=beside)
