"""Item instances and quality bounds (entities 2.2, game design 8.4)."""

import math
from dataclasses import asdict, dataclass
from typing import Any

from karst41.content.schema import CharacterStart, ItemTemplate
from karst41.server.players import Player

QUALITY_MIN = .85  # Game design 8.4.
QUALITY_MAX = 1.15
SECURED_SLOTS = 3  # Game design 5.4.
CACHE_SECONDS = 300  # Game design 5.4 / S12 dropped caches.
CONSUMABLE_SECONDS = 10  # Game design 5.3.


def cooldown_line(cooldown_class: str, remaining: float) -> str:
    """#319: why a consumable is refused, in seconds left (presentation lead, #319 7264566674).

    The food class is shared by the bar drinks and the ration, so it says so;
    every other class gets the general line. The raw class id never shows.
    N is the time left rounded up, 10 down to 1.
    """
    seconds = min(CONSUMABLE_SECONDS, max(1, math.ceil(remaining)))
    wait = "1 second" if seconds == 1 else f"{seconds} seconds"
    return f"Eat or drink again in {wait}." if cooldown_class == "food" else f"Too soon. Wait {wait}."


@dataclass
class ItemInstance:
    id: str
    template: str
    owner: str | None
    quality: float = 1.0
    ammo: int = 0
    charges: int = 0
    secured: bool = False
    stack: int = 1
    created_at: str = ""
    bound: bool = False
    health: int | None = None  # Deployed/packed drone condition, entity 2.2.
    key_for: str | None = None  # S18 tenancy generation, never a file path.
    key_tier: int = 0
    mission: str | None = None  # S19 instance, independent of live crews.
    mission_stage: str = ''

    def __post_init__(self) -> None:
        # Exhausted rechargeable ammunition retains its container at zero.
        # Inventory enforces that template-specific exception.
        if not QUALITY_MIN <= self.quality <= QUALITY_MAX or self.stack < 0:
            raise ValueError("invalid item quality or stack")
        if self.health is not None and (type(self.health) is not int or self.health < 0):
            raise ValueError("invalid drone health")
        if type(self.key_tier) is not int or (self.key_for is not None and not 1 <= self.key_tier <= 3):
            raise ValueError("invalid apartment key tier")

    @classmethod
    def from_record(cls, row: dict[str, Any]) -> "ItemInstance":
        return cls(**{key: value for key, value in row.items() if key in cls.__dataclass_fields__})

    def record(self) -> dict[str, Any]:
        return asdict(self)


def make_item(iid: str, template: ItemTemplate, owner: str, at: str,
              stack: int = 1, quality: float = 1.0) -> ItemInstance:
    if not 1 <= stack <= template.stack_max:
        raise ValueError("stack exceeds template limit")
    return ItemInstance(iid, template.id, owner, quality, secured=template.secured_default,
                        stack=stack, created_at=at,
                        charges=template.consumable.uses if template.consumable else 0,
                        health=template.drone.health if template.drone else None)


def protection(player: Player, item: ItemInstance) -> str:
    """Game 5.4. The same test for the pocket and for the corpse cache."""
    if item.id in player.implants.values():
        return "Installed"
    if item.template.startswith("story_"):
        return "Story"
    if item.bound:
        return "Bound"
    return "Secured" if item.secured else ""


def availability(template: ItemTemplate) -> str:
    """State future behaviour openly when selling physical items now."""
    if template.id.startswith("story_"):
        return ""
    if template.drone:
        return "O on the street opens drone controls."
    if template.id == "key_containment_charge":
        return "At hardware: X selects a range-3 containment cut; Y confirms. Service fee 150 chits."
    if template.id == 'key_ringfall_chart':
        return 'Use to read the next committed Ring-fall forecast. Your chart remains.'
    if template.salvage:
        return "Take salvage to a workshop."
    if template.door_key:
        return "Use at the matching apartment door. Only the vestibule opens."
    owner = {"rig": "rig operation", "pass": "restricted access", "key": "controls",
             "data": "objectives", "misc": "objectives", "salvage": "fabrication"}
    supported = ("health", "stamina", "stamina_full", "end_chemical_dot", "recharge_cell", "dark_sight")
    if template.class_ == "consumable" and not any(k in template.consumable.effects for k in supported):
        return "Not yet usable: this item's effect."
    if template.implant:
        return ""
    return "Not yet usable: " + owner[template.class_] + "." if template.class_ in owner else ""


def grant_starter_kit(player: Player, start: CharacterStart, templates: dict[str, ItemTemplate], serial: int) -> list[dict[str, Any]]:
    """Catalog 11; issuance is committed with character creation exactly once."""
    records = []
    for template_id, quantity in start.items.items():
        template = templates[template_id]
        while quantity:
            count = min(quantity, template.stack_max)
            iid = f"{player.origin}:item:{(serial << 32) + len(records)}"
            records.append(make_item(iid, template, player.id, player.created_at, count).record())
            player.inventory.append(iid)
            for slot, key in start.equipment.items():
                if key == template_id: player.equipment[slot] = iid
            for slot, key in start.implants.items():
                if key == template_id: player.implants[slot] = iid
            quantity -= count
    return records
