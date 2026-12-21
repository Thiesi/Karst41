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
