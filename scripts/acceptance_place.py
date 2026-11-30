"""#331: put an actor on a fixture tile, first moving aside anyone standing there.

Acceptance drivers stage a scene by relocating an actor beside the caller
(S42: a regular at (11,10), east of the caller at (10,10)). On a live Row
the wanderers and the posted residents (#329) may be standing on that tile
when the driver gets there, and `World.enter` refuses an occupied tile
("entry tile is blocked", #329 run 46350187525).

Moving the occupant aside is a declared fixture. The staged actor still
enters through `World.enter` and its rules, and the scene and its
captures are unchanged.
"""

from typing import Any

Tile = tuple[int, int]


def place(world: Any, zone_id: str, actor: Any, tile: Tile, *, aside: Tile = (0, 4)) -> list[str]:
    """Enter `actor` at `tile`; return the ids of the actors moved off it first.

    Each occupant goes to the free tile nearest `tile` + `aside`, away from
    the staged scene. Nothing awaits between the moves and the entry, so no
    one can step back onto the tile in between.
    """
    zone = world.zones[zone_id]
    occupants = sorted((other for other in zone.actors.values() if other.position == tile and other is not actor),
                       key=lambda other: other.id)
    for other in occupants:
        world.enter(other, zone_id, world.free_tile(zone_id, (tile[0]+aside[0], tile[1]+aside[1]), other))
    world.enter(actor, zone_id, tile)
    return [other.id for other in occupants]
