"""#350 4e: Vesper after her core is run.

The owner's lines (#316 7311610949 §3), the technical lead's rulings
(#350 7363862642) and the presentation lead's line order (#350 7363894769):

- A known line goes only to the runner whose trace reached 100 in that run:
  first match in the owner's table order, said once per run.
- The anyone line goes to every caller for CORE_RUN_RECENT_SECONDS (1200)
  after anyone's run of the core, once per caller per run, and never to a
  runner who was already told their own known line for that run.
- Known lines come before Vesper's job lines; the anyone line comes after
  `first`, so a newcomer hears their onboarding first.
- The run record is the latest run per non-training core, in memory during
  the run and saved when it ends (B at the entry, or jack-out). Only a
  committed lift or flip is a take. An old save without the keys is no run.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.server.dialogue import Facts, condition
from karst41.server.lattice.encounters import CORE_RUN_RECENT_SECONDS
from karst41.server.clock import TICK_HZ
from karst41.server.players import Player
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
HALO = 'lat-tin-halo'
VESPER = 'npc-vendor-sodium-tin-halo-vesper'
KNOWN = {'committed-event-rumour': 'after-run-forecast', 'back-door': 'after-run-latch',
         'core-credit': 'after-run-cache', 'halo-contract-archive': 'after-run-archive'}
FIRST = ('first', 'first-card')  # Her first-meeting lines (`first-card` if they carry her card).
USUAL = 'wake'  # Her repeating line for a fresh, unsigned character.


@pytest.fixture(scope='module')
def content():
    tree = load_content(ROOT/'src/karst41/content')
    # Vesper only: no other spawns, so every case is deterministic.
    tree.zones = {k: replace(z, meta=replace(z.meta, spawners=tuple(
        s for s in z.meta.spawners if s.npc == VESPER))) for k, z in tree.zones.items()}
    return tree


def world(content, names=('Noor',)):
    game = HeadlessServer(deepcopy(content), character_state={})
    callers = []
    for index, name in enumerate(names):
        caller = game.connect({'user_id': index+1, 'handle': name, 'node_name': 'S350'})
        create(game, caller, archetype=0, card='none', name=name)
        game.core.characters.players[caller.session.player_id].progress['wake_combat'] = 'skipped'
        callers.append(caller)
    return game, callers


def player_of(game, caller) -> Player:
    return game.core.characters.players[caller.session.player_id]


def enter_halo(game, caller):
    """Jack in from the Halo's board (#350 4c) and enter Vesper's core."""
    place(game, caller, 'sodium-tin-halo', (10, 14))
    game.step(3)
    act(game, caller, Frame('key', {'k': 'j', 't': 0}))
    game.step(20)
    game.commit_commerce()
    lat = game.core.lattice
    presence = lat.presences[caller.session.player_id]
    presence.sector, presence.cell = 'lat-sodium-row', 'lat-sodium-row-c03'
    lat.encounters.enter(caller.session, HALO, risk=True)
    return lat, presence


def lift_archive(game, lat, presence, *, error: bool = False) -> None:
    """A real lift of the Back bar's contract archive, committed or failed."""
    enc = lat.encounters
    presence.room = 'room-2'
    data = next(d for d in enc.core(presence).graph.room('room-2').data if d.id == 'halo-contract-archive')
    source = lat.sources.refresh(enc.source(presence, data), data, game.clock.now_tick())
    enc.start_lift(presence, data.id, source.generation)
    for _ in range(100):
        game.step(1)
        game.commit_commerce(error=error)
        if not presence.procedure:
            return
    raise AssertionError('the lift never finished')


def leave(game, caller, lat, presence, *, by: str = 'entry') -> None:
    """End the run with B at the entry, then jack out; or jack out from inside."""
    if by == 'entry':
        presence.room = 'entry'
        lat.encounters.leave_core(caller.session)
        assert presence.core is None
    lat.leave(caller.session)
    game.step(2)


