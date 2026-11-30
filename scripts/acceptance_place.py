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


def clear(world: Any, zone_id: str, tile: Tile, *, keep: tuple[Any, ...] = (), aside: Tile = (0, 4)) -> list[str]:
    """Move everyone but `keep` off `tile`; return the ids moved (#338).

    Each occupant goes to the free tile nearest `tile` + `aside`, chosen by
    `World.free_tile` under that occupant's own entry rules, and moves there
    through `World.enter`, so no rule is bypassed.
    """
    zone = world.zones[zone_id]
    occupants = sorted((other for other in zone.actors.values()
                        if other.position == tile and not any(other is kept for kept in keep)),
                       key=lambda other: other.id)
    for other in occupants:
        world.enter(other, zone_id, world.free_tile(zone_id, (tile[0]+aside[0], tile[1]+aside[1]), other))
    return [other.id for other in occupants]


def place(world: Any, zone_id: str, actor: Any, tile: Tile, *, aside: Tile = (0, 4)) -> list[str]:
    """Enter `actor` at `tile`; return the ids of the actors moved off it first.

    Nothing awaits between the moves and the entry, so no one can step back
    onto the tile in between.
    """
    moved = clear(world, zone_id, tile, keep=(actor,), aside=aside)
    world.enter(actor, zone_id, tile)
    return moved
