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


def test_the_route_on_the_same_offer_uses_each_readers_keys(tree: ContentTree) -> None:
    t = Table(tree)
    t.one.keymap_id = 'vi'

    def read_route(session: Session, jack: str, other: str) -> None:
        text = t.picture(session, 132, 50)
        assert 'E manual latch 5s. '+jack+' loan terminal 3s.' in text
        assert other+' loan terminal' not in text and '{jack}' not in text

    read_route(t.one, 'Ctrl-O', 'J')
    read_route(t.two, 'J', 'Ctrl-O')
    t.key(t.one, 'c')
    read_route(t.two, 'J', 'Ctrl-O')
    read_route(t.one, 'Ctrl-O', 'J')
    t.key(t.two, 'a')
    t.key(t.one, 's')
    read_route(t.one, 'Ctrl-O', 'J')
    assert not t.owner.state.engine.instances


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


@pytest.mark.parametrize("n,answers,word", [
    (0, {"stairwell-c-oduya": ["loop"]}, "loose loop"),
    (1, {"complaints": ["corner"]}, "the fold"),
    (1, {"complaints": ["corner"], "okafor": ["leave-light"]}, "my half"),
    (2, {"ration-clerk": ["nick"]}, "bill him"),
    (2, {"ration-clerk": ["nick"], "vesper": ["ate"]}, "what I cost"),
    (2, {"ration-clerk": ["nick", "dinner"], "vesper": ["ate"]}, "Just the once"),
    (3, {"ivey": ["copy"]}, "the top sheet"),
    (3, {"ivey": ["copy"], "stairwell-c-oduya": ["paid-up"]}, "landing to look"),
])
def test_9_4_one_workers_words_do_not_go_on_a_crewmates_copy(
        tree: ContentTree, n: int, answers: dict[str, list[str]], word: str) -> None:
    from karst41.server.players import Player

    t = Table(tree, n)
    iid = t.start()
    t.complete(iid, t.pa, t.pb)
    reader, other = (t.owner.game.players[pid] for pid in (t.pa, t.pb))
    reader.progress['told'] = answers
    for fail in (True, False):
        assert word not in t.words(t.one)
        t.words(t.two)  # Both are reading that sheet at the bar.
        t.key(t.two, 't', 'y')
        assert word not in t.words(t.one)
        assert t.game.commit_commerce(error=fail)
        assert (word in t.words(t.one)) == (not fail)
        assert word not in t.words(t.two)
        assert ('pay_lines' in reader.progress) == (not fail)
    paid = t.board(t.one)['receipt']['paragraphs'][:-1]
    normal = t.board(t.two)['receipt']['paragraphs'][:-1]
    assert tuple(normal) == tree.contracts[JOBS[n]].afterword
    assert sum(x != y for x, y in zip(paid, normal, strict=True)) == 1
    assert 'pay_lines' not in other.progress
    assert JOBS[n] in Player.from_record(reader.record()).progress['pay_lines']
    for w, h in ((80, 24), (94, 29), (100, 24), (100, 30), (120, 36), (132, 50)):
        # Follow the text column across wraps. The illustration has its own words.
        rows = t.picture(t.one, w, h).splitlines()
        start, x = next((i, row.index('PAID')) for i, row in enumerate(rows) if 'PAID' in row)
        page = ' '.join(' '.join(row[x:-1].strip() for row in rows[start:]).split())
        assert 'PAID / Lune界' in page and word in page and 'chits' in page
        assert ' '.join(t.board(t.one)['receipt']['paragraphs']).replace('\xa0', ' ') in page
    # The crewmate has that conversation later. Neither slip changes.
    other.progress['told'] = answers
    for session, original in ((t.one, paid), (t.two, normal)):
        t.key(session, 'b', 'q', 'd')
        t.picture(session, 132, 50)
        assert ' '.join(original) in t.words(session)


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
    t.key(t.two, 'b', 'q')
    assert 'No current jobs' in t.picture(t.two)
    assert 'D opens your last paid story' in t.words(t.two)
    t.key(t.two, 'd')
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
    from karst41.layout import paper_lines

    names = [glyph * 7 for glyph in '星花月夜雨']
    for prefix in ('Waiting for ', 'Crew: ', 'Roster: '):
        text = prefix + ', '.join(names)
        lines = paper_lines(text, width)
        assert all(display_width(s) <= width for s in lines)
        assert ' '.join(lines) == text


