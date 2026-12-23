"""An ordinary walk towards a public sign or a mark on the caller's last view.

The search sees only the chart and memory, plus people last disclosed.
The simulation rechecks the next step and uses normal movement. No
client-supplied tile, live path oracle, remote interaction or travel.
"""

from dataclasses import dataclass
from heapq import heappop, heappush
from typing import Any

from karst41.content.places import wall, water
from karst41.content.schema import Look, Tile
from karst41.hints import mark_tiles
from karst41.server.views.zone_view import Perception
from karst41.server.wake import menu
from karst41.server.world.actors import Actor
from karst41.server.world.zone import ZoneInstance


# The largest street chart is 120 by 40. Bound input work independently
# of the size or shape of an operator-supplied map.
MAX_VISITS = 4800
PASSING_TICKS = 2  # Game 5.2. One walking stride per guided walk.
VISIBLE_STEPS = 4  # Game 5.2. A brief approach to a moving speaker.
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
    running: bool = False
    counter: str = ''  # Server only. Walk to the posted door until the vendor is in sight.
    yielded: bool = False  # The last legal-looking step was refused.
    desks: tuple[str, ...] = ()  # Fixed counters served by this posted job entrance.
    crowd: frozenset[Tile] = frozenset()  # Disclosed feet blocking the only route.
    wait_until: int = 0
    passing: bool = False
    gave_way: int = 0
    adjustments: int = 0


def distance(a: Tile, b: Tile) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def entrance(sign: Sign, options: dict[str, tuple[Tile, ...]], here: Tile) -> Sign:
    """Same desk behind several printed doors. No live access or traffic."""
    if not (doors := options.get(sign[2])):
        return sign
    x, y = min(doors, key=lambda tile: abs(here[0] - tile[0]) + abs(here[1] - tile[1]))
    return x, y, sign[2], sign[3]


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
    detail = signs[cursor][3] + '\n\nYou walk there. Esc stops you before the next step.'
    result = menu('ON FOOT / ' + name, rows, cursor, detail,
                  'Up/Down reads  Enter walks  Esc/B returns', 'walk')
    result['columns'] = ['Sign', 'Direction']
    result['directory'] = True
    return result


def public_plan(view: Perception, zone: ZoneInstance) -> tuple[str, ...]:
    """A reduction of the base chart. No live tiles, doors, hazards or memory."""
    if view.public_template is not zone.template or not view.public:
        return ()
    if not view.directory:
        hidden = {ex.tile for ex in zone.template.meta.exits if ex.hidden}

        def sample(at: Tile, name: str) -> str:
            if at not in view.public or at in hidden:
                return " "
            if at in view.ground_only:
                return "."
            tile = zone.tiles[name]
            return "#" if wall(tile) else "~" if water(tile) else "."

        view.directory = tuple("".join(sample((x, y), name) for x, name in enumerate(row))
                               for y, row in enumerate(zone.template.grid))
    return view.directory


def directory(zone: ZoneInstance, view: Perception, signs: tuple[Sign, ...],
              position: Tile, cursor: int) -> dict[str, Any]:
    """The numbers point to signs. Enter remains the only walk action."""
    body = wayfinding(zone.template.meta.name, signs, position, cursor)
    plan = public_plan(view, zone)
    if plan and len(signs) <= 10:
        body["plan"] = {"zone": zone.id, "block": list(plan), "here": list(position),
                        "points": [[x, y] for x, y, _, _ in signs],
                        "note": signs[body["cursor"]][3]}
        body["actions"].extend({"key": str((i+1) % 10), "label": "read"} for i in range(len(signs)))
        until = "1-9/0" if len(signs) == 10 else f"1-{len(signs)}"
        body["hint"] = f"Up/Down or {until}  Esc/B back  Enter walks  Esc stops"
    return body


