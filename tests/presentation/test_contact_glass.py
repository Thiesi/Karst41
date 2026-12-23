"""Game §13.4. A private first sound and a contact through the glass."""

from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from karst41.server.players import Player
from tests.presentation.test_plaza import press
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


ROW = "vatside-vat-row"


def beside(city: ContentTree, size: tuple[int, int], tile: tuple[int, int] = (43, 17)) -> Reader:
    r = Reader(city, ROW, tile, size, residents=True)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    for _ in range(10):
        r.advance()
    return r


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (120, 36), (132, 50)])
@pytest.mark.parametrize('key,chosen,label,greeting', [
    ('n', 'name', 'VOICE  /  RESPONSE FIRST', 'red light'),
    ('h', 'hold', 'TWO PULSES   /  HOLD', 'Clear as anything'),
    ('t', 'twice', 'TWO   /   TWO   /   THREE', 'school')])
def test_answer_after_leaving_and_find_your_copy(
        city: ContentTree, size: tuple[int, int], key: str, chosen: str, label: str, greeting: str) -> None:
    r = beside(city, size)
    if chosen == 'twice':
        r.player.progress['told'] = {'stairwell-c-oduya': ['ask-copy']}
    before = r.player.chits_hand, r.player.xp
    assert r.display.body['focus']['verb'] == 'inspect'
    assert r.display.body['street']['scene'] == 'scene-glass'
    assert 'The glass has' in press(r, 'e')
    assert r.display.body['still']['picture'] == 'scene-glass'
    assert 'faster beat' in press(r, 'l')
    press(r, 'escape')
    assert not r.player.progress.get('told', {}).get('test-glass')
    press(r, 'e')
    assert 'One finger at' in press(r, 'p')
    assert r.display.body['still']['picture'] == 'scene-reach'
    assert ('Two knocks' in r.screen()) == (chosen == 'twice')
    press(r, 'escape')
    assert r.display.body['street']['scene'] == 'scene-reach'
    press(r, 'e')
    assert {a['key'] for a in r.display.body['actions']} == (
        {'n', 'h', 't'} if chosen == 'twice' else {'n', 'h'})
    first = press(r, key)
    assert all(term in first for term in ('Q then J', label, r.player.name))
    assert not r.display.body.get('actions')
    press(r, 'escape')
    assert r.display.body['street']['scene'] == 'scene-transfer'
    press(r, 'e')
    assert r.display.body['still']['picture'] == 'scene-transfer'
    assert not r.display.body.get('actions') and 'keepsake' not in r.display.body
    press(r, 'escape')
    press(r, 'q')
    assert label in press(r, 'j')
    restored = Player.from_record(r.player.record())
    assert restored.progress['told']['test-glass'] == sorted([chosen, 'palm'])
    assert (restored.chits_hand, restored.xp) == before
    press(r, 'escape')
    place(r.game, r.client, ROW, (44, 28))
    for _ in range(8):
        r.advance()
    assert greeting in press(r, 'e')


def test_same_pane_two_encounters_and_a_rejected_save(city: ContentTree) -> None:
    r = beside(city, (80, 24))
    press(r, 'e')
    act(r.game, r.client, Frame('key', {'k': 'p', 't': 0}))
    assert r.game.commit_commerce(error=True)
    for _ in range(6):
        r.advance()
    assert r.display.body['still']['picture'] == 'scene-glass'
    assert not r.player.progress.get('told')
    press(r, 'p')
    press(r, 'h')
    press(r, 'escape')
    assert r.display.body['street']['scene'] == 'scene-transfer'
    guest = r.game.connect({'user_id': 2, 'handle': 'Visitor', 'node_name': 'P1'})
    create(r.game, guest, name='Visitor', card='none')
    place(r.game, guest, ROW, (42, 16))
    act(r.game, guest, Frame('key', {'k': 'e', 't': 0}))
    r.game.commit_commerce()
    r.game.step(6)
    page = r.manager.sim.external_views[guest.session.id][1]
    assert page['still']['picture'] == 'scene-glass'
    assert page['still']['reader'] == 'Visitor' and r.player.name not in str(page)
    assert [a['key'] for a in page['actions']] == ['l', 'p']


