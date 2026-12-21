"""Game §§5.5 and 13.4. The Civic glass, the street and a print you choose."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.door.cells import CellBuffer
from karst41.door.present.pictures import Pictures
from karst41.layout import Rect
from karst41.picture import problems_with
from karst41.server.npcs.templates import REACH_ACTIVE_TICKS
from karst41.server.players import Player
from karst41.server.protocol import Frame
from tests.character_helpers import act, place
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


def photographer(city: ContentTree, size: tuple[int, int]) -> Reader:
    r = Reader(city, 'core-plaza', (66, 36), size, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    for _ in range(8):
        r.advance()
    return r


def press(r: Reader, key: str) -> str:
    r.go(key)
    for _ in range(7):
        r.advance()
    return r.screen()


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (120, 36), (132, 50)])
@pytest.mark.parametrize('key,chosen,label', [('w', 'water', 'MERIDIAN 01'), ('s', 'stair', 'THE STAIR 02')])
def test_one_print_in_person_and_in_the_readers_own_book(
        city: ContentTree, size: tuple[int, int], key: str, chosen: str, label: str) -> None:
    r = photographer(city, size)
    assert 'Street photographer' in press(r, 'e')
    press(r, 'escape')
    assert not r.player.progress.get('told')
    before = r.player.chits_hand, r.player.chits_bank
    assert 'a photograph' in press(r, 'e') or 'print' in r.screen()
    first = press(r, key)
    assert all(t in first for t in (label, r.player.name, 'Q then J', 'Esc/B')), first
    assert r.player.progress['told']['photographer'] == [chosen]
    assert not {a['key'] for a in r.display.body['actions']} & {'w', 's'}
    press(r, 'escape')
    assert 'One print,' not in press(r, 'e')
    press(r, 'escape')
    press(r, 'q')
    journal = press(r, 'j')
    assert label in journal and r.player.name in journal and 'Esc/B' in journal, journal
    assert 'caption' in r.display.body['keepsake']
    assert (r.player.chits_hand, r.player.chits_bank) == before
    # The receipt is re-derived from the ordinary saved character.
    restored = Player.from_record(r.player.record())
    assert restored.progress['told']['photographer'] == [chosen]
    press(r, 'escape')
    assert r.display.kind == 'zone'


def test_a_failed_reply_does_not_consume_the_plate_or_publish_a_print(city: ContentTree) -> None:
    r = photographer(city, (80, 24))
    press(r, 'e')
    act(r.game, r.client, Frame('key', {'k': 'w', 't': 0}))
    assert 'keepsake' not in r.manager.sim.external_views[r.session.id][1]
    assert not r.player.progress.get('told')
    r.game.commit_commerce(error=True)
    for _ in range(5):
        r.advance()
    assert not r.player.progress.get('told')
    assert 'keepsake' not in r.display.body
    assert 'THE STAIR 02' in press(r, 's')


def test_civic_glass_never_reuses_a_name_or_writes_outside_a_label(city: ContentTree) -> None:
    pic = city.pictures['scene-roll']
    assert problems_with(replace(pic, lettering=((0, 0, '{other}', '.', '.'),)))
    for tier in ['16', '256', 'truecolor']:
        book = Pictures(tier, {pic.id: pic})
        for w, h in [(55, 6), (86, 10), (94, 12)]:
            buf = CellBuffer(w+2, h+2)
            card = book.get(pic.id, h)
            assert card is not None
            before = card.screen_text()
            names = ('Noor界', 'B\x1b[2J'+'界'*36, '')
            for name in names:
                fields = {'{name}': name, '{lease}': 'day 1/90', '{clock}': '03:12'}
                assert book.draw(buf, pic.id, Rect(1, 1, w, h), fields=fields)
                s = buf.screen_text()
                assert ('Noor界' in s) == (name == 'Noor界')
                assert 'day 1/90' in s and '03:12' in s and '{name}' not in s and '\x1b' not in s
                assert not any(row[0].glyph.strip() or row[-1].glyph.strip() for row in buf.cells)
                assert book.get(pic.id, h) is card and card.screen_text() == before
            assert '界' not in s


def test_a_keepsake_needs_a_saved_answer_and_a_static_picture(city: ContentTree) -> None:
    artist = city.dialogue['photographer']
    choice = artist.offers[0]
    assert choice.keepsake
    for offer, phrase in [
            (replace(choice, kind='ask'), 'unique personal reply'),
            (replace(choice, keepsake=replace(choice.keepsake, picture='scene-roll')), 'static scene'),
            (replace(choice, keepsake=replace(choice.keepsake, caption='bad\x1b')), 'short title')]:
        changed = replace(artist, offers=(offer, *artist.offers[1:]))
        broken = replace(city, dialogue={**city.dialogue, artist.id: changed})
        assert any(phrase in p.message for p in validate(broken))


def test_unarmed_patrol_waits_for_a_caller_then_picks_up_the_round(city: ContentTree) -> None:
    r = photographer(city, (80, 24))
    game = r.game
    world = game.core.world
    zone = world.zones['core-plaza']
    worker = next(a for a in zone.actors.values() if a.behaviour.get("template") == 'npc-cleaner')
    world.enter(worker, zone.id, (85, 11))
    place(game, r.client, zone.id, (86, 11))
    r.session.last_action_tick = game.clock.now_tick()
    start = worker.position
    game.step(8)
    assert worker.position == start
    press(r, 'e')
    assert r.display.body.get('portrait') == 'face-cleaner'
    r.session.last_action_tick = game.clock.now_tick() - REACH_ACTIVE_TICKS - 1
    game.step(12)
    assert worker.position == start
    press(r, 'escape')
    r.session.last_action_tick = game.clock.now_tick() - REACH_ACTIVE_TICKS - 1
    game.step(12)
    assert worker.position != start