def marked_walk(actor: Actor, body: dict[str, Any], look: Look | None = None) -> Walk | None:
    goals = tuple(mark_tiles(body))
    if not goals or not actor.zone:
        return None
    source = next(s for s in (body.get('objective'), body.get('lesson')) if s and s.get('marks'))
    title = source.get('route') or source.get('next_action') or source.get('short') or 'the mark'
    # A card with one public destination can use the same standing
    # room as the directory. Stay independent of live NPC positions.
    places: tuple[Tile, ...] = ()
    desks: tuple[str, ...] = ()
    if len(goals) == 1 and look:
        places = next((look.landings[label] for x, y, label, _ in look.ways
                       if (x, y) == goals[0] and label in look.landings), ())
        if not places:
            desks = tuple(look.counters[label] for x, y, label, _ in look.ways
                          if (x, y) == goals[0] and label in look.counters)
            if desks:
                places = goals  # Come right to a posted threshold to see inside.
                if source is not body.get('objective'):
                    desks = ()
                elif target := source.get('target'):
                    desks = (target,) if target in desks else ()
    return Walk(actor.zone, actor.position, actor.health, title, goals, True,
                landings=places, desks=desks)


def desk_in_view(actor: Actor, door: Tile, desk: Tile) -> bool:
    """A diagonal glimpse across a corner doesn't put us inside."""
    return desk in actor.visible and distance(actor.position, desk) <= distance(door, desk)


def through_door(walk: Walk, actor: Actor, body: dict[str, Any], goals: tuple[Tile, ...]) -> bool:
    """A single exception to stopping on a changed mark.

    Stand on the public threshold, then take the *new* view. Require
    the same job instruction, a fixed counter listed at this door and
    its live object in sight. No other change, even to a nearby person,
    may extend a walk. Normal path and interruption checks still apply.
    """
    task = body.get('objective')
    if (not walk.desks or walk.goals != (walk.here,) or len(goals) != 1
            or not task or task.get('next_action') != walk.title or task.get('route')
            or goals[0] not in actor.visible):
        return False
    # A moving witness has a two-coordinate mark. A job destination
    # here must carry the static glyph of a public counter.
    marks = task.get('marks')
    if not marks or len(marks[0]) != 3:
        return False
    if not any(o['id'] in walk.desks and (o['x'], o['y']) == goals[0]
               for o in body.get('objects', ())):
        return False
    walk.goals = goals
    walk.landings = ()
    walk.desks = ()
    walk.steps = ()
    return True


def interrupted(body: dict[str, Any]) -> bool:
    me = body['me']
    return bool(body.get('target') or body.get('hazards') or body.get('boarding')
                or me.get('pvp') or me.get('hunted') or me.get('marked_until')
                or me.get('channel') or any(n['relation'] == '!' for n in body.get('nearby', ())))


def in_sight(walk: Walk, actor: Actor, body: dict[str, Any]) -> bool:
    """Adjust a short approach only between consecutive, direct sightings.

    Use the same public identity as the door's people list. Do not query
    the zone, someone's destination, their underlying job or patrol.
    """
    person = body.get('street', {}).get('people', {}).get(walk.person)
    if not person or not any(a['id'] == walk.person and a['name'] == walk.title
                             for a in body['nearby']):
        return False
    seen = next(((a['x'], a['y']) for a in body['actors']
                 if a['id'] == walk.person and not a.get('relay')), None)
    if seen is None or seen not in actor.visible:
        return False
    if seen == walk.goals[0]:
        return True
    if (not person['talk'] or walk.yielded or walk.adjustments >= VISIBLE_STEPS
            or distance(seen, walk.goals[0]) != 1):
        return False
    walk.adjustments += 1
    walk.goals = (seen,)
    # Replan from the current square, keeping the walk's original limits
    # for detours, giving way and waiting. No reservation at the new spot.
    walk.steps = ()
    walk.crowd = frozenset()
    walk.passing = False
    return True


def make_room(walk: Walk, actor: Actor, body: dict[str, Any], perception: Perception) -> bool:
    """A crowded desk. Can we stand to the side and still reach everyone?

    Only at a posted stop that includes the desk itself. The last view
    must show every place taken, including a worker at the desk. Keep
    the public goal and normal E checks. No pursuit if they leave.
    """
    if len(walk.landings) < 2 or len(walk.goals) != 1 or walk.goals[0] not in walk.landings:
        return False
    seen = {(a["x"], a["y"]): a.get("class") for a in body["actors"]
            if a["id"] != actor.id and (a["x"], a["y"]) in actor.visible}
    if not all(t in seen for t in walk.landings) or not any(seen[t] == "service" for t in walk.landings):
        return False

    x, y = walk.goals[0]
    sides = tuple(t for dx, dy, _ in DIRECTIONS
                  if (t := (x + dx, y + dy)) in perception.public
                  and t in actor.visible and t not in seen and t not in perception.ground_only
                  and all(distance(t, seat) <= 1 for seat in walk.landings))
    if not sides:
        return False
    walk.landings = sides
    walk.steps = ()
    return True