def test_two_hands_at_the_hatch_and_an_empty_hand_at_the_bar(tree: ContentTree) -> None:
    from tests.contracts.test_hatch import press

    t = Table(tree)
    iid = t.start()
    t.key(t.one, 'b')
    t.key(t.two, 'b')
    g, owner = t.game, t.owner
    a = owner.actions
    first = owner.state.engine.instances[iid]
    latch, tray = first.stages[1].stage.target, first.stages[2].stage.target
    door = owner.world.zones[latch.zone].objects[latch.object]
    place(g, t.a, latch.zone, (71, 25))
    for step in (0, 1, 2):
        a.perform(t.one, iid, first.stages[step].targets[0])
        if step == 1:
            g.step(50)
        assert g.commit_commerce()
    assert door.open
    assert a.carried(owner.game.players[t.pa], iid, tray.item)
    coords = g.core.interaction_views(t.two)[0]
    assert not coords or coords['verb'] != 'hand over'
    g.step(2)
    body = g.core.characters.sim.views[t.two.id].previous['body']
    assert body['objective']['next_action'] == 'Meet at The Tin Halo / Q shows pickup'
    t.key(t.one, 'q')
    t.key(t.two, 'q')
    assert "In hand: Vesper's parcel." in t.words(t.one)
    assert 'Empty-handed' in t.words(t.two) and 'Parcel shelf, Block Street' in t.words(t.two)
    assert t.board(t.one)['study']['reader'] == 'Lune界'
    assert 'study' not in t.board(t.two)
    assert 'inspect' not in body['objective']
    assert 'Escort' in t.picture(t.two)
    t.key(t.one, 'b')
    t.key(t.two, 'b')
    # A clock reset must not give out a copy through a closed hatch.
    place(g, t.b, latch.zone, (73, 25))
    g.clock.advance(1200)
    g.step(5)
    g.commit_commerce()
    g.step(3)
    assert not door.open
    assert g.core.interaction_views(t.two)[0]['verb'] == 'reopen'
    assert (g.core.interaction_views(t.one)[0] or {}).get('verb') != 'reopen'
    with pytest.raises(ValueError, match='labelled supply point'):
        a.reissue(t.two, iid, tray)
    press(g, t.b)
    g.step(50)
    assert g.commit_commerce()
    assert door.open
    assert owner.state.engine.instances[iid].index == 3
    assert not a.carried(owner.game.players[t.pb], iid, tray.item)
    focus, _ = g.core.interaction_views(t.two)
    assert (focus['verb'], focus['label']) == ('take copy of', "Vesper's parcel")
    press(g, t.b)
    assert g.commit_commerce()
    assert a.carried(owner.game.players[t.pb], iid, tray.item)
    assert t.pb not in owner.state.engine.instances[iid].contributions
    with pytest.raises(ValueError, match='already carry'):
        a.reissue(t.two, iid, tray)
    # The spare is good for delivery. It is still only one job.
    place(g, t.b, 'sodium-tin-halo', (34, 11))
    assert g.core.interaction_views(t.two)[0]['verb'] == 'hand over'
    press(g, t.b)
    assert g.commit_commerce()
    job = owner.state.engine.instances[iid]
    assert job.state == 'complete' and job.contributions == {t.pa, t.pb}
    owner.claim(iid, t.pb)
    assert g.commit_commerce()
    assert len(owner.state.engine.claims) == 2
    assert not a.carried(owner.game.players[t.pa], iid, tray.item)


def test_the_bar_names_the_copy_and_the_counter_is_for_the_carrier(tree: ContentTree) -> None:
    from tests.contracts.test_hatch import press

    t = Table(tree, 1)
    iid = t.start()
    t.key(t.one, 'b')
    t.key(t.two, 'b')
    press(t.game, t.a)
    assert t.game.commit_commerce()
    focus, _ = t.game.core.interaction_views(t.two)
    assert (focus['verb'], focus['label']) == ('take copy of', "Vesper's envelope")
    t.key(t.two, 'q')
    assert 'Vesper at the Tin Halo' in t.words(t.two)
    t.key(t.two, 'b')
    place(t.game, t.b, 'vatside-wake-hall', (36, 18))
    focus, _ = t.game.core.interaction_views(t.two)
    assert focus and focus['verb'] == 'talk to' and 'Okafor' in focus['label']
    assert t.owner.state.engine.instances[iid].state == 'active'


def test_the_pen_moves_without_taking_the_signature_along(tree: ContentTree) -> None:
    t = Table(tree, 3)
    iid = t.start()
    t.complete(iid, t.pa, t.pb)
    assert 'Your work is in the book.' in t.words(t.two)
    t.key(t.one, 't', 'y')
    assert t.game.commit_commerce()
    t.key(t.one, 'p')
    t.key(t.two, 'p')
    lines = tree.contracts[JOBS[3]].inscriptions

    def inspect(cursor: int, saved: int | None) -> None:
        body = t.board(t.one)
        assert body['cursor'] == cursor and body['ink']['saved'] == saved
        face = 'face-' + lines[cursor].reader if cursor == saved else ''
        assert body['ink']['portrait'] == face
        assert t.board(t.two)['ink']['saved'] is None
        assert t.board(t.two)['ink']['portrait'] == ''
        for w, h in ((80, 24), (99, 24), (100, 24), (120, 36), (132, 50)):
            screen = t.picture(t.one, w, h)
            assert all(i.line in screen for i in lines) and 'Lune界' in screen
            assert 'Corin' not in screen and 'Esc/B back' in screen
            for index, choice in enumerate(lines):
                row = next(r for r in screen.splitlines() if choice.line in r)
                assert ('►' in row) == (index == cursor)
                assert ('√' in row) == (index == saved)
            prose = ' '.join(screen.split())
            for note in body['ink']['notes']:
                assert all(word in prose for word in note.split())

    inspect(0, None)
    for index in range(3):
        if index:
            move = Frame('intent', {'name': 'menu_cursor', 'args': {'delta': 1}})
            assert t.panels.input(t.one, move, 2)
        old = index - 1 if index else None
        inspect(index, old)
        for fail in (True, False):
            t.key(t.one, 'enter')
            assert t.board(t.one)['ink']['saved'] == old
            assert t.game.commit_commerce(error=fail)
            inspect(index, old if fail else index)
    t.key(t.one, 'escape', 'p')
    inspect(2, 2)
    assert not t.game.commit_commerce()