def run(game, caller, *, traced: bool = False, archive: bool = False, by: str = 'entry') -> None:
    lat, presence = enter_halo(game, caller)
    if traced:
        lat.encounters.trace(presence, 100)
    if archive:
        lift_archive(game, lat, presence)
    leave(game, caller, lat, presence, by=by)


def talk(game, caller, *, error: bool = False, keep_open: bool = False) -> str:
    """Open Vesper's page beside her; returns the id of the line she says."""
    dialogue = game.core.dialogue
    zone = game.core.world.zones['sodium-tin-halo']
    for tile in ((34, 12), (35, 12), (36, 12)):  # The bar's floor; she spawns at her counter.
        try:
            place(game, caller, zone.id, tile)
            break
        except ValueError:  # Another caller stands there.
            continue
    game.step(3)
    game.commit_commerce()  # A clock jump can leave a world transfer pending.
    vesper = next(a for a in zone.actors.values() if a.behaviour.get('template') == VESPER)
    sid = caller.session.id
    for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
        try:
            place(game, caller, zone.id, (vesper.position[0]+dx, vesper.position[1]+dy))
        except ValueError:
            continue
        if (contact := dialogue.contact(caller.session, vesper.id)) is not None:
            break
    else:
        raise AssertionError('no tile beside Vesper reaches her')
    dialogue.open(caller.session, contact, game.clock.now_tick())
    game.commit_commerce(error=error)
    game.step()
    if sid not in dialogue.menus:
        return ''
    text = dialogue.menus[sid].line
    if not keep_open:
        dialogue.close(caller.session)
    return next(line.id for line in game.core.characters.content.dialogue['vesper'].lines if line.text == text)


def meet(game, caller) -> None:
    assert talk(game, caller) in FIRST


def give_job(game, caller) -> None:
    owner, pid = game.core.contracts, caller.session.player_id
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()


def saved(game, caller) -> dict:
    """The run record as a reload would see it."""
    return Player.from_record(player_of(game, caller).record()).progress.get('core_runs', {})


# --- the run record ------------------------------------------------------------

def test_a_traced_run_that_lifts_is_saved_when_it_ends_and_she_names_it_once(content):
    game, (noor,) = world(content)
    meet(game, noor)
    lat, presence = enter_halo(game, noor)
    assert HALO not in saved(game, noor)  # In memory during the run.
    lat.encounters.trace(presence, 100)
    lift_archive(game, lat, presence)
    run_record = lat.encounters.runs[noor.session.player_id]
    assert (run_record.traced, run_record.took) == (True, ['halo-contract-archive'])
    leave(game, noor, lat, presence)
    record = saved(game, noor)[HALO]
    assert (record['traced'], record['took'], record['said']) == (True, ['halo-contract-archive'], False)
    assert lat.encounters.last_run[HALO] == record['at']
    assert talk(game, noor) == 'after-run-archive'
    assert saved(game, noor)[HALO]['said'] is True
    # Once per run, and no anyone line after her known line (TL ruling 2).
    assert talk(game, noor) == USUAL


def test_a_run_ended_by_jacking_out_inside_the_core_is_saved_too(content):
    game, (noor,) = world(content)
    run(game, noor, traced=True, by='jack-out')
    assert saved(game, noor)[HALO]['traced'] is True


def test_a_second_run_in_the_same_jack_in_at_trace_100_is_traced_too(content):
    """Review 7367343765: B keeps the presence, and its threshold 100 has already fired
    for this core, so a re-entry must still count as traced."""
    game, (noor,) = world(content)
    meet(game, noor)
    lat, presence = enter_halo(game, noor)
    lat.encounters.trace(presence, 100)
    presence.room = 'entry'
    lat.encounters.leave_core(noor.session)  # B: still jacked in, trace still 100.
    assert presence.trace == 100 and saved(game, noor)[HALO]['traced'] is True
    lat.encounters.enter(noor.session, HALO, risk=True)
    lift_archive(game, lat, presence)
    leave(game, noor, lat, presence)
    record = saved(game, noor)[HALO]
    assert (record['traced'], record['took']) == (True, ['halo-contract-archive'])
    assert talk(game, noor) == 'after-run-archive'


