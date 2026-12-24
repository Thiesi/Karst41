"""An inspection at the counter or in the caller's own bag (Game 5.4, 8)."""

from dataclasses import asdict, dataclass
from typing import Any

from karst41.content.schema import HymnTemplate, ItemTemplate
from karst41.server.inventory import Inventory, quick_item
from karst41.server.items import ItemInstance, cooldown_line, protection
from karst41.server.players import Player
from karst41.server.world.actors import Actor


def study(player: Player, item: ItemInstance, template: ItemTemplate) -> dict[str, Any] | None:
    """A close-up travels with its carrier, never in the welcome or a crew view."""
    view = template.study
    if (not view or not item.mission or item.owner != player.id or item.id not in player.inventory
            or item.template != template.id):
        return None
    heard = view.reply in player.progress.get("told", {}).get(view.speaker, ())
    return {"name": template.name, "reader": player.name, "picture": asdict(view.picture),
            "turns": view.turns, "note": view.memory if heard else view.invitation, "heard": heard}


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


@dataclass(frozen=True)
class Binding:
    """An equipment slot as it works on this caller's keyboard."""
    label: str
    item: str = ""
    ability: bool = False
    automatic: bool = False


def binding(player: Player, inventory: Inventory, hymns: dict[str, HymnTemplate], slot: str) -> Binding:
    iid = player.equipment.get(slot)
    if slot.startswith("quick"):
        key = slot[5:]
        if aid := player.progress.get("quick_abilities", {}).get(key):
            hymn = hymns.get(aid)
            return Binding("Ability / " + hymn.name if hymn else "Ability", ability=True)
        iid = quick_item(player, key, inventory.items)
    if not iid:
        return Binding("Empty")
    # Only the caller's belongings may appear on their key list.
    item = inventory.items.get(iid)
    if not item or item.owner != player.id or iid not in player.inventory or item.template not in inventory.templates:
        return Binding("Unavailable")
    name = inventory.templates[item.template].name
    if slot not in player.equipment:
        return Binding("Auto / " + name, iid, automatic=True)
    return Binding(name, iid)


def slot_name(slot: str) -> str:
    return ("Quick " + slot[5:] if slot.startswith("quick")
            else slot.replace("_", " ").title())


def fitting(player: Player, iid: str, slot: str, current: Binding) -> tuple[str, str]:
    """The object in hand stays put while the cursor moves."""
    place = slot_name(slot)
    source = next((s for s, value in player.equipment.items() if value == iid), "")
    if source == slot:
        return "keep", f"Already in {place}."
    action = "move" if source else "equip"
    lines = [f"{place}   {current.label}"]
    if current.ability:
        lines.append("The key changes. You keep the ability.")
        action = "replace"
    elif current.automatic:
        lines.append("Binds the patch to 1." if current.item == iid else "Takes the patch off key 1.")
    elif current.item:
        lines.append("The old item goes back in your bag.")
        action = "replace"
    if source:
        lines.append(f"Moves from {slot_name(source)}.")
    return action, "\n".join(lines)


def inspect(player: Player, inventory: Inventory, mode: str,
            row: dict[str, Any], summary: str, now: float, actor: Actor,
            *, in_hand: str = "") -> dict[str, Any]:
    """The selected object only. No NPC stock secrets or undisclosed holdings."""
    selected, cells = row["id"], row["cells"]
    owned = mode in ("inventory", "sell", "equipment")
    iid = (in_hand if mode == "slots" else
           player.equipment.get(selected) if mode == "equipment" else selected)
    item = inventory.items.get(iid) if mode != "buy" else None
    template = inventory.templates.get(item.template if item else selected)
    name = cells[1] if mode in ("slots", "equipment") else cells[0]
    if mode == "slots" and template:
        name = template.name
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
