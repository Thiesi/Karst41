"""Private work slips in the live menu. No local estimate of settlement."""

from dataclasses import asdict, replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.door.cells import CellBuffer
from karst41.door.palette import Palette
from karst41.door.present.paint import Paint
from karst41.door.present.screen import render
from karst41.layout import compute
from karst41.server.contracts.panels import Panel
from karst41.server.protocol import Frame
from tests.character_helpers import place
from tests.server.test_316_g1_night_jobs import caller_after_first_thing, take

JOBS = ('vesper-first-thing', 'vesper-night-envelope', 'vesper-night-ledger', 'vesper-night-drones')


@pytest.fixture(scope='module')
def tree() -> ContentTree:
    return load_content(Path(__file__).parents[2] / 'src/karst41/content')


def test_no_copy_until_a_successful_write_and_no_second_payment(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    place(game, client, 'sodium-tin-halo', (34, 11))
    session, panels = client.session, owner.panels
    panel = Panel(1, 'vesper', 'vesper')
    panels.menus[session.id] = panel
    iid = take(game, client, owner, pid, JOBS[1])
    job = owner.state.engine.instances[iid]
    job.state, job.index = 'complete', len(job.stages)
    job.contributions.add(pid)

    def key(name: str) -> None:
        assert panels.input(session, Frame('key', {'k': name}), 3)

    def shown() -> str:
        return ' '.join(panels.body(session, panel)['detail'].split())

    secret = 'I saw this one choose to come back.'
    for fail in (True, False):
        key('t')
        key('y')
        assert secret not in shown()
        assert 'receipt' not in panels.body(session, panel)
        assert game.commit_commerce(error=fail)
        assert (secret in shown()) == (not fail)
        assert ('receipt' in panels.body(session, panel)) == (not fail)
    paid = panels.body(session, panel)
    assert '150 chits' in shown() and '200 XP' in shown()
    assert paid['receipt']['name'] == owner.game.players[pid].name
    assert {a['key'] for a in paid['actions']} == {'enter'}
    key('t')
    key('y')
    assert panels.input(session, Frame('intent', {'name': 'menu_cursor', 'args': {'delta': 1}}), 4)
    assert panels.body(session, panel) == paid
    assert not game.commit_commerce()
    key('enter')
    assert panels.body(session, panel)['rows'][0]['id'] == JOBS[2]
    key('b')
    assert session.id not in panels.menus
    key('q')
    key('d')
    panel = panels.menus[session.id]
    assert secret in shown()  # Read it later, away from the board.
    assert 'receipt' not in panels.body(session, panel)


def test_returning_a_job_without_contributing_never_grants_a_copy(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    place(game, client, 'sodium-tin-halo', (34, 11))
    panel = Panel(1, 'vesper', 'vesper')
    iid = take(game, client, owner, pid, JOBS[1])
    job = owner.state.engine.instances[iid]
    job.state, job.index = 'complete', len(job.stages)
    for k in ('t', 'y'):
        owner.panels.act(client.session, panel, k, iid)
    game.commit_commerce()
    assert pid not in owner.state.engine.instances[iid].paid
    assert 'receipt' not in owner.panels.body(client.session, panel)
    panel.tab = 'done'
    assert 'choose to come back' not in owner.panels.body(client.session, panel)['detail']


def test_four_distinct_returns_and_small_board_controls(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    owner.state.engine.completed[pid].clear()
    place(game, client, 'sodium-tin-halo', (34, 11))
    panel = Panel(1, 'vesper', 'vesper')
    palette = Palette(asdict(tree.palette), '256')
    paint = Paint(palette)
    paint.pictures.sources = tree.pictures
    seen = set()

    def screen(w: int, h: int) -> str:
        client.session.caps.update(width=w, height=h)
        b = owner.panels.body(client.session, panel)
        buf = CellBuffer(w, h, palette.style())
        render(buf, compute(w, h), paint, 'menu', b, [], b['hint'], 0., handle='Via界')
        assert buf.cells[-1][-1].glyph == ' '
        return buf.screen_text()

    for slug in JOBS:
        offer = owner.panels.body(client.session, panel)
        assert offer['rows'][0]['id'] == slug
        at_minimum = screen(80, 24)
        assert 'a solo' in at_minimum and 'Esc/B back' in at_minimum
        if owner.panels.body(client.session, panel)['pages'] > 1:
            assert 'page 1/' in at_minimum and '] more' in at_minimum
        iid = take(game, client, owner, pid, slug)
        job = owner.state.engine.instances[iid]
        job.state, job.index = 'complete', len(job.stages)
        job.contributions.add(pid)
        for k in ('t', 'y'):
            owner.panels.act(client.session, panel, k, iid)
        game.commit_commerce()
        seen.add(owner.panels.body(client.session, panel)['illustration'])
        for w, h in ((80, 24), (100, 24), (120, 36), (132, 50)):
            page = ' '.join(screen(w, h).split())
            assert 'PAID / Noor' in page, (slug, w, h)
            assert 'work board' in page and 'Esc/B leave' in page
            assert 'Paid:' in page and 'chits' in page
            assert tree.contracts[slug].name in page
        owner.panels.act(client.session, panel, 'enter', iid)
    assert len(seen) == len(JOBS)


def test_slips_are_checked_by_the_installed_content_validator() -> None:
    broken = load_content(Path(__file__).parents[2] / 'src/karst41/content')
    slug = JOBS[2]
    broken.contracts[slug] = replace(broken.contracts[slug], illustration='missing-drawing',
                                     pitch=('bad\nline',), afterword=(' ',))
    errors = str(validate(broken))
    for label in ('missing-drawing', 'pitch', 'afterword'):
        assert label in errors


def test_handwriting_belongs_to_the_paid_reader_and_their_last_saved_line(tree: ContentTree) -> None:
    game, client, owner, pid = caller_after_first_thing(tree)
    owner.state.engine.completed[pid].update(JOBS[:-1])
    place(game, client, 'sodium-tin-halo', (34, 11))
    session, panels, slug = client.session, owner.panels, JOBS[-1]
    panel = Panel(1, 'vesper', 'vesper')
    panels.menus[session.id] = panel
    iid = take(game, client, owner, pid, slug)

    def send(frame: Frame) -> None:
        assert panels.input(session, frame, 2)

    def key(name: str) -> None:
        send(Frame('key', {'k': name}))

    def readers() -> set[str]:
        return {did for did in ('stairwell-c-oduya', 'dolf', 'okafor')
                for o in game.core.dialogue.offers(session, tree.dialogue[did]) if o.ref == 'ask-copy'}

    with pytest.raises(ValueError):
        panels.paper(pid, iid)
    job = owner.state.engine.instances[iid]
    job.state, job.index = 'complete', len(job.stages)
    job.contributions.add(pid)
    key('t')
    key('y')
    game.commit_commerce()
    assert not readers()
    key('p')
    key('b')
    assert panels.body(session, panel)['receipt'] and not game.commit_commerce()
    key('p')
    key('enter')
    assert not readers() and game.commit_commerce(error=True)
    assert not readers()
    key('enter')
    game.commit_commerce()
    assert readers() == {'stairwell-c-oduya'}
    body = panels.body(session, panel)
    assert 'Mrs. Oduya' in body['detail']
    old = body['rows'][body['cursor']]['id']
    send(Frame('intent', {'name': 'menu_cursor', 'args': {'delta': 1}}))
    send(Frame('intent', {'name': 'menu_select', 'args': {'key': 'enter', 'row': old},
                          'request_id': 'ink-1', 'expected_revision': session.view_revision}))
    assert not game.commit_commerce()  # A delayed key cannot sign the next line.
    key('enter')
    assert readers() == {'stairwell-c-oduya'}
    game.commit_commerce()
    assert readers() == {'okafor'}
    key('enter')  # Put it down.
    key('escape')
    key('q')
    key('d')
    panel = panels.menus[session.id]
    assert 'Nurse' in panels.body(session, panel)['detail']
    key('p')
    send(Frame('intent', {'name': 'menu_cursor', 'args': {'delta': 1}}))
    key('enter')
    game.commit_commerce()
    assert readers() == {'dolf'}
    assert owner.game.players[pid].progress['inscriptions'] == {slug: 'debt'}
    assert len(owner.state.engine.claims) == 1