def test_b_at_the_entry_queues_a_save(content):
    game, (noor,) = world(content)
    lat, presence = enter_halo(game, noor)
    queued = []
    game.core.characters.queue = lambda *args, **kwargs: queued.append(args[0])
    presence.room = 'entry'
    lat.encounters.leave_core(noor.session)
    assert 'save' in queued and HALO in player_of(game, noor).progress['core_runs']


def test_a_failed_lift_is_not_a_take(content):
    game, (noor,) = world(content)
    lat, presence = enter_halo(game, noor)
    lat.encounters.trace(presence, 100)
    lift_archive(game, lat, presence, error=True)
    leave(game, noor, lat, presence)
    assert saved(game, noor)[HALO]['took'] == []
    assert talk(game, noor) == 'after-run-nothing'


def test_a_committed_flip_is_a_take(content):
    game, (noor,) = world(content)
    lat, presence = enter_halo(game, noor)
    run_record = lat.encounters.runs[noor.session.player_id]
    presence.room = 'room-3'
    interlock = lat.interlock
    control = interlock.control(presence, 'back-door')
    from karst41.server.lattice.presence import Procedure
    procedure = Procedure('flip', 'back-door', game.clock.now_tick(), presence.instance,
                          lat.encounters.hit_serial(presence), control.revision,
                          interlock.check_effect(control, presence.player_id, presence.core) or '')
    interlock.complete_flip(presence, procedure)
    assert run_record.took == []  # Proposed, not committed.
    game.commit_commerce()
    game.step()
    assert run_record.took == ['back-door']


def test_a_take_that_commits_after_the_run_ended_updates_that_runs_record_and_saves(content):
    """A lift's commit is asynchronous: jack-out doesn't wait for it."""
    game, (noor,) = world(content)
    lat, presence = enter_halo(game, noor)
    lat.encounters.trace(presence, 100)
    enc = lat.encounters
    presence.room = 'room-2'
    data = next(d for d in enc.core(presence).graph.room('room-2').data if d.id == 'halo-contract-archive')
    source = lat.sources.refresh(enc.source(presence, data), data, game.clock.now_tick())
    enc.start_lift(presence, data.id, source.generation)
    while presence.procedure:
        game.step(1)  # No commit: the transfer stays in the outbox.
    assert game.core.commerce.pending
    lat.leave(noor.session)  # Jack out before the write lands; the run ends with nothing.
    assert player_of(game, noor).progress['core_runs'][HALO]['took'] == []
    game.commit_characters()
    game.commit_commerce()
    assert saved(game, noor)[HALO]['took'] == ['halo-contract-archive']
    saves = [effect for effect in game.core.characters.outbox if effect['action'] == 'save']
    assert saves and saves[-1]['player']['progress']['core_runs'][HALO]['took'] == ['halo-contract-archive']
    game.step(2)
    assert talk(game, noor) == 'after-run-archive'


def test_she_cannot_spend_the_line_while_the_runs_take_is_still_being_written(content):
    """Review 7366635151 case 2: a talk during the lift's commit window is refused
    (Commerce.settle takes one proposal at a time), so the take always lands first."""
    game, (noor,) = world(content)
    meet(game, noor)
    lat, presence = enter_halo(game, noor)
    lat.encounters.trace(presence, 100)
    enc = lat.encounters
    presence.room = 'room-2'
    data = next(d for d in enc.core(presence).graph.room('room-2').data if d.id == 'halo-contract-archive')
    source = lat.sources.refresh(enc.source(presence, data), data, game.clock.now_tick())
    enc.start_lift(presence, data.id, source.generation)
    while presence.procedure:
        game.step(1)
    lat.leave(noor.session)  # The lift's write is still pending.
    dialogue = game.core.dialogue
    zone = game.core.world.zones['sodium-tin-halo']
    vesper = next(a for a in zone.actors.values() if a.behaviour.get('template') == VESPER)
    place(game, noor, zone.id, (vesper.position[0], vesper.position[1]+1))
    assert game.core.commerce.pending
    contact = dialogue.contact(noor.session, vesper.id)
    with pytest.raises(ValueError, match='settle before talking'):
        dialogue.open(noor.session, contact, game.clock.now_tick())
    assert player_of(game, noor).progress['core_runs'][HALO]['said'] is False
    game.commit_commerce()
    assert talk(game, noor) == 'after-run-archive'