def at_goal(walk: Walk, tile: Tile | None = None) -> bool:
    here = walk.here if tile is None else tile
    if walk.landings:
        return here in walk.landings
    return any(distance(here, t) <= 1 for t in walk.goals)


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
    approach: set[Tile] = set()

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
            # A door you remember can guide you as far as the sill.
            # No step on or across it until the caller sees it open.
            if (kind and kind.interaction == 'door' and kind.passable and not kind.hazard
                    and tile in memory and tile in perception.public and tile not in opened
                    and distance(walk.here, tile) > 1):
                approach.add(tile)
                available[tile] = True
                return True
            available[tile] = bool(kind and not kind.hazard and
                                   (tile in opened or kind.passable and kind.interaction in
                                    (None, 'vendor', 'terminal', 'hardware', 'light')))
        return available[tile]

    def remaining(tile: Tile) -> int:
        return min(distance(tile, t) for t in (walk.landings or walk.goals))

    start = walk.here
    first = DIRECTIONS
    if walk.steps and walk.steps[0][0] in occupied:
        # Facing someone, break equal-cost ties to our right. The
        # opposite walker will then prefer the opposite side. Never
        # change the cost of a step or force either body to give way.
        nx, ny = walk.steps[0][0]
        dx0, dy0 = nx - start[0], ny - start[1]
        first = tuple(sorted(DIRECTIONS, key=lambda d: dy0*d[0] - dx0*d[1]))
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
                if approach and not approach.isdisjoint((here, (here[0], before[1]), (before[0], here[1]))):
                    steps.clear()  # Discard this crossing and everything after it.
                else:
                    steps.append((here, direction))
                here = before
            return tuple(reversed(steps))
        x, y = here
        cost = costs[here] + 1
        for dx, dy, direction in (first if here == start else DIRECTIONS):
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
    walk.passing = False
    refused = walk.yielded
    if refused:
        # A step can lose a race after the caller's last view. Replan
        # only if the *next* view shows a person on the step or across
        # its diagonal. No retry through an unexplained obstruction.
        if not walk.steps:
            return None
        nx, ny = walk.steps[0][0]
        if not any(t in occupied and t in actor.visible for t in ((nx, ny), (nx, actor.y), (actor.x, ny))):
            return None
        walk.yielded = False
    if walk.crowd and walk.crowd.issubset(occupied):
        return None  # The same feet still block the way. Don't search again.
    walk.crowd = frozenset()
    opened = set()
    closed = set()
    for entry in body['objects']:
        if entry['kind'] in ('gate', 'door', 'apartment_door', 'shutter'):
            tile = entry['x'], entry['y']
            if entry['state']['open'] is True and tile in actor.visible:
                opened.add(tile)
            else:
                occupied.add(tile)
                closed.add(tile)
    if walk.steps:
        nx, ny = walk.steps[0][0]
        if (occupied.isdisjoint(((nx, ny), (nx, actor.y), (actor.x, ny)))
                and (nx, ny) in actor.visible and not zone.tiles[zone.tile_id((nx, ny))].hazard):
            return walk.steps[0]
        # Two people travelling abreast can race to turn in front
        # of each other at every stride. Let a neighbour get ahead
        # before changing direction again. Check for a gap each tick.
        if (not refused and walk.detours and walk.gave_way < PASSING_TICKS
                and nx != actor.x and ny != actor.y
                and any(t in occupied and t in actor.visible and t not in closed
                        for t in ((nx, ny), (nx, actor.y), (actor.x, ny)))):
            walk.gave_way += 1
            walk.passing = True
            return None
        walk.detours += 1
        if walk.detours > 6:
            return None
    walk.steps = path(zone, perception, walk, occupied, frozenset(opened))
    if walk.steps:
        return walk.steps[0]
    # No room to go round. Only pause if a visible neighbour is
    # actually in the way. Never use that second route as a plan.
    people = frozenset(t for t in occupied if t in actor.visible and t not in closed
                       and distance(t, walk.here) <= 1)
    if people and path(zone, perception, walk, occupied - people, frozenset(opened)):
        walk.crowd = people
    return None
