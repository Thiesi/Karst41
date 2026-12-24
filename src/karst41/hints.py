"""Presentation groups for already selected E/J targets (terminal UI 11)."""

from collections.abc import Mapping, Sequence
import re
from typing import Any

_KEY = re.compile(r"\{([a-z_0-9]+)\}")
_NAMES = {"tab": "Tab", "enter": "Enter", "escape": "Esc", "up": "Up", "down": "Down",
          "left": "Left", "right": "Right", "pgup": "PgUp", "pgdn": "PgDn", "home": "Home", "end": "End"}


def movement_order(keymap_id: str) -> tuple[str, ...]:
    """UI 5.1. The four arrow glyphs or the four letters in keyboard order."""
    return ("left", "down", "up", "right") if keymap_id == "vi" else ("up", "down", "left", "right")


def key_name(binding: str) -> str:
    """A keymap binding as the hint row writes it: `tab` -> Tab, `f` -> F, `ctrl-p` -> Ctrl-P."""
    parts = binding.split("-")
    if len(parts) > 1 and parts[-1]:
        return "-".join([*(p.title() for p in parts[:-1]), key_name(parts[-1])])
    return _NAMES.get(binding, binding.upper() if len(binding) == 1 else binding.title())


def binding_name(keys: Sequence[str]) -> str:
    """A letter is a capital on the key row only if that key works."""
    key = keys[0]
    return key if len(key) == 1 and key.upper() not in keys else key_name(key)


def street_keys(keymap: dict[str, Any], keymap_id: str) -> tuple[str, str]:
    """The two generic key groups replaced by the illustrated street."""
    table = next((t for t in keymap.get('keymaps', ()) if t.get('id') == keymap_id), {})
    bindings = table.get('bindings', {})

    def label(action: str, default: str) -> str:
        return binding_name(bindings[action]) if bindings.get(action) else default

    weapons = (f"{label('target_next', 'Tab')} target  {label('fire', 'F')} fire  "
               f"{label('weapon_cycle', 'X')} weapon  1-5 quick  {label('abilities', 'V')} abilities  ")
    return weapons, label('inventory', 'I') + ' inventory'


def resolve_keys(text: str, keymap: Any | None) -> str:
    """Fill `{action}` with the caller's key (#220 section 4: key names come
    from the caller's keymap). `{move}` and `{directions}` spell out the
    four walking keys or say "Arrow keys" and "Arrows" respectively.
    Raises KeyError for an unknown action."""
    bindings = getattr(keymap, "bindings", None) or {}

    def one(match: re.Match[str]) -> str:
        action = match.group(1)
        if action in ("move", "directions"):
            order = movement_order(getattr(keymap, "id", "arrows"))
            keys = [bindings.get("move_" + d, ("",))[0] for d in order]
            if not bindings or keys == list(order):
                return "Arrow keys" if action == "move" else "Arrows"
            return "".join(keys)
        if bindings and action not in bindings:
            raise KeyError(action)
        keys = bindings.get(action)
        if not keys:
            return action
        # Both e and E answer at an interaction, including in vi
        # (interaction.interact, UI 11). A shot has no such alias.
        return key_name(keys[0]) if action == "interact" else binding_name(keys)
    return _KEY.sub(one, text)


def keymap_named(table: Any | None, keymap_id: str | None) -> Any | None:
    """The caller's keymap from `keymaps.json` (#348): the one `keymap_id` names,
    else the default `arrows` a session starts with, else None."""
    keymaps = getattr(table, "keymaps", None) or ()
    return (next((k for k in keymaps if k.id == keymap_id), None)
            or next((k for k in keymaps if k.id == "arrows"), None))


def focus_context(focus: Mapping[str, str] | None, jack: Mapping[str, str] | None,
                  jack_key: str = 'J') -> list[tuple[str, str]]:
    """Group aliases only when both keys have the same target and verb."""
    if focus and jack and focus['id'] == jack['id'] and focus['verb'] == jack['verb']:
        return [(f"E/{jack_key} {focus['verb']}", focus['label'])]
    return [(f"{key} {target['verb']}", target['label'])
            for key, target in (('E', focus), (jack_key, jack)) if target]


def mark_tiles(body: dict[str, Any]) -> list[tuple[int, int]]:
    """The tiles the view asks to mark: the objective's, else the errand's."""
    for source in (body.get('objective'), body.get('lesson')):
        if isinstance(source, dict) and source.get('marks'):
            return [(int(t[0]), int(t[1])) for t in source['marks']]
    return []
