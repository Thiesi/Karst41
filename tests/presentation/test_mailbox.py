"""Game §13.4. One chosen square, publicly counted, never signed."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place, state
from tests.harness import HeadlessServer
from tests.presentation.test_plaza import press
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


LOBBY = 'terraces-lobby'
CLOTH = 'lobby-mailboxes'


def at_slots(city: ContentTree, size: tuple[int, int] = (80, 24)) -> Reader:
    r = Reader(city, LOBBY, (10, 16), size, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    for _ in range(10):
        r.advance()
    return r


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (120, 36), (132, 50)])
@pytest.mark.parametrize('key,chosen,label,greeting', [
    ('w', 'wait', '║║║', 'waiting for you'), ('s', 'safe', '▀▄▀', 'early tram'),
    ('h', 'home', '▌█▐', 'Welcome home')])
def test_one_choice_ever_and_a_voice_at_the_desk(
        city: ContentTree, size: tuple[int, int], key: str, chosen: str, label: str, greeting: str) -> None:
    r = at_slots(city, size)
    before = r.player.chits_hand
    assert r.display.body['street']['stitches'] == [0, 0, 0]
    assert all(line in r.screen() for line in ('WAIT FOR ME', 'COME BACK SAFE', "I'M HOME"))
    assert 'Everyone sees' in press(r, 'e')
    press(r, 'escape')
    assert not r.player.progress.get('told')
    press(r, 'e')
    press(r, key)
    assert not r.display.body.get('actions')
    for replay in ('w', 's', 'h'):
        press(r, replay)
    assert label in press(r, 'escape')
    assert r.player.progress.get('told') == {'mailbox-quilt': [chosen]}
    assert r.player.chits_hand == before
    counts = [int(x == key) for x in 'wsh']
    assert r.display.body['street']['stitches'] == counts
    restored = HeadlessServer(city, character_state=state(r.game)).core.characters
    assert list(restored.sim.quilts.totals[LOBBY][CLOTH]) == counts
    press(r, 'e')
    assert not r.display.body.get('actions')
    press(r, 'escape')
    place(r.game, r.client, LOBBY, (13, 4))
    for _ in range(8):
        r.advance()
    assert 'stitches' not in r.display.body['street']
    assert greeting in press(r, 'e')


def test_only_successful_contributions_change_a_second_readers_cloth(city: ContentTree) -> None:
    r = at_slots(city)
    guest = r.game.connect({'user_id': 2, 'handle': 'Visitor', 'node_name': 'P1'})
    create(r.game, guest, name='Visitor', card='none')
    place(r.game, guest, LOBBY, (9, 16))
    for _ in range(10):
        r.advance()
    assert r.display.body['street']['stitches'] == [0, 0, 0]
    act(r.game, guest, Frame('key', {'k': 'e', 't': 0}))
    r.game.commit_commerce()
    r.game.step(6)
    body = r.manager.sim.external_views[guest.session.id][1]
    assert 'Mailbox quilt' in body['title']
    assert {'w', 's', 'h'} == {o['key'] for o in body['actions']}
    act(r.game, guest, Frame('key', {'k': 's', 't': 0}))
    r.pump()
    assert r.display.body['street']['stitches'] == [0, 0, 0]
    assert r.game.commit_commerce(error=True)
    for _ in range(7):
        r.advance()
    assert r.display.body['street']['stitches'] == [0, 0, 0]
    assert not r.manager.players[guest.session.player_id].progress.get('told')
    act(r.game, guest, Frame('key', {'k': 's', 't': 0}))
    # Close the conversation while the write is still in flight.
    act(r.game, guest, Frame('key', {'k': 'escape', 't': 0}))
    assert r.game.commit_commerce()
    for _ in range(7):
        r.advance()
    assert guest.session.id not in r.manager.sim.external_views
    assert r.display.body['street']['stitches'] == [0, 1, 0]
    assert 'mailbox-quilt' not in str(r.display.body['street'])
    assert not r.player.progress.get('told')
    assert 'Everyone sees' in press(r, 'e')
    press(r, 'h')
    press(r, 'escape')
    assert r.display.body['street']['stitches'] == [0, 1, 1]
    # The authoritative state can be restored in either roster order.
    saved = state(r.game)
    saved['players'].reverse()
    new = HeadlessServer(city, character_state=saved).core.characters
    assert new.sim.quilts.totals[LOBBY][CLOTH] == (0, 1, 1)
    visitor = new.players[guest.session.player_id]
    effect = dict(action='delete', user=visitor.bbs_user_id, player=visitor.record(), identity={})
    new.committed(effect, error=True)
    assert new.sim.quilts.totals[LOBBY][CLOTH] == (0, 1, 1)
    new.committed(effect)
    assert new.sim.quilts.totals[LOBBY][CLOTH] == (0, 0, 1)


def test_no_observation_of_a_private_reply_and_no_double_sewing(city: ContentTree) -> None:
    node = city.dialogue['mailbox-quilt']
    look = city.looks[LOBBY]
    edited = replace(node, offers=(replace(node.offers[0], when=()), *node.offers[1:]))
    forged = replace(look, observations=tuple(
        replace(o, quilt='lobby-concierge') if o.quilt else o for o in look.observations))
    bad = replace(city, dialogue={**city.dialogue, node.id: edited}, looks={**city.looks, LOBBY: forged})
    errors = [str(error) for error in validate(bad)]
    assert any('three mutually exclusive' in e for e in errors)
    assert any('local public stitch board' in e for e in errors)
