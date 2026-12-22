"""#364 item 1: a completed job keeps guiding until it is turned in.

The technical lead's ruling (#364 7386203692): while a job is `complete`
and not yet turned in, the view still carries an objective. Its
`next_action` is the contract panel's own turn-in text, from the same
function. In the Lattice, JOB shows that row with no map mark. In a zone
view, the turn-in place is guided with #334's route and marks.

One completion line goes in the log at the commit, once per job. It is the
presentation lead's chrome (7386705481), accepted in 7386837000:
"Contract complete. Turn it in to get paid." It is sent with
confirmation=True to each participant who can still turn the job in, and
it carries no destination.

The route target is the engineer's proposal, accepted on #364, with rule 1
following the text (7395432426). It marks only boards in places the
turn-in text names: the Tin Halo's or the giver's own for an ordinary job,
the giver's own only for a story or service job. In the text's order:
1. the nearest such board in the player's zone;
2. else the zone of the first place the text names, with no tile;
3. else no route, only the text row.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.server.paced import reading_ticks
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.harness import HeadlessServer

ROOT = Path(__file__).parents[2]
HACK = 'vesper-local-hack'
COMPLETE = 'Contract complete. Turn it in to get paid.'
TURN_IN = "return to the Tin Halo or Vesper's board"
DRAWS = {'r-entry': 'o-364-1', 'r-foyer': 'o-364-5'}  # Offer ids that draw each room (seeded by the id).


def runner(oid: str, template: str = HACK, edit=None) -> SimpleNamespace:
    """Noor, at the Tin Halo's board, holding `template` from offer `oid`."""
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    if edit:
        edit(content)
    game = HeadlessServer(content, character_state={})
    caller = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'S364'})
    create(game, caller, archetype=0, card='none', name='Noor')
    pid = caller.session.player_id
    owner = game.core.contracts
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, caller, 'sodium-tin-halo', (10, 14))
    game.step(3)
    engine = owner.state.engine
    proposal = owner.propose(pid, engine.offer(engine.templates[template], oid, owner.now()+3600), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    [instance] = [job for job in owner.state.engine.instances.values() if job.template == template]
    game.frames_for(caller)
    return SimpleNamespace(content=content, game=game, caller=caller, owner=owner, pid=pid, iid=instance.id)


def jack_in(run: SimpleNamespace) -> Any:
    act(run.game, run.caller, Frame('key', {'k': 'j', 't': 0}))
    run.game.step(20)
    run.game.commit_commerce()
    return run.game.core.lattice.presences[run.pid]


def complete_hack(run: SimpleNamespace, room: str) -> None:
    """Into the Civic Ledger, and on to `room` when it isn't the entry (the room-move path)."""
    lat = run.game.core.lattice
    presence = jack_in(run)
    presence.sector, presence.cell = 'lat-core', 'lat-core-c14'
    lat.encounters.enter(run.caller.session, 'lat-civic-ledger', risk=True)
    run.game.step(3)
    run.game.commit_commerce()
    if room != 'r-entry':
        presence.room = room
        run.owner.entered(presence)
        run.game.step(1)
        run.game.commit_commerce()
    run.game.step(2)
    assert job(run).state == 'complete'


def job(run: SimpleNamespace) -> Any:
    return run.owner.state.engine.instances[run.iid]


def lattice_view(run: SimpleNamespace) -> dict[str, Any]:
    lat = run.game.core.lattice
    presence = lat.presences[run.pid]
    return lat.encounters.view(run.caller.session, presence, lat.view(run.caller.session, presence))[1]


def zone_body(run: SimpleNamespace) -> dict[str, Any]:
    """The next full zone view (the jack-out's return transition may hold it a few ticks)."""
    run.caller.session.needs_full_view = True
    for _ in range(40):
        run.game.step(1)
        bodies = [f.data['body'] for f in run.game.frames_for(run.caller)
                  if f.type == 'view' and f.data.get('kind') == 'zone']
        if bodies:
            return bodies[-1]
    raise AssertionError('no zone view')


def jack_out(run: SimpleNamespace) -> None:
    act(run.game, run.caller, Frame('key', {'k': 'j', 't': 0}))
    for _ in range(60):  # The escape walks back from a deeper room first.
        run.game.step(5)
        run.game.commit_commerce()
        if run.pid not in run.game.core.lattice.presences:
            return
    raise AssertionError('the jack-out never finished')


def logged(run: SimpleNamespace) -> list[str]:
    return [line['text'] for line in run.caller.session.log_ring]


# --- the objective stays until the turn-in ----------------------------------

@pytest.mark.parametrize('room', sorted(DRAWS))
def test_a_completed_job_keeps_an_objective_pointing_at_the_turn_in(room):
    run = runner(DRAWS[room])
    complete_hack(run, room)
    objective = lattice_view(run).get('objective')
    assert objective and objective['next_action'] == TURN_IN, objective
    assert 'target_mark' not in objective  # The Lattice draws no mark for a turn-in.
    jack_out(run)
    objective = zone_body(run).get('objective')
    assert objective and objective['next_action'] == TURN_IN, objective


def test_the_objective_text_is_the_panels_own():
    run = runner(DRAWS['r-entry'])
    complete_hack(run, 'r-entry')
    panels = run.owner.panels
    assert panels.turn_in(job(run)) == TURN_IN  # One function for the panel's Next line and the HUD.


def without_receipt(content: Any) -> None:
    """Keep the original timing check for a job with no paced beat."""
    for name in (HACK, 'vesper-local-survey'):
        job = content.contracts[name]
        content.contracts[name] = replace(job, post_route=False, stages=(
            replace(job.stages[0], receipt_line=''),))


@pytest.mark.parametrize('edit', [None, without_receipt])
@pytest.mark.parametrize('room', sorted(DRAWS))
def test_the_completion_line_comes_once(room, edit):
    run = runner(DRAWS[room], edit=edit)
    complete_hack(run, room)
    run.game.step(10)
    run.game.commit_commerce()
    if edit is None:
        receipt = job(run).stages[-1].stage.receipt_line
        assert logged(run).count(receipt) == 1 and COMPLETE not in logged(run)
        run.game.step(reading_ticks(receipt))
    assert logged(run).count(COMPLETE) == 1, logged(run)
    jack_out(run)
    zone_body(run)
    assert logged(run).count(COMPLETE) == 1


def test_after_the_turn_in_the_objective_is_gone():
    run = runner(DRAWS['r-entry'])
    complete_hack(run, 'r-entry')
    jack_out(run)
    run.owner.claim(run.iid, run.pid)
    run.game.step(2)
    run.game.commit_commerce()
    assert job(run).state == 'turned_in'
    assert not zone_body(run).get('objective')
    assert logged(run).count(COMPLETE) == 1


def test_a_withdrawn_participant_gets_no_turn_in_objective():
    run = runner(DRAWS['r-entry'])
    complete_hack(run, 'r-entry')
    jack_out(run)
    job(run).withdrawn.add(run.pid)  # As a withdrawal leaves it for one who left a crew job.
    assert not zone_body(run).get('objective')


# --- the route (the engineer's proposal, accepted on #364) -------------------

def test_in_the_tin_halo_the_route_marks_the_nearer_of_its_two_boards():
    run = runner(DRAWS['r-entry'])
    complete_hack(run, 'r-entry')
    jack_out(run)
    halo = run.game.core.world.zones['sodium-tin-halo']
    actor = run.game.core.world.actors[run.pid]
    boards = {oid: halo.objects[oid].spec.tile for oid in ('halo-contract-board', 'vesper')}
    near = min(boards, key=lambda oid: max(abs(boards[oid][0]-actor.position[0]), abs(boards[oid][1]-actor.position[1])))
    objective = zone_body(run)['objective']
    assert actor.zone == 'sodium-tin-halo'
    tiles = [mark[:2] for mark in objective['marks']]  # #316 batch 3a (2a): a mark may carry its static glyph.
    assert [list(boards[near])] == [tile for tile in tiles if tile == list(boards[near])], objective
    assert list(boards[{'halo-contract-board': 'vesper', 'vesper': 'halo-contract-board'}[near]]) not in tiles


def test_from_another_zone_the_route_leads_to_the_tin_halo():
    run = runner(DRAWS['r-entry'])
    complete_hack(run, 'r-entry')
    jack_out(run)
    place(run.game, run.caller, 'sodium-row', run.content.zones['sodium-row'].meta.spawn)
    run.game.commit_commerce()
    objective = zone_body(run)['objective']
    assert objective['next_action'] == TURN_IN
    assert objective['route'], objective  # #334's route toward sodium-tin-halo.
    from karst41.server.guidance import guide
    expected = guide(run.game.core.world, run.game.core.world.actors[run.pid], 'sodium-tin-halo', None)
    assert (objective['place'], objective['route'], objective['marks']) == (
        expected.place, expected.route, expected.mark_list())


def halvard_story(content) -> None:
    """A story job from a giver with no board object (Halvard's are season 1, so a test copy)."""
    content.contracts[HACK] = replace(content.contracts[HACK], story=True, giver='halvard')


@pytest.mark.parametrize('zone', ['sodium-tin-halo', 'sodium-row'])
def test_a_story_job_from_a_giver_with_no_board_gets_the_text_row_only(zone):
    """In every zone, the Tin Halo included: its boards take the job at the
    counter (`takes_turnin`), but the row names only Halvard's board (7395432426)."""
    run = runner(DRAWS['r-entry'], edit=halvard_story)
    assert not any(obj.spec.params.get('contract_handler') == 'halvard'
                   for zone_ in run.game.core.world.zones.values() for obj in zone_.objects.values())
    instance = job(run)
    instance.index, instance.state = len(instance.stages), 'complete'  # Its stages taken as done.
    instance.contributions.add(run.pid)
    if zone != 'sodium-tin-halo':
        place(run.game, run.caller, zone, run.content.zones[zone].meta.spawn)
        run.game.commit_commerce()
    assert run.game.core.world.actors[run.pid].zone == zone
    objective = zone_body(run)['objective']
    assert objective['next_action'] == 'return to ' + run.owner.panels.board_of('halvard')
    assert not objective.get('route') and not objective.get('marks'), objective


@pytest.mark.parametrize('edit', [None, without_receipt])
def test_on_an_action_job_the_line_follows_objective_recorded(edit):
    """The presentation lead's build note (7386705481): on an action job's last
    stage, "Objective recorded." then this line, so the status row keeps it."""
    run = runner('o-364-survey', 'vesper-local-survey', edit=edit)
    zone = run.game.core.world.zones['vatside-clinics']
    tile = zone.objects['clinic-public-west'].spec.tile
    beside = next((tile[0]+dx, tile[1]+dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                  if (dx, dy) != (0, 0) and zone.passable((tile[0]+dx, tile[1]+dy)))
    place(run.game, run.caller, 'vatside-clinics', beside)
    run.game.commit_commerce()
    act(run.game, run.caller, Frame('key', {'k': 'e', 't': 0}))
    for _ in range(40):
        run.game.step(5)
        run.game.commit_commerce()
        if job(run).state == 'complete':
            break
    run.game.step(2)
    run.game.commit_commerce()
    lines = logged(run)
    assert job(run).state == 'complete', lines
    if edit is None:
        receipt = job(run).stages[-1].stage.receipt_line
        assert lines.count(receipt) == 1 and 'Objective recorded.' not in lines and COMPLETE not in lines
        run.game.step(reading_ticks(receipt))
        assert logged(run).count('Objective recorded.') == 1 and COMPLETE not in logged(run)
        run.game.step(reading_ticks('Objective recorded.'))
        lines = logged(run)
        assert lines.index(receipt) < lines.index('Objective recorded.')
    assert lines.count(COMPLETE) == 1 and lines.index('Objective recorded.') < lines.index(COMPLETE), lines
    assert zone_body(run)['objective']['next_action'] == TURN_IN


# --- who is guided: the claim's eligible set (review 7396851204, ruling 7396912409) --

def survey_all(game, caller, instance_id: str) -> None:
    """E on each target of the job's first stage, in turn, by `caller`."""
    owner = game.core.contracts
    for target in owner.state.engine.instances[instance_id].stages[0].targets:
        zone = game.core.world.zones[target.zone]
        tile = zone.objects[target.object].spec.tile
        beside = next((tile[0]+dx, tile[1]+dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                      if (dx, dy) != (0, 0) and zone.passable((tile[0]+dx, tile[1]+dy)))
        place(game, caller, target.zone, beside)
        game.commit_commerce()
        act(game, caller, Frame('key', {'k': 'e', 't': 0}))
        for _ in range(20):
            game.step(5)
            game.commit_commerce()


def test_a_crew_member_who_did_not_contribute_gets_neither_the_line_nor_the_objective():
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    noor = game.connect({'user_id': 1, 'handle': 'Noor', 'node_name': 'A'})
    create(game, noor, archetype=0, card='none', name='Noor')
    kit = game.connect({'user_id': 2, 'handle': 'Kit', 'node_name': 'B'})
    create(game, kit, archetype=0, card='none', name='Kit')
    owner, crews = game.core.contracts, game.core.crews
    a, b = noor.session.player_id, kit.session.player_id
    for pid in (a, b):
        owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, noor, 'sodium-tin-halo', (10, 14))
    place(game, kit, 'sodium-tin-halo', (12, 14))
    game.step(3)
    crews.perform(noor.session, 'invite', b)
    crews.perform(kit.session, 'accept', next(i for i in crews.registry.invites.values() if i.target == b).id)
    game.commit_characters()
    engine = owner.state.engine
    proposal = owner.propose(a, engine.offer(engine.templates['vesper-local-survey'], 'o-364-crew', owner.now()+3600), (a, b))
    owner.consent(proposal.id, a)
    owner.consent(proposal.id, b)
    owner.start(proposal.id, a)
    game.commit_commerce()
    [iid] = list(owner.state.engine.instances)
    survey_all(game, noor, iid)
    instance = owner.state.engine.instances[iid]
    assert instance.state == 'complete' and instance.contributions == {a}  # Kit stayed in the Halo.
    texts = lambda caller: [line['text'] for line in caller.session.log_ring]
    assert texts(noor).count(COMPLETE) == 1 and COMPLETE not in texts(kit)
    assert [j.id for j in owner.turnin_jobs(a)] == [iid] and list(owner.turnin_jobs(b)) == []


def story_survey(content) -> None:
    content.contracts['vesper-local-survey'] = replace(content.contracts['vesper-local-survey'], story=True)


def test_a_story_helper_gets_neither_the_line_nor_the_objective():
    run = runner('o-364-helper', 'vesper-local-survey', edit=story_survey)
    run.owner.state.engine.completed.setdefault(run.pid, set()).add('vesper-local-survey')  # A replay: a helper.
    assert run.owner.state.engine.helper(job(run), job(run).roster[0])
    survey_all(run.game, run.caller, run.iid)
    assert job(run).state == 'complete'
    assert COMPLETE not in logged(run)
    assert not zone_body(run).get('objective')


def wardens_story(content) -> None:
    """A story job whose giver's board is in another zone (core-precinct)."""
    content.contracts['vesper-local-fetch'] = replace(content.contracts['vesper-local-fetch'], story=True, giver='wardens')


def test_with_two_completed_jobs_the_hud_prefers_one_with_a_board_here():
    run = runner('o-364-wardens', 'vesper-local-fetch', edit=wardens_story)  # Held first: first in order.
    owner, engine = run.owner, run.owner.state.engine
    proposal = owner.propose(run.pid, engine.offer(engine.templates[HACK], DRAWS['r-entry'], owner.now()+3600), (run.pid,))
    owner.consent(proposal.id, run.pid)
    owner.start(proposal.id, run.pid)
    run.game.commit_commerce()
    jobs = list(owner.state.engine.instances.values())
    assert [j.template for j in jobs] == ['vesper-local-fetch', HACK]
    for instance in jobs:
        instance.index, instance.state = len(instance.stages), 'complete'
        instance.contributions.add(run.pid)
    assert run.game.core.world.actors[run.pid].zone == 'sodium-tin-halo'
    objective = zone_body(run)['objective']
    assert objective['next_action'] == TURN_IN, objective  # Not "return to Wardens' board".
    halo = run.game.core.world.zones['sodium-tin-halo']
    assert list(halo.objects['halo-contract-board'].spec.tile) in [mark[:2] for mark in objective['marks']]