def test_the_training_core_keeps_no_record(content):
    game, (noor,) = world(content)
    lat, presence = enter_halo(game, noor)
    lat.encounters.leave_core(noor.session)  # Back to the district first.
    presence.room = None
    presence.core = presence.instance = None
    lat.encounters.runs.clear()
    player_of(game, noor).progress.pop('core_runs', None)
    training = next(cid for cid, core in game.core.characters.content.cores.items() if core.training)
    instance = lat.encounters.spawn(training, training+':'+noor.session.player_id)
    lat.encounters.instances[instance.id] = instance
    presence.core, presence.instance, presence.room = training, instance.id, instance.graph.entry
    lat.encounters.leave_core(noor.session)  # The lesson's B jacks out.
    assert lat.encounters.runs == {} and 'core_runs' not in player_of(game, noor).progress


def test_an_old_save_without_the_keys_reads_as_no_run(content):
    game, (noor,) = world(content)
    meet(game, noor)
    record = player_of(game, noor).record()
    progress = record['progress'] if isinstance(record['progress'], dict) else None
    assert progress is None or not {'core_runs', 'core_heard'} & set(progress)
    old = Player.from_record(record)
    facts = game.core.dialogue.facts(noor.session, game.core.characters.content.dialogue['vesper'])
    assert (dict(facts.core_runs), dict(facts.heard_runs)) == ({}, {})
    talker = game.core.characters.content.dialogue['vesper']
    for text in (f'core_traced {HALO}', f'core_took {HALO} nothing', f'core_took {HALO} core-credit',
                 f'core_run_recent {HALO}'):
        assert not condition(text, talker, Facts(core_runs=old.progress.get('core_runs', {}),
                                                 heard_runs=old.progress.get('core_heard', {})))
    assert talk(game, noor) == USUAL


# --- which line, and once ------------------------------------------------------

@pytest.mark.parametrize('took, line', [
    (['core-credit', 'committed-event-rumour'], 'after-run-forecast'),  # Owner's table order.
    (['halo-contract-archive', 'back-door'], 'after-run-latch'),
    (['halo-contract-archive', 'core-credit'], 'after-run-cache'),
    (['halo-contract-archive'], 'after-run-archive'),
    ([], 'after-run-nothing'),
])
def test_the_first_known_line_in_the_owners_order_wins(content, took, line):
    game, (noor,) = world(content)
    meet(game, noor)
    lat, presence = enter_halo(game, noor)
    lat.encounters.trace(presence, 100)
    lat.encounters.runs[noor.session.player_id].took.extend(took)
    leave(game, noor, lat, presence)
    assert talk(game, noor) == line


def test_an_untraced_runner_hears_the_anyone_line_once_and_nobody_is_named(content):
    game, (noor,) = world(content)
    meet(game, noor)
    run(game, noor, archive=True)
    assert talk(game, noor) == 'after-run-anyone'
    assert talk(game, noor) == USUAL


