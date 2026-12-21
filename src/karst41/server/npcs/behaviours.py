"""Small, deterministic behaviour decisions; movement uses ordinary rules."""

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from karst41.content.schema import Region, Tile
from karst41.server.world.actors import Actor, mission_pair
from karst41.server.world.movement import move
from karst41.server.world.zone import ZoneInstance


def step_toward(actor: Actor, zone: ZoneInstance, target: Tile, tick: int,
                region: Region | None = None, avoid: set[Tile] | None = None,
                permit: Callable[[Tile], bool] | None = None) -> bool:
    if actor.position == target or tick < actor.cooldowns.get("move", 0):
        return False
    dx, dy = target[0] - actor.x, target[1] - actor.y
    horizontal = "right" if dx > 0 else "left"
    vertical = "down" if dy > 0 else "up"
    choices = ([horizontal, vertical] if abs(dx) >= abs(dy) else [vertical, horizontal])
    vectors = {"right": (1, 0), "left": (-1, 0), "up": (0, -1), "down": (0, 1)}
    # Greedy wall sliding needs a short memory: two patrols meeting head-on
    # must step around each other rather than oscillate into the same tile.
    if actor.behaviour.get("nav_target") != target:
        actor.behaviour.update(nav_target=target, nav_recent=[])
    recent = actor.behaviour["nav_recent"]
    alternatives = sorted(vectors, key=lambda name: (
        abs(actor.x+vectors[name][0]-target[0])+abs(actor.y+vectors[name][1]-target[1]), name))
    for name in dict.fromkeys([*choices, *alternatives]):
        vx, vy = vectors[name]
        tile = actor.x + vx, actor.y + vy
        if tile in recent or (region and not region.contains(tile)) or tile in (avoid or set()):
            continue
        if permit is not None and not permit(tile):
            continue
        before = actor.position
        if move(actor, zone, name, tick):
            actor.behaviour["nav_recent"] = [*recent, before][-8:]
            return True
    actor.behaviour["nav_recent"] = []
    return False


def body_on(zone: ZoneInstance, actor: Actor, tile: Tile) -> bool:
    """Another body the actor cannot step through stands on tile."""
    return any(other.id != actor.id and other.position == tile and mission_pair(actor, other)
               and not (other.behaviour.get("training") and other.owner != actor.id)
               for other in zone.actors.values())


def patrol(actor: Actor, zone: ZoneInstance, waypoints: list[Tile], tick: int,
           bounce: bool = False, avoid: set[Tile] | None = None, route: "Route | None" = None) -> None:
    """Loop or bounce through the waypoints (game design 5.5).

    #284: the old greedy step slid sideways (and away) with an 8-tile memory,
    so a body briefly on a waypoint could lure the patrol into a permanent
    orbit around a building. Now a patrol only takes a free step that brings
    it closer to the waypoint; when none is free (a wall or a body in the
    way), it follows the bounded shortest path hunts use, until it arrives.
    Open ground costs no search. A body parked on the next waypoint must not
    hold the patrol either: arriving beside a held waypoint counts as
    reaching it. A reserved waypoint (an exit, object or spawn tile in
    `avoid`) is never stepped on; arriving beside it counts as reaching it.
    """
    if not waypoints:
        return
    avoid = avoid or set()
    index = int(actor.behaviour.get("waypoint", 0)) % len(waypoints)
    goal = waypoints[index]
    beside = abs(actor.x-goal[0]) + abs(actor.y-goal[1]) == 1
    if actor.position == goal or (beside and (goal in avoid or body_on(zone, actor, goal))):
        direction = int(actor.behaviour.get("patrol_direction", 1))
        if bounce and not 0 <= index + direction < len(waypoints):
            direction = -direction
        index = (index + direction) % len(waypoints)
        actor.behaviour.update(waypoint=index, patrol_direction=direction)
        goal = waypoints[index]
    if goal in avoid and abs(actor.x-goal[0]) + abs(actor.y-goal[1]) == 1:
        return  # route_toward may step onto its goal; a reserved one, never.
    if actor.position == goal or tick < actor.cooldowns.get("move", 0):
        return
    route = route if route is not None else Route()
    # Keep to a path already found for this waypoint; otherwise take a free
    # step that brings the patrol closer (never one that leads away, so it
    # cannot orbit), and search only when no such step is free.
    if not (route.path and route.key[:1] == (goal,) and actor.position in route.path[:-1]):
        if closer_step(actor, zone, goal, tick, avoid):
            return
    route_toward(actor, zone, goal, tick, route, avoid)


def closer_step(actor: Actor, zone: ZoneInstance, goal: Tile, tick: int, avoid: set[Tile]) -> bool:
    """One ordinary move that shortens the 4-way distance to goal, if one is free."""
    dx, dy = goal[0] - actor.x, goal[1] - actor.y
    names = [("right" if dx > 0 else "left", dx), ("down" if dy > 0 else "up", dy)]
    names.sort(key=lambda item: -abs(item[1]))
    for name, delta in names:
        if not delta:
            continue
        vx, vy = dict(STEPS)[name]
        tile = actor.x + vx, actor.y + vy
        if tile in avoid or body_on(zone, actor, tile):
            continue
        if move(actor, zone, name, tick):
            return True
    return False


