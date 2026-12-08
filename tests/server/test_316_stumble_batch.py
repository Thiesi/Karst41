"""#316 stumble batch (a) and (c): owner decisions 2026-12-08, #316 7500203438.

(a) In the night job's envelope `collect` stage and the first job's
`deliver-parcel` stage, E on Vesper performs the stage (`Stage.by_speaker`,
the carrier prototyped in fa8f6c73 and read in 7500179049). Her line is
logged once, as her speech at the commit; no page opens on that press, and
her next E opens it. The counter object `vesper` at (34,10) keeps working.
The two lines are approved word for word.

(c) The Row 3 public terminal lands the runner at `lat-sodium-row-c13`
(Spare Parts Jack), which has no note of its own; the terminal's own note
still plays on jacking in, and Old Works Edge's note one step east.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.content.schema import StageTarget
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.server.test_316_g1_night_jobs import caller_after_first_thing, log, take, wait_out_the_pace
from tests.server.test_316_g3_shutter_walk import C14, FRAGMENT, jack_in_at_row_3, logged, press, street, walk_to

ROOT = Path(__file__).parents[2]
VESPER = 'npc-vendor-sodium-tin-halo-vesper'
ENVELOPE, FIRST = 'vesper-night-envelope', 'vesper-first-thing'
TAKE_THIS = "Take this to Nurse Okafor at the Wake Hall. Don't open it, sweetheart. It's about you, and it's dull."
STILL_SEALED = 'Okafor, at the Wake Hall, sweetheart. Still sealed, I hope.'  # Owner-approved, 7500203438.
MY_PARCEL = "My parcel. That hatch sticks, doesn't it?"  # Owner-approved, 7500203438.
ROW_3_NOTE = ("If you're reading this on the Row, you're one street short, kid. Somebody keeps leaving me on "
              "terminals. I don't mind. Gets me out. //99")


@pytest.fixture(scope='module')
def content():
    return load_content(ROOT/'src/karst41/content')


def vesper_body(game):
    zone = game.core.world.zones['sodium-tin-halo']
    return next(a for a in zone.actors.values() if a.behaviour.get('template') == VESPER)


def beside_vesper(game, client):
    """Stand one tile west of Vesper's body, two or more from her counter at
    (34,10): only the speaker can take the E here."""
    place(game, client, 'sodium-tin-halo', (30, 11))
    game.commit_commerce()
    game.step(5)
    vesper = vesper_body(game)
    tile = (vesper.x-1, vesper.y)
    assert max(abs(tile[0]-34), abs(tile[1]-10)) >= 2, tile
    place(game, client, 'sodium-tin-halo', tile)
    game.commit_commerce()
    game.step(2)
    return vesper


def predicted(game, client):
    prediction = game.core.resolve_interaction(client.session, Frame('key', {'k': 'e', 't': 0}))
    assert prediction is not None
    return prediction.route.name, prediction.choice


def page_open(game, client) -> bool:
    return client.session.id in game.core.dialogue.menus


def spoken(lines, text) -> int:
    return sum(1 for line, kind in lines if kind == 'speech' and line.endswith(': '+text))


def test_a_the_two_stages_carry_the_approved_words_and_name_vesper(content):
    envelope = content.contracts[ENVELOPE].stages[0]
    parcel = next(s for s in content.contracts[FIRST].stages if s.id == 'deliver-parcel')
    assert (envelope.by_speaker, envelope.speech_by, envelope.speech) == (True, VESPER, TAKE_THIS)
    assert (parcel.by_speaker, parcel.speech_by, parcel.speech) == (True, VESPER, MY_PARCEL)
    assert {s.id for c in content.contracts.values() for s in c.stages if s.by_speaker} == {'collect', 'deliver-parcel'}
    line = next(line for line in content.dialogue['vesper'].lines if line.id == 'night-in-hand-envelope-1')
    assert line.text == STILL_SEALED


def test_a_the_validator_allows_by_speaker_only_on_a_fetch_at_a_zone_object_with_speech_by(content):
    assert not validate(content)
    template = content.contracts[ENVELOPE]
    stage = template.stages[0]
    for broken in (replace(stage, speech='', speech_by=''), replace(stage, verb='hack'),
                   replace(stage, completion='lifted')):
        edited = replace(content, contracts={**content.contracts,
                                             ENVELOPE: replace(template, stages=(broken, *template.stages[1:]))})
        assert any('by_speaker needs a fetch at a zone object with speech_by' in problem.message
                   for problem in validate(edited))


def test_386_by_speaker_is_refused_on_a_stage_that_would_channel(content):
    """#386 (7503640330, #389 review 7502112009 finding 2): a channel's finish
    re-checks reach without the speaker, so a `by_speaker` stage must be
    instant: no `seconds` and no `linked_control` (Contracts.duration). Fails
    on a09c135f: both variants validated."""
    assert not validate(content)
    template = content.contracts[ENVELOPE]
    stage = template.stages[0]
    control = StageTarget('core_control', zone=stage.target.zone, core='lat-tin-halo', control='hall-doors')
    for broken in (replace(stage, seconds=3), replace(stage, linked_control=control)):
        edited = replace(content, contracts={**content.contracts,
                                             ENVELOPE: replace(template, stages=(broken, *template.stages[1:]))})
        assert any('by_speaker needs an instant stage' in problem.message for problem in validate(edited)), broken


def test_a_beside_vesper_e_takes_the_envelope_once_and_her_next_e_opens_her_page(content):
    """Fails on 18365cd8: there E beside her (off the counter) opens her page,
    which logs the take-this line, and the stage stays at 0."""
    game, client, owner, pid = caller_after_first_thing(content)
    vesper = beside_vesper(game, client)
    iid = take(game, client, owner, pid, ENVELOPE)
    game.step(2)
    route, choice = predicted(game, client)
    assert (route, choice.kind, choice.focus.verb, choice.focus.label, choice.focus.id) == (
        'contracts', 'contract_speaker', 'take', "Vesper's envelope", vesper.id)
    before = len(client.session.log_ring)
    press(game, client, 'e', 4)
    wait_out_the_pace(game, client)
    lines = log(client)[before:]
    # Predicted = dispatched: the contract route acted, the talker didn't.
    assert owner.state.engine.instances[iid].index == 1
    assert not page_open(game, client)
    assert spoken(lines, TAKE_THIS) == 1 and sum(TAKE_THIS in text for text, _ in lines) == 1, lines
    assert lines[[i for i, (t, _) in enumerate(lines) if TAKE_THIS in t][0]+1] == ('Objective recorded.', 'system')
    assert any(game.core.commerce.items[i].template == 'story_vesper_envelope'
               for i in owner.game.players[pid].inventory)
    since = len(client.session.log_ring)
    press(game, client, 'e', 4)
    assert page_open(game, client)
    assert spoken(log(client)[since:], STILL_SEALED) == 1
    assert not any(TAKE_THIS in text for text, _ in log(client)[since:])


def test_a_the_counter_still_takes_the_envelope_with_the_line_once(content):
    game, client, owner, pid = caller_after_first_thing(content)
    place(game, client, 'sodium-tin-halo', (35, 10))
    game.commit_commerce()
    iid = take(game, client, owner, pid, ENVELOPE)
    game.step(2)
    route, choice = predicted(game, client)
    assert (route, choice.focus.verb, choice.focus.label) == ('contracts', 'take', "Vesper's envelope")
    before = len(client.session.log_ring)
    press(game, client, 'e', 4)
    wait_out_the_pace(game, client)
    assert owner.state.engine.instances[iid].index == 1
    assert sum(TAKE_THIS in text for text, _ in log(client)[before:]) == 1


def test_a_out_of_reach_vesper_is_not_a_speaker_and_perform_refuses(content):
    game, client, owner, pid = caller_after_first_thing(content)
    vesper = beside_vesper(game, client)
    iid = take(game, client, owner, pid, ENVELOPE)
    place(game, client, 'sodium-tin-halo', (vesper.x-2, vesper.y))
    game.commit_commerce()
    game.step(2)
    stage = owner.state.engine.instances[iid].stages[0]
    avatar = game.core.characters.sim.avatars[client.session.user_id]
    assert owner.actions.speaker(avatar.actor, stage.stage) is None
    prediction = game.core.resolve_interaction(client.session, Frame('key', {'k': 'e', 't': 0}))
    assert prediction is None or prediction.route.name != 'contracts'
    with pytest.raises(ValueError, match='Move next to the labelled objective'):
        owner.actions.perform(client.session, iid, stage.targets[0], speaker=True)
    assert owner.state.engine.instances[iid].index == 0


def first_job_at_the_hand_over(content):
    """The first job with Vesper on the floor, its parcel collected from the
    hatch by hand (test_first_job's manual route, spawners kept)."""
    game = HeadlessServer(content, character_state={})
    client = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'STUMBLE'})
    create(game, client, archetype=0, card='none', name='Noor')
    owner, pid = game.core.contracts, client.session.player_id
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, client, 'sodium-tin-halo', (34, 9))
    game.commit_commerce()
    proposal = owner.propose(pid, owner.offer(FIRST, pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    iid = next(i for i, j in owner.state.engine.instances.items() if j.template == FIRST)
    job = lambda: owner.state.engine.instances[iid]  # Replaced on each commit.
    place(game, client, 'terraces-blocks', (71, 25))
    owner.actions.perform(client.session, iid, job().stages[0].targets[0])
    game.commit_commerce()
    owner.actions.perform(client.session, iid, job().stages[1].targets[0])
    game.step(50)
    game.commit_commerce()
    place(game, client, 'terraces-blocks', (72, 24))
    owner.actions.perform(client.session, iid, job().stages[2].targets[0])
    game.commit_commerce()
    assert job().stages[job().index].stage.id == 'deliver-parcel'
    return game, client, owner, iid


def test_a_beside_vesper_e_hands_over_the_parcel_once_with_no_page(content):
    """Fails on 18365cd8: there E beside her (off the counter) opens her page,
    and the stage has no speech."""
    game, client, owner, iid = first_job_at_the_hand_over(content)
    vesper = beside_vesper(game, client)
    route, choice = predicted(game, client)
    assert (route, choice.kind, choice.focus.verb, choice.focus.label, choice.focus.id) == (
        'contracts', 'contract_speaker', 'hand over', "Vesper's parcel", vesper.id)
    before = len(client.session.log_ring)
    press(game, client, 'e', 4)
    wait_out_the_pace(game, client)
    lines = log(client)[before:]
    assert owner.state.engine.instances[iid].state == 'complete'
    assert not page_open(game, client)
    assert spoken(lines, MY_PARCEL) == 1 and sum(MY_PARCEL in text for text, _ in lines) == 1, lines
    assert 'Contract complete. Turn it in to get paid.' in [text for text, _ in lines]


def test_c_row_3_lands_at_spare_parts_jack_with_its_note_then_old_works_edge_east():
    """Fails on 18365cd8: Row 3 landed at the sector entrance."""
    game, caller, _ = street()
    terminal = game.core.world.zones['sodium-row'].objects['row-public-3']
    assert terminal.spec.params['cell'] == 'lat-sodium-row-c13'
    since = len(caller.session.log_ring)
    jack_in_at_row_3(game, caller)
    presence = game.core.lattice.presences[caller.session.player_id]
    assert presence.cell == 'lat-sodium-row-c13'
    assert game.core.lattice.sectors.cells['lat-sodium-row']['lat-sodium-row-c13'].access_kind == 'public'
    assert ROW_3_NOTE in logged(caller, since)
    assert C14 in game.core.lattice.sectors.cells['lat-sodium-row']['lat-sodium-row-c13'].neighbours
    since = len(caller.session.log_ring)
    walk_to(game, caller, C14)
    assert logged(caller, since)[:2] == ['You enter Old Works Edge.', FRAGMENT]


# --- the S48e board grant at Vesper (technical lead's ruling, option 1) ---------------

AROUND = [(32, 10), (33, 10), (32, 11), (34, 11), (32, 12), (33, 12), (34, 12)]  # Within one of (33,11), off the counter.


def envelope_beside(content, tile):
    """The night job taken, Vesper held at (33,11) and the caller on `tile`."""
    from tests.test_s48e_talker_reach import HALO, at
    game, client, vesper = at(content, HALO, VESPER, (33, 11), tile)
    owner, pid = game.core.contracts, client.session.player_id
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    owner.state.engine.completed.setdefault(pid, set()).add(FIRST)
    game.commit_characters()
    iid = take(game, client, owner, pid, ENVELOPE)
    game.step(2)
    return game, client, owner, iid


@pytest.mark.parametrize('tile', AROUND)
def test_a_on_every_tile_beside_vesper_e_takes_the_envelope_never_her_page(content, tile):
    """Owner's decision 7500203438: during the stage, E beside her hands over.
    Where her counter (34,10) is also in reach, its own focus takes it: the same
    stage, the same line once, no page (route and focus as P3 predicts them)."""
    game, client, owner, iid = envelope_beside(content, tile)
    route, choice = predicted(game, client)
    counter = max(abs(tile[0]-34), abs(tile[1]-10)) <= 1
    assert (route, choice.kind, choice.focus.verb, choice.focus.label) == (
        'contracts', 'contract_action' if counter else 'contract_speaker', 'take', "Vesper's envelope")
    before = len(client.session.log_ring)
    press(game, client, 'e', 4)
    wait_out_the_pace(game, client)
    assert owner.state.engine.instances[iid].index == 1 and not page_open(game, client)
    assert sum(TAKE_THIS in text for text, _ in log(client)[before:]) == 1


@pytest.mark.parametrize('tile', [(33, 12), (34, 11)], ids=['33_12', 'counter_in_reach_34_11'])
def test_a_from_33_12_and_beside_the_counter_e_hands_the_parcel_over_with_no_page(content, tile):
    """The S48e tile (33,12): with the parcel, E hands it over with no page (the
    board path is for stages without by_speaker). At (34,11) the counter's own
    focus takes it, with the same result."""
    from tests.test_s48e_board_action import carrying_the_parcel
    from tests.test_s48e_talker_reach import HALO
    game, client, iid, job = carrying_the_parcel(content, shipped=True)
    place(game, client, HALO, tile)
    game.step(2)
    route, choice = predicted(game, client)
    assert (route, choice.focus.verb, choice.focus.label) == ('contracts', 'hand over', "Vesper's parcel")
    before = len(client.session.log_ring)
    press(game, client, 'e', 4)
    wait_out_the_pace(game, client)
    assert job().state == 'complete' and not page_open(game, client)
    assert sum(MY_PARCEL in text for text, _ in log(client)[before:]) == 1


def test_a_the_board_grant_still_offers_its_action_at_vesper_for_a_stage_without_by_speaker(content):
    """S48 (S48-first-evening.md:591-603): a stage at the talker's counter is
    done from their board, for every stage without by_speaker."""
    from tests.test_s48e_board_action import actions, carrying_the_parcel
    from tests.test_s48e_talker_reach import talk
    game, client, iid, job = carrying_the_parcel(content)  # The parcel stage without by_speaker.
    assert not job().stages[job().index].stage.by_speaker
    talk(game, client)
    press(game, client, 'c', 1)
    assert actions(game, client)[0] == {'key': 'e', 'label': 'hand over'}


def test_a_a_crewmate_without_the_parcel_beside_vesper_gets_her_page_not_a_hand_over(content):
    """Automated review 7502112009 finding 1: in a two-runner crew on the first
    job, the runner who doesn't carry the bound parcel is offered no speaker
    hand-over, so E beside Vesper opens her page as before. Fails on 5f0fba09:
    the focus read "hand over Vesper's parcel" and E only toasted "Carry the
    bound Vesper's parcel from this job first."."""
    game = HeadlessServer(content, character_state={})
    a = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'A'})
    create(game, a, archetype=0, card='none', name='Noor')
    b = game.connect({'user_id': 2, 'handle': 'Ilse', 'node_name': 'B'})
    create(game, b, archetype=0, card='none', name='Ilse')
    owner, pa, pb = game.core.contracts, a.session.player_id, b.session.player_id
    for pid in (pa, pb):
        owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, a, 'sodium-tin-halo', (34, 9))
    place(game, b, 'sodium-tin-halo', (35, 9))
    game.commit_commerce()
    crews = game.core.crews
    crews.perform(a.session, 'invite', pb)
    crews.perform(b.session, 'accept', next(iter(crews.registry.invites)))
    game.step(2)
    proposal = owner.propose(pa, owner.offer(FIRST, pa, 'vesper'), (pa, pb))
    for pid in (pa, pb):
        owner.consent(proposal.id, pid)
    owner.start(proposal.id, pa)
    game.commit_commerce()
    iid = next(i for i, j in owner.state.engine.instances.items() if j.template == FIRST)
    job = lambda: owner.state.engine.instances[iid]
    place(game, a, 'terraces-blocks', (71, 25))
    owner.actions.perform(a.session, iid, job().stages[0].targets[0])
    game.commit_commerce()
    owner.actions.perform(a.session, iid, job().stages[1].targets[0])
    game.step(50)
    game.commit_commerce()
    place(game, a, 'terraces-blocks', (72, 24))
    owner.actions.perform(a.session, iid, job().stages[2].targets[0])
    game.commit_commerce()
    assert job().stages[job().index].stage.id == 'deliver-parcel'
    assert owner.actions.carried(owner.game.players[pb], iid, 'story_stuck_door_package') is None
    vesper = beside_vesper(game, b)
    prediction = game.core.resolve_interaction(b.session, Frame('key', {'k': 'e', 't': 0}))
    assert prediction is not None and prediction.choice.kind != 'contract_speaker'
    assert (prediction.choice.focus.verb, prediction.choice.focus.id) == ('talk to', vesper.id)
    press(game, b, 'e', 3)
    assert page_open(game, b) and job().state == 'active'