@pytest.mark.parametrize("error", [False, True])
def test_the_ring_is_only_for_the_caller_who_told_her(content, error: bool) -> None:
    game, (noor, ida) = world(content, ("Noor", "Ida"))
    meet(game, ida)
    run(game, noor, archive=True)
    assert talk(game, noor, keep_open=True) in FIRST
    dialogue = game.core.dialogue
    session = noor.session
    vesper = content.dialogue["vesper"]
    assert any(o.ref == "archive" for o in dialogue.offers(session, vesper))
    dialogue.input(session, Frame("key", {"k": "k", "t": 0}), game.clock.now_tick())
    game.commit_commerce(error=error)
    game.step()
    progress = Player.from_record(player_of(game, noor).record()).progress
    assert ("archive" in progress.get("told", {}).get("vesper", ())) != error
    assert not progress["core_runs"][HALO]["traced"]
    dialogue.close(session)
    assert talk(game, ida) == "after-run-anyone"
    assert talk(game, noor) == ("after-run-anyone" if error else "remembered-ring")
    assert talk(game, noor) == USUAL
    run(game, noor, traced=True)
    assert talk(game, noor) == "after-run-nothing"


def test_a_caller_who_never_ran_hears_about_someone_elses_run_once(content):
    game, (noor, ida) = world(content, ('Noor', 'Ida'))
    meet(game, ida)
    run(game, noor, traced=True)
    assert talk(game, ida) == 'after-run-anyone'
    assert talk(game, ida) == USUAL
    # The traced runner hears only their own line (one after-run line per run).
    meet_line = talk(game, noor)
    assert meet_line == 'after-run-nothing'
    assert talk(game, noor) == USUAL


def test_newcomer_first_then_the_anyone_line_on_the_next_open(content):
    """Presentation lead's case 1: onboarding is never lost to a rumour."""
    game, (noor, ida) = world(content, ('Noor', 'Ida'))
    run(game, noor)
    assert talk(game, ida) in FIRST
    assert talk(game, ida) == 'after-run-anyone'
    assert talk(game, ida) == USUAL


def test_a_never_met_traced_runner_hears_their_known_line_as_her_first_words(content):
    game, (noor,) = world(content)
    run(game, noor, traced=True)
    assert talk(game, noor) == 'after-run-nothing'
    assert 'vesper' in player_of(game, noor).progress['met_talkers']
    assert talk(game, noor) == USUAL


def test_a_caller_holding_her_job_gets_no_anyone_line_while_it_is_active(content):
    game, (noor, ida) = world(content, ('Noor', 'Ida'))
    meet(game, ida)
    give_job(game, ida)
    run(game, noor)
    assert talk(game, ida).startswith('job-in-hand-')
    assert talk(game, ida).startswith('job-in-hand-')


def test_a_traced_runner_with_her_job_hears_the_known_line_once_then_the_job(content):
    """Presentation lead's case 3."""
    game, (noor,) = world(content)
    meet(game, noor)
    give_job(game, noor)
    run(game, noor, traced=True, archive=True)
    assert talk(game, noor) == 'after-run-archive'
    assert talk(game, noor).startswith('job-in-hand-')
    assert talk(game, noor).startswith('job-in-hand-')


def test_the_anyone_line_lasts_1200_seconds_after_the_run_ends(content):
    assert CORE_RUN_RECENT_SECONDS == 1200
    game, (noor, ida, kai) = world(content, ('Noor', 'Ida', 'Kai'))
    meet(game, ida)
    meet(game, kai)
    run(game, noor)
    ended = game.core.lattice.encounters.last_run[HALO]
    def to(seconds: float) -> None:  # `talk` steps 0.3 s before her page opens.
        game.clock.advance(round((ended+seconds-.3-game.clock.now_utc().timestamp())*TICK_HZ))
    to(CORE_RUN_RECENT_SECONDS-1)
    assert talk(game, ida) == 'after-run-anyone'
    to(CORE_RUN_RECENT_SECONDS+1)
    assert talk(game, kai) == USUAL


