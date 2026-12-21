"""Game §§5.5 and 13.4. Six doorways, two shifts and a private map."""

from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.players import Player
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.presentation.test_plaza import press
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


def foot(city: ContentTree, start: tuple[int, int], size: tuple[int, int] = (80, 24)) -> Reader:
    r = Reader(city, 'sodium-row', start, size, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    for _ in range(10):
        r.advance()
    return r


def keys(r: Reader) -> set[str]:
    return {action['key'] for action in r.display.body['actions']}


@pytest.mark.parametrize('day', [True, False])
@pytest.mark.parametrize('key,chosen,label', [('s', 'same', 'SAME SHIFT'), ('d', 'off', 'A DAY OFF')])
def test_either_clerk_can_introduce_the_other_and_neither_spends_a_ticket(
        city: ContentTree, day: bool, key: str, chosen: str, label: str) -> None:
    x, y = (85, 88) if day else (88, 85)
    r = foot(city, (x, 12), (80, 24) if day else (132, 50))
    before = r.player.chits_hand, r.player.chits_bank
    assert 'Outside the Tin Halo' in press(r, 'e')
    press(r, 'r')
    assert 't' not in keys(r)
    press(r, 'escape')
    # Down the clear lane in front of both of them.
    for _ in range(3):
        press(r, 'right' if day else 'left')
    assert r.actor.position == (y, 12)
    press(r, 'e')
    assert 't' not in keys(r)
    press(r, 'r')
    assert 't' in keys(r)
    press(r, 't')
    assert {'s', 'd'} <= keys(r) and 'keepsake' not in r.display.body
    press(r, 'escape')
    press(r, 'e')
    printout = press(r, key)
    assert label in printout and 'Q then J' in printout
    assert not {'a', 's', 'd', 't'} & keys(r)
    restored = Player.from_record(r.player.record())
    owner = 'row-roll' if day else 'row-halo-doorstep'
    assert restored.progress['told'][owner] == sorted(['roll', 'join', chosen])
    assert (r.player.chits_hand, r.player.chits_bank) == before
    press(r, 'escape')
    press(r, 'q')
    assert label in press(r, 'j')
    press(r, 'escape')
    place(r.game, r.client, 'sodium-row', (x, 12))
    for _ in range(6):
        r.advance()
    press(r, 'e')
    assert keys(r) == {'p'}
    assert not r.display.body.get('keepsake')
    # Somebody else on the same street gets the first meeting, no private clue.
    guest = r.game.connect({'user_id': 2, 'handle': 'Visitor', 'node_name': 'P1'})
    create(r.game, guest, name='Visitor', card='none')
    place(r.game, guest, 'sodium-row', (y, 12))
    act(r.game, guest, Frame('key', {'k': 'e', 't': 0}))
    r.game.commit_commerce()
    r.game.step(6)
    body = r.manager.sim.external_views[guest.session.id][1]
    assert 'Outside the Tin Halo' in body['title']
    assert {'r', 'w'} <= {o['key'] for o in body['actions']} <= {'a', 'r', 'w'}
    assert not r.manager.players[guest.session.player_id].progress.get('told')


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (120, 36), (132, 50)])
def test_the_name_only_goes_on_the_chalkboard_if_you_ask(city: ContentTree, size: tuple[int, int]) -> None:
    r = foot(city, (56, 5), size)
    assert r.display.body['street']['scene'] == 'scene-slate'
    press(r, 'e')
    press(r, 'escape')
    assert r.display.body['street']['scene'] == 'scene-slate'
    press(r, 'e')
    press(r, 'c')
    after = press(r, 'escape')
    assert r.display.body['street']['scene'] == 'scene-slate-name'
    assert 'THE CLAUSE' in after and r.player.name in after.split('THE CLAUSE', 1)[1]
    assert 'day 1/90' in after
    assert "name's clear" in press(r, 'e')
    assert 'c' not in keys(r)


def test_the_tout_sells_no_imaginary_passage(city: ContentTree) -> None:
    r = foot(city, (4, 12))
    funds = r.player.chits_hand
    assert "Row ticket tout" in press(r, 'e')
    assert "haven't a seat" in press(r, 'f')
    assert "till roll" in press(r, 'p')
    press(r, 'escape')
    assert r.actor.zone == 'sodium-row' and not r.avatar.travel and r.player.chits_hand == funds
