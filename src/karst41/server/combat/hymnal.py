"""Game 5.3. The Choir's songbook uses the same instrument as the singer."""

from math import ceil
from typing import Any

from karst41.content.schema import HymnTemplate
from karst41.server import kit
from karst41.server.inventory import Inventory
from karst41.server.modifiers import Modifiers
from karst41.server.players import Player
from karst41.server.rules import combat as rules
from karst41.server.wake import menu
from karst41.server.world.actors import Actor


def unlocked(player: Player, mods: Modifiers, song: HymnTemplate) -> bool:
    tier = mods.bonus("hymn_tier" if song.kind == "hymn" else "dissonance_tier")
    return player.archetype == "cantor" and tier >= song.tier and (not song.requires_one_of
        or bool(mods.installed_templates.intersection(song.requires_one_of)))


def duration(actor: Actor, song: HymnTemplate) -> int:
    base = song.cast_seconds * actor.modifiers.get("cantor_cast_multiplier", 1)
    return rules.ticks(rules.action_seconds(base, actor.shock))


def radius(actor: Actor) -> float:
    return (max(rules.ABILITY_RANGE, actor.modifiers.get("hymn_radius", 0))
            + actor.modifiers.get("hymn_radius_bonus", 0))


def instrument(player: Player, mods: Modifiers, song: HymnTemplate, inventory: Inventory) -> str:
    """Name a real example from the catalog, preferring the one fitted."""
    need = song.kind + "_tier"
    examples: list[tuple[float, str]] = []
    for template in inventory.templates.values():
        block = template.implant
        if not block or block.portable or (song.requires_one_of and template.id not in song.requires_one_of):
            continue
        tier = block.effects.get(need, 0)
        if not isinstance(tier, (float, int)) or tier < song.tier:
            continue
        if template.id in mods.installed_templates and unlocked(player, mods, song):
            return "Through your " + template.name
        examples.append((tier, template.name))
    implant = min(examples)[1] if examples else "resonance implant"
    if player.archetype != "cantor":
        return "Cantor only   /   " + implant
    return "Needs an implant like " + implant


def verse(message: str, song: HymnTemplate, *, answer: bool = False) -> str:
    if not song.refrain:
        return message
    return f'{message} "{song.refrain[1 if answer else 0]}"'


def wait_seconds(actor: Actor, aid: str, tick: int) -> int:
    until = max(actor.cooldowns.get("ability:" + aid, 0), actor.cooldowns.get("knockdown", 0))
    return ceil(max(0, until - tick) * rules.TICK_SECONDS)


def page(player: Player, actor: Actor, mods: Modifiers, inventory: Inventory,
         songs: dict[str, HymnTemplate], cursor: int, tick: int, singing: bool) -> dict[str, Any]:
    rows = []
    hush = any(effect.get("hush") for effect in actor.effects)
    for song in songs.values():
        wait = wait_seconds(actor, song.id, tick)
        if not unlocked(player, mods, song):
            state = "locked"
        elif wait > 0:
            state = f"{wait}s"
        else:
            state = "hushed" if hush else "singing" if singing else "fitted"
        rows.append({"id": song.id, "cells": [song.name, f"T{song.tier}", state], "group": song.kind})
    chosen = songs[rows[cursor]["id"]]
    access = instrument(player, mods, chosen, inventory)
    pace = duration(actor, chosen) * rules.TICK_SECONDS
    rest = rules.ticks(chosen.cooldown_seconds) * rules.TICK_SECONDS
    reach = f"Crew {radius(actor):g}" if chosen.kind == "hymn" else f"Target {rules.ABILITY_RANGE:g}"
    timing = f"{reach} tiles    Sing {pace:g}s    Rest {rest:g}s"
    keys = [kit.binding(player, inventory, songs, "quick" + k).label for k in "12345"]
    state = rows[cursor]["cells"][2]
    action = "    Enter sing" if state == "fitted" else ""
    bind = "    1-5 replace a key" if state != "locked" else ""
    hint = f"↑↓ read{action}{bind}    Esc/B returns"
    detail = "\n".join((chosen.description, access, timing))
    body = menu("ABILITIES / THE CHOIR", rows, cursor, detail, hint)
    body["actions"] = [{"key": k, "label": "bind " + k} for k in "12345"]
    body["song"] = {"score": chosen.score, "lines": list(chosen.refrain), "text": chosen.description,
                    "timing": timing, "access": access, "keys": keys}
    return body
