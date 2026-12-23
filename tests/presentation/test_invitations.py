"""The back of the last slip. Only a paid caller can make this trip."""

from dataclasses import replace
from typing import Any

import pytest

from karst41.content.loader import ContentTree
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from karst41.server.world.city import Bookmark
from tests.presentation.test_city_diagram import BLOCK, CITY, CLINIC, HALO, PLAZA, ROW, WAKE
from tests.presentation.test_crew_paper import JOBS, Table
from tests.server.test_316_g1_night_jobs import take
from tests.world.test_on_foot import Reader


def paid(tree: ContentTree) -> Table:
    t = Table(tree, 3)
    iid = t.start()
    t.complete(iid, t.pa, t.pb)
    t.key(t.one, 't', 'y')
    assert t.game.commit_commerce()
    t.key(t.one, 'p')
    t.key(t.two, 'p')
    return t


def test_a_mark_needs_a_saved_line_a_known_route_and_the_right_row() -> None:
    t = paid(CITY)
    sim = t.owner.sim
    av = sim.avatars[t.one.user_id]
    assert not sim.bookmarks
    t.key(t.one, 'enter', 'g')
    assert t.game.commit_commerce(error=True)
    t.key(t.one, 'g', 'enter')
    assert t.game.commit_commerce()
    av.seen_zones.add(BLOCK)
    t.key(t.one, 'g')
    assert not sim.bookmarks  # No connecting streets.
    av.seen_zones.update((ROW, PLAZA))
    assert 'mark route' in t.picture(t.one) and 'mark route' not in t.picture(t.two)
    saved = t.board(t.one)['rows'][0]['id']
    for row, rev in [('ink:elsewhere', t.one.view_revision), (saved, -31)]:
        frame = Frame('intent', {'name': 'menu_select', 'expected_revision': rev, 'request_id': 'visit',
                                 'args': {'key': 'g', 'row': row}})
        assert t.panels.input(t.one, frame, 2)
    assert not sim.bookmarks
    move = Frame('intent', {'name': 'menu_cursor', 'args': {'delta': 1}})
    assert t.panels.input(t.one, move, 3)
    t.key(t.one, 'g')
    assert not sim.bookmarks
    t.key(t.one, 'enter')
    assert t.game.commit_commerce()
    av.seen_zones.update((CLINIC, WAKE))
    assert 'mark route' not in t.picture(t.one)
    av.perception.remembered.setdefault(WAKE, {})[(35, 18)] = 'floor'
    assert 'mark route' in t.picture(t.one)
    t.key(t.one, 'g')
    assert sim.bookmarks == {t.one.id: Bookmark(WAKE, 'Nurse Okafor', 'okafor', 'ask-copy')}
    assert not av.walking and t.one.id not in t.panels.menus
    assert t.two.id in t.panels.menus and 'mark route' not in t.picture(t.two)


def test_another_signature_can_cancel_the_trip_only_after_commit() -> None:
    t = paid(CITY)
    sim = t.owner.sim
    av = sim.avatars[t.one.user_id]
    av.seen_zones.update((ROW, PLAZA, BLOCK))
    t.key(t.one, 'enter')
    assert t.game.commit_commerce()
    trip = sim.bookmarks[t.one.id] = Bookmark(BLOCK, 'Stairwell C', 'stairwell-c-oduya', 'ask-copy')
    assert t.panels.input(t.one, Frame('intent', {'name': 'menu_cursor', 'args': {'delta': 2}}), 2)
    for failed in (True, False):
        t.key(t.one, 'enter')
        assert sim.bookmarks == {t.one.id: trip}
        assert t.game.commit_commerce(error=failed)
        assert sim.bookmarks == ({t.one.id: trip} if failed else {})
    t.owner.game.players[t.pa].progress.setdefault('told', {})['dolf'] = ['ask-copy']
    assert 'mark route' not in t.picture(t.one)
    t.key(t.one, 'g')
    assert not sim.bookmarks


