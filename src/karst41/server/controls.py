"""Private terminal choices. Only the two public labels travel on a view."""

from typing import Any

from karst41.server.players import Player
from karst41.server.sessions import Session
from karst41.server.wake import menu

TITLE = "KEYS AND COLOURS"
OPTIONS = (
    ("a", "keymap", "arrows"),
    ("v", "keymap", "vi"),
    ("1", "palette", "default"),
    ("2", "palette", "deutan"),
    ("3", "palette", "protan"),
)


def current(player: Player) -> dict[str, str]:
    palette = player.settings.get("palette")
    return {"keymap": "vi" if player.settings.get("keymap") == "vi" else "arrows",
            "palette": palette if palette in ("deutan", "protan") else "default"}


def bind(session: Session, player: Player, *, chooser: bool = False) -> None:
    values = current(player)
    session.keymap_id = values["keymap"]
    # A caller choosing between bodies, or changing back to defaults,
    # needs an explicit pair. Retain the old wire shape until then.
    if chooser or session.controls or session.keymap_id != "arrows" or "palette" in player.settings:
        session.controls = values


def panel(player: Player, unsigned: bool) -> dict[str, Any]:
    values = current(player)
    vi = values["keymap"] == "vi"
    detail = ("hjkl walk. yubn diagonals. Shift runs. Ctrl-O jacks. f fires."
              if vi else "Arrows walk. Shift runs. J jacks. F fires.")
    if not unsigned:
        detail += " i opens kit." if vi else " I opens kit."
    elif vi:
        detail += " At the range, b steps and B skips the drone."
    hint = ("These choices stay with you if you sign. Esc/B back" if unsigned else
            "Changes apply now. Esc/B back")
    row = {"id": "controls", "cells": [values["keymap"].title() + "  /  " + values["palette"].title()]}
    return {**menu(TITLE, [row], 0, detail, hint), "kind": "controls",
            "unsigned": unsigned, "controls": values,
            "actions": [{"key": k, "label": v} for k, _, v in OPTIONS]}


def choose(session: Session, player: Player, data: dict[str, Any]) -> bool:
    args = data.get("args", {})
    if (args.get("row") != "controls" or session.menus.get(session.view_revision) != ("menu", TITLE)
            or not session.fresh(data.get("expected_revision"))):
        return False
    values = current(player)
    for key, name, value in OPTIONS:
        if args.get("key") == key and values[name] != value:
            values[name] = value
            player.settings.update(values)
            bind(session, player)
            return True
    return False
