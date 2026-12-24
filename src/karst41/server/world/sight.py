"""Symmetric integer Bresenham visibility (game design 5.2)."""

from itertools import repeat
from math import isqrt

from karst41.content.schema import Tile
from karst41.server.world.actors import Actor, mission_pair
from karst41.server.world.zone import ZoneInstance
from karst41.server.interlock_effects import lighting_radius


def sight_radius(actor: Actor, zone: ZoneInstance, night: bool) -> int:
    base = (zone.template.meta.sight_radius_night if night else None) or zone.template.meta.sight_radius
    radius = lighting_radius(actor, zone, base)
    dark = radius < zone.template.meta.sight_radius or radius <= 5
    radius += actor.modifiers.get("sight", 0)
    if dark:
        radius += actor.modifiers.get("dark_sight_bonus", 0)
    floor = max(actor.modifiers.get("dark_sight", 0),
                max((float(e.get("dark_sight", 0)) for e in actor.effects), default=0))
    return max(1, int(radius), int(floor))


def detection_limit(radius: int, target: Actor) -> float:
    reduction = target.modifiers.get("stealth_sight_reduction", .5) if target.stance == "stealth" else 0
    return radius*(1-reduction)


def line(a: Tile, b: Tile) -> list[Tile]:
    # Canonical endpoint ordering makes Bresenham tie choices reciprocal.
    if a > b:
        return list(reversed(line(b, a)))
    x, y = a
    dx, dy = abs(b[0] - x), -abs(b[1] - y)
    sx, sy = (1 if x < b[0] else -1), (1 if y < b[1] else -1)
    error = dx + dy
    result = []
    while True:
        result.append((x, y))
        if (x, y) == b:
            return result
        doubled = 2 * error
        if doubled >= dy:
            error += dy
            x += sx
        if doubled <= dx:
            error += dx
            y += sy


def line_of_sight(zone: ZoneInstance, a: Tile, b: Tile) -> bool:
    # Walk the canonical ray directly, preserving line()'s tie cells and
    # ignoring both endpoints. No full list, reverse or slice is needed.
    if a > b:
        a, b = b, a
    x, y = a
    end_x, end_y = b
    dx, dy = abs(end_x - x), -abs(end_y - y)
    sx, sy = (1 if x < end_x else -1), (1 if y < end_y else -1)
    error = dx + dy
    while x != end_x or y != end_y:
        doubled = 2 * error
        if doubled >= dy:
            error += dy
            x += sx
        if doubled <= dx:
            error += dx
            y += sy
        if x == end_x and y == end_y:
            return True
        if zone.opaque((x, y)):
            return False
    return True


# Performance bound, not a game rule. Covers all shipped unmodified
# radii, including the Tin Halo. Larger radii still use individual rays.
_TABLE_RADIUS = 28
_SIDE = 2 * _TABLE_RADIUS + 1


def _occlusion_table() -> tuple[tuple[int, ...], ...]:
    """Invert the canonical rays once. No observer or world state here.

    Translating both ends preserves the endpoint order and every tie.
    Each intermediate cell blocks the endpoints in its bit mask. A wall
    never masks itself. Number endpoints row by row in a square centred
    on the viewer so even a clipped row needs just one slice of bits.
    """
    r = _TABLE_RADIUS
    shadows = [[0] * _SIDE for _ in range(_SIDE)]
    for y in range(-r, r+1):
        for x in range(-r, r+1):
            if x*x + y*y <= r*r:
                bit = 1 << ((y+r)*_SIDE + x+r)
                for dx, dy in line((0, 0), (x, y))[1:-1]:
                    shadows[dy+r][dx+r] |= bit
    return tuple(map(tuple, shadows))


_SHADOWS = _occlusion_table()
# Each horizontal slice of the exact integer disc, as (dy, half-width).
_SPANS = tuple(tuple((y, isqrt(r*r - y*y)) for y in range(-r, r+1))
               for r in range(_TABLE_RADIUS + 1))


def _blocked(zone: ZoneInstance, ax: int, ay: int, radius: int) -> int:
    """Combine the shadows of all local barriers, including hidden ones."""
    rows = zone.barrier_rows()
    # Intermediate cells are strictly closer than their endpoint.
    left = max(0, ax - radius + 1)
    right = min(zone.template.width, ax + radius)
    mask = (1 << (right - left)) - 1
    blocked = 0
    for y in range(max(0, ay - radius + 1), min(zone.template.height, ay + radius)):
        walls = (rows[y] >> left) & mask
        if walls:
            shadows = _SHADOWS[y - ay + _TABLE_RADIUS]
            while walls:
                bit = walls.bit_length() - 1
                blocked |= shadows[left + bit - ax + _TABLE_RADIUS]
                walls ^= 1 << bit
    return blocked


def _field(actor: Actor, zone: ZoneInstance, radius: int) -> set[Tile]:
    width, height = zone.template.width, zone.template.height
    ax, ay = actor.position
    if not 1 <= radius <= _TABLE_RADIUS or not (0 <= ax < width and 0 <= ay < height):
        return {(x, y) for y in range(max(0, ay - radius), min(height, ay + radius + 1))
                for x in range(max(0, ax - radius), min(width, ax + radius + 1))
                if (x - ax) ** 2 + (y - ay) ** 2 <= radius ** 2
                and line_of_sight(zone, actor.position, (x, y))}
    visible: set[Tile] = set()
    blocked = _blocked(zone, ax, ay, radius)
    for dy, half in _SPANS[radius]:
        y = ay + dy
        if not 0 <= y < height:
            continue
        left, right = max(0, ax - half), min(width, ax + half + 1)
        offset = (dy + _TABLE_RADIUS) * _SIDE + left - ax + _TABLE_RADIUS
        mask = (1 << (right - left)) - 1
        shade = (blocked >> offset) & mask
        if not shade:
            visible.update(zip(range(left, right), repeat(y)))
        else:
            clear = mask ^ shade
            while clear:
                bit = clear.bit_length() - 1
                visible.add((left + bit, y))
                clear ^= 1 << bit
    return visible


def visible_tiles(actor: Actor, zone: ZoneInstance, radius: int) -> set[Tile]:
    key = (zone.id, actor.position, radius, zone.geometry_revision)
    if actor.sight_key != key:
        actor.visible = _field(actor, zone, radius)
        actor.sight_key = key
    return actor.visible


def private_visible(observer: Actor, target: Actor) -> bool:
    if not mission_pair(observer, target):
        return False
    owner = target.behaviour.get("private_owner")
    return not owner or observer.id in (owner, target.id) or bool(
        observer.kind == "drone" and observer.behaviour.get("player_drone") and observer.owner == owner)


def sees_actor(observer: Actor, target: Actor, visible: set[Tile], radius: int) -> bool:
    if target.position not in visible or not private_visible(observer, target):
        return False
    if target.behaviour.get("training") and target.owner != observer.id:
        return False
    limit = detection_limit(radius, target)
    return (observer.x - target.x) ** 2 + (observer.y - target.y) ** 2 <= limit ** 2
