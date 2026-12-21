"""Game 5.2 movement and 3.1 stamina on the authoritative tick budget."""

from collections.abc import Callable

from karst41.content.schema import Tile
from karst41.server.world.actors import Actor, mission_pair
from karst41.server.world.zone import ZoneInstance
from karst41.server.rules.combat import action_seconds, cooldown_deadline, TICK_SECONDS

WALK_TICKS = 2  # Game design 5.2: 200 ms at 10 Hz.
SPRINT_TICKS = 1  # Game design 5.2: 100 ms.
SPRINT_COST = 2  # Game design 3.1.
STAMINA_REGEN = 1  # Game design 3.1: per non-sprinting tick.


def direction(name: str) -> tuple[int, int] | None:
    return {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0),
            "up_left": (-1, -1), "up_right": (1, -1),
            "down_left": (-1, 1), "down_right": (1, 1)}.get(name)


def bearing(here: Tile, there: Tile) -> str:
    """One of the eight ordinary directions. Empty on the same square."""
    x, y = there[0] - here[0], there[1] - here[1]
    across = ("left" if x < 0 else "right") if x else ""
    along = ("up" if y < 0 else "down") if y else ""
    return "_".join(part for part in (along, across) if part)


def blocks(actor: Actor, other: Actor, at: Tile) -> bool:
    return (other.id != actor.id and other.position == at and mission_pair(actor, other)
            and not (other.behaviour.get("training") and other.owner != actor.id))


def move(actor: Actor, zone: ZoneInstance, name: str, tick: int, sprint: bool = False,
         forced: bool = False, *, yield_to_owner: Callable[[Actor, Actor, int], bool] | None = None) -> bool:
    vector = direction(name)
    if vector is None or actor.stance in ("down", "dead", "sleeper", "jacked") or tick < max(actor.cooldowns.get("move", 0),actor.cooldowns.get("knockdown",0)):
        return False
    target = actor.x + vector[0], actor.y + vector[1]
    if forced and (not zone.allows_hostile(actor.position) or not zone.allows_hostile(target)):
        return False
    if not zone.can_enter(actor, target):
        return False
    partner = None
    for other in zone.actors.values():
        if not blocks(actor, other, target):
            continue
        if (partner or forced or not yield_to_owner or not yield_to_owner(actor, other, tick)
                or tick < max(other.cooldowns.get("move", 0), other.cooldowns.get("knockdown", 0))
                or not zone.can_enter(other, actor.position)
                or any(a is not actor and blocks(other, a, actor.position) for a in zone.actors.values())):
            return False
        partner = other
    # A diagonal cannot bypass a closed corner or another player's body.
    if vector[0] and vector[1]:
        for side in ((actor.x + vector[0], actor.y), (actor.x, actor.y + vector[1])):
            for walker in (actor, partner) if partner else (actor,):
                if (not zone.can_enter(walker, side)
                        or any(blocks(walker, a, side) for a in zone.actors.values())):
                    return False
    # Both legal before either moves. The drone walks on its own budget.
    if partner:
        _advance(partner, zone, bearing(target, actor.position), actor.position, tick, False)
    _advance(actor, zone, name, target, tick, sprint)
    return True


def _advance(actor: Actor, zone: ZoneInstance, name: str, target: Tile, tick: int, sprint: bool) -> None:
    stamina_multiplier = min((float(e.get("stamina_multiplier",1)) for e in actor.effects),default=1)
    cost = SPRINT_COST*stamina_multiplier*actor.modifiers.get("stamina_cost_multiplier", 1)
    sprint = sprint and actor.stamina >= cost
    actor.x, actor.y = target
    zone.position_update(actor)
    actor.facing = name
    # Game design 3.1 / S12: excess carry weight doubles tile time.
    duration = ((actor.modifiers.get("sprint_ms", SPRINT_TICKS*100)/100) if sprint else WALK_TICKS)
    duration = max(duration, actor.modifiers.get("move_ms", 0)/100)
    # Game 5.2: pump layouts change the live destination tile's cost.
    duration *= zone.tiles[zone.tile_id(target)].movement_cost
    duration *= 2 if actor.overweight else 1
    duration = max(duration,max((int(e.get("move_ticks",0)) for e in actor.effects),default=0))
    duration = action_seconds(duration,actor.shock)
    previous = actor.cooldowns.get("move", 0)
    # Keep a bounded fractional budget for Sprint Legs' 80 ms. Inputs
    # still resolve on ticks, sometimes two in one tick; idle time cannot
    # accumulate a burst of free movement.
    actor.cooldowns["move"] = cooldown_deadline(tick, duration*TICK_SECONDS, previous)
    if sprint:
        value = round(max(0, actor.stamina-cost), 6)
        actor.stamina = int(value) if value % 1 == 0 else value
        actor.last_sprint_tick = tick
    zone.revision += 1


def regenerate(actor: Actor, elapsed: int, tick: int) -> bool:
    before = actor.stamina
    skipped = int(tick - elapsed < actor.last_sprint_tick <= tick)
    value = round(min(actor.stamina_max, actor.stamina + max(0, elapsed - skipped)
                     * STAMINA_REGEN*actor.modifiers.get("stamina_regen_multiplier", 1)), 6)
    actor.stamina = int(value) if value % 1 == 0 else value
    return actor.stamina != before
