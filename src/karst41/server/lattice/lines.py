"""Lattice log lines that name a key (#316 batch 2, item 1).

`{action}` names the caller's own key through `hints.resolve_keys`, as the
jack-in ritual does since #370, so jack reads J on the default map and
Ctrl-O under vi. The validator resolves every line here in every keymap.

B stays literal. It is not a keymap action: in a core or the Silt a raw b
or B that the caller's keymap doesn't resolve to a `move_*` action
retreats or leaves, in every keymap (`Encounters.input`). vi binds b to
move_down_left, which wins, and B to sprint_down_left, which still
retreats (pinned in tests/lattice/test_s48c3a_core_back.py).
"""

CORE_ENTRY = "B returns along the entry; {jack} starts escape."
SILT_ENTRY = "B follows the riser; {jack} starts escape."
PINNED = "You are pinned. {jack} still starts escape."

KEY_LINES = {"core entry": CORE_ENTRY, "Silt entry": SILT_ENTRY, "pinned": PINNED}
