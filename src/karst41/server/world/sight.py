"""Symmetric integer Bresenham visibility (game design 5.2)."""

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


def _occlusion_table() -> tuple[tuple[int, int, int, int, int], ...]:
    """Invert the canonical rays once. No observer or world state here.

    Translating both ends preserves the endpoint order and every tie.
    Each intermediate cell blocks exactly the endpoints in its bit mask.
    A wall never masks itself. Bit numbers follow distance order so small
    fields of view can stop as soon as the first target is out of range.
    """
    span = range(-_TABLE_RADIUS, _TABLE_RADIUS + 1)
    rays = sorted((x*x + y*y, x, y) for x in span for y in span if x*x + y*y <= _TABLE_RADIUS**2)
    shadows: dict[Tile, int] = {}
    for i, (_, x, y) in enumerate(rays):
        bit = 1 << i
        for cell in line((0, 0), (x, y))[1:-1]:
            shadows[cell] = shadows.get(cell, 0) | bit
    return tuple((d, x, y, 1 << i, shadows.get((x, y), 0)) for i, (d, x, y) in enumerate(rays))


_RAYS = _occlusion_table()


def _field(actor: Actor, zone: ZoneInstance, radius: int) -> set[Tile]:
    width, height = zone.template.width, zone.template.height
    ax, ay = actor.position
    if radius > _TABLE_RADIUS or not (0 <= ax < width and 0 <= ay < height):
        return {(x, y) for y in range(max(0, ay - radius), min(height, ay + radius + 1))
                for x in range(max(0, ax - radius), min(width, ax + radius + 1))
                if (x - ax) ** 2 + (y - ay) ** 2 <= radius ** 2
                and line_of_sight(zone, actor.position, (x, y))}
    visible: set[Tile] = set()
    blocked = 0
    limit = radius * radius
    opaque = zone.barriers()
    for distance, dx, dy, bit, shadow in _RAYS:
        if distance > limit:
            break
        x, y = ax + dx, ay + dy
        if 0 <= x < width and 0 <= y < height:
            # All intervening cells are strictly closer. Even an unseen
            # wall must still cast its shadow on other, non-collinear rays.
            tile = x, y
            if not blocked or not blocked & bit:
                visible.add(tile)
            if shadow and tile in opaque:
                blocked |= shadow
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
    if not private_visible(observer, target):
        return False
    if target.behaviour.get("training") and target.owner != observer.id:
        return False
    if target.position not in visible:
        return False
    limit = detection_limit(radius, target)
    return (observer.x - target.x) ** 2 + (observer.y - target.y) ** 2 <= limit ** 2
