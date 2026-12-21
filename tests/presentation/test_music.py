"""Game §12. A real Surge can leave a private echo after the clock runs out."""

from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.layout import compute
from karst41.server.players import Player
from tests.character_helpers import place
from tests.presentation.test_plaza import press
from tests.server.test_event_engine import advance
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


def settle(r: Reader, ticks: int = 10) -> None:
    for _ in range(ticks):
        r.advance()


def street(city: ContentTree, size: tuple[int, int] = (80, 24),
           start: tuple[int, int] = (26, 21)) -> Reader:
    r = Reader(city, 'sodium-row', start, size, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    settle(r)
    return r


def start_surge(r: Reader) -> None:
    # First reservation of this city's seeded engine. The delayed
    # announcement guard still gets its full warning on a clock jump.
    ev = r.game.core.events
    plan = next(p for p in ev.scheduler.reserved() if p.template == 'choir-surge')
    advance(r.game, plan.starts_at-ev.now()+1)
    settle(r)
    assert r.display.body['event']['plans'][0]['warning'] > 0
    assert 'song' not in r.display.body['event']
    assert 'CHOIR SURGE' not in r.screen()
    advance(r.game, 7)
    settle(r)
    assert 'CHOIR SURGE' in r.screen()


def test_no_note_before_start_or_after_cancellation_with_the_window_open(city: ContentTree) -> None:
    r = street(city)
    assert 'Learn the note' not in press(r, 'e')
    press(r, 'escape')
    start_surge(r)
    assert 'Learn the note' in press(r, 'e')
    ev = r.game.core.events
    plan = next(p for p in ev.active() if p.template == 'choir-surge')
    answer: list[Any] = []
    ev.admin('event.cancel', {'plan': plan.id}, answer.append)
    r.game.step()
    assert ev.active()
    r.game.commit_commerce(error=True)
    settle(r)
    assert not answer[0]['ok'] and 'Learn the note' in r.screen()
    ev.admin('event.cancel', {'plan': plan.id}, answer.append)
    r.game.step()
    assert ev.active()
    r.game.commit_commerce()
    settle(r)
    assert answer[-1]['ok'] and 'Learn the note' not in r.screen()
    press(r, 'l')
    assert not r.player.progress.get('told', {}).get('sound-check')
    press(r, 'escape')
    assert 'CHOIR SURGE' not in r.screen()


@pytest.mark.parametrize('size,key,ref,picture,label', [
    ((80, 24), 't', 'together', 'scene-duet', 'Two voices'),
    ((132, 50), 'l', 'alone', 'scene-solo', 'One voice')])
def test_keep_a_note_and_come_back_after_the_surge(
        city: ContentTree, size: tuple[int, int], key: str, ref: str, picture: str, label: str) -> None:
    r = street(city, size)
    start_surge(r)
    layout = compute(*size)
    row = r.screen().splitlines()[layout.separator.y]
    assert 'CHOIR SURGE' in row and r.display.body['event']['song']['line'] in row
    assert row[0] == '├' and row[-1] == '┤' and row[layout.divider.x] == '┴'
    press(r, 'e')
    assert 'Third bar' in press(r, 'l')
    before = r.player.chits_hand, r.player.xp
    press(r, 'escape')
    advance(r.game, 901)
    settle(r)
    assert 'CHOIR SURGE' not in r.screen()
    for k in ('m', 'w', '8', 'enter'):
        press(r, k)
    for _ in range(180):
        if not r.avatar.walking:
            break
        r.advance()
    assert r.display.body['focus']['label'] == 'Choir listener'
    assert 'Give the listener the note.' in r.screen()
    press(r, 'e')
    assert 'Shall I sing' in press(r, 's')
    press(r, 'escape')
    assert 'Tap the glass' in press(r, 'e')
    reply = press(r, key)
    assert label in reply and 'Q then J' in reply
    assert r.display.body['keepsake']['picture'] == picture
    assert {a['key'] for a in r.display.body['actions']} == {'a'}
    press(r, 'escape')
    press(r, 'q')
    assert label in press(r, 'j')
    restored = Player.from_record(r.player.record())
    assert restored.progress['told']['row-choir-listener'] == sorted([ref, 'glass'])
    assert (restored.chits_hand, restored.xp) == before
    press(r, 'escape')
    place(r.game, r.client, 'sodium-row', (39, 7))
    settle(r)
    assert r.display.body['street']['scene'] == picture


def test_the_same_lesson_can_be_heard_on_the_public_stage_line(city: ContentTree) -> None:
    r = street(city, start=(40, 16))
    start_surge(r)
    for key in ('j', 'down', 'right'):
        press(r, key)
        settle(r, 13)
        assert r.display.kind == 'lattice' and 'CHOIR SURGE' in r.screen()
    assert r.display.body['me']['cell'] == 'lat-sodium-row-c10'
    assert 'Learn the note' in press(r, 'e')
    press(r, 'l')
    assert r.player.progress['told']['sound-check'] == ['hum']
    press(r, 'escape')
    assert r.display.kind == 'lattice'
    press(r, 'j')
    settle(r, 13)
    assert r.display.kind == 'zone' and r.display.body['me']['zone'] == 'sodium-row'
