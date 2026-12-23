"""#381: a paced beat that starts while an earlier one for the same caller is
still pacing (creative lead, #379 in-play check 7464220754).

Vesper's collect beat (her "take this" speech, then "Objective recorded.")
is still pacing when the caller hands the envelope to Okafor. Her speech,
the receipt, "Objective recorded." and the contract-complete notice must
still each show whole, in order, for their reading time, as they do with a
long gap (tests/door/test_316_g1_handover_pace.py).

Headless, through the production Core and Display. Disclosed injections, as
in that file: `wake_combat` skipped, the first thing marked done, the job
started with propose/consent/start, `place()` to the Halo and beside Okafor
(the teleport the creative lead used). The crewmate case adds a crew
(invite/accept) and gives the crewmate a releasing pace through
`karst41.server.paced` itself. The raise case replaces the receipt's
`emit` on the caller's session with one that raises.

Technical lead's ruling B (#381): the new beat is the reply to the caller's
own key, one commit late, so the running pace's remaining lines go at once,
in order (`paced.intercept`'s key-reply rule), then the new beat paces.
"""

from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.pace import pace_seconds
from karst41.server import paced
from karst41.server.clock import TICK_HZ
from karst41.server.contract_engine import COMPLETED
from karst41.server.protocol import Frame
from tests.character_helpers import create, place
from tests.door.test_316_g1_handover_pace import (BEATS, ENVELOPE, ITEM, RECEIPT, SPEECH, WORDS, Door,
                                                  beats_after_e, deliver, whole_for_reading_time)
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def caller(game, user_id, name):
    client = game.connect({'user_id': user_id, 'handle': name, 'node_name': 'G1'}, width=80, height=24)
    game.step(2)
    create(game, client, archetype=1, card='none', name=name)
    owner = game.core.contracts
    owner.game.players[client.session.player_id].progress['wake_combat'] = 'skipped'
    owner.state.engine.completed.setdefault(client.session.player_id, set()).add('vesper-first-thing')
    game.step(2)
    game.commit_characters()
    game.commit_commerce()
    return client


