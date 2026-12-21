"""Game 5.5. The patrol order and the actual encounter are distinct."""
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.door.present.street import tactical
from karst41.server.views.looks import street
from tests.character_helpers import create, place
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2] / "src/karst41/content")


def wait_for_frame(r: Reader, ticks: int = 8) -> str:
    for _ in range(ticks):
        r.advance()
    return r.screen()


@pytest.mark.parametrize('size', [(80, 24), (120, 36), (132, 50)])
def test_5_5_the_slip_and_clock_belong_only_to_the_dispatched_caller(
        city: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(city, 'core-plaza', (80, 31), size)
    game = r.game
    other = game.connect({'user_id': 2, 'handle': 'Stone', 'node_name': 'P1'}, width=size[0], height=size[1])
    create(game, other, card='none')
    place(game, other, 'core-plaza', (79, 31))
    assert 'DISPATCH' not in wait_for_frame(r)
    game.core.npcs.dispatch(r.actor)
    text = wait_for_frame(r, 10)
    assert 'SAFE' in text.splitlines()[0] and 'HEAT' in text.splitlines()[0]
    assert 'Wardens 9m 59s' in text and 'WARDENS' in text and 'DISPATCH' in text
    assert text.count('Verifier界') >= 2
    assert 'Tab select target' not in text and not tactical(r.display.body)
    assert r.display.body['street']['scene'] == 'scene-dispatch'
    neighbour = r.manager.sim.views[other.session.id].previous['body']
    assert 'heat_seconds' not in neighbour['me']
    assert neighbour['street'].get('scene') != 'scene-dispatch'
    assert any(o['id'] == 'plaza-public-4' for o in neighbour['objects'])
    assert 'Wardens 9m 58s' in wait_for_frame(r, 10)
    r.go('p')
    assert 'Warden heat' in wait_for_frame(r)
    r.go('down')
    assert 'Patrols pursue' in wait_for_frame(r)
    r.go('escape')
    wait_for_frame(r)
    game.clock.advance(6000)
    text = wait_for_frame(r)
    assert 'HEAT' not in text.splitlines()[0] and 'DISPATCH' not in text
    assert not r.player.warden_heat_until and 'heat_seconds' not in r.display.body['me']


def test_5_5_a_powered_visible_local_jack_only(city: ContentTree) -> None:
    look, zone = city.looks['core-plaza'], city.zones['core-plaza']
    for sight in (o for o in look.observations if o.dispatch):
        jack = next(obj for obj in zone.meta.objects if obj.id == sight.dispatch)
        shown = {'id': jack.id, 'x': jack.tile[0], 'y': jack.tile[1], 'state': {}}
        assert street(look, zone, jack.tile, True, [shown], [], heat=True)['scene'] == 'scene-dispatch'
        for objects in ([], [{**shown, 'state': {'enabled': False}}]):
            assert street(look, zone, jack.tile, True, objects, [], heat=True).get('scene') != 'scene-dispatch'


def test_5_5_a_curfew_order_ends_on_its_real_deadline_and_hostiles_still_take_priority(
        city: ContentTree) -> None:
    r = Reader(city, 'sodium-tin-halo', (8, 10), residents=True)
    r.game.core.npcs.heat_multiplier = 2
    r.game.core.npcs.dispatch(r.actor)
    text = wait_for_frame(r, 10)
    assert 'Wardens 19m 59s' in text and ', people' in text
    b = r.display.body
    assert not tactical(b)
    assert tactical({**b, 'nearby': [{'relation': '!'}]})
    assert tactical({**b, 'target': {'id': 'visible'}})
    assert tactical({**b, 'me': {**b['me'], 'marked_until': 'still active'}})
    r.game.clock.advance(11970)
    assert 'Wardens 0m 02s' in wait_for_frame(r, 2)
    assert 'heat_seconds' in r.display.body['me']
    r.game.clock.advance(20)
    wait_for_frame(r, 2)
    assert 'heat_seconds' not in r.display.body['me']
