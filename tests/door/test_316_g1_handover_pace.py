"""#316 G1: the paced envelope hand-over at 80x24 (technical lead's route (b),
#379 7448590369, and its refinements; presentation lead's bar, 7448570088).

Okafor's speech, the receipt, "Objective recorded." and the
contract-complete notice each show whole, in that order, with nothing
between them:
- in the presentation renderer, each for its `karst41.pace` reading time;
- in the legacy renderer, when it lands (no protection there, P12).

Plain movement keeps the pace. A reply to the caller's own key, or a
danger line, sends the remaining beats at once, in order, then itself.
Barks and other lines wait until the last beat's reading time. Every beat
is in the full log (the replay ring, which Ctrl-P reads).

Headless, through the production Core and Display, frames fed as they
arrive. Disclosed injections: `wake_combat` skipped, the first thing
marked done, the job started with propose/consent/start, `place()` to the
Halo and beside Okafor.
"""

from dataclasses import replace
from pathlib import Path
import re

import pytest

from karst41.content.loader import load_content
from karst41.door.model import Display
from karst41.pace import pace_seconds
from karst41.server.clock import TICK_HZ
from karst41.server.contract_engine import COMPLETED
from karst41.server.protocol import Frame
from tests.character_helpers import create, place
from tests.fake_terminal import FakeTerminal
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
ENVELOPE, ITEM = 'vesper-night-envelope', 'story_vesper_envelope'
OKAFOR = "That's Vesper's hand on the front. Give it here before it gets wet."
SPEECH = 'Nurse Bea Okafor: ' + OKAFOR
RECEIPT = 'Okafor files the envelope without opening it. The drawer it goes in is nearly empty.'
RECORDED = 'Objective recorded.'
BEATS = [SPEECH, RECEIPT, RECORDED, COMPLETED]
WORDS = [OKAFOR, RECEIPT, RECORDED, COMPLETED]  # What each beat's reading time counts.
BARK = 'G1 test bark.'


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


class Door:
    """One caller's frames, with the tick each arrived, fed to both renderers."""

    def __init__(self, info, game, client):
        self.game, self.client, self.arrivals = game, client, []
        self.models = {name: (Display(replace(info, width=80, height=24, color_depth='256'), presentation=presentation),
                              FakeTerminal(80, 24)) for name, presentation in (('presentation', True), ('legacy', False))}
        self.screens: dict[str, list[tuple[float, str]]] = {'presentation': [], 'legacy': []}
        self.drain()

    def drain(self):
        now = self.game.core.clock.now_tick() / TICK_HZ
        for frame in self.game.frames_for(self.client):
            self.arrivals.append((now, frame))
            for model, _ in self.models.values():
                model.receive(frame, now)
                model.prompt = None  # Creation's name prompt, long answered.

    def step(self, ticks=1):
        for _ in range(ticks):
            self.game.step()
            self.game.commit_commerce()  # The off-loop writer drains every tick.
            self.drain()
            now = self.game.core.clock.now_tick() / TICK_HZ
            for name, (model, terminal) in self.models.items():
                model.update(1 / TICK_HZ, now)
                terminal.write(model.render(now)[0])
                self.screens[name].append((now, flat(terminal.screen_text())))

    def lines(self):
        """(arrival seconds, text) of every log line, transient ones included."""
        return [(at, line['text']) for at, frame in self.arrivals if frame.type == 'log' and not frame.data.get('replay')
                for line in frame.data['lines']]


def flat(screen: str) -> str:
    return re.sub(r'\s+', ' ', re.sub(r'[║│]', ' ', screen))


