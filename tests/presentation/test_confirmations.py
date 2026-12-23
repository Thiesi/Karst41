"""Confirmations at 80x24 (#316: ruling 7276106667, addendum 7276129543).

Terminal UI 2.5's notice kinds are restarts, maintenance, node news and a
rule's price. "Contract accepted." and "Objective recorded." confirm the
player's own action, so they aren't notices. The server marks them with
`kind: "confirmation"` on the toast frame. The presentation renderer then
shows them for the server's seconds (4) with no key hold, and keeps their
history line. Unmarked toasts keep the notice path (8 s and a key). The
default renderer is unchanged.
"""

from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.door.model import NOTICE_SECONDS
from karst41.server.protocol import Frame, ProtocolError, validate
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.presentation.test_client_foundations import content, display, zone_body  # noqa: F401

CONFIRMED = {'text': 'Objective recorded.', 'role': 'ui_text', 'seconds': 4, 'kind': 'confirmation'}
NOTICE = {'text': 'Maintenance soon.', 'role': 'ui_text', 'seconds': 4}


def zone(content, model, width=80, height=24):
    model.receive(Frame('view', {'rev': 1, 'kind': 'zone', 'body': zone_body(content, width, height)}), 0)


def test_the_toast_frame_takes_an_optional_confirmation_kind():
    validate('toast', dict(CONFIRMED), 'server')
    validate('toast', dict(NOTICE), 'server')
    validate('toast', {**NOTICE, 'kind': 'notice', 'price': True}, 'server')  # Session.emit's notices (S44).
    with pytest.raises(ProtocolError):
        validate('toast', {**NOTICE, 'kind': 'price'}, 'server')  # Nothing else is a kind.


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_a_confirmation_clears_at_its_own_seconds_without_a_key_and_keeps_its_line(content: Any, size):
    model = display(content, *size)
    zone(content, model, *size)
    model.receive(Frame('toast', dict(CONFIRMED)), 1)
    model.update(3.9, 4.9)
    assert model.toast is not None and model.toast[0] == 'Objective recorded.'
    model.update(4.1, 5.1)  # 4 s later, no key pressed.
    assert model.toast is None
    assert any(line['kind'] == 'notice' and line['text'] == 'Objective recorded.' for line in model.logs)


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_an_unmarked_toast_still_holds_eight_seconds_and_a_key(content: Any, size):
    model = display(content, *size)
    zone(content, model, *size)
    model.receive(Frame('toast', dict(NOTICE)), 1)
    model.update(4.1, 5.1)
    assert model.toast is not None  # Its 4 s are up, but a notice holds 8.
    model.update(NOTICE_SECONDS + 1, NOTICE_SECONDS + 2)
    assert model.toast is not None  # And until a key.
    model.key('ctrl-l', NOTICE_SECONDS + 2)
    assert model.toast is None


def test_a_price_notice_returns_after_a_confirmation_clears(content: Any):
    model = display(content)
    zone(content, model)
    model.receive(Frame('toast', {**NOTICE, 'text': 'That costs 50.', 'price': True}), 1)
    model.receive(Frame('toast', dict(CONFIRMED)), 2)  # Feedback is never held back.
    assert model.toast[0] == 'Objective recorded.'
    model.update(4.1, 6.1)
    assert model.toast is not None and model.toast[0] == 'That costs 50.'


def test_the_default_renderer_is_unchanged(content: Any):
    model = display(content, enabled=False)
    zone(content, model)
    for data in (CONFIRMED, NOTICE):
        model.receive(Frame('toast', dict(data)), 1)
        model.update(4.1, 5.1)
        assert model.toast is None, data  # Both at their 4 s, as before.


