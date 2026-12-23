"""UI §11. Read the actual statement, including on an old signed slip."""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.schema import StageTarget
from karst41.content.validate import validate
from karst41.server.contracts.panels import Panel
from tests.presentation.test_plaza import press
from tests.world.test_on_foot import Reader


@pytest.fixture(scope='module')
def city() -> ContentTree:
    return load_content(Path(__file__).parents[2]/'src/karst41/content')


def issue(r: Reader, city: ContentTree) -> None:
    owner = r.game.core.contracts
    for key, source in (
            ('stairwell-c-latch-record', StageTarget('zone_object', zone='terraces-blocks',
                                                     object='stairwell-c-parcel-hatch')),
            ('halo-tally', StageTarget('core_data', core='lat-civic-ledger', room='r-records'))):
        assert owner.state.acquire(r.session.player_id, city.evidence[key], source, owner.now())


@pytest.mark.parametrize('size', [(80, 24), (94, 29), (100, 30), (120, 36), (132, 50)])
def test_thumb_index_and_each_side_of_a_sheet(city: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(city, size=size)
    r.player.progress.update(opening={'done': True, 'hints': []}, told={'photographer': ['water']})
    issue(r, city)
    press(r, 'q')
    entry = press(r, 'j')
    assert all(t in entry for t in ('Two bowls, one chit', 'PARCEL FEED', 'Observed:', 'Source says:',
                                    'Open question:', 'Next action:', 'Stay still for 5 s.',
                                    'Publication:', 'Where: Stairwell C parcel hatch', 'p source text',
                                    '↑↓ pages', 'j jobs', 'Esc/B back')), entry
    assert ('At the water' in entry) == (size[0] >= 100)
    other = press(r, 'p')
    assert 'NO FAULT FOUND. NOBODY HOME.' in other and 'p entry' in other
    assert 'Observed:' in press(r, 'escape')
    press(r, 'p')
    second = press(r, 'down')
    assert 'Observed:' in second and 'THUMB' in second and 'p source text' in second
    assert '00416' not in second
    original = press(r, 'p')
    assert '14.06        00416     1 BOWL' in original and '14.07        00416     1 BOWL' in original
    assert 'Open question:' not in original and 'Civic Hall Annex' in original
    assert 'Open question:' in press(r, 'p')
    print_ = press(r, 'down')
    assert 'MERIDIAN 01' in print_ and r.player.name in print_ and '3 of 3' in print_
    assert 'p source text' not in print_
    press(r, 'j')
    assert r.display.kind == 'menu' and 'JOURNAL' not in r.display.body['title']


def test_the_print_on_the_back_stays_there_across_a_sorted_save(city: ContentTree) -> None:
    import json
    r = Reader(city)
    owner = r.game.core.contracts
    pid = r.session.player_id
    issue(r, city)
    records = owner.state.journal[pid]
    records['halo-tally']['observed_at'] += 42
    r.player.progress.update(opening={'done': True, 'hints': []}, told={
        'ration-clerk': ['dinner'], 'ivey': ['copy'], 'dolf': ['delivery']})
    order = ['print:ration-clerk:dinner', 'print:ivey:copy', 'print:dolf:delivery']
    r.player.progress['print_order'] = [*order, order[0], 'print:photographer:water']

    def titles() -> list[str]:
        return [row['cells'][1] for row in owner.panels.papers(pid)]

    before = titles()
    assert before[-3:] == ['The split shift', 'Nothing owing', 'In good order']
    assert len(before) == 5

    def saved(data: dict) -> dict:
        return json.loads(json.dumps(data, sort_keys=True))

    r.player.progress = saved(r.player.progress)
    owner.state.journal[pid] = saved(records)
    assert titles() == before
    press(r, 'q')
    assert 'n last print' in press(r, 'j')
    assert '14.07        00416     1 BOWL' in press(r, 'p')  # Latest evidence, even in a sorted save.
    assert 'PARCEL FEED' in press(r, 'up')
    assert 'NO FAULT FOUND' in press(r, 'p')
    last = press(r, 'n')
    assert 'In good order' in last and 'RECEIVED BY' in last and '5 of 5' in last
    assert 'Nothing owing' in press(r, 'up')
    assert 'The split shift' in press(r, 'up')
    assert 'Observed:' in press(r, 'up')
    del r.player.progress['print_order']
    assert list(owner.panels.keepsakes(pid)) == sorted(order)


@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_a_new_record_waits_while_the_book_is_open(city: ContentTree, size: tuple[int, int]) -> None:
    from karst41.server.combat.reprint import receipt
    r = Reader(city, size=size)
    owner = r.game.core.contracts
    pid = r.session.player_id
    key = 'print:ration-clerk:dinner'
    r.player.progress.update(opening={'done': True, 'hints': []}, told={'ration-clerk': ['dinner']},
                             journal_latest={'id': key, 'at': owner.now()})
    press(r, 'q')
    assert 'The split shift' in press(r, 'j')
    panel = owner.panels.menus[r.session.id]
    issue(r, city)
    records = owner.state.journal[pid]
    records['stairwell-c-latch-record']['observed_at'] -= 1
    # Neither a pushed view nor a fast arrow before it changes the book's order.
    current = owner.panels.body(r.session, panel)
    assert current['rows'][current['cursor']]['id'] == key
    assert 'THUMB' in press(r, 'up')
    press(r, 'j')
    press(r, 'j')
    assert '14.06        00416     1 BOWL' in press(r, 'p')
    assert 'The split shift' in press(r, 'n')
    press(r, 'escape')
    # A missing receipt is not a licence to read that page.
    r.player.progress['journal_latest'] = {'id': 'copy:lat-wake-hall:decant-record', 'at': owner.now()}
    direct = Panel(0)
    owner.panels.open_journal(pid, direct)
    assert direct.reading == 'halo-tally'
    assert all(row['id'] != r.player.progress['journal_latest']['id'] for row in owner.panels.papers(pid))
    r.player.progress['last_decant'] = receipt(r.player, owner.now(), 100, 0, 100, 0, 0)
    owner.panels.open_journal(pid, direct)
    assert direct.reading == 'receipt:decant'


def test_cover_reuses_neither_a_siblings_receipt_nor_a_reassigned_asset(city: ContentTree) -> None:
    r = Reader(city)
    owner = r.game.core.contracts
    pages = owner.panels
    pid = r.session.player_id
    claim = 'id:lat-wake-hall:decant-record:identity:' + r.player.bbs_user_id
    r.player.progress.update(lattice_records={'lattice-training-record': 'this'},
                             lattice_receipts={claim: 'other'})
    assert not pages.papers(pid)
    r.player.progress['lattice_receipts'][claim] = 'this'
    assert [row['cover'] for row in pages.papers(pid)] == ['scene-grip']
    press(r, 'q')
    first = press(r, 'j')
    assert all(t in first for t in ('SABLIER', r.player.name, "Right hand grips examiner's finger.",
                                    'WOULD NOT LET GO.', 'You keep the copy.')), first
    issue(r, city)
    saved = owner.state.journal[pid]['halo-tally']
    assert {'heading', 'cover'}.isdisjoint(saved)
    saved.update(asset='another-source', observation='This is the original entry.')
    page = pages.body(r.session, Panel(0, tab='journal', cursor=1))
    assert page['rows'][1]['cover'] == ''
    assert 'This is the original entry.' in page['detail'] and 'Two bowls, one chit' not in str(page)


def test_partial_paper_never_includes_the_rest_and_a_plate_cannot_show_live_data(city: ContentTree) -> None:
    r = Reader(city)
    issue(r, city)
    owner = r.game.core.contracts
    old = owner.state.journal[r.session.player_id]['stairwell-c-latch-record']
    old.update(next_action='Follow the thread. ' * 60 + 'The far end.')
    first = owner.panels.body(r.session, Panel(0, tab='journal'))
    assert first['pages'] > 1 and 'journal' not in first and 'The far end.' not in str(first)
    assert {']', '['} <= {a['key'] for a in first['actions']}
    tree = replace(city, evidence={**city.evidence, 'halo-tally': replace(
        city.evidence['halo-tally'], heading='?', cover='scene-dispatch')})
    assert 'a journal cover needs a heading and a static scene' in str(validate(tree))


@pytest.mark.parametrize("size", [(80, 24), (94, 29), (100, 30), (120, 36), (132, 50)])
def test_5_4_bring_the_bill_back_to_the_vat_scan(city: ContentTree, size: tuple[int, int]) -> None:
    from karst41.server.combat.reprint import receipt
    from karst41.server.protocol import Frame
    from karst41.server.sessions import choice_state

    r = Reader(city, 'terraces-blocks', (76, 27), size)
    owner = r.game.core.contracts
    data = receipt(r.player, owner.now(), 64, 64, 0, 3, 7)
    data['recovered'] = 3
    r.player.progress.update(opening={'done': True, 'hints': []}, told={'ration-clerk': ['dinner']},
                             last_decant=data)
    press(r, 'q')
    entry = press(r, 'j')
    assert all(t in entry for t in ('Last decant', r.player.name, '2 of 2', 'Clone charge 64', 'Debt owed 0',
                                    '3 XP', 'Block Street', 'Picked up   3 of 7 stacks.', '■■■····',
                                    'M, W / Where you fell', 'at most. Look for *.', '↑↓ pages',
                                    'n last print', 'j jobs', 'Esc/B back')), entry
    assert r.display.body['journal']['bill']['scan'] == 'record-' + r.player.archetype
    if size[0] == 132:
        assert 'The split shift' in entry

    def shown() -> Frame:
        paper = owner.panels.menus[r.session.id]
        return Frame('view', {'kind': 'menu', 'body': owner.panels.body(r.session, paper)})

    held = shown()
    for _ in range(12):
        r.advance()
    after = shown()
    assert held != after and choice_state(held) == choice_state(after)
    data['recovered'] = 7
    assert choice_state(shown()) != choice_state(after)
    assert 'The split shift' in press(r, 'up')
    done = press(r, 'down')
    assert 'You got every last thing back.' in done and '■■■■■■■' in done
    assert 'Where you fell' not in done and 'Expiry' not in done
    del data['recovered']
    press(r, 'up')
    past = press(r, 'down')
    assert 'Picked up' not in past and '····' not in past and 'M, W / Where you fell' in past
