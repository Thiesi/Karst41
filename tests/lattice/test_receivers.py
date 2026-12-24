"""Game §§6 and 13.4. Public Lattice calls carry a private conversation."""

from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.schema import Offer
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import FakeClient, HeadlessServer
from tests.lattice.test_circuit_prints import drawn, view
from tests.lattice.test_encounters import room
from tests.lattice.test_engine import intent, jack
from tests.server.test_316_g1_night_jobs import ENVELOPE, LEDGER, caller_after_first_thing, take


@pytest.fixture(scope="module")
def content() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


def press(game: HeadlessServer, c: FakeClient, key: str) -> dict[str, Any]:
    act(game, c, Frame('key', {'k': key, 't': 0}))
    game.commit_commerce()
    game.step(5)
    game.commit_commerce()
    game.frames_for(c)
    return game.core.characters.sim.external_views.get(c.session.id, ('zone', {}))[1]


def step(game: HeadlessServer, c: FakeClient, p: Any, direction: str) -> None:
    intent(game, c, 'move', dir=direction)
    assert p.destination
    assert 'handset' not in view(game, c, p)['body']
    assert game.core.dialogue.contact(c.session) is None
    game.step(p.move_until - game.clock.now_tick() + 1)
    game.commit_commerce()


def from_plaza(game: HeadlessServer, c: FakeClient) -> Any:
    p = jack(game, c)
    assert p.cell == 'lat-core-c01'
    assert view(game, c, p)['body']['handset']['name'] == 'Exchange operator'
    for k in ['right']*5+['down']:
        step(game, c, p, k)
    assert p.cell == 'lat-core-c14'
    return p


def test_only_the_occupied_number_answers_and_only_in_words(content: ContentTree) -> None:
    game, c, owner, pid = caller_after_first_thing(content, 0)
    place(game, c, 'core-plaza', (30, 5))
    p = from_plaza(game, c)
    here = view(game, c, p)
    assert 'handset' not in here['body']
    assert any(v.get('dial') == 'E' and v['id'] == 'lat-core-c22' for v in here['body']['cells'])
    assert game.core.dialogue.contact(c.session, 'cell:lat-core:lat-core-c22') is None
    step(game, c, p, 'down')
    assert p.cell == 'lat-core-c22'
    drawn(content, view(game, c, p), ('E call', 'Civic Hall Annex', 'Ration clerk'))
    menu = press(game, c, 'e')
    assert menu['portrait'] == 'face-ration-clerk' and not menu['walk_away']
    assert {o['key'] for o in menu['actions']} == {'q', 'n', 'w'}
    for service in ('vendor', 'contract', 'recruit', 'forecast', 'service'):
        with pytest.raises(ValueError, match='physical counter'):
            game.core.dialogue.dispatch(c.session, Offer(service, 'Unavailable', 'a', 'vesper'))
    assert c.session.id not in game.core.commerce.reach
    assert 'Fourteen steps' in press(game, c, 'q')['detail']
    assert 'told' not in owner.game.players[pid].progress
    assert press(game, c, 'escape')['handset']['name'] == 'Ration clerk'


def test_follow_the_ration_print_to_vesper_and_back_without_sharing_it(content: ContentTree) -> None:
    game, c, owner, pid = caller_after_first_thing(content, 0)
    owner.state.engine.completed[pid].add(ENVELOPE)
    take(game, c, owner, pid, LEDGER)
    other = game.connect({'user_id': 2, 'handle': 'Mica', 'node_name': 'B'})
    create(game, other, archetype=0, card='none', name='Mica')
    place(game, other, 'core-plaza', (56, 5))
    neighbour = jack(game, other)
    neighbour.cell = 'lat-core-c22'
    place(game, c, 'core-plaza', (30, 5))
    p = from_plaza(game, c)
    intent(game, c, 'lat.enter', core='lat-civic-ledger')
    room(game, c, 'r-foyer')
    room(game, c, 'r-records')
    game.commit_commerce()
    records = view(game, c, p)['body']
    assert 'Annex' in records['exhibit'][-1] and 'handset' not in records
    assert not any('dial' in row for row in records['cells'])
    press(game, c, 'j')
    game.step(35)
    game.commit_commerce()
    assert pid not in game.core.lattice.presences
    player = owner.game.players[pid]
    chits = (player.chits_hand, player.chits_bank)

    def call() -> dict[str, Any]:
        # Place the body beside a public jack, then travel by the marked links.
        place(game, c, 'core-plaza', (30, 5))
        presence = from_plaza(game, c)
        step(game, c, presence, 'down')
        return press(game, c, 'e')

    assert 'Read him the two lines' in str(call()['actions'])
    answer = press(game, c, 'p')
    assert "That's my thumb" in answer['detail'] and 'Did she get to eat?' in answer['detail']
    assert 'Read him the two lines' not in str(answer['actions'])
    speech = [v for v in c.session.log_ring if 'Chit four' in v['text'] or "That's my thumb" in v['text']]
    assert len(speech) == 2 and all(v['channel'] == 'lat' for v in speech)
    assert not any('thumb' in v['text'] or 'Chit four' in v['text'] for v in other.session.log_ring)
    assert 'two lines' not in str(press(game, other, 'e')['actions'])
    assert 'ration-clerk' not in owner.game.players[other.session.player_id].progress.get('told', {})
    press(game, c, 'escape')
    press(game, c, 'j')

    place(game, c, 'sodium-tin-halo', (34, 9))
    game.step(5)
    vesper = next(a for a in game.core.world.zones['sodium-tin-halo'].actors.values()
                  if a.behaviour.get('template') == 'npc-vendor-sodium-tin-halo-vesper')
    place(game, c, 'sodium-tin-halo', (vesper.x-1, vesper.y))
    game.step(3)
    assert 'The clerk had a question' in str(press(game, c, 'e')['actions'])
    assert 'I eat every night' in press(game, c, 'a')['detail']
    press(game, c, 'escape')
    assert 'Pass on her answer' in str(call()['actions'])
    assert 'last carrot' in press(game, c, 'd')['detail']
    press(game, c, 'escape')
    remembered = press(game, c, 'e')
    assert 'last carrot' in remembered['detail'] and 'Pass on her answer' not in str(remembered['actions'])
    assert player.progress['told']['ration-clerk'] == ['dinner', 'nick']
    assert player.progress['told']['vesper'] == ['ate']
    assert (player.chits_hand, player.chits_bank) == chits
