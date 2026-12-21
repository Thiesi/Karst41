"""UI 4: server-built character and skills menus with readable row details."""

from collections.abc import Mapping
from dataclasses import dataclass
from math import ceil
import textwrap
from typing import Any

from karst41.content.loader import ContentTree
from karst41.server.factions import JOIN_STANDING
from karst41.server.implants import SLOTS, tolerance_used
from karst41.server.inventory import Inventory
from karst41.server.items import ItemInstance
from karst41.server.quality import detail as quality_detail
from karst41.server.modifiers import Modifiers, collect
from karst41.server.players import Player
from karst41.server.rules import character
from karst41.server.skills import DAILY_USE_CAP, LINE_GROUP
from karst41.server.wake import menu


@dataclass(frozen=True)
class Row:
    id: str
    label: str
    value: str
    detail: str


def build(title: str, rows: list[Row], cursor: int,
          actions: list[dict[str, str]]) -> dict[str, Any]:
    cursor = max(0, min(cursor, len(rows)-1))
    selected = rows[cursor]
    # The 132-column split pane is narrower than the 80-column detail
    # pane. Four lines fit both; put the selected row's facts first.
    detail = "\n".join(line for paragraph in selected.detail.split("\n")
                       for line in textwrap.wrap(paragraph, 52))
    return {**menu(title, [{"id": row.id, "cells": [row.label, row.value]} for row in rows],
                    cursor, detail), "columns": ["Record", "Value"], "actions": actions}