def deliver(info, content):
    """A caller holding the envelope, beside Okafor; returns before E."""
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'G1'}, width=80, height=24)
    game.step(2)
    create(game, client, archetype=1, card='none', name='Noor')
    pid = client.session.player_id
    owner = game.core.contracts
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    owner.state.engine.completed.setdefault(pid, set()).add('vesper-first-thing')
    game.step(2)
    game.commit_characters()
    game.commit_commerce()
    place(game, client, 'sodium-tin-halo', (34, 9))
    proposal = owner.propose(pid, owner.offer(ENVELOPE, pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    iid = next(i for i, j in owner.state.engine.instances.items() if j.template == ENVELOPE)
    owner.actions.perform(client.session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    for _ in range(30 * TICK_HZ):  # Vesper's collect speech paces "Objective recorded." (ruling C).
        game.step()
        game.commit_commerce()
        game.frames_for(client)
        if client.session.pace is None and game.core.contracts.state.engine.instances[iid].index == 1:
            break
    assert client.session.pace is None
    assert any(game.core.commerce.items[i].template == ITEM for i in owner.game.players[pid].inventory)
    hall = game.core.world.zones['vatside-wake-hall']
    okafor = next(a for a in hall.actors.values() if a.behaviour.get('template') == 'npc-cast-okafor')
    place(game, client, 'vatside-wake-hall', (okafor.x+1, okafor.y))
    game.step(3)
    door = Door(info, game, client)
    return door, owner, iid, okafor


def press(door, key):
    door.client.send(Frame('key', {'k': key, 't': 0}))


def beats_after_e(door):
    """Lines from the speech on; the speech must be there."""
    lines = door.lines()
    start = next(i for i, (_, text) in enumerate(lines) if text == SPEECH)
    return lines[start:]


def test_g1_handover_beats_come_one_reading_time_apart_and_nothing_between(info, content):
    door, owner, iid, _ = deliver(info, content)
    press(door, 'e')
    door.step(int(sum(pace_seconds(w) for w in WORDS) * TICK_HZ) + 20)
    assert owner.state.engine.instances[iid].state == 'complete'
    lines = beats_after_e(door)
    assert [text for _, text in lines[:4]] == BEATS, lines
    for (at, _), (later, _), words in zip(lines, lines[1:4], WORDS):
        assert later - at >= pace_seconds(words) - 1e-9, (at, later, words)
    assert client_session_has_no_talk_page(door)
    # Every beat is in the full log (Ctrl-P reads the replay ring), in order.
    ring = [line['text'] for line in door.client.session.log_ring]
    start = ring.index(SPEECH)
    assert ring[start:start+4] == BEATS


def client_session_has_no_talk_page(door):
    return door.client.session.id not in door.game.core.dialogue.menus


def whole_for_reading_time(door, renderer):
    """Each beat is whole on screen from its arrival until its reading time ends
    (presentation), or on the first render after it lands (legacy)."""
    lines = beats_after_e(door)[:4]
    screens = door.screens[renderer]
    for (at, text), words in zip(lines, WORDS):
        until = at + pace_seconds(words) - 1 / TICK_HZ if renderer == 'presentation' else at
        shown = [(now, text in screen) for now, screen in screens if at <= now <= until]
        assert shown and all(ok for _, ok in shown), (renderer, text, [now for now, ok in shown if not ok][:5])


@pytest.mark.parametrize('renderer', ['presentation', 'legacy'])
def test_g1_handover_each_beat_shows_whole_in_turn_at_80x24(info, content, renderer):
    door, _, _, _ = deliver(info, content)
    press(door, 'e')
    door.step(int(sum(pace_seconds(w) for w in WORDS) * TICK_HZ) + 20)
    whole_for_reading_time(door, renderer)


@pytest.mark.parametrize('renderer', ['presentation', 'legacy'])
def test_g1_handover_keeps_its_pace_while_the_caller_walks_three_steps(info, content, renderer):
    """Plain movement logs nothing, so it never flushes the beats."""
    door, _, _, okafor = deliver(info, content)
    press(door, 'e')
    door.step(3)
    start = door.game.core.world.actors[door.client.session.player_id].position
    for _ in range(3):
        door.client.send(Frame('intent', {'name': 'move', 'args': {'dir': 'up'}}))  # Okafor stands west.
        door.step(6)
    me = door.game.core.world.actors[door.client.session.player_id]
    assert me.zone == 'vatside-wake-hall' and me.position == (start[0], start[1]-3), 'the caller walked three steps'
    door.step(int(sum(pace_seconds(w) for w in WORDS) * TICK_HZ))
    assert [text for _, text in beats_after_e(door)[:4]] == BEATS
    whole_for_reading_time(door, renderer)


def test_g1_a_bark_mid_pause_waits_until_after_the_notices(info, content):
    door, _, _, okafor = deliver(info, content)
    press(door, 'e')
    door.step(TICK_HZ * 2)  # Mid-pause: the speech is out, the receipt isn't.
    assert RECEIPT not in [text for _, text in door.lines()]
    door.game.core.characters.sim.speak(door.client.session, okafor, BARK, replay=False)  # P8's transient bark.
    door.step(int(sum(pace_seconds(w) for w in WORDS) * TICK_HZ) + 20)
    texts = [text for _, text in beats_after_e(door)]
    assert texts[:4] == BEATS and any(BARK in t for t in texts[4:]), texts


def test_g1_a_key_reply_mid_pause_sends_the_beats_then_the_reply(info, content):
    door, _, _, _ = deliver(info, content)
    press(door, 'e')
    door.step(TICK_HZ * 2)
    assert RECEIPT not in [text for _, text in door.lines()]
    press(door, 'f')  # No target: the reply is a log line, written while the key is handled.
    door.step(2)
    lines = beats_after_e(door)
    texts = [text for _, text in lines]
    assert texts[:5] == BEATS + ['Select a visible target with Tab.'], texts
    assert lines[4][0] - lines[0][0] < 3, 'the reply never waits out the beats'


def test_g1_leaving_the_hall_mid_pause_sends_the_beats_then_the_arrival(info, content):
    door, _, _, _ = deliver(info, content)
    press(door, 'e')
    door.step(TICK_HZ * 2)
    place(door.game, door.client, 'vatside-wake-hall', (37, 17))  # Beside the hall door (38, 16).
    door.step(2)
    assert RECEIPT not in [text for _, text in door.lines()], 'still mid-pause'
    press(door, 'e')  # The hall door: E from beside it.
    door.step(4)
    assert door.game.core.world.actors[door.client.session.player_id].zone == 'vatside-clinics'
    texts = [text for _, text in beats_after_e(door)]
    assert texts[:4] == BEATS and len(texts) > 4, texts


def test_g1_a_danger_line_mid_pause_sends_the_beats_first(info, content):
    door, _, _, _ = deliver(info, content)
    press(door, 'e')
    door.step(TICK_HZ * 2)
    session = door.client.session
    session.emit('G1 test danger.', kind='danger', channel='zone', role='danger',
                 at=door.game.core.clock.now_utc().isoformat())
    door.step(1)
    texts = [text for _, text in beats_after_e(door)]
    assert texts[:5] == BEATS + ['G1 test danger.'], texts


LEDGER = 'vesper-night-ledger'
LEDGER_RECEIPT = "A thumb mark beside the Halo. You follow the white nick in it down to the next line."


def ledger_runner(info, content, room):
    """A runner on the Ledger job whose target is `room` (disclosed: the
    shipped target is r-records since ruling D, 7463711795; the foyer case
    keeps the 2.5 rule pinned beside the Tripwire), jacked in and inside the
    Civic Ledger's entry, before walking to the room."""
    from tests.lattice.test_encounters import enter
    job = content.contracts[LEDGER]
    stage = job.stages[0]
    target = replace(stage.target, room=room)
    narrowed = replace(job, stages=(replace(stage, target=target, target_pool=()),))
    content = replace(content, contracts={**content.contracts, LEDGER: narrowed})
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'G1'}, width=80, height=24)
    game.step(2)
    create(game, client, archetype=1, card='none', name='Noor')
    pid = client.session.player_id
    owner = game.core.contracts
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    owner.state.engine.completed.setdefault(pid, set()).update({'vesper-first-thing', ENVELOPE})
    game.step(2)
    game.commit_characters()
    game.commit_commerce()
    place(game, client, 'core-plaza', (30, 5))
    proposal = owner.propose(pid, owner.offer(LEDGER, pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    enter(game, client, 'lat-civic-ledger')
    return Door(info, game, client)


@pytest.mark.parametrize('room', ['r-foyer', 'r-records'])
def test_g1_the_ledger_receipt_stays_whole_for_its_reading_time_at_80x24(info, content, room):
    """Presentation lead's D1 (7448570088): the receipt lands beside the
    room's ICE warning and under "Contract complete."; terminal UI 2.5
    (7448642347) keeps it whole for its reading time, ahead of older danger
    and combat lines. The runner stands still, as in the foyer run."""
    door = ledger_runner(info, content, room)
    presence = door.game.core.lattice.presences[door.client.session.player_id]
    for step in ('r-foyer', 'r-records')[:('r-foyer', 'r-records').index(room)+1]:
        door.client.send(Frame('intent', {'name': 'lat.room', 'args': {'room': step}}))
        for _ in range(10 * TICK_HZ):  # A room move takes its time (#360).
            door.step()
            if presence.room == step:
                break
    door.step(int(pace_seconds(LEDGER_RECEIPT) * TICK_HZ) + 10)
    assert presence.room == room, (presence.room, [text for _, text in door.lines()][-12:])
    at = next(at for at, text in door.lines() if text == LEDGER_RECEIPT)
    later = [text for when, text in door.lines() if when >= at and text != LEDGER_RECEIPT]
    assert COMPLETED in later, later
    screens = [(now, LEDGER_RECEIPT in screen) for now, screen in door.screens['presentation']
               if at <= now <= at + pace_seconds(LEDGER_RECEIPT) - 1 / TICK_HZ]
    # Only the newest line can take a receipt's rows, and only when it needs
    # them: a hidden render must have a danger or combat line newer than the
    # receipt as its newest entry.
    ordered = [(when, line) for when, frame in door.arrivals if frame.type == 'log' and not frame.data.get('replay')
               for line in frame.data['lines']]
    mine = next(i for i, (_, line) in enumerate(ordered) if line['text'] == LEDGER_RECEIPT)
    dangers = [when for when, line in ordered[mine+1:] if line.get('kind') in ('danger', 'combat')]  # Newer only.
    hidden = [now for now, ok in screens if not ok]
    assert screens and all(dangers and now >= min(dangers) for now in hidden), (room, hidden[:5], dangers[:5], later)


def test_g1_a_crewmate_elsewhere_gets_the_receipt_at_once_without_speech_or_pace(info, content):
    """Technical lead (#379): the speech and the pace are the delivering
    player's alone. A crewmate elsewhere gets the receipt as before,
    unpaced, with no Okafor line and nothing held."""
    game = HeadlessServer(content, character_state={})
    clients = []
    for uid, name in ((1, 'Noor'), (2, 'Ide')):
        client = game.connect({'user_id': uid, 'handle': name, 'node_name': 'G1'}, width=80, height=24)
        game.step(2)
        create(game, client, archetype=1, card='none', name=name)
        clients.append(client)
    owner = game.core.contracts
    pids = [c.session.player_id for c in clients]
    for pid in pids:
        owner.game.players[pid].progress['wake_combat'] = 'skipped'
        owner.state.engine.completed.setdefault(pid, set()).add('vesper-first-thing')
    game.step(2)
    game.commit_characters()
    game.commit_commerce()
    crews = game.core.crews
    crews.perform(clients[0].session, 'invite', pids[1])
    invitation = next(i for i in crews.registry.invites.values() if i.target == pids[1])
    crews.perform(clients[1].session, 'accept', invitation.id)
    game.commit_characters()
    for client in clients:
        place(game, client, 'sodium-tin-halo', (34, 9 + clients.index(client)))
    proposal = owner.propose(pids[0], owner.offer(ENVELOPE, pids[0], 'vesper'), tuple(pids))
    for pid in pids:
        owner.consent(proposal.id, pid)
    owner.start(proposal.id, pids[0])
    game.commit_commerce()
    iid = next(i for i, j in owner.state.engine.instances.items() if j.template == ENVELOPE)
    owner.actions.perform(clients[0].session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    game.step(5)
    game.commit_commerce()
    hall = game.core.world.zones['vatside-wake-hall']
    okafor = next(a for a in hall.actors.values() if a.behaviour.get('template') == 'npc-cast-okafor')
    place(game, clients[0], 'vatside-wake-hall', (okafor.x+1, okafor.y))
    game.step(3)
    deliverer, crewmate = (Door(info, game, client) for client in clients)
    press(deliverer, 'e')
    deliverer.step(3)
    crewmate.drain()
    mine = [text for _, text in crewmate.lines()]
    assert mine.count('Crew report: '+RECEIPT) == 1 and RECEIPT not in mine and SPEECH not in mine, mine
    assert crewmate.client.session.pace is None  # Nothing held for the crewmate.
    assert deliverer.client.session.pace is not None  # The deliverer's beat is running.
    deliverer.step(int(sum(pace_seconds(w) for w in WORDS) * TICK_HZ) + 20)
    assert [text for _, text in beats_after_e(deliverer)[:4]] == BEATS


def walk_the_ledger(door, room):
    presence = door.game.core.lattice.presences[door.client.session.player_id]
    for step in ('r-foyer', 'r-records')[:('r-foyer', 'r-records').index(room)+1]:
        door.client.send(Frame('intent', {'name': 'lat.room', 'args': {'room': step}}))
        for _ in range(10 * TICK_HZ):  # A room move takes its time (#360).
            door.step()
            if presence.room == step:
                break
    assert presence.room == room


def paced_and_whole_in_both_renderers(door, receipt):
    """The notice comes a reading time after the receipt, and the receipt is
    whole in every render of that time in both renderers at 80x24."""
    at = next(at for at, text in door.lines() if text == receipt)
    done = next(when for when, text in door.lines() if text == COMPLETED and when >= at)
    assert done - at >= pace_seconds(receipt) - 1 / TICK_HZ, (at, done)
    for renderer in ('presentation', 'legacy'):
        screens = [(now, receipt in screen) for now, screen in door.screens[renderer]
                   if at <= now <= at + pace_seconds(receipt) - 1 / TICK_HZ]
        assert screens and all(ok for _, ok in screens), (renderer, [now for now, ok in screens if not ok][:5])


def test_g1_the_ledger_receipt_is_paced_and_whole_in_legacy_in_calm_play(info, content):
    """Technical lead (#379, after the presentation lead's 7449410716): the
    notices follow every night job's receipt by its reading time, so in calm
    play the receipt is whole at 80x24 in legacy too. The records room is
    calm: nothing fires there. (In the foyer the Tripwire's shots are never
    held, so legacy shows it about 2 s; accepted as legacy's limit.)"""
    door = ledger_runner(info, content, 'r-records')
    walk_the_ledger(door, 'r-records')
    door.step(25 * TICK_HZ)
    paced_and_whole_in_both_renderers(door, LEDGER_RECEIPT)


def test_g1_the_drones_receipt_is_paced_and_whole_in_legacy_in_calm_play(info, content):
    """The same for the drones: the third goes down, the caller stands. Only
    the kill's own reward line may come between the receipt and the notice."""
    from tests.server.test_316_g1_night_jobs import DRONES, LEDGER as LEDGER_JOB, RECEIPTS, caller_after_first_thing, take
    game, client, owner, pid = caller_after_first_thing(content)
    owner.state.engine.completed[pid].update({ENVELOPE, LEDGER_JOB})
    iid = take(game, client, owner, pid, DRONES)
    place(game, client, 'terraces-blocks', (60, 10))
    owner.scenes.reconcile()
    game.step(2)
    game.commit_commerce()
    door = Door(info, game, client)
    me = game.core.world.actors[pid]
    drones = sorted((a for a in game.core.world.actors.values() if a.behaviour.get('mission') == iid), key=lambda a: a.id)
    assert len(drones) == 3
    for drone in drones:  # Disclosed: each kill is injected, three seconds apart.
        drone.health = 0
        game.core.npcs.died(me, drone)
        door.step(3 * TICK_HZ)
    door.step(25 * TICK_HZ)
    receipt = RECEIPTS[DRONES]
    paced_and_whole_in_both_renderers(door, receipt)
    texts = [text for _, text in door.lines()]
    between = texts[texts.index(receipt)+1:texts.index(COMPLETED)]
    assert all(re.fullmatch(r'You gain \d+ XP\.', text) for text in between), between


def beat_times(door):
    """The four beats' texts and arrival times, relative to the speech."""
    lines = [(at, text) for at, text in beats_after_e(door) if text in BEATS][:4]
    return [round(at - lines[0][0], 1) for at, _ in lines], [text for _, text in lines]


def test_g1_another_players_whisper_and_invite_pass_through_and_the_beats_keep_their_timing(info, content):
    """Technical lead (#379, after review notes 7449428623 and 7449610544):
    other players' chat and their crew invitations are never held, and
    unlike a flush they release nothing. A whisper mid-pause shows at once,
    in its normal chat style and speaker tag (creative lead, via the
    technical lead), and the remaining beats keep their timing."""
    total = int(sum(pace_seconds(w) for w in WORDS) * TICK_HZ) + 20
    calm, _, _, _ = deliver(info, content)
    press(calm, 'e')
    calm.step(total)
    expected, texts = beat_times(calm)
    assert texts == BEATS

    door, owner, iid, _ = deliver(info, content)
    game = door.game
    other = game.connect({'user_id': 2, 'handle': 'Ide', 'node_name': 'G1'}, width=80, height=24)
    game.step(2)
    create(game, other, archetype=1, card='none', name='Ide')
    game.commit_characters()
    door.drain()
    game.frames_for(other)
    press(door, 'e')
    door.step(int(pace_seconds(OKAFOR) * TICK_HZ) + 5)  # The receipt is out; two beats still to come.
    assert door.client.session.pace is not None
    sent_at = game.core.clock.now_tick() / TICK_HZ
    game.core.chat.speak(other.session, 'whisper', 'You still in the hall?', game.core.clock.now_tick(), target='Noor')
    game.core.crews.perform(other.session, 'invite', door.client.session.player_id)
    door.drain()
    assert door.client.session.pace is not None  # Nothing was flushed.
    mine = [(at, line) for at, frame in door.arrivals if frame.type == 'log' and not frame.data.get('replay')
            for line in frame.data['lines'] if at >= sent_at]
    whisper = next(line for at, line in mine if line['text'].endswith('You still in the hall?'))
    assert any('Ide invites you.' in line['text'] for _, line in mine)
    assert any(frame.type == 'toast' and 'Ide invites you.' in frame.data['text'] for at, frame in door.arrivals if at >= sent_at)
    game.frames_for(other)
    echo = next(line for line in other.session.log_ring if line['text'] == whisper['text'])
    strip = lambda line: {k: v for k, v in line.items() if k not in ('at', 'id')}  # Per-session stamps.
    assert strip(whisper) == strip(echo)  # The same chat style and speaker tag the sender sees.
    assert (whisper['kind'], whisper['speaker'], whisper['speaker_role'], whisper['channel']) == ('speech', 'Ide', 'caller', 'whisper')
    assert RECORDED not in [line['text'] for _, line in mine]  # Not released early.
    door.step(total)
    times, texts = beat_times(door)
    assert texts == BEATS and times == expected, (times, expected)
