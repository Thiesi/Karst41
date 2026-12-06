"""Data-backed actors and faction relations (game design 5.5, 7.2)."""

from karst41.content.loader import ContentTree
from karst41.content.schema import NpcTemplate, WeaponBlock
from karst41.server.world.actors import Actor
from karst41.server.clock import TICK_HZ
from karst41.server.rules.character import health_max
from karst41.server.factions import relation as faction_relation

EVALUATION_TICKS = 5
LOST_SIGHT_SECONDS = 20
DORMANT_SECONDS = 30 * 60
PROVOCATION_SECONDS = 5 * 60
HEAT_SECONDS = 10 * 60
RESPONSE_COUNT = 2
RESPONSE_RADIUS = 3
HEAT_SAVE_SECONDS = 1  # Game design 5.5: coalesce repeated refused inputs.
FLEE_FRACTION = .20
MISSION_LEASH = 8  # #316 G1 ruling 3: a mission actor flees only this far from its mission tile.
WANDER_PAUSE_TICKS = (2, 10)
REACH_ACTIVE_TICKS = 30 * TICK_HZ  # Game design 5.5: thirty seconds.
SUBDUE_SECONDS = 3  # Game design 5.3.
SUBDUE_SHOCK = 80


def relation(content: ContentTree, source: str | None, target: str | None) -> str:
    return faction_relation(content.factions, source, target)


def weapon(content: ContentTree, template: NpcTemplate) -> WeaponBlock | None:
    item = content.items.get(template.weapon)
    return template.attack or (item.weapon if item else None)


def make_actor(template: NpcTemplate, actor_id: str, state: dict[str, object]) -> Actor:
    health = template.health or health_max(template.attributes.vitals)
    return Actor(actor_id, template.name, kind="drone" if template.training else "npc",
                 faction=template.faction, health=health, health_max=health,
                 behaviour={"template": template.id, "evasion": template.attributes.nerve/3, **state})