def bar(value: float) -> str:
    """One block per ten. Show the first fraction earned on an empty line."""
    value = max(0.0, min(100.0, value))
    full = int(value // 10)
    fraction = value - 10 * full
    last = "▌" if fraction >= 5 else "▒" if fraction >= 1 else "░" if fraction else ""
    return "[" + ("█" * full + last).ljust(10, "·") + "]"


def skill_menu(player: Player, content: ContentTree, cursor: int, now: float) -> dict[str, Any]:
    from datetime import datetime, timezone
    day = datetime.fromtimestamp(now, timezone.utc).date().isoformat()
    ledger = player.progress.get("skill_use", {})
    points = player.progress.get("points", 0)
    rows = []
    daily: list[float] = []
    for line, attribute in LINE_GROUP.items():
        value = float(player.skills.get(line, 0))
        definition = content.skills.get(line)
        name = definition.name if definition else line.title()
        used = ledger.get("gains", {}).get(line, 0) if ledger.get("day") == day else 0
        daily.append(used)
        detail = (f"{name}: {value:g}/100. {points} grade points available.\n"
                  f"Use gain today {used:g}/2; spending is separate.\n"
                  f"One point buys up to 1 skill, capped at 100.\n"
                  f"10 permanent group points raise {attribute.title()} by 1.")
        rows.append(Row(line, name, f"{value:g} {bar(value)}", detail))
    body = build("SKILLS - "+player.name, rows, cursor,
                 [{"key": "+", "label": "spend 1 grade point"}])
    selected = rows[body["cursor"]]
    group = LINE_GROUP[selected.id]
    siblings = [name for name, owner in LINE_GROUP.items() if owner == group]
    total = sum(player.skills.get(k, 0) for k in siblings)
    definition = content.skills.get(selected.id)
    example = definition.practice if definition else ""
    if example and len(definition.uses) == 1:
        example += f"  +{next(iter(definition.uses.values())):g}"
    group_goal = (int(total // 10) + 1) * 10
    threshold = ("Attribute at maximum." if player.attributes[group] >= 100 else
                 f"{group_goal-total:g} more for +1 {group.title()}.")
    practical = [f"{selected.label}    {player.skills.get(selected.id, 0):g}/100",
                 f"Use gain today {daily[body['cursor']]:g}/{DAILY_USE_CAP}. Spending is separate.",
                 "One point buys 1 skill, capped at 100."]
    body["papers"] = {
        "mode": "skills", "heading": f"{points} grade point{'s' if points != 1 else ''} to spend",
        "caption": f"{group.title()}    /    {player.attributes[group]} permanent",
        "facts": ["\n".join(practical), " + ".join(k.title() for k in siblings),
                  f"Group total {total:g}    /    +1 per 10\n" + threshold],
        "note": example, "related": siblings, "daily": daily, "cap": DAILY_USE_CAP,
    }
    body["hint"] = "Practice or spend  Esc/B returns to your record"
    return body


def character_sheet(player: Player, content: ContentTree,
                    items: Mapping[str, ItemInstance], now: float,
                    lease_days: int, cursor: int = 0,
                    modifiers: Modifiers | None = None,
                    surge_preview: str | None = None) -> dict[str, Any]:
    mods = modifiers or collect(player, items, content.items, now)
    grade = next((g for g in content.grades.values() if g.grade == player.grade), None)
    title = grade.title if grade else character.grade_name(player.grade)
    next_xp = character.grade_threshold(player.grade+1) if player.grade < 30 else None
    rows = [Row("archetype", "Archetype", player.archetype.title(), f"BBS handle: {player.bbs_handle}"),
        Row("grade", "Grade", f"{player.grade} {title}",
                f"Grade {player.grade}: {title}.\nEach gained grade adds 3 points and 1 Vitals.\nPersonhood stays once reached."),
        Row("xp", "XP", str(player.xp), f"{max(0, next_xp-player.xp)} XP to grade {player.grade+1}." if next_xp else "You reach the maximum grade, 30."),
        Row("points", "Grade points", str(player.progress.get("points", 0)), "S opens skills. Select a line and press + to spend.\nSpending has no daily use-gain cap."),
        Row("health", "Health", f"{player.health}/{mods.health_max(player)}", "Installed and active health modifiers are included.\nA grade gain preserves your current health ratio."),
        Row("stamina", "Stamina", f"{player.stamina}/{character.stamina_max(mods.attribute(player, 'nerve'), mods.attribute(player, 'frame'))}", "Nerve and Frame determine your stamina pool."),
        Row("carry", "Carry kg", f"{Inventory(dict(items), content.items).weight(player):g}/{character.carry_kg(mods.attribute(player, 'frame'))+mods.bonus('carry_kg'):g}", "Carried mass / current capacity.\nAbove capacity your walk and sprint take twice as long."),
        Row("tolerance", "Tolerance", f"{tolerance_used(player, items, content.items)}/{mods.tolerance(player)}", "Installed tolerance used / current capacity.\nChrome adds one temporarily; expiry may unseat hardware."),
        Row("identity", "Personhood", "Granted" if player.legal_at else "Under lease", f"Elapsed lease: {lease_days}/90 days.\nSignatory: {player.xp}/1500 XP, grade 5. Rent and join.\nPvP grade protection is separate from personhood."),
        Row("hand", "Hand chits", str(player.chits_hand), "Carried chits pay ordinary counters and surgery."),
        Row("bank", "Bank chits", str(player.chits_bank), "Banked chits remain separate from carried money.")]
    card = content.wake_cards.get(player.progress.get("introduction", ""))
    if card and (intro := card.introduction):
        met = intro.reply in player.progress.get("told", {}).get(intro.speaker, ())
        fid = card.faction or card.id
        address = f"{intro.address}  /  Standing {player.standing.get(fid, 0):+d}"
        message = "On the back" if met else "Show this card"
        rows.insert(1, Row("card", "Card", card.name,
                           f"{address}\n{message}\n{intro.ink if met else intro.invitation}"))
    if notes := player.progress.get("freight"):
        used = sum(not slip for slip in notes.values())
        rows.insert(1, Row("freight", "Filed as freight", str(len(notes)),
                           f"Crossings on file  {used}   Awaiting entry  {len(notes) - used}\n"
                           "You check the box marked GOODS.\nIt contains your name."))
    if heat := player.heat_left(now):
        rows.insert(1, Row("heat", "Warden heat", f"{heat//60}m {heat%60:02d}s",
                           "Patrols pursue you on open and contested ground.\n"
                           "Safe streets and pockets shelter you.\n"
                           "Time left when read. See the street for live time."))
    gear_evasion = sum(content.items[items[iid].template].armour.evasion
        for iid in set(player.equipment.values()) if iid in items
        and content.items[items[iid].template].armour)
    evasion = mods.attribute(player, 'nerve') / 3 + mods.bonus('evasion') + gear_evasion
    rows.append(Row("evasion", "Evasion", f"{evasion:.1f}".removesuffix(".0"),
                    "Nerve / 3 plus equipment.\nCover is separate and is not counted twice."))
    base = character.attributes(player.archetype)
    for name, permanent in player.attributes.items():
        effective = mods.attribute(player, name)
        rows.append(Row("attribute:"+name, name.title(), str(effective),
            f"Base {base[name]}; permanent gain {permanent-base[name]:+d}; temporary {effective-permanent:+d}.\n"
            +("Vitals rises through grades and implants." if name == "vitals" else "Only permanent skills raise attribute groups.")))
    for line in LINE_GROUP:
        value = float(player.skills.get(line, 0))
        rows.append(Row("skill:"+line, line.title(), f"{value:g} {bar(value)}",
            f"Permanent {line.title()} {value:g}/100.\nS opens the skills menu; + spends one grade point there."))
    for slot in SLOTS:
        item = items.get(player.implants.get(slot, ""))
        template = content.items.get(item.template) if item else None
        name = template.name if template else "Native rig" if slot == "rig" and player.archetype == "ghost" else "Empty"
        detail = (f"{slot.title()}: {name}.\nTolerance {template.implant.tolerance}; quality {item.quality:g}."
                  if template and template.implant else f"{slot.title()}: {name}.")
        if template and template.implant:
            detail += "\n" + quality_detail(template, item.quality)
        if template and template.implant and template.implant.effects.get("surge_inspect"):
            detail += "\n"+(surge_preview or "No effect yet: Surge forecasts are not available.")
        rows.append(Row("implant:"+slot, slot.title(), name, detail))
    dependent = {d["template"] for d in player.dependencies}
    for state in player.drugs_active:
        template = content.items.get(state["template"])
        if not template or now >= state["crash_until"]:
            continue
        positive = now < state["effect_until"]
        phase, until = ("Effect", state["effect_until"]) if positive else ("Crash", state["crash_until"])
        detail = f"{template.name}: {phase.lower()} {ceil(until-now)}s remaining."
        if template.id in dependent:
            detail += "\nDependency withdrawal also applies until detox."
        rows.append(Row("substance:"+template.id, template.name, phase, detail))
    for tid in sorted(dependent):
        name = content.items[tid].name if tid in content.items else "Unknown substance"
        rows.append(Row("dependency:"+tid, name, "Dependency", "Withdrawal persists until detox.\nSablier: 400 chits, 10 minutes; logging out is safe."))
    detox = player.progress.get("detox")
    if detox and now < detox["until"]:
        rows.append(Row("detox", "Detox", f"{ceil(detox['until']-now)}s", "Treatment blocks actions in the clinic pocket.\nLogging out does not restart or extend treatment."))
    body = build("CHARACTER - "+player.name, rows, cursor,
                 [{"key": "s", "label": "skills"}, {"key": "d", "label": "delete character"}])

    # Game 3.4. The legal clock belongs to the identity, the work to
    # this character. A previous grade never grants the former early.
    lease = f"{lease_days}/{character.LEASE_DAYS} days elapsed"
    threshold = character.grade_threshold(character.SIGNATORY_GRADE)
    access = character.signatory(player.grade, player.legal_at)
    claim = content.factions.get("sablier")
    member = content.factions.get(player.faction or '')
    signature = ("Registered" if player.grade >= character.SIGNATORY_GRADE
                 else "By right" if player.legal_at else f"{player.xp}/{threshold} XP")
    handle = f"Grade {player.grade}  {title}    {player.xp} XP"
    if next_xp is not None:
        handle += f"    {max(0, next_xp - player.xp)} to next grade"
    caption = ("Civic roll    /    Personhood granted" if player.legal_at else
               "Labour lease    /    " + (claim.name if claim else "On file"))
    facts = [
        f"{lease}\n" + ("Your time is your own." if player.legal_at else
                         "Days count even while you are away."),
        f"Signature    {signature}\n" + (
            f"Rent in your name. Join at +{JOIN_STANDING} standing." if access else
            f"Rent or join at grade {character.SIGNATORY_GRADE} or day {character.LEASE_DAYS}.\nJoining also takes +{JOIN_STANDING} standing."),
        f"Clone debt {player.clone_debt} chits    " + (member.short if member else "Unaffiliated"),
    ]
    chosen = rows[body["cursor"]]
    tip = content.text.get("wake-archetype-" + player.archetype) if chosen.id == "archetype" else None
    body["papers"] = {
        "mode": "body", "heading": handle, "caption": caption, "facts": facts,
        "art": "record-" + player.archetype, "note": tip.body.strip() if tip else "",
        "selection": chosen.detail, "points": player.progress.get("points", 0),
    }
    if chosen.id == "card" and card and card.introduction:
        # Keep the ordinary row and detail intact as a fallback. The seal
        # and the inscription get the space of the lease while it is open.
        body["papers"].update(mode="introduction", caption=card.name, facts=[address],
                              art="seal-" + fid, selection=message, note=intro.ink if met else intro.invitation)
    body["hint"] = "Up/Down reads the record. Points buy skills. Practice earns them too."
    return body
