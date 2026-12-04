"""#316 batch item 6: the room menu never shows a raw data kind.

Technical lead 7416902997 and the final ruling on item 6; the presentation
lead accepted the word "file" for `contract_key`. Vesper's back bar read
`Vesper's forecast | contract_key | ready` (#369 play-through 7408005884).
"""

from __future__ import annotations

from pathlib import Path

from karst41.content.loader import load_content
from karst41.server.lattice.encounters import DATA_KIND_WORDS, EncounterMenu
from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.server.test_316_forecast import FORECAST, HALO, content, world  # noqa: F401

ROOT = Path(__file__).parents[2]


def room_data(tree):
    """Every data record that can reach the room menu's kind cell."""
    yield from (data for core in tree.cores.values() for room in core.rooms for data in room.data)
    yield from (data for band in (tree.silt.bands if tree.silt else ()) for data in band.data)
    yield from (data for job in tree.contracts.values() for data in job.mission_data)


def test_every_data_kind_content_uses_has_a_display_word():
    tree = load_content(ROOT/'src/karst41/content')
    used = {data.kind for data in room_data(tree)} - {'chits'}  # Chits show their amount.
    assert used, 'no room data found'
    assert used <= set(DATA_KIND_WORDS), sorted(used - set(DATA_KIND_WORDS))
    assert all(word and '_' not in word for word in DATA_KIND_WORDS.values()), DATA_KIND_WORDS


def test_vespers_back_bar_lists_her_forecast_as_a_file(content):
    game, (noor,) = world(content)
    place(game, noor, 'sodium-tin-halo', (10, 14))  # Jack in at her board, as the lift helper does.
    game.step(3)
    act(game, noor, Frame('key', {'k': 'j', 't': 0}))
    game.step(20)
    game.commit_commerce()
    lat = game.core.lattice
    presence = lat.presences[noor.session.player_id]
    presence.sector, presence.cell = 'lat-sodium-row', 'lat-sodium-row-c03'
    lat.encounters.enter(noor.session, HALO, risk=True)
    presence.room = 'room-3'
    rows = lat.encounters.rows(presence, EncounterMenu('room'))
    [row] = [row for row in rows if row['id'].startswith(f'lift:{FORECAST}:')]
    assert row['cells'][:2] == ["Vesper's forecast", 'file'], row
