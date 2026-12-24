"""Game §§9 and 10. A runner, a paid guard, and a missed wage."""

import pytest

from karst41.content.loader import ContentTree
from karst41.server.clock import TICK_HZ
from karst41.server.contract_engine import COMPLETED
from karst41.server.crews import GUARD_SECONDS
from karst41.server.dialogue import page_line
from tests.character_helpers import place
from tests.lattice.test_encounters import room
from tests.lattice.test_engine import intent, jack
from tests.presentation.test_crew_paper import JOBS, Table, tree


def test_the_price_of_staying_by_the_chair_is_on_both_copies(tree: ContentTree) -> None:
    t = Table(tree, 2)
    t.key(t.one, 'c')
    for w, h in ((80, 24), (100, 24), (132, 50)):
        front = ' '.join(t.picture(t.two, w, h).split())
        detail = t.words(t.two)
        assert '100 chits' in front and 'Lune界 starts the job' in detail
        assert 'First into the room earns' in detail and '6 tiles for 10 s' in detail
        assert 'Wardens to the chair' in detail and 'a sign' in front
    t.key(t.two, 'a')
    t.key(t.one, 's')
    assert 'guard their chair' in t.words(t.one)
    assert '110 chits' in t.picture(t.one)
    t.key(t.one, 'y')
    assert t.game.commit_commerce()
    assert 'guard their chair' in t.words(t.two)


def greeting(t: Table) -> str:
    talker = t.owner.content.dialogue['vesper']
    facts = t.game.core.dialogue.facts(t.two, talker)
    line = page_line(talker, facts)
    assert line
    return line.id


def notices(t: Table) -> list[str]:
    return [line['text'] for line in t.two.log_ring]


@pytest.mark.parametrize('guard', [False, True])
def test_one_room_two_workers_and_a_failed_settlement(tree: ContentTree, guard: bool) -> None:
    t = Table(tree, 2)
    t.owner.game.players[t.pb].progress['met_talkers'] = ['vesper']
    iid = t.start()
    t.key(t.one, 'b')
    t.key(t.two, 'b')
    place(t.game, t.a, 'core-plaza', (30, 5))
    place(t.game, t.b, 'core-plaza', (30 if guard else 56, 6))
    p = jack(t.game, t.a)
    p.cell = 'lat-core-c14'
    t.game.step(GUARD_SECONDS*TICK_HZ+1)
    intent(t.game, t.a, 'lat.enter', core='lat-civic-ledger')
    room(t.game, t.a, 'r-foyer')
    room(t.game, t.a, 'r-records')
    assert t.game.commit_commerce()
    job = t.owner.state.engine.instances[iid]
    due = {t.pa, t.pb} if guard else {t.pa}
    assert job.state == 'complete' and job.contributions == due
    assert ('halo-tally' in t.owner.state.journal.get(t.pb, {})) == guard
    assert (COMPLETED in notices(t)) == guard
    assert sum('No step credited' in s for s in notices(t)) == int(not guard)
    assert 'No step credited' not in str(list(t.one.log_ring))
    assert greeting(t) == ('ration-due' if guard else 'ration-blank')
    for fails in (True, False):
        t.owner.claim(iid, t.pa)
        assert greeting(t) == ('ration-due' if guard else 'ration-blank')
        assert not any('take the job again' in s for s in notices(t))
        assert t.game.commit_commerce(error=fails)
        assert t.owner.state.engine.instances[iid].paid == (set() if fails else due)
    assert sum('take the job again' in s for s in notices(t)) == int(not guard)
    assert (JOBS[2] in t.owner.state.engine.completed[t.pb]) == guard
    assert not t.game.core.dialogue.facts(t.two, None).no_share
    assert not t.owner.requirements(t.pb, tree.contracts[JOBS[3] if guard else JOBS[2]], broker=True)


@pytest.mark.parametrize('job,blank', list(enumerate(
    ['paper-blank', 'letter-blank', 'ration-blank', 'drones-blank'])))
def test_the_fixer_does_not_promise_someone_elses_pay(tree: ContentTree, job: int, blank: str) -> None:
    t = Table(tree, job)
    iid = t.start()
    t.complete(iid, t.pa)
    assert greeting(t) == blank
    t.owner.state.engine.instances[iid].withdrawn.add(t.pb)
    assert greeting(t) != blank
