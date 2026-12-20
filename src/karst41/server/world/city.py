"""Server-authored map overview; no unvisited terrain or hidden exits."""

import textwrap
from typing import Any

from karst41.content.loader import ContentTree
from karst41.server.wake import menu, wrapped


def overview(content: ContentTree, current: str, visited: set[str], cursor: int,
             width: int) -> dict[str, Any]:
    district = content.zones[current].meta.district
    zones = sorted((z for z in content.zones.values() if z.meta.district == district), key=lambda z: z.meta.name)
    rows = [{"id": z.id, "cells": [z.meta.name, z.meta.safety]} for z in zones if z.id in visited or z.id == current]
    cursor = max(0, min(cursor, len(rows) - 1))
    selected = content.zones[rows[cursor]["id"]] if rows else content.zones[current]
    # #316 batch 3a (newcomer run 7425671450): the selected zone and its exits
    # lead, single-spaced, so the 80x24 detail's four rows say something before
    # P12's cut; identical exits (Block Street's five lobby doors) are one line.
    exits: dict[tuple[str, str], int] = {}
    for e in selected.meta.exits:
        if not e.hidden and e.target_zone in content.zones:
            key = (content.zones[e.target_zone].meta.name, e.kind)
            exits[key] = exits.get(key, 0) + 1
    lines = [f"{selected.meta.name}: {selected.meta.safety}", "KNOWN EXITS",
             *[f"{name} ({count} {kind}s)" if count > 1 else f"{name} ({kind})" for (name, kind), count in exits.items()]]
    lore = [" ".join(paragraph.split()) for asset in selected.meta.lore if asset in content.text
            for paragraph in content.text[asset].body.strip().split("\n\n")]
    lines.extend(["", *lore])
    lines.extend(["", "DISTRICT: " + district, *[f"{z.meta.name}: {z.meta.safety}" for z in zones]])
    body = menu("CITY MAP - " + district, rows, cursor, "\n".join(lines),
                "Up/Down selects visited zones  Enter reads  Esc/B returns")
    body["columns"] = ["Visited zone", "Class"]
    return body


def page_lines(detail: str, width: int) -> list[str]:
    """The CITY MAP page (Enter): one row per detail line, wrapped, blank lines kept."""
    return [row for line in detail.split("\n") for row in (textwrap.wrap(line, width) or [""])]