# S44 (#187): hunt routing. A breadth-first search over the zone's passable
# tiles, bounded per call: at most ROUTE_NODES tiles are expanded, inside the
# box around the hunter and its goal widened by ROUTE_MARGIN. Neighbours are
# expanded in a fixed order and no RNG is drawn, so a route is deterministic.
ROUTE_NODES = 1024
ROUTE_MARGIN = 8
# A search that hits the bound finds no path. The greedy step is used for
# this many moves, then the search runs again from closer (a smaller box),
# so a far hunter is never left greedy-walking into a wall.
ROUTE_RETRY_MOVES = 8
STEPS = (("left", (-1, 0)), ("right", (1, 0)), ("up", (0, -1)), ("down", (0, 1)))


@dataclass
class Route:
    """A cached path; recomputed only when its goal or blocking set changes."""
    key: tuple = ()
    path: list[Tile] = field(default_factory=list)
    blocked: frozenset[Tile] = frozenset()
    searches: int = 0  # Tests count recomputations.
    retry: int = 0  # Greedy moves left before a missed search runs again.


def blocking(zone: ZoneInstance, avoid: set[Tile] | None, blocked: frozenset[Tile]) -> tuple:
    doors = tuple(sorted((tile, obj.open) for tile, obj in zone.doors.items()))
    return zone.geometry_revision, doors, frozenset(avoid or ()), blocked


def search(actor: Actor, zone: ZoneInstance, goal: Tile, avoid: set[Tile] | None,
           blocked: frozenset[Tile]) -> list[Tile]:
    """Shortest 4-way path from the actor to goal, or [] past the bound.

    A zone exit is never a step (guards never cross one) unless it is the
    goal itself; reserved spawn tiles and known blocking bodies are skipped.
    """
    start = actor.position
    exits = {ex.tile for ex in zone.template.meta.exits}
    # Spawn reservations cover every object tile; an open door is still a way through.
    doors = {tile for tile, obj in zone.doors.items() if obj.open}
    skip = ((set(avoid or ()) - doors) | exits | blocked) - {goal}
    x0, x1 = min(start[0], goal[0]) - ROUTE_MARGIN, max(start[0], goal[0]) + ROUTE_MARGIN
    y0, y1 = min(start[1], goal[1]) - ROUTE_MARGIN, max(start[1], goal[1]) + ROUTE_MARGIN
    parents: dict[Tile, Tile | None] = {start: None}
    queue = deque([start])
    expanded = 0
    while queue and expanded < ROUTE_NODES:
        current = queue.popleft()
        expanded += 1
        if current == goal:
            path = []
            node: Tile | None = current
            while node is not None:
                path.append(node)
                node = parents[node]
            return path[::-1]
        for _, (dx, dy) in STEPS:
            tile = current[0] + dx, current[1] + dy
            if (tile in parents or tile in skip or not (x0 <= tile[0] <= x1 and y0 <= tile[1] <= y1)
                    or not zone.can_enter(actor, tile)):
                continue
            parents[tile] = current
            queue.append(tile)
    return []


def route_toward(actor: Actor, zone: ZoneInstance, target: Tile, tick: int, route: Route,
                 avoid: set[Tile] | None = None, *, slide: bool = True) -> bool:
    """One ordinary move along a bounded shortest path (#187).

    Movement, cooldown and collision stay the ordinary rules (`move`).
    A body on the next tile joins the blocking set, which recomputes the
    path once; past the search bound the greedy step is the fallback.
    """
    if actor.position == target or tick < actor.cooldowns.get("move", 0):
        return False
    if route.key[:1] != (target,):
        route.blocked = frozenset()
    elif route.blocked:
        # A body that has moved on no longer blocks; that changes the key.
        held = {other.position for other in zone.actors.values() if other.id != actor.id}
        route.blocked = route.blocked & held
    for _ in range(2):
        key = (target, *blocking(zone, avoid, route.blocked))
        # A missed search (past the bound) is cached for ROUTE_RETRY_MOVES
        # greedy moves; a found path is kept until the goal or blockers change.
        stale = route.path and actor.position not in route.path[:-1]
        if key != route.key or stale or (not route.path and route.retry <= 0):
            route.key, route.path = key, search(actor, zone, target, avoid, route.blocked)
            route.searches += 1
            route.retry = ROUTE_RETRY_MOVES
        if not route.path:
            if not slide:  # A short errand waits or gives up instead of skirting the block.
                return False
            moved = step_toward(actor, zone, target, tick, avoid=avoid)
            route.retry -= moved
            return moved
        nxt = route.path[route.path.index(actor.position) + 1]
        if body_on(zone, actor, nxt):
            if nxt == target:
                return False  # The goal is held; wait beside it.
            route.blocked = route.blocked | {nxt}
            continue
        name = next(name for name, (dx, dy) in STEPS if (actor.x + dx, actor.y + dy) == nxt)
        return move(actor, zone, name, tick)
    return False
