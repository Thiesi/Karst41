"""#316 batch 2b item 2: at 80 columns a menu's detail takes the rows its
text needs, and the list gives way (presentation lead 7491049454; owner's
canon sentence for 03-terminal-ui §4 in the technical lead's 7492083493).

For each relay panel state, at 80x24 and 132x50, in both renderers:
- the rows drawn in the detail box are exactly wrap_text(detail, width),
  and none ends in `...`;
- the selected list row is drawn;
- the column header follows #241;
- the actions row hasn't moved.
"""

from __future__ import annotations

from dataclasses import asdict, replace
from typing import Any

import pytest

from karst41.door.fit import wrap_text
from karst41.door.model import Display
from karst41.layout import compute
from karst41.server.protocol import Frame, encode
from karst41.server.relay_views import Panel
from tests.character_helpers import create, place
from tests.fake_terminal import FakeTerminal
from tests.server.test_relay_benefits import owned
from tests.server.test_relay_engine import content, relay_game  # noqa: F401
from tests.server.test_relay_passages import passage, passage_content  # noqa: F401

SIZES = ((80, 24), (132, 50))


def draw(info: Any, size: tuple[int, int], content: Any, body: dict[str, Any], presentation: bool) -> FakeTerminal:
    display = Display(replace(info, width=size[0], height=size[1], color_depth='16'), presentation=presentation)
    display.receive(Frame('welcome', {'keymap': asdict(content.keymaps), 'palette': asdict(content.palette)}), 0)
    frame = Frame('view', {'rev': 1, 'kind': 'menu', 'body': body})
    encode(frame)
    display.receive(frame, 1)
    terminal = FakeTerminal(*size)
    terminal.write(display.render(1)[0])
    return terminal


def check(info: Any, content: Any, body: dict[str, Any]) -> None:
    for size in SIZES:
        base = compute(*size).menu_for(False)
        wrapped = wrap_text(str(body['detail']), base.detail.width)
        shape = base.for_detail(len(wrapped))
        assert len(wrapped) <= 13 or size != (80, 24), 'No shipped state reaches the last resort.'
        for presentation in (True, False):
            terminal = draw(info, size, content, body, presentation)
            text = terminal.screen_text().splitlines()
            drawn = [''.join(terminal.cell(x, shape.detail.y + i)
                             for x in range(shape.detail.x, shape.detail.x + shape.detail.width)).rstrip()
                     for i in range(len(wrapped))]  # By cell: a wide name in the list shifts text columns.
            assert drawn == [row.rstrip() for row in wrapped], (size, presentation, drawn)
            assert not any(row.endswith('...') for row in drawn)
            header, listing = shape.listing_for(len(body['rows']))
            selected = body['rows'][body['cursor']]
            first = max(0, min(len(body['rows']) - listing.height, body['cursor'] - listing.height + 1))
            row_y = listing.y + body['cursor'] - first
            assert selected['cells'][0] in text[row_y], (size, presentation, text[row_y])
            if header and body.get('columns'):
                assert str(body['columns'][0].get('label', body['columns'][0]) if isinstance(body['columns'][0], dict)
                           else body['columns'][0]) in text[shape.columns.y]
            assert shape.actions == compute(*size).menu.actions  # The actions row never moves.
            assert 'Esc' in text[shape.actions.y] or 'back' in text[shape.actions.y].lower()


def card(game: Any, client: Any, rid: str = 'cold-chain', cursor: int = 0) -> dict[str, Any]:
    return game.core.relays.views.body(client.session, Panel(rid, cursor=cursor))


def test_layout_detail_needing_k_rows_gets_max_4_k_rows_capped_at_13_at_80x24():
    menu = compute(80, 24).menu
    for k in range(0, 20):
        shape = menu.for_detail(k)
        assert shape.detail.height == min(max(4, k), 13), k
        assert shape.detail.bottom == menu.detail.bottom and shape.actions == menu.actions
        header, listing = shape.listing_for(1)
        assert listing.height >= 1 and listing.bottom <= shape.detail.y
        assert header == (shape.detail.height <= 12)  # The header gives way first.
    wide = compute(132, 50).menu
    assert all(wide.for_detail(k) == wide for k in range(0, 40))  # The detail beside the list doesn't change.
    contracts = compute(80, 24).menu_for(True)
    assert contracts is not menu  # The contract card keeps its own shape (renderers skip for_detail).


