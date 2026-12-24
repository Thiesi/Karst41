"""Game 5.4. One private receipt, and directions from memory only."""

from math import ceil
from typing import Any

from karst41.content.loader import ContentTree
from karst41.hints import key_name, keymap_named
from karst41.server.guidance import guide
from karst41.server.players import Player
from karst41.server.rules import combat as rules
from karst41.server.sessions import Session
from karst41.server.world.actors import Actor
from karst41.server.world.on_foot import Sign
from karst41.server.world.registry import World

RETURN_TITLE = "Where you fell"


def direction(content: ContentTree, session: Session) -> str:
    keymap = keymap_named(content.keymaps, session.keymap_id)
    binding = getattr(keymap, "bindings", {}).get("map")
    return f"{key_name(binding[0])}, W / {RETURN_TITLE}" if binding else ""


def receipt(player: Player, now: float, charge: int, paid: int, debt: int, fade: int,
            dropped: int) -> dict[str, Any]:
    """Save only at settlement. No cache handle, attacker or live loot facts."""
    return {"charge": charge, "paid": paid, "debt": debt, "fade": fade, "dropped": dropped, "recovered": 0,
            "place": player.zone, "tile": list(player.tile), "expires": now + rules.CACHE_SECONDS}


def collect(player: Player, cache: dict[str, Any]) -> str:
    """Stamp the pickup draft only for this player's most recent fall.

    Role, site and exact expiry come from the original settlement. An
    older receipt without a counter cannot tell how much came back.
    """
    bill = player.progress.get("last_decant")
    if (cache.get("victim") != player.id or not bill or "recovered" not in bill
            or bill["place"] != cache["zone"] or bill["tile"] != cache["tile"]
            or bill["expires"] != cache["expires"] or bill["recovered"] >= bill["dropped"]):
        return ""
    bill["recovered"] += 1
    if bill["recovered"] == bill["dropped"]:
        return " You got it all back."
    return f" {bill['recovered']} of {bill['dropped']} back."


def account(data: dict[str, Any], content: ContentTree, now: float, *, journal: bool = False) -> list[str]:
    lines = [f"Clone charge {data['charge']}   Paid {data['paid']}   Debt owed {data['debt']}",
             f"Training fade   {data['fade']} XP"]
    if not data["dropped"]:
        return [*lines, "You drop nothing."]
    zone = content.zones.get(data["place"])
    name = zone.meta.name if zone else "your last street"
    lines.append(f"At death   Gear left at {name}.")
    if journal and "recovered" in data:
        noun = "stack" if data["dropped"] == 1 else "stacks"
        lines.append(f"Picked up   {data['recovered']} of {data['dropped']} {noun}.")
    if data.get("recovered") == data["dropped"]:
        return [*lines, "You got every last thing back."]
    if data["expires"] > now:
        if journal:
            lines.append(f"Expiry: {ceil(data['expires'] - now)} s at most. Look for *.")
        else:
            lines.append(f"Look for *. Up to {rules.CACHE_SECONDS // 60} min from death.")
    else:
        lines.append("The recovery window has closed.")
    return lines


def way(world: World, actor: Actor, player: Player, now: float) -> Sign | None:
    """A fall is a place you remember, even if somebody already took the gear."""
    data = player.progress.get("last_decant")
    if (not data or not data["dropped"] or data["expires"] <= now or not actor.zone
            or data.get("recovered") == data["dropped"]):
        return None
    route = guide(world, actor, data["place"], tuple(data["tile"]))
    if not route.marks:
        return None
    x, y = min(route.marks, key=lambda tile: rules.distance(tile, actor.position))
    if route.here:
        note = "Your gear fell here. If the cache is still there, use E on the *."
    else:
        via = f" by {route.route}" if route.route != route.place else ""
        note = f"Back to {route.place}{via}. Someone else may already have taken your gear."
    return x, y, RETURN_TITLE, note


def page(player: Player, state: dict[str, Any], session: Session, content: ContentTree,
         now: float) -> dict[str, Any]:
    left = max(0, ceil(state["until"] - now))
    down = state["stage"] == "down"
    if down:
        notice = content.text.get("down-screen")
        lines = notice.body.splitlines() if notice else ["A crew member beside you can press E to lift you."]
        total = rules.DOWN_SECONDS
    else:
        lines = content.text["dead-screen"].body.splitlines()
        data = player.progress.get("last_decant")
        if data:
            lines += ["", *account(data, content, now)]
            look = content.looks.get(data["place"])
            if data["dropped"] and data["expires"] > now and look and look.ways:
                if hint := direction(content, session):
                    lines.append(hint)
        else:  # Older save already in a vat.
            lines.append(f"Clone charge {state.get('charge', 0)}. Debt owed {player.clone_debt}.")
        total = rules.DECANT_SECONDS
    return {"title": "DOWN" if down else "SABLIER DECANT", "seconds_left": left,
            "lines": [f"{left} seconds.", *lines],
            "reprint": {"name": player.name, "scan": "" if down else "record-" + player.archetype,
                        "total": total, "down": down},
            "hint": "Your log remains below. Ctrl-X leaves. The timer continues.", "clear_prompt": True}