@pytest.fixture
def job_game():
    tree = load_content(Path(__file__).parents[2]/'src/karst41/content')
    game = HeadlessServer(tree, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Confirm', 'node_name': 'conf'})
    create(game, client, card='none')
    game.core.contracts.game.players[client.session.player_id].progress['wake_combat'] = 'skipped'
    place(game, client, 'sodium-tin-halo', (34, 9))
    game.step(2)
    game.frames_for(client)
    return game, client


def toasts(game, client) -> list[dict]:
    return [f.data for f in game.frames_for(client) if f.type == 'toast']


def test_the_server_marks_its_two_confirmations_and_nothing_else(job_game):
    game, client = job_game
    owner, pid = game.core.contracts, client.session.player_id
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    accepted = [t for t in toasts(game, client) if t['text'].startswith('Contract accepted.')]
    assert accepted and all(t.get('kind') == 'confirmation' for t in accepted)
    owner.log(pid, 'The action could not be saved. Your supplies remain.')
    owner.log(pid, 'Objective recorded.', confirmation=True)
    got = {t['text']: t.get('kind') for t in toasts(game, client)}
    assert got == {'The action could not be saved. Your supplies remain.': None,
                   'Objective recorded.': 'confirmation'}


def test_objective_recorded_is_marked_on_a_real_stage(job_game):
    game, client = job_game
    owner, pid = game.core.contracts, client.session.player_id
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    iid = next(i for i, j in owner.state.engine.instances.items() if j.template == 'vesper-first-thing')
    place(game, client, 'terraces-blocks', (73, 25))
    game.frames_for(client)
    owner.actions.perform(client.session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    game.commit_commerce()
    line = 'No fault, says the service slip. A foil strip of pills glints through the grille.'
    from karst41.server.paced import reading_ticks
    first = game.frames_for(client)
    assert any(msg['text'] == line and msg['kind'] == 'place'
               for f in first if f.type == 'log' for msg in f.data['lines'])
    assert not any(f.type == 'toast' and f.data['text'] == 'Objective recorded.' for f in first)
    game.step(reading_ticks(line) + 1)
    recorded = [t for t in toasts(game, client) if t['text'] == 'Objective recorded.']
    assert recorded and all(t.get('kind') == 'confirmation' for t in recorded)


def test_every_toast_a_live_session_sends_passes_the_doors_protocol(job_game):
    # #343 CI at c798c165: the first protocol check refused Session.emit's existing
    # kind "notice" (S44's price path), so the door's read_frame dropped every notice
    # toast and its screen stopped. Both kinds now pass, and nothing else does.
    game, client = job_game
    owner, pid = game.core.contracts, client.session.player_id
    client.session.emit('Sable considers it settled.', kind='notice', channel='system', role='ui_text',
                        at=game.clock.now_utc().isoformat(), price=True)
    client.session.emit('Maintenance soon.', kind='notice', channel='system', role='ui_text',
                        at=game.clock.now_utc().isoformat())
    owner.log(pid, 'Objective recorded.', confirmation=True)
    owner.log(pid, 'The action could not be saved. Your supplies remain.')
    sent = [f for f in game.frames_for(client) if f.type == 'toast']
    assert {f.data.get('kind') for f in sent} == {'notice', 'confirmation', None}
    for frame in sent:
        validate('toast', dict(frame.data), 'server')


@pytest.mark.parametrize('size', [(80, 24), (132, 50)])
def test_2_5_one_entry_per_reply_even_when_the_same_thing_happens_twice(job_game, size) -> None:
    game, client = job_game
    owner, pid = game.core.contracts, client.session.player_id
    model = display(owner.content, *size)
    zone(owner.content, model, *size)
    for _ in range(2):
        owner.log(pid, CONFIRMED['text'], confirmation=True)
    sent = [f for f in game.frames_for(client) if f.type in ('log', 'toast')]
    assert [f.type for f in sent] == ['log', 'toast', 'log', 'toast']
    for frame in sent:
        validate(frame.type, frame.data, 'server')
        if frame.type == 'toast':
            assert frame.data['logged'] is True and frame.data['kind'] == 'confirmation'
        model.receive(frame, 1)
    assert model.toast and model.toast[0] == CONFIRMED['text']
    assert len(model.logs) == len({line['id'] for line in model.logs}) == 2
    assert all(line['channel'] == 'zone' for line in model.logs)
    model.update(4.1, 5.1)
    model.key('ctrl-p', 5.2)
    model.render(5.3)
    screen = model.previous.screen_text()
    rows = screen.splitlines()
    history = '\n'.join(rows[model.layout.viewport.y:model.layout.viewport.bottom])
    live = '\n'.join(rows[model.layout.log.y:model.layout.log.bottom])
    assert 'SCROLLBACK' in history and history.count('[zone] ' + CONFIRMED['text']) == 2
    assert live.count(CONFIRMED['text']) == 1 and '(x2)' in live
    # Reconnect keeps both real replies and cannot append a duplicate.
    model.receive(Frame('log', {'lines': list(client.session.log_ring)[-2:], 'replay': True}), 6)
    assert len(model.logs) == 2


def test_2_5_orphan_warnings_and_standalone_confirmations_keep_their_own_entry(content: Any) -> None:
    with pytest.raises(ProtocolError):
        validate('toast', {**CONFIRMED, 'logged': 'true'}, 'server')
    model = display(content)
    zone(content, model)
    paired = {**CONFIRMED, 'logged': True}
    model.receive(Frame('toast', paired), 1)
    assert len(model.logs) == 1 and model.logs[-1]['kind'] == 'notice'
    for i, (banner, kind, text, count) in enumerate((
        (paired, 'system', 'Something else.', 2),
        (paired, 'speech', CONFIRMED['text'], 2),
        (CONFIRMED, 'system', CONFIRMED['text'], 2),
        (paired, 'reward', CONFIRMED['text'], 1),
        ({**paired, 'price': True, 'kind': 'notice'}, 'system', CONFIRMED['text'], 2),
    )):
        before = len(model.logs)
        line = {'text': text, 'kind': kind, 'channel': 'system', 'id': str(i), 'role': 'chan_sys',
                'at': '2025-11-02T00:00:00+00:00'}
        model.update(10., 20 + i * 10)
        model.receive(Frame('log', {'lines': [line]}), 20 + i * 10)
        model.receive(Frame('toast', banner), 20 + i * 10)
        assert len(model.logs) == before + count


@pytest.mark.parametrize('size', [(80, 24), (120, 36), (132, 50)])
def test_2_5_the_last_confirmation_does_not_cover_a_signature_or_the_pen(size: tuple[int, int]) -> None:
    from tests.presentation.test_crew_paper import Table

    tree = load_content(Path(__file__).parents[2]/'src/karst41/content')
    t = Table(tree, 3, False)
    t.one.caps.update(width=size[0], height=size[1])
    t.key(t.one, 'a', 'y')
    assert t.game.commit_commerce()
    iid = next(i for i, job in t.owner.state.engine.instances.items() if job.state == 'active')
    t.complete(iid, t.pa)
    t.key(t.one, 't')
    model = display(tree, *size)
    model.paint.pictures.sources = tree.pictures
    t.game.frames_for(t.a)
    t.owner.log(t.pa, 'Contract complete. Turn it in to get paid.', confirmation=True)
    for rev, field, key in [(1, 'signature', 'y turn in'), (2, 'receipt', 'p pen')]:
        if rev == 2:
            t.key(t.one, 'y')
            assert t.game.commit_commerce()
        for frame in t.game.frames_for(t.a):
            if frame.type in ('log', 'toast'):
                model.receive(frame, 1 + rev)
        page = t.board(t.one)
        assert page[field]
        model.receive(Frame('view', {'rev': rev, 'kind': 'menu', 'body': page}), 1 + rev)
        model.render(1.1 + rev)
        text = model.previous.screen_text()
        assert key in text and 'Esc/B' in text and model.notice_header, text
        assert model.toast and not model.notice_hold
        assert model.toast[0].startswith('Contract complete.' if rev == 1 else 'Contract settled:')
        if rev == 2:
            assert 'Turn it in' not in text.splitlines()[0] and 'Paid:' in text
    assert len(model.logs) == 2
    model.update(4.1, 7.1)
    assert model.toast is None


def test_2_5_the_second_worker_gets_time_to_read_an_unexpected_wage() -> None:
    from tests.presentation.test_crew_paper import Table

    t = Table(load_content(Path(__file__).parents[2]/'src/karst41/content'))
    iid = t.start()
    t.complete(iid, t.pa, t.pb)
    for client in (t.a, t.b):
        t.game.frames_for(client)
    t.key(t.one, 't', 'y')
    assert t.game.commit_commerce()
    for client in (t.a, t.b):
        wage, = [f for f in toasts(t.game, client) if f['text'].startswith('Contract settled:')]
        assert wage['logged'] is True
        assert (wage.get('kind') == 'confirmation') == (client is t.a)