def test_only_public_faces_in_both_lists_can_come_first() -> None:
    t = Table(CITY)
    visitor = {'id': 'listener', 'name': 'Dolf'}
    for visible, nearby in [(False, False), (False, True), (True, False), (True, True)]:
        street: dict[str, Any] = {'people': {'listener': {}} if visible else {}}
        body = {'street': street, 'nearby': [visitor] if nearby else [], 'lesson': {}}
        t.owner.sim.visit(body, "Dolf's bar", 'dolf')
        assert street.get('recognise') == ('listener' if visible and nearby else None)


def test_a_page_cannot_supply_a_tile_or_an_unlisted_sign() -> None:
    job = CITY.contracts[JOBS[-1]]
    bad = replace(job.inscriptions[0], address=(BLOCK, 'private shelf'))
    updated = replace(job, inscriptions=(bad, *job.inscriptions[1:]))
    invalid = replace(CITY, contracts={**CITY.contracts, job.id: updated})
    assert any('existing street sign' in str(p) for p in validate(invalid))


@pytest.mark.parametrize('index,size', [(0, (80, 24)), (1, (132, 50)), (2, (80, 24))])
def test_read_write_walk_and_hand_it_over(index: int, size: tuple[int, int]) -> None:
    r = Reader(CITY, HALO, (34, 11), size, residents=True)
    r.avatar.seen_zones.update((ROW, HALO, PLAZA, CLINIC, WAKE, BLOCK))
    r.avatar.perception.remembered.setdefault(WAKE, {})[(35, 18)] = 'floor'
    pid, owner = r.session.player_id, r.game.core.contracts
    owner.state.engine.completed.setdefault(pid, set()).update(JOBS[:-1])
    r.player.progress['wake_combat'] = 'skipped'
    iid = take(r.game, r.client, owner, pid, JOBS[-1])
    job = owner.state.engine.instances[iid]
    job.state, job.index = 'complete', len(job.stages)
    job.contributions.add(pid)
    note = CITY.contracts[JOBS[-1]].inscriptions[index]
    name = CITY.dialogue[note.reader].name
    r.advance()
    for key in ('e', 'c', 't', 'y'):
        r.go(key)
    r.advance()
    for key in ('p', *(['down'] * index), 'enter'):
        r.go(key)
    r.advance()
    assert 'mark route' in r.screen()
    r.go('g')
    r.advance()
    assert r.display.kind == 'zone' and not r.avatar.walking
    assert '[.] walk' in r.screen().splitlines()[-2]
    assert note.address
    for _ in range(5):
        assert r.display.body['lesson']['trip']
        r.go('.')
        if r.avatar.walking:
            r.go('>')
        for _ in range(430):
            if not r.avatar.walking:
                break
            r.advance()
        assert not r.avatar.walking and not r.avatar.travel
        if r.actor.zone == note.address[0]:
            break
        r.go('e')
    assert r.display.body['lesson']['visit']
    assert r.display.body['lesson']['route'] == note.address[1]
    if index == 0:
        assert '[,] Mrs. Oduya' in r.screen().splitlines()[-2]
    r.go(',')
    chosen = r.display.observing
    assert any(p['id'] == chosen and p['name'] == name for p in r.display.body['nearby'])
    if not r.display.body['street']['people'][chosen]['beside']:
        r.go('.')
        for _ in range(30):
            if not r.avatar.walking:
                break
            r.advance()
    r.go('e')
    r.advance()
    assert name in r.display.body['title']
    assert r.session.id in owner.sim.bookmarks
    r.go('m')
    r.advance()
    assert note.exchange in owner.game.players[pid].progress['told'][note.reader]
    r.go('escape')
    r.advance()
    assert r.session.id not in owner.sim.bookmarks
    assert not (r.display.body.get('lesson') or {}).get('trip')
