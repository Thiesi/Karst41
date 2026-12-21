"""An inspection at the counter or in the caller's own bag (Game 5.4, 8)."""

from typing import Any

from karst41.content.schema import ItemTemplate
from karst41.server.inventory import Inventory
from karst41.server.items import ItemInstance, cooldown_line, protection
from karst41.server.players import Player
from karst41.server.world.actors import Actor


def serving(inventory: Inventory, player: Player, tid: str) -> str | None:
    """One already paid for. Leave secured, quick, bound and job goods alone."""
    template = inventory.templates.get(tid)
    if not template or not template.serve:
        return None
    for iid in player.inventory:
        item = inventory.items[iid]
        if (item.template == tid and item.owner == player.id and item.mission is None
                and not protection(player, item) and item.stack > 0 and iid not in player.equipment.values()):
            return iid
    return None


def use_result(player: Player, draft: Player, template: ItemTemplate) -> str:
    """State the changes in the committed proposal, including a partial dose."""
    changes = []
    for label, before, after in (("HP", player.health, draft.health),
                                 ("stamina", player.stamina, draft.stamina),
                                 ("shock", player.shock, draft.shock)):
        if before != after:
            changes.append(f"{label} {after - before:+g}")
    if not changes and template.consumable:
        effects = template.consumable.effects
        if effects.keys() == {"stamina", "shock"}:
            changes.append("No change to stamina or shock.")
        elif effects.keys() == {"stamina"}:
            changes.append("No change to stamina.")
        elif effects.keys() == {"health"}:
            changes.append("No change to health.")
    action = f"You {template.serve} your" if template.serve else "Used"
    return f"{action} {template.name}." + (" " + "  ".join(changes) if changes else "")


def pocket(item: ItemInstance, player: Player) -> str:
    slot = next((name for name, iid in player.equipment.items() if iid == item.id), "")
    if not slot:
        slot = next((name for name, iid in player.implants.items() if iid == item.id), "")
    return {"weapon_main": "main", "weapon_side": "side"}.get(slot, slot.replace("_", " "))


def inspect(player: Player, inventory: Inventory, mode: str,
            row: dict[str, Any], summary: str, now: float, actor: Actor) -> dict[str, Any]:
    """The selected object only. No NPC stock secrets or undisclosed holdings."""
    selected, cells = row["id"], row["cells"]
    owned = mode in ("inventory", "sell", "equipment")
    iid = player.equipment.get(selected) if mode in ("slots", "equipment") else selected
    item = inventory.items.get(iid) if mode != "buy" else None
    template = inventory.templates.get(item.template if item else selected)
    name = cells[1] if mode in ("slots", "equipment") else cells[0]
    card: dict[str, Any] = {"mode": mode, "name": name, "summary": summary}
    if mode in ("buy", "sell"):
        count, quote = cells[1:3]
        price = f"{quote} chits" if quote.isdigit() else quote
        if mode == "buy" and cells[3]:
            price += " / locked"
        card["offer"] = f"{count} for {price}" if quote.isdigit() else price
        if mode == "buy" and quote.isdigit() and not cells[3]:
            short = int(quote) - player.chits_hand
            if short > 0:
                card["limit"] = f"Short {short} chits"
    if template:
        card["art"] = template.illustration
        card["handling"] = template.handling
        if item and owned:
            keep = protection(player, item)
            card["state"] = keep or "At risk"
            card["slot"] = pocket(item, player)
            if keep == "Secured":
                card["note"] = "One slot. Insurance replaces it."
            elif keep == "Bound":
                card["note"] = "Stays with you. No sale or drop."
            elif keep:
                card["note"] = "Stays with you through decant."
            else:
                card["note"] = "Drops on death in contested or open ground."
        if mode == "buy" and template.serve:
            if template.plate:
                card["plate"] = template.plate
            count = sum(inventory.items[i].stack for i in player.inventory
                        if inventory.items[i].template == template.id)
            card["carried"] = f"You carry {count}. Enter buys one."
        if template.consumable and (owned or mode == "buy" and template.serve):
            points = []
            effects = template.consumable.effects
            if "health" in effects:
                points.append(f"HP {actor.health}/{actor.health_max}")
            if "stamina" in effects or "stamina_full" in effects:
                points.append(f"Stamina {int(actor.stamina)}/{actor.stamina_max}")
            if "shock" in effects:
                points.append(f"Shock {int(actor.shock)}")
            if points:
                card["pools"] = "    ".join(points)
            group = template.consumable.cooldown_class
            wait = player.progress.get("item_cooldowns", {}).get(group, 0) - now
            if wait > 0:
                card["readiness"] = cooldown_line(group, wait)
        if template.weapon:
            ammo = inventory.templates.get(template.weapon.ammo)
            if ammo:
                rounds = sum(inventory.items[i].stack for i in player.inventory
                             if inventory.items[i].template == ammo.id)
                card["feed"] = f"{ammo.name} / {rounds} carried"
            elif template.weapon.melee:
                card["feed"] = f"{template.weapon.stamina:g} stamina per strike"
        if item and template.consumable and template.consumable.uses > 1:
            card["feed"] = f"{item.charges} uses left"
    return card
