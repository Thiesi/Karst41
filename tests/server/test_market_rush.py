"""Game 8.3, architecture 5.3 and 15.2. One item across five locations."""
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.clock import TICK_HZ
from karst41.server.items import make_item
from karst41.server.protocol import Frame
from karst41.server.storage.db import Storage
from tests.character_helpers import create, place
from tests.harness import FakeClient, HeadlessServer

DESKS = (
    ('vatside-clinics', 'clinic-public-west'), ('core-plaza', 'plaza-public-1'),
    ('sodium-tin-halo', 'halo-market-board'), ('core-tram-hub', 'hub-public-east'),
    ('vatside-wake-hall', 'wake-terminal'), ('core-plaza', 'plaza-public-3'),
    ('core-tram-hub', 'hub-public-west'), ('vatside-clinics', 'clinic-public-east'),
)


@pytest.fixture(scope='module')
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2] / 'src/karst41/content')


def drain(game: HeadlessServer, clients: list[FakeClient]) -> list[list[str]]:
    messages = []
    for c in clients:
        assert c.session and not c.session.closed
        messages.append([f.data['text'] for f in game.frames_for(c) if f.type == 'toast'])
        c.session.acknowledge(c.session.view_revision)
    return messages


@pytest.mark.parametrize('count,fail_first', [(5, False), (8, True), (16, False)])
def test_8_3_one_copy_among_many_confirmations(
        city: ContentTree, tmp_path: Path, count: int, fail_first: bool) -> None:
    game = HeadlessServer(city, character_state={})
    core = game.core
    trade, commerce = core.market, core.commerce
    clients: list[FakeClient] = []
    players = []
    original = [300 + 11*i for i in range(count)]
    for i, (zone, desk) in enumerate((DESKS * 2)[:count]):
        w, h = (80, 24) if i % 2 == 0 else (132, 50)
        name = f'Guest界{i+1}'
        client = game.connect({'user_id': i+1, 'handle': name, 'node_name': 'test'}, width=w, height=h)
        clients.append(client)
        create(game, client, name=name, card='none')
        assert client.session
        player = core.characters.players[client.session.player_id]
        players.append(player)
        player.chits_bank = original[i]
        terminal = core.world.zones[zone].objects[desk].spec
        place(game, client, zone, core.world.free_tile(zone, terminal.tile))
        assert trade.terminal(client.session).spec.id == desk
        game.commit_commerce()
        drain(game, clients)
    template = next(t for t in city.items.values() if t.class_ == 'weapon' and t.weapon.ammo
                    and not t.no_vendor_sale)
    iid = f'{core.sessions.origin}:item:{core.combat.next_serial()+1}'
    item = make_item(iid, template, players[0].id, game.clock.now_utc().isoformat())
    item.quality, item.ammo, item.secured = 1.12, 3, False
    commerce.items[item.id] = item
    players[0].inventory.append(item.id)
    store = Storage(tmp_path / 'world.db', game.clock)

    def commit() -> None:
        effect = commerce.outbox.pop(0)
        assert commerce.can_commit(effect)
        store.commerce_write(commerce.prepare(effect))
        commerce.committed(effect, True)

    def press(key: str, selection: str) -> None:
        for c in clients[1:]:
            assert c.session
            c.send(Frame('intent', {'name': 'menu_select', 'args': {'key': key, 'row': selection},
                                    'request_id': 'race-' + key, 'expected_revision': c.session.view_revision}))
        game.step()

    try:
        for p in players:
            store.mark_dirty('players', p.id, p.record())
        for good in commerce.items.values():
            store.mark_dirty('items', good.id, good.record())
        store.flush_now()
        trade.execute(clients[0].session, 'list', {'item': iid, 'price': 50, 'buyout': 100, 'expiry': 86400})
        commit()
        lid = next(iter(trade.market.listings))
        # One of the losing buyers already has 60 in escrow.
        trade.execute(clients[-1].session, 'bid', {'listing': lid, 'chits': 60})
        commit()
        for c in clients:
            c.send(Frame('intent', {'name': 'market.open', 'args': {}}))
        game.step()
        drain(game, clients)
        press('u', lid)
        drain(game, clients)
        for i, c in enumerate(clients[1:], 1):
            assert c.session
            slip = trade.views.body(c.session, trade.views.menus[c.session.id])['exchange_board']
            held = i == count-1
            assert slip['bank'] == original[i] - (60 if held else 0)
            assert dict(slip['amounts'])['Bank after'] == original[i] - 100
            assert ('Already held' in dict(slip['amounts'])) == held
        press('y', 'confirm')
        assert commerce.player_queued() == count - 2
        game.step(3)
        assert [p.chits_bank for p in players] == [*original[:-1], original[-1]-60]
        assert trade.market.listings[lid].winner is None
        if fail_first:
            commerce.committed(commerce.outbox.pop(0), False)
            assert trade.market.listings[lid].winner is None
        commit()
        assert not commerce.waiting and not commerce.pending and not commerce.outbox
        winner = 2 if fail_first else 1
        assert trade.market.listings[lid].winner == players[winner].id
        messages = drain(game, clients)
        for i, lines in enumerate(messages):
            text = ' '.join(lines)
            assert ('Market sale:' in text) == (i == 0)
            assert ('purchase waits' in text) == (i == winner)
            assert ('could not be saved' in text) == (fail_first and i == 1)
            assert ('Terms changed' in text) == (i > winner)
            assert ('escrow returns' in text) == (i == count-1)
        game.step(TICK_HZ)
        drain(game, clients)
        press('c', '')
        for i, c in enumerate(clients[1:], 1):
            assert c.session
            panel = trade.views.menus[c.session.id]
            assert panel.kind == 'collect'
            rows = trade.views.rows(c.session, panel)
            assert [row['id'] for row in rows] == ([iid] if i == winner else [])
    finally:
        store.close()

    store = Storage(tmp_path / 'world.db', game.clock)
    try:
        saved = store.character_state()
    finally:
        store.close()
    expected = original.copy()
    expected[0] += 95
    expected[winner] -= 100
    assert [p.chits_bank for p in players] == expected
    assert {p['id']: p['chits_bank'] for p in saved['players']} == {
        p.id: expected[i] for i, p in enumerate(players)}
    assert saved['relays']['factions']['kestrel']['treasury'] == 5
    assert [(row['id'], row['winner']) for row in saved['market']['listings']] == [(lid, players[winner].id)]
    assert [i['owner'] for i in saved['items'] if i['id'] == iid] == ['impound:' + players[winner].id]
    assert [pid for pid, row in saved['interlock']['impounds'].items()
            if iid in row['items']] == [players[winner].id]
