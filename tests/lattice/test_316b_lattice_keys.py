"""#316 batch 2, item 1 (technical lead 7424706099): Lattice log lines name the caller's keys.

The core-entry and Silt-entry lines, and the "pinned" refusal in a core and
in a district, named J under every keymap. They now name the caller's own
jack key through `resolve_keys`, as the jack-in ritual does since #370: J on
the default map, Ctrl-O under vi. B stays literal: a raw B retreats in every
keymap (tests/lattice/test_s48c3a_core_back.py).
"""

import pytest

from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.server.lattice import lines
from tests.lattice.test_engine import intent, jack, runners  # noqa: F401

LEDGER = "lat-civic-ledger"  # r-entry links to r-foyer.
KEYMAPS = [("arrows", "J"), ("vi", "Ctrl-O")]


def logged(client, since: int = 0) -> list[str]:
    return [line["text"] for line in list(client.session.log_ring)[since:]]


def jacked(game, client, keymap: str):
    """Jack in on the default map (its J), then switch to `keymap`."""
    presence = jack(game, client)
    client.session.keymap_id = keymap
    return presence


def enter(game, client, keymap: str):
    presence = jacked(game, client, keymap)
    presence.cell = next(c.id for c in game.core.lattice.sectors.records[presence.sector].cells
                         if c.core_id == LEDGER)
    intent(game, client, "lat.enter", core=LEDGER)
    assert presence.core == LEDGER
    return presence


def descend(game, client, keymap: str):
    presence = jacked(game, client, keymap)
    presence.sector = "lat-chapel-ward"  # As tests/lattice/test_silt_encounters.py.
    presence.cell = next(c.id for c in game.core.lattice.sectors.records[presence.sector].cells
                         if c.kind == "descent")
    intent(game, client, "lat.descend", risk=True)
    game.commit_commerce()
    game.step()
    assert presence.descent and presence.depth == 0
    return presence


@pytest.mark.parametrize(("keymap", "named"), KEYMAPS)
def test_the_core_entry_line_names_the_callers_jack_key(runners, keymap, named) -> None:
    game, a, _, _ = runners
    enter(game, a, keymap)
    name = game.core.lattice.content.cores[LEDGER].name
    assert f"You enter {name}. B returns along the entry; {named} starts escape." in logged(a)
    assert not any("{" in text for text in logged(a))


@pytest.mark.parametrize(("keymap", "named"), KEYMAPS)
def test_the_silt_entry_line_names_the_callers_jack_key(runners, keymap, named) -> None:
    game, a, _, _ = runners
    descend(game, a, keymap)
    entry = [t for t in logged(a) if t.startswith("SILT / ")]
    assert entry and entry[-1].endswith(f". No trace. B follows the riser; {named} starts escape."), entry
    assert not any("{" in text for text in logged(a))


@pytest.mark.parametrize(("keymap", "named"), KEYMAPS)
def test_pinned_in_a_core_names_the_callers_jack_key(runners, keymap, named) -> None:
    game, a, _, _ = runners
    presence = enter(game, a, keymap)
    presence.pinned_until = game.core.clock.now_tick()+10_000
    since = len(a.session.log_ring)
    intent(game, a, "lat.room", room="r-foyer")
    assert presence.room == "r-entry" and presence.room_destination is None
    assert f"You are pinned. {named} still starts escape." in logged(a, since)


@pytest.mark.parametrize(("keymap", "named"), KEYMAPS)
def test_pinned_in_a_district_names_the_callers_jack_key(runners, keymap, named) -> None:
    game, a, _, _ = runners
    presence = jacked(game, a, keymap)
    here = game.core.lattice.sectors.cells[presence.sector][presence.cell]
    presence.pinned_until = game.core.clock.now_tick()+10_000
    since = len(a.session.log_ring)
    intent(game, a, "lat.move", sector=presence.sector, cell=sorted(here.neighbours)[0])
    assert presence.cell == here.id
    assert f"You are pinned. {named} still starts escape." in logged(a, since)


def test_every_key_line_resolves_in_every_keymap_and_an_unbound_one_fails(repo_root, monkeypatch) -> None:
    tree = load_content(repo_root/"src/karst41/content")
    assert not [p for p in validate(tree) if "lattice" in str(p) and "unknown key" in str(p)]
    monkeypatch.setitem(lines.KEY_LINES, "core entry", lines.CORE_ENTRY.replace("{jack}", "{nowhere}"))
    problems = [str(p) for p in validate(tree)]
    assert any("core entry" in p and "nowhere" in p for p in problems), problems