def test_recovery_still_works_and_the_intercom_does_not_open_surgery(city: ContentTree) -> None:
    r = beside(city, (80, 24), (15, 15))
    assert 'RECOVERY KIT' in r.screen() and r.player.name in r.screen()
    assert r.display.body['focus']['verb'] == 'use'
    press(r, 'e')
    assert any('recovery supplies' in log.get('text', '') for log in r.display.logs)
    place(r.game, r.client, ROW, (76, 25))
    for _ in range(10):
        r.advance()
    assert 'Clinic intercom' in press(r, 'e')
    assert 'No bookings here.' in press(r, 'f')
    assert 'Clinic Row' in press(r, 'r')
    assert r.session.id not in r.game.core.progression.clinics.menus


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (120, 36), (132, 50)])
def test_take_a_seat_and_bring_back_an_answer(
        city: ContentTree, size: tuple[int, int]) -> None:
    stair = 'stairwell-c-oduya'
    paper = 'vesper-night-drones'
    street = 'terraces-blocks'
    r = Reader(city, street, (69, 26), size, residents=True)
    pid = r.session.player_id
    owner = r.game.core.contracts
    owner.state.engine.completed.setdefault(pid, set()).update((
        'vesper-first-thing', 'vesper-night-envelope', 'vesper-night-ledger', paper))
    owner.game.touch(pid)
    r.player.progress.update(opening={'hints': [], 'done': True},
                             hints_seen=['shift-runs', 'read-back'])
    before = r.player.chits_hand, r.player.xp, list(r.player.inventory)

    def visit(zone: str, tile: tuple[int, int]) -> str:
        place(r.game, r.client, zone, tile)
        for _ in range(10):
            r.advance()
        return press(r, 'e')

    def choices() -> set[str]:
        return {a['key'] for a in r.display.body.get('actions', ())}

    visit(street, (69, 26))
    assert not {'m', 'k', 'r'} & choices()
    press(r, 'escape')
    r.player.progress['inscriptions'] = {paper: 'neighbour'}
    visit(street, (69, 26))
    assert 'm' in choices() and not {'k', 'r'} & choices()
    assert 'Two knocks' in press(r, 'm')
    assert 'k' in choices() and not {'r'} & choices()
    press(r, 'escape')
    press(r, 'e')
    act(r.game, r.client, Frame('key', {'k': 'k', 't': 0}))
    assert r.game.commit_commerce(error=True)
    for _ in range(6):
        r.advance()
    assert r.player.progress['told'][stair] == ['ask-copy']
    assert not r.player.progress.get('print_order') and not r.player.progress.get('journal_latest')
    assert 'keepsake' not in r.display.body
    paper_front = press(r, 'k')
    assert all(term in paper_front for term in ('Q then J', 'chip', 'A place on the stairs'))
    assert r.display.body['keepsake']['picture'] == 'scene-second-cup'
    assert 'Vat Row' in ' '.join(paper_front.split())
    assert not {'m', 'k', 'r'} & choices()
    press(r, 'escape')
    press(r, 'q')
    assert 'both signatures' in ' '.join(press(r, 'j').split())
    press(r, 'escape')
    visit(ROW, (43, 17))
    press(r, 'p')
    assert 'Three in answer' in press(r, 't')
    press(r, 'escape')
    assert 'blue one' in visit(street, (69, 26))
    assert 'r' in choices() and not {'m', 'k'} & choices()
    assert 'another cup' in ' '.join(press(r, 'r').split())
    assert not {'m', 'k', 'r'} & choices()
    press(r, 'escape')
    assert 'Three cups' in press(r, 'e')
    saved = Player.from_record(r.player.record())
    assert saved.progress['told'][stair] == ['ask-copy', 'kettle', 'three']
    assert saved.progress['print_order'] == [f'print:{stair}:kettle', 'print:test-glass:twice']
    assert saved.progress['journal_latest']['id'] == 'print:test-glass:twice'
    assert (saved.chits_hand, saved.xp, list(saved.inventory)) == before