def deliver_mid_pace(info, content, crewmate=False):
    """A caller holding the envelope beside Okafor while Vesper's collect beat
    still paces; returns before E. With `crewmate`, a second runner on the
    same job stands in the Halo."""
    game = HeadlessServer(content, character_state={})
    client = caller(game, 1, 'Noor')
    pid = client.session.player_id
    owner = game.core.contracts
    place(game, client, 'sodium-tin-halo', (34, 9))
    roster = (pid,)
    mate = None
    if crewmate:
        mate = caller(game, 2, 'Ilse')
        place(game, mate, 'sodium-tin-halo', (30, 11))
        crews = game.core.crews
        crews.perform(client.session, 'invite', mate.session.player_id)
        crews.perform(mate.session, 'accept', next(iter(crews.registry.invites)))
        game.step(2)
        roster = (pid, mate.session.player_id)
    proposal = owner.propose(pid, owner.offer(ENVELOPE, pid, 'vesper'), roster)
    for who in roster:
        owner.consent(proposal.id, who)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    iid = next(i for i, j in owner.state.engine.instances.items() if j.template == ENVELOPE)
    owner.actions.perform(client.session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    for _ in range(5 * TICK_HZ):
        game.step()
        game.commit_commerce()
        game.frames_for(client)
        if owner.state.engine.instances[iid].index == 1:
            break
    assert owner.state.engine.instances[iid].index == 1
    assert client.session.pace is not None, "Vesper's collect beat is still pacing"
    assert any(game.core.commerce.items[i].template == ITEM for i in owner.game.players[pid].inventory)
    hall = game.core.world.zones['vatside-wake-hall']
    okafor = next(a for a in hall.actors.values() if a.behaviour.get('template') == 'npc-cast-okafor')
    place(game, client, 'vatside-wake-hall', (okafor.x+1, okafor.y))
    game.step(3)
    door = Door(info, game, client)
    assert client.session.pace is not None, 'still pacing when E is pressed'
    return door, owner, iid, mate


def waiting(session):
    """The log lines a releasing pace still holds back, in the order it sends them."""
    pace = session.pace
    return [line['text'] for frame in [f for _, beat in pace.beats for f in beat] + pace.held
            if frame.type == 'log' for line in frame.data['lines']]


def run(door):
    door.client.send(Frame('key', {'k': 'e', 't': 0}))
    door.step(int((30 + sum(pace_seconds(w) for w in WORDS)) * TICK_HZ))


def test_381_a_second_beat_comes_in_order_one_reading_time_apart(info, content):
    door, owner, iid, _ = deliver_mid_pace(info, content)
    earlier = waiting(door.client.session)
    assert earlier, "Vesper's beat still has lines to send when E is pressed"
    run(door)
    assert owner.state.engine.instances[iid].state == 'complete'
    lines = beats_after_e(door)
    assert [text for _, text in lines[:4]] == BEATS, lines
    for (at, _), (later, _), words in zip(lines, lines[1:4], WORDS):
        assert later - at >= pace_seconds(words) - 1e-9, (at, later, words)
    ring = [line['text'] for line in door.client.session.log_ring]
    assert ring[ring.index(SPEECH):ring.index(SPEECH)+4] == BEATS
    # Vesper's waiting lines arrive first, at once and in order, then Okafor's speech.
    texts = [text for _, text in door.lines()]
    at = texts.index(SPEECH)
    assert texts[at-len(earlier):at] == earlier, (earlier, texts)
    when = [at_ for at_, _ in door.lines()]
    assert set(when[at-len(earlier):at+1]) == {when[at]}


@pytest.mark.parametrize('renderer', ['presentation', 'legacy'])
def test_381_a_second_beat_shows_each_line_whole_in_turn_at_80x24(info, content, renderer):
    door, _, _, _ = deliver_mid_pace(info, content)
    run(door)
    whole_for_reading_time(door, renderer)


def test_381_a_crewmate_who_did_not_press_e_keeps_their_pace(info, content):
    """Only the player who completed the stage is flushed. A crewmate's own
    releasing pace keeps its beats and timing, and the receipt waits behind
    it, as before #381 (the receipt reaches a crewmate unpaced, #379)."""
    door, owner, iid, mate = deliver_mid_pace(info, content, crewmate=True)
    game, session = door.game, mate.session
    game.frames_for(mate)
    paced.begin(session, 'Crew test lead.')
    session.emit('Crew test beat.', kind='place', channel='zone', role='chan_zone',
                 at=game.core.clock.now_utc().isoformat())
    paced.end_capture(session, game.core.clock.now_tick())
    owner.paced[session.id] = session
    theirs = session.pace
    door.client.send(Frame('key', {'k': 'e', 't': 0}))
    door.step(3)
    assert owner.state.engine.instances[iid].state == 'complete'
    expected = ['Crew test beat.', 'Crew report: '+RECEIPT,
                'Crew finished. No step credited to you. Q shows the job.']
    assert session.pace is theirs and waiting(session) == expected
    assert not set(expected).intersection(line['text'] for line in session.log_ring)
    door.step(int((5 + sum(pace_seconds(w) for w in WORDS)) * TICK_HZ))
    ring = [line['text'] for line in session.log_ring]
    assert ring[ring.index('Crew test beat.'):][:3] == expected
    assert all(ring.count(line) == 1 for line in expected)
    assert COMPLETED not in ring  # Only people who can turn in the job.


def test_381_a_raise_after_the_capture_begins_still_ends_it(info, content, monkeypatch):
    """#381 item 2 (7465238216): `completion_lines` runs inside the `try`,
    with `pacing` bound first, so a raise after a caller's `paced.begin`
    still ends that capture. No earlier pace here, so Okafor's speech starts
    one (`deliver`, the #379 setup). Fails on 6ceaaad5: the caller stayed
    capturing outside the pace registry."""
    door, owner, iid, _ = deliver(info, content)
    session = door.client.session
    assert session.pace is None
    emit = session.emit

    def receipt_raises(text, **kw):
        if kw.get('receipt'):
            raise RuntimeError('#381 test: the receipt fails')
        return emit(text, **kw)

    monkeypatch.setattr(session, 'emit', receipt_raises)
    door.client.send(Frame('key', {'k': 'e', 't': 0}))
    with pytest.raises(RuntimeError, match='the receipt fails'):
        for _ in range(3 * TICK_HZ):
            door.game.step()
            door.game.commit_commerce()
    assert session.pace is not None and not session.pace.capturing
    assert owner.paced.get(session.id) is session
