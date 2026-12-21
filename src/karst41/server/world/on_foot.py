"""An ordinary walk towards a public sign or a mark on the caller's last view.

The search sees only the chart and memory, plus people last disclosed.
The simulation rechecks the next step and uses normal movement. No
client-supplied tile, live path oracle, remote interaction or travel.
"""

from dataclasses import dataclass
from heapq import heappop, heappush
from typing import Any

from karst41.content.schema import Tile
from karst41.hints import mark_tiles
from karst41.server.views.zone_view import Perception
from karst41.server.wake import menu
from karst41.server.world.actors import Actor
from karst41.server.world.zone import ZoneInstance


# The largest street chart is 120 by 40. Bound input work independently
# of the size or shape of an operator-supplied map.
MAX_VISITS = 4800
DIRECTIONS = ((1, 0, 'right'), (-1, 0, 'left'), (0, 1, 'down'), (0, -1, 'up'),
              (1, 1, 'down_right'), (-1, 1, 'down_left'),
              (1, -1, 'up_right'), (-1, -1, 'up_left'))
Sign = tuple[int, int, str, str]
Step = tuple[Tile, str]


@dataclass
class Walk:
    zone: str
    here: Tile
    hp: int
    title: str
    goals: tuple[Tile, ...]
    following: bool
    steps: tuple[Step, ...] = ()
    detours: int = 0
    started: int = 0
    landings: tuple[Tile, ...] = ()
    person: str = ''


def distance(a: Tile, b: Tile) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def wayfinding(name: str, signs: tuple[Sign, ...], position: Tile, cursor: int) -> dict[str, Any]:
    """A local directory, printed on site. No report of who is there."""
    cursor = max(0, min(len(signs)-1, cursor))
    rows = []
    for i, (x, y, label, _) in enumerate(signs):
        dx, dy = x - position[0], y - position[1]
        course = ' '.join(s for s in (
            ('East ' if dx > 0 else 'West ') + str(abs(dx)) if dx else '',
            ('South ' if dy > 0 else 'North ') + str(abs(dy)) if dy else '') if s)
        rows.append({'id': 'sign-' + str(i), 'cells': [label, course or 'Here']})
    detail = signs[cursor][3] + '\n\nYou walk there. Any key breaks your stride.'
    result = menu('ON FOOT / ' + name, rows, cursor, detail,
                  'Up/Down reads  Enter walks  Esc/B returns', 'walk')
    result['columns'] = ['Sign', 'Direction']
    result['directory'] = True
    return result


def marked_walk(actor: Actor, body: dict[str, Any]) -> Walk | None:
    goals = tuple(mark_tiles(body))
    if not goals or not actor.zone:
        return None
    source = next(s for s in (body.get('objective'), body.get('lesson')) if s and s.get('marks'))
    title = source.get('route') or source.get('next_action') or source.get('short') or 'the mark'
    return Walk(actor.zone, actor.position, actor.health, title, goals, True)


def interrupted(body: dict[str, Any]) -> bool:
    me = body['me']
    return bool(body.get('target') or body.get('hazards') or body.get('boarding')
                or me.get('pvp') or me.get('hunted') or me.get('marked_until')
                or me.get('channel') or any(n['relation'] == '!' for n in body.get('nearby', ())))


def at_goal(walk: Walk) -> bool:
    if walk.landings:
        return walk.here in walk.landings
    return any(distance(walk.here, t) <= 1 for t in walk.goals)


def path(zone: ZoneInstance, perception: Perception, walk: Walk,
         occupied: set[Tile], opened: frozenset[Tile] = frozenset()) -> tuple[Step, ...]:
    """Deterministic A* to a public stop or beside a mark. Never cross an exit.

    Unknown and withheld tiles are absent. A ground-only tile is ordinary
    floor until seen, whatever it actually contains. No shortcut through
    unknown corners. Prefer a straight approach over zigzagging.
    """
    memory = perception.remembered.get(zone.id, {})
    exits = {e.tile for e in zone.template.meta.exits if not e.hidden}
    omitted = {e.tile for e in zone.template.meta.exits if e.hidden}
    available: dict[Tile, bool] = {}

    def free(tile: Tile) -> bool:
        if tile in occupied or tile in exits:
            return False
        if tile not in available:
            tid = memory.get(tile)
            if tid is None and tile in perception.public and tile not in omitted:
                if tile in perception.ground_only:
                    return True
                tid = zone.template.tile_at(tile)
            kind = zone.tiles.get(tid) if tid else None
            # No E or J on the way. Ordinary shop floors, terminals and
            # hardware are walkable. A door requires a positive, current
            # sighting. The next step still has to pass live collision.
            available[tile] = bool(kind and not kind.hazard and
                                   (tile in opened or kind.passable and kind.interaction in
                                    (None, 'vendor', 'terminal', 'hardware', 'light')))
        return available[tile]

    def remaining(tile: Tile) -> int:
        return min(distance(tile, t) for t in (walk.landings or walk.goals))

    start = walk.here
    costs = {start: 0}
    previous: dict[Tile, Step] = {}
    queue = [(remaining(start), 0, 0, start)]
    serial = 0
    for _ in range(MAX_VISITS):
        if not queue:
            break
        _, negative, _, here = heappop(queue)
        if costs[here] != -negative:
            continue
        if remaining(here) <= (0 if walk.landings else 1):
            steps = []
            while here != start:
                before, direction = previous[here]
                steps.append((here, direction))
                here = before
            return tuple(reversed(steps))
        x, y = here
        cost = costs[here] + 1
        for dx, dy, direction in DIRECTIONS:
            tile = x + dx, y + dy
            if (costs.get(tile, cost + 1) <= cost or not free(tile)
                    or dx and dy and (not free((x + dx, y)) or not free((x, y + dy)))):
                continue
            serial += 1
            previous[tile] = here, direction
            costs[tile] = cost
            heappush(queue, (cost + remaining(tile), -cost, serial, tile))
    return ()


def next_step(zone: ZoneInstance, perception: Perception, actor: Actor,
              walk: Walk, body: dict[str, Any]) -> Step | None:
    """Adjust to pedestrians in sight. Collision still belongs to move()."""
    occupied = {(a['x'], a['y']) for a in body['actors'] if a['id'] != actor.id}
    opened = set()
    for entry in body['objects']:
        if entry['kind'] in ('gate', 'door', 'apartment_door', 'shutter'):
            tile = entry['x'], entry['y']
            if entry['state']['open'] is True and tile in actor.visible:
                opened.add(tile)
            else:
                occupied.add(tile)
    if walk.steps:
        nx, ny = walk.steps[0][0]
        if (occupied.isdisjoint(((nx, ny), (nx, actor.y), (actor.x, ny)))
                and (nx, ny) in actor.visible and not zone.tiles[zone.tile_id((nx, ny))].hazard):
            return walk.steps[0]
        walk.detours += 1
        if walk.detours > 6:
            return None
    walk.steps = path(zone, perception, walk, occupied, frozenset(opened))
    return walk.steps[0] if walk.steps else None