def test_a_new_run_brings_a_new_line(content):
    """At most one after-run line per caller per run; each run counts again."""
    game, (noor,) = world(content)
    meet(game, noor)
    run(game, noor)
    assert talk(game, noor) == 'after-run-anyone'
    assert talk(game, noor) == USUAL
    run(game, noor, traced=True)
    assert talk(game, noor) == 'after-run-nothing'
    assert talk(game, noor) == USUAL
    run(game, noor)
    assert talk(game, noor) == 'after-run-anyone'


def test_a_failed_save_does_not_use_up_the_line(content):
    game, (noor,) = world(content)
    meet(game, noor)
    run(game, noor, traced=True)
    assert talk(game, noor, error=True) == ''
    assert saved(game, noor)[HALO]['said'] is False
    assert talk(game, noor) == 'after-run-nothing'


def test_a_line_that_never_reached_the_caller_is_restored(content):
    game, (noor,) = world(content)
    meet(game, noor)
    run(game, noor)
    game.core.dialogue.show = lambda *args: False  # The caller walked off before the commit.
    talk(game, noor)
    game.commit_commerce()
    assert 'core_heard' not in player_of(game, noor).progress
    del game.core.dialogue.show
    assert talk(game, noor) == 'after-run-anyone'


# --- content checks ------------------------------------------------------------

def test_the_six_lines_sit_where_the_presentation_lead_put_them(content):
    ids = [line.id for line in content.dialogue['vesper'].lines]
    assert ids == ['marked', 'enemy', 'after-run-forecast', 'after-run-latch', 'after-run-cache',
                   'after-run-archive', 'after-run-nothing', 'job-in-hand-0', 'job-in-hand-1',
                   'job-in-hand-2', 'job-in-hand-3',
                   # #316 G1: the night jobs' in-hand lines, one per work stage, where her job-in-hand lines sit.
                   'night-in-hand-envelope-0', 'night-in-hand-envelope-1', 'night-in-hand-ledger-0',
                   'night-in-hand-drones-0',
                   # At the counter, settle the work before an introduction or a rumour.
                   'paper-blank', 'letter-blank', 'ration-blank', 'drones-blank',
                   'paper-due', 'letter-due', 'ration-break', 'ration-due', 'drones-due',
                   'first-card', 'first', 'remembered-ring', 'after-run-anyone',
                   'own-copy', 'warm', 'paper-coat', 'paper-ration',
                   # #316 batch 3a: the two hook lines (one approved text) sit directly before first-done.
                   'first-done-hook', 'first-done-hook-forecast', 'first-done', 'wake', 'finale',
                   # #316: her Forecast offer's three sale lines, which ordinary selection never picks.
                   'forecast-plan', 'forecast-quiet', 'forecast-held',
                   'ask-ring', 'ask-name', 'ask-pen', 'archive', 'ate', 'greeting']
    lines = {line.id: line for line in content.dialogue['vesper'].lines}
    for took, lid in [*KNOWN.items(), ('nothing', 'after-run-nothing')]:
        assert lines[lid].when == (f'core_traced {HALO}', f'core_took {HALO} {took}')
    assert lines['after-run-anyone'].when == (f'core_run_recent {HALO}',)
    assert lines['remembered-ring'].when == (f'core_run_recent {HALO}', 'told vesper archive')


@pytest.mark.parametrize('text, message', [
    (f'core_took {HALO} no-such-thing', "has no data or control 'no-such-thing'"),
    ('core_traced lat-no-such-core', "'lat-no-such-core' does not exist"),
    ('core_run_recent lat-no-such-core', "'lat-no-such-core' does not exist"),
])
def test_the_validator_checks_the_core_and_its_items(text, message):
    from karst41.content.validate import validate
    tree = load_content(ROOT/'src/karst41/content')
    vesper = tree.dialogue['vesper']
    first = vesper.lines[0]
    tree.dialogue['vesper'] = replace(vesper, lines=(replace(first, when=(text,)), *vesper.lines[1:]))
    problems = [p.message for p in validate(tree)]
    assert any(message in m for m in problems), problems