def test_f8_list_without_and_with_a_runner_claim(info, relay_game, content):
    game, caller, runner, _ = relay_game
    owner = game.core.relays
    check(info, content, owner.views.body(caller.session, Panel('')))
    owner.start(caller.session, 'cold-chain')
    owner.support(runner.session, next(iter(owner.claims.active.values())).id)
    body = owner.views.body(runner.session, Panel(''))
    assert 'Your runner claim' in body['detail']
    check(info, content, body)


def test_card_as_a_player_with_no_faction(info, relay_game, content):
    game, caller, _, _ = relay_game
    player = game.core.characters.players[caller.session.player_id]
    player.faction = None
    game.core.factions.refresh(player)
    check(info, content, card(game, caller))


@pytest.mark.parametrize('claims', [0, 1, 3])
def test_card_as_an_attacker_with_claims_one_a_runners(info, relay_game, content, claims):
    game, caller, runner, third = relay_game
    owner = game.core.relays
    if claims:
        owner.start(caller.session, 'cold-chain')
        owner.support(runner.session, next(iter(owner.claims.active.values())).id)
    if claims == 3:
        owner.start(third.session, 'cold-chain')  # choir
        fourth = game.connect({'user_id': 4, 'handle': 'Wide界4', 'node_name': 'test'})
        create(game, fourth, name='Holder界4')
        player = game.core.characters.players[fourth.session.player_id]
        player.faction = 'sable'
        game.core.factions.refresh(player)
        place(game, fourth, 'vatside-clinics', (32, 17))
        game.commit_commerce()
        owner.start(fourth.session, 'cold-chain')
    body = card(game, caller)
    assert len(body['rows']) == 1 + claims
    assert 'capture credit' in body['detail'] and 'Curfew pause clocks' in body['detail']
    check(info, content, body)
    check(info, content, card(game, caller, cursor=len(body['rows']) - 1))  # The last claim selected.


def test_card_as_the_owner(info, relay_game, content):
    game, caller, _, _ = relay_game
    owned(game, 'cold-chain')
    body = card(game, caller)
    assert 'active physical defence' in body['detail']
    check(info, content, body)


def test_card_while_contested(info, relay_game, content):
    game, caller, _, third = relay_game
    owner = game.core.relays
    owner.start(caller.session, 'cold-chain')
    owner.start(third.session, 'cold-chain')
    body = card(game, caller)
    assert body['rows'][0]['cells'][1] == 'Relay contested: clocks paused'
    check(info, content, body)


def test_card_under_curfew(info, relay_game, content, monkeypatch):
    game, caller, _, _ = relay_game
    monkeypatch.setattr(game.core.relays, 'curfew', lambda zone: True)
    body = card(game, caller)
    assert body['rows'][0]['cells'][1] == 'Curfew: clocks paused'
    check(info, content, body)


@pytest.mark.parametrize('lines', [
    ['Cold Chain pump: running / Halvard'],
    ['Patrol warden: (1, 2) -> (3, 4) -> (5, 6)', 'Night warden: (7, 8) -> (9, 10)', 'Gate warden: (11, 12) -> (13, 14)'],
], ids=['pump', 'patrol'])
def test_card_with_telemetry_lines_fixture(info, relay_game, content, monkeypatch, lines):
    game, caller, _, _ = relay_game
    owned(game, 'cold-chain')
    monkeypatch.setattr(game.core.relays.benefits, 'telemetry', lambda player, rid: list(lines))
    body = card(game, caller)
    assert body['detail'].endswith(lines[-1])
    check(info, content, body)


def test_passage_cards_gate_and_cable_fixture(info, passage):
    game, caller, cable, gate = passage
    owner = game.core.relays
    for eid in (cable.id, gate):
        zid, exit = next((zid, e) for zid, zone in game.core.world.zones.items()
                         for e in zone.template.meta.exits if e.id == eid)
        place(game, caller, zid, exit.tile)
        check(info, owner.content, owner.passages.body(caller.session, eid))


def test_at_80x24_an_attackers_card_shows_every_detail_line_on_screen(info, relay_game, content):
    """Uses no new layout API, so it shows the defect on main too: the fourth
    row was cut with `...` and the capture-credit and Curfew lines dropped."""
    game, caller, runner, _ = relay_game
    owner = game.core.relays
    owner.start(caller.session, 'cold-chain')
    owner.support(runner.session, next(iter(owner.claims.active.values())).id)
    body = card(game, caller)
    for presentation in (True, False):
        screen = draw(info, (80, 24), content, body, presentation).screen_text()
        for row in wrap_text(str(body['detail']), compute(80, 24).menu.detail.width):
            assert row.rstrip() in screen, (presentation, row)
