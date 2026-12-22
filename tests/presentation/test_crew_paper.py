"""Game 9.1/9.4 and UI 11. Two workers, one job, distinct claims and memories."""

from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.present.screen import render
from karst41.layout import compute
from karst41.server.contracts.panels import Panel
from karst41.server.protocol import Frame, encode
from karst41.server.sessions import Session
from tests.character_helpers import create, place
from tests.harness import FakeClient, HeadlessServer
from tests.server.test_crews import invite


JOBS = ('vesper-first-thing', 'vesper-night-envelope', 'vesper-night-ledger', 'vesper-night-drones')


@pytest.fixture(scope='module')
def tree() -> ContentTree:
    return load_content(Path(__file__).parents[2] / 'src/karst41/content')


class Table:
    def __init__(self, tree: ContentTree, n: int = 0, crew: bool = True) -> None:
        self.game = game = HeadlessServer(tree, character_state={})
        self.owner = game.core.contracts
        self.panels = self.owner.panels
        self.a, self.b = self.worker(1, 'Lune界', n), self.worker(2, 'Corin', n)
        self.one, self.two = self.a.session, self.b.session
        self.pa, self.pb = self.one.player_id, self.two.player_id
        game.commit_characters()
        game.commit_commerce()
        if crew:
            invite(game, self.b, self.a)  # The proposer is not the crew leader.
        for session in (self.one, self.two):
            self.panels.menus[session.id] = Panel(1, 'vesper', 'vesper')
        self.palette = Palette(asdict(tree.palette), '16')
        self.paint = Paint(self.palette)
        self.paint.pictures.sources = tree.pictures

    def worker(self, uid: int, name: str, n: int) -> FakeClient:
        client = self.game.connect({'user_id': uid, 'handle': 'Band'+str(uid), 'node_name': name})
        create(self.game, client, archetype=3 if uid == 1 else 0, card='none', name=name)
        place(self.game, client, 'sodium-tin-halo', (33+uid, 11))
        pid = client.session.player_id
        self.owner.game.players[pid].progress['wake_combat'] = 'skipped'
        self.owner.state.engine.completed.setdefault(pid, set()).update(JOBS[:n])
        return client

    def key(self, session: Session, *keys: str) -> None:
        for key in keys:
            assert self.panels.input(session, Frame('key', {'k': key}), self.game.clock.now_tick()), key

    def board(self, session: Session) -> dict[str, Any]:
        return self.panels.body(session, self.panels.menus[session.id])

    def words(self, session: Session) -> str:
        return ' '.join(self.board(session)['detail'].split())

    def picture(self, session: Session, w: int = 80, h: int = 24) -> str:
        session.caps.update(width=w, height=h)
        body = self.board(session)
        encode(Frame('view', {'rev': 1, 'kind': 'menu', 'body': body}))
        buf = CellBuffer(w, h, self.palette.style())
        render(buf, compute(w, h), self.paint, 'menu', body, [], body['hint'], 0., handle='Band界')
        assert buf.cells[-1][-1].glyph == ' '
        return buf.screen_text()

    def start(self) -> str:
        self.key(self.one, 'c')
        self.key(self.two, 'a')
        self.key(self.one, 's', 'y')
        assert self.game.commit_commerce()
        return next(i for i, job in self.owner.state.engine.instances.items() if job.state == 'active')

    def complete(self, iid: str, *actors: str) -> None:
        # Settlement fixture. Actual guard accounting has a separate test.
        job = self.owner.state.engine.instances[iid]
        job.state, job.index = 'complete', len(job.stages)
        job.contributions.update(actors)


def test_crew_means_crew_and_nobody_signs_by_reaching_for_the_same_sheet(tree: ContentTree) -> None:
    t = Table(tree, crew=False)
    t.key(t.one, 'c', 'y')
    assert not t.owner.proposals and not t.owner.state.engine.instances
    assert not t.game.commit_commerce()
    invite(t.game, t.b, t.a)
    t.key(t.one, 'c')
    proposal, = t.owner.proposals.values()
    assert {row['id'] for row in t.board(t.two)['rows']}.isdisjoint({JOBS[0]})
    for w in (80, 100):
        t.picture(t.two, w, 24)
        assert '200 chits' in t.words(t.two) and 'stand guard' in t.words(t.two)
        front = t.words(t.two)
        t.key(t.two, ']')
        assert 'manual latch' in (front+t.words(t.two)) and 'sheltered' in t.words(t.two)
        t.key(t.two, '[')
    t.panels.act(t.two, t.panels.menus[t.two.id], 'c', JOBS[0])
    assert len(t.owner.proposals) == 1 and proposal.consent == {t.pa}
    assert 'Waiting for Corin.' in t.words(t.one)
    t.key(t.two, 'x')
    assert not t.owner.proposals
    t.key(t.one, 's', 'y')
    assert not t.game.commit_commerce()
    t.key(t.one, 'a')
    assert 'You work alone.' in t.words(t.one)
    t.key(t.one, 'escape')
    assert not t.owner.proposals


