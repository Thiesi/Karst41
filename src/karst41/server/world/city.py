"""The caller's city map. A stop needs an actual visit (architecture §5.5.4)."""

import heapq
import textwrap
from typing import Any, NamedTuple

from karst41.content.loader import ContentTree
from karst41.content.schema import Exit
from karst41.server.wake import menu
from karst41.server.world.on_foot import Sign


class Bookmark(NamedTuple):
    """Where the caller chose to go. A sign and an optional reader and reply."""
    zone: str
    sign: str = ""
    reader: str = ""
    exchange: str = ""


def stops(content: ContentTree, current: str, visited: set[str]) -> list[str]:
    """Read from the top left. The fallback list also works without diagram data."""
    def order(name: str) -> tuple[int, int, str]:
        look = content.looks.get(name)
        x, y = look.map_cell if look and look.map_cell is not None else (3, 4)
        return y, x, content.zones[name].meta.name
    return sorted(content.zones.keys() & (visited | {current}), key=order)


def connections(content: ContentTree, known: list[str]) -> dict[str, dict[str, Exit]]:
    """One line between known stops, only on public two-way routes.

    A row of identical lobby doors is one line. The first signed
    threshold is sufficient. No live lock, occupancy or shortcut data.
    """
    public: dict[str, dict[str, Exit]] = {z: {} for z in known}
    for zone in known:
        for ex in content.zones[zone].meta.exits:
            if (ex.target_zone in public and ex.target_zone != zone and not ex.hidden
                    and not ex.requirement and not ex.relay):
                public[zone].setdefault(ex.target_zone, ex)
    return {z: {end: ex for end, ex in choices.items()
                if z in public[end] and public[end][z].kind == ex.kind}
            for z, choices in public.items()}


def itinerary(graph: dict[str, dict[str, Exit]], origin: str, target: str) -> tuple[str, ...]:
    """Fewest crossings, favour walking in a tie. Directions, not a time estimate."""
    seen: set[str] = set()
    queue = [(0, 0, (origin,))]
    while queue:
        steps, cars, path = heapq.heappop(queue)
        here = path[-1]
        if here in seen:
            continue
        if here == target:
            return path
        seen.add(here)
        for other, ex in graph[here].items():
            if other not in seen:
                heapq.heappush(queue, (steps + 1, cars + int(ex.kind == 'tram'), path + (other,)))
    return ()


def first_sign(content: ContentTree, current: str, path: tuple[str, ...],
               ways: tuple[Sign, ...] | None = None) -> Sign | None:
    """Only a published sign can start a walk. Never use a personal note."""
    if len(path) < 2 or path[0] != current or not (look := content.looks.get(current)):
        return None
    target = path[1]
    exits = {e.tile for e in content.zones[current].meta.exits if e.target_zone == target
             and not e.hidden and not e.requirement and not e.relay}
    known = look.ways if ways is None else ways
    for sign in known:
        if sign[:2] not in exits:
            continue
        if sign in look.ways or sign in look.familiar:
            return sign
        # The directory may have picked a nearer door to the same lobby.
        # Check that exact door against the exits and the complete notice.
        if (sign[:2] in look.entrances.get(sign[2], ())
                and any(original[2:] == sign[2:] for original in look.ways)):
            return sign
    return None


def overview(content: ContentTree, current: str, visited: set[str], cursor: int,
             width: int, ways: tuple[Sign, ...] | None = None) -> dict[str, Any]:
    known = stops(content, current, visited)
    cursor = max(0, min(cursor, len(known) - 1))
    selected = content.zones[known[cursor]].meta
    district = selected.district
    rows = [{"id": z, "cells": [content.zones[z].meta.name, content.zones[z].meta.safety]}
            for z in known]
    # #316 batch 3a. Keep the full page in reading order and collapse
    # identical exits, even when the street drawing isn't available.
    exits: dict[tuple[str, str], int] = {}
    for e in selected.exits:
        if not e.hidden and e.target_zone in content.zones:
            title = content.zones[e.target_zone].meta.name if e.target_zone in known else "Unvisited"
            key = (title, e.kind)
            exits[key] = exits.get(key, 0) + 1
    lines = [f"{selected.name}: {selected.safety}", "KNOWN EXITS",
             *[f"{name} ({count} {kind}s)" if count > 1 else f"{name} ({kind})"
               for (name, kind), count in exits.items()]]
    lore = [" ".join(paragraph.split()) for asset in selected.lore if asset in content.text
            for paragraph in content.text[asset].body.strip().split("\n\n")]
    lines.extend(["", *lore])
    lines.extend(["", "DISTRICT: " + district, *[f"{z.name}: {z.safety}"
                  for z in (content.zones[k].meta for k in known) if z.district == district]])
    body = menu("CITY MAP - " + content.zones[current].meta.district, rows, cursor, "\n".join(lines),
                "Up/Down selects visited places  Enter reads  Esc/B returns", "read")
    body["columns"] = ["Visited place", "Class"]
    if all(z in content.looks and content.looks[z].map_cell is not None for z in known):
        links = connections(content, known)
        path = itinerary(links, current, selected.id)
        sign = first_sign(content, current, path, ways)
        body["chart"] = {
            "origin": current,
            "at": {z: list(content.looks[z].map_cell or ()) for z in known},
            "links": [[z, end, ex.kind] for z, edges in links.items()
                      for end, ex in edges.items() if z < end],
            "note": content.looks[selected.id].map_note,
            "district": selected.district,
            "route": list(path),
            "sign": sign[2] if sign else "",
        }
        if sign:
            body["actions"].append({"key": "g", "label": "walk to first crossing"})
    if current in content.looks and content.looks[current].ways and ways != ():
        body["actions"].append({"key": "w", "label": "local walks"})
        if content.looks[current].rounds:
            body["actions"].append({"key": "r", "label": "staff rounds"})
    keys = [a["key"] for a in body["actions"]]
    body["hint"] = "  ".join(item for item in (
        "Up/Down", "Enter reads", "G walk" if "g" in keys else "",
        "W on foot" if "r" in keys else "W local walks" if "w" in keys else "",
        "R staff rounds" if "r" in keys else "", "Esc/B back") if item)
    return body


def page_lines(detail: str, width: int) -> list[str]:
    """The CITY MAP page (Enter): one row per detail line, wrapped, blank lines kept."""
    return [row for line in detail.split("\n") for row in (textwrap.wrap(line, width) or [""])]
