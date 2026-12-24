"""A visit to the letting office is personal, optional, and leaves no inventory."""

from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.dialogue import Facts, eligible_offers
from tests.character_helpers import place
from tests.world.test_on_foot import Reader

LAST = 'vesper-night-drones'
STREET = 'terraces-blocks'
RESIDENT = 'stairwell-c-oduya'


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path(__file__).resolve().parents[2] / "src/karst41/content")


def test_the_super_writes_only_after_the_last_notice(city: ContentTree) -> None:
    def letters(who: str, facts: Facts) -> set[str]:
        return {o.hotkey for o in eligible_offers(city.dialogue[who], facts)}

    no_receipt = Facts(contracts={LAST: 0})
    assert 'w' not in letters('ivey', no_receipt)
    for done in (Facts(contracts={LAST: 1}, awaiting_pay={LAST}), Facts(completed={LAST})):
        assert letters('ivey', done) == {'p', 'c', 'r', 'w'}
        assert 'w' not in letters(RESIDENT, done)
    # The pen back at the bar works independently. A caller can bring both in one trip.
    both = Facts(completed={LAST}, told={'ivey': ('copy',)}, inscriptions={LAST: 'neighbour'})
    assert 'w' not in letters('ivey', both)
    assert {'w', 'm', 'h'} <= letters(RESIDENT, both)


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_two_copies_and_one_flower(city: ContentTree, size: tuple[int, int]) -> None:
    reader = Reader(city, STREET, (102, 10), size=size, residents=True)
    reader.display.paint.pictures.sources = city.pictures
    pid = reader.session.player_id
    owner = reader.game.core.contracts
    owner.state.engine.completed.setdefault(pid, set()).update((
        'vesper-first-thing', 'vesper-night-envelope', 'vesper-night-ledger', LAST))
    owner.game.touch(pid)
    original = list(reader.player.inventory)

    def settle(press: str = '') -> None:
        if press:
            reader.go(press)
        for _ in range(10):
            reader.advance()

    def failed_exchange() -> None:
        for frame in reader.display.key('w', reader.now()):
            reader.client.send(frame)
        reader.game.step()
        reader.game.commit_commerce(error=True)
        reader.pump()
        settle()
        assert 'keepsake' not in reader.display.body
        assert any(a['key'] == 'w' for a in reader.display.body['actions'])

    settle()
    assert 'Get it in writing' in reader.screen()
    settle('e')
    settle('c')
    assert 'Paid to the day' in reader.screen() and not reader.player.progress.get('told')
    failed_exchange()
    assert not reader.player.progress.get('told')
    settle('w')
    assert reader.display.body['keepsake']['picture'] == 'scene-zero'
    assert 'Nothing owing' in reader.screen() and 'MRS. ODUYA' in reader.screen()
    assert reader.player.progress['told'] == {'ivey': ['copy']}
    assert reader.player.progress['print_order'] == ['print:ivey:copy']
    settle('escape')
    place(reader.game, reader.client, STREET, (71, 25))
    settle()
    assert reader.display.body['focus']['id'] == 'stairwell-c-loan'
    settle('left')
    assert 'copy from the office' in reader.screen()
    settle('e')
    failed_exchange()
    assert RESIDENT not in reader.player.progress['told']
    assert reader.player.progress['print_order'] == ['print:ivey:copy']
    settle('w')
    # The answer now sits under the print. It wraps after "flower" on the big screen.
    words = ' '.join(reader.screen().replace('║', ' ').split())
    assert "Hold the corners. I'll do the paste. Oh, look at that. I could put a flower in that zero." in words
    assert 'In the zero' in words and 'Q then J' in words
    settle('escape')
    assert reader.display.body['street']['scene'] == 'scene-pinned'
    assert 'R. IVEY' in reader.screen()
    settle('e')
    # Give her last thought a row without reducing the pictured face.
    screen = reader.screen()
    assert 'I used to do whole gardens.' in screen
    assert not any(a['key'] == 'w' for a in reader.display.body['actions'])
    settle('escape')
    settle('q')
    settle('j')
    assert 'two petals' in reader.screen()
    settle('up')
    assert 'Nothing owing' in reader.screen()
    assert 'n last print' in reader.screen()
    settle('n')
    assert all(word in reader.screen() for word in ('In the zero', 'R. IVEY', 'two petals'))
    assert reader.player.progress['print_order'] == ['print:ivey:copy', 'print:stairwell-c-oduya:paid-up']
    assert reader.player.progress['told'] == {'ivey': ['copy'], RESIDENT: ['paid-up']}
    assert list(reader.player.inventory) == original
    assert LAST in owner.state.engine.completed[pid]