def test_the_crew_reads_the_warning_before_accepting_and_after_start(tree: ContentTree) -> None:
    t = Table(tree, 3)
    t.key(t.one, 'c')
    t.key(t.two, 'b', 'q')
    for w, h in ((80, 24), (100, 24), (120, 36), (132, 50)):
        shot = t.picture(t.two, w, h)
        detail = t.words(t.two)
        assert 'They hit back.' in detail and '150 chits' in detail and 'Lune界 starts the job.' in detail
        assert 'a sign' in shot and 'x decline' in shot and 'Listed route' not in shot
        assert 's start' not in t.picture(t.one, w, h)
    t.key(t.one, 's', 'y')
    assert not t.game.commit_commerce()
    t.key(t.two, 'a')
    assert 's start' in t.picture(t.one)
    assert 's start' not in t.picture(t.two)
    t.key(t.one, 's')
    assert 'Y starts' in t.words(t.one)
    assert 'Lune界, Corin' in t.words(t.one)
    t.key(t.one, 'y')
    assert t.game.commit_commerce()
    assert 'stand guard' in t.words(t.two)
    t.key(t.two, 'n')
    assert 'Mrs. Oduya' in t.words(t.two) and 'bleeding' in t.words(t.two)
    t.key(t.two, 'w', 'y', 'escape')
    assert 'Next:' in t.words(t.two) and not t.game.commit_commerce()


def test_shared_receipts_arrive_only_at_commit_and_at_the_right_table(tree: ContentTree) -> None:
    t = Table(tree)
    iid = t.start()
    t.complete(iid, t.pa, t.pb)
    for fail in (True, False):
        assert 'Your work is in the book.' in t.words(t.two)
        t.key(t.one, 't')
        assert '220 chits' in t.words(t.one) and 'everyone' in t.words(t.one)
        t.key(t.one, 'y')
        assert 'receipt' not in t.board(t.two)
        assert t.game.commit_commerce(error=fail)
        assert ('receipt' in t.board(t.two)) == (not fail)
    assert 'PAID   /   Corin' in t.picture(t.two) and '200 chits' in t.words(t.two)
    assert 'PAID   /   Lune界' in t.picture(t.one)
    t.key(t.one, 'enter')
    t.key(t.two, 'enter')
    assert 'receipt' not in t.board(t.two)

    # A worker reading something else sees a line without losing the page.
    iid = t.start()
    t.complete(iid, t.pa, t.pb)
    t.key(t.two, 'b', 'q', 'j')
    assert 'JOURNAL' in t.board(t.two)['title']
    t.key(t.one, 't', 'y')
    assert t.game.commit_commerce()
    assert 'JOURNAL' in t.board(t.two)['title']
    assert any('Q then D' in line['text'] for line in t.two.log_ring)
    t.key(t.two, 'b', 'q', 'd')
    assert 'Paid: 150 chits' in t.words(t.two)
    assert 'choose to come back' in t.words(t.two)


@pytest.mark.parametrize('helped', [False, True])
def test_an_unpaid_worker_can_submit_without_promising_a_personal_wage(
    tree: ContentTree, helped: bool,
) -> None:
    t = Table(tree)
    if helped:
        t.owner.state.engine.completed[t.pb].add(JOBS[0])
    iid = t.start()
    t.complete(iid, t.pa, *([t.pb] if helped else []))
    text = t.words(t.two)
    assert 'Your reward:' not in text and ('Helper.' if helped else 'No step') in text
    assert 'Next: Collect' not in text
    assert 'Your reward:' in t.words(t.one)
    t.key(t.two, 't')
    assert 'no pay' in t.words(t.two)
    t.key(t.two, 'y')
    assert t.game.commit_commerce()
    assert 'receipt' not in t.board(t.two)
    assert t.board(t.one)['receipt']['name'] == 'Lune界'
    assert t.owner.state.engine.instances[iid].paid == {t.pa}


@pytest.mark.parametrize('width', [50, 66])
def test_every_name_fits_when_the_whole_crew_uses_wide_characters(width: int) -> None:
    from karst41.door.cells import display_width
    from karst41.server.contracts.panels import paper_lines

    names = [glyph * 7 for glyph in '星花月夜雨']
    for prefix in ('Waiting for ', 'Crew: ', 'Roster: '):
        text = prefix + ', '.join(names)
        lines = paper_lines(text, width)
        assert all(display_width(s) <= width for s in lines)
        assert ' '.join(lines) == text
