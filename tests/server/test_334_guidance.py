"""#334: job guidance on the server. What, where and which way.

The presentation lead's spec (#316 7245182632) with the technical lead's
rulings (#316 7245343043). Rule 5 (visibility) has one test per clause:
the holder sees the target object and its route exits; a person is marked
only while in sight; a target in a private interior is routed only as far
as its door; hidden exits are never marked or routed.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import load_content
from karst41.server.guidance import first_hop, guide, static_glyph
from tests.character_helpers import create, place
from tests.harness import HeadlessServer
from tests.test_apartments import housing, housing_content, rent  # noqa: F401

ROOT = Path(__file__).parents[2]


@pytest.fixture
def job():
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect()
    create(game, caller, archetype=0, card='none')
    owner, pid = game.core.contracts, caller.session.player_id
    owner.game.players[pid].progress['wake_combat'] = 'skipped'
    place(game, caller, 'sodium-tin-halo', (34, 9))
    proposal = owner.propose(pid, owner.offer('vesper-first-thing', pid, 'vesper'), (pid,))
    owner.consent(proposal.id, pid)
    owner.start(proposal.id, pid)
    game.commit_commerce()
    iid = next(iid for iid, j in owner.state.engine.instances.items() if j.template == 'vesper-first-thing')
    return game, caller, owner, iid


def objective(game, caller):
    game.step(2)
    return game.core.characters.sim.views[caller.session.id].previous['body']['objective']


def exits_to(game, zone, target):
    """The marks toward `target`, each with its static glyph (#316 batch 3a, 2a)."""
    world = game.core.world
    tiles = sorted(list(ex.tile) for ex in world.zones[zone].template.meta.exits if ex.target_zone == target)
    return [[*tile, glyph] if (glyph := static_glyph(world, zone, tuple(tile))) else tile for tile in tiles]


def test_334_the_crew_beacon_and_job_guidance_share_one_route_search(job):
    game, *_ = job
    crews, content = game.core.crews, game.core.world.content
    for source in content.zones:
        for destination in content.zones:
            hop = first_hop(content, source, destination)
            assert crews.direction(source, destination) == (content.zones[hop].meta.name if hop else 'elsewhere')


@pytest.mark.parametrize('zone, tile, place_name, route, toward', [
    ('sodium-tin-halo', (34, 9), 'Block Street', 'Sodium Row', 'sodium-row'),
    ('sodium-row', (40, 12), 'Block Street', 'Meridian Plaza', 'core-plaza'),
    ('core-plaza', (40, 10), 'Block Street', 'Block Street', 'terraces-blocks'),
])
def test_334_away_from_the_target_the_step_says_where_and_which_way(job, zone, tile, place_name, route, toward):
    game, caller, *_ = job
    place(game, caller, zone, tile)
    seen = objective(game, caller)
    assert (seen['next_action'], seen['place'], seen['route']) == ('Check the parcel hatch', place_name, route)
    assert seen['marks'] == exits_to(game, zone, toward) and seen['approach'] == []
    assert seen['progress'] == ''  # One target: no 0/1 (spec).


def test_334_in_the_targets_zone_the_target_is_marked_and_beside_it_the_ways_show(job):
    game, caller, owner, iid = job
    hatch = [*game.core.world.zones['terraces-blocks'].objects['stairwell-c-parcel-hatch'].spec.tile, '+']  # 2a: closed door.
    place(game, caller, 'terraces-blocks', (40, 20))
    seen = objective(game, caller)
    assert (seen['place'], seen['route'], seen['marks'], seen['approach']) == ('', '', [hatch], [])
    place(game, caller, 'terraces-blocks', (71, 25))  # On the loan terminal, beside the hatch.
    owner.actions.perform(caller.session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    game.commit_commerce()
    seen = objective(game, caller)
    assert seen['next_action'] == 'Release the parcel hatch'
    assert seen['approach'] == [{'key': 'E', 'label': 'by hand', 'seconds': 5, 'cost': ''},
                                {'key': 'J', 'label': 'loan terminal', 'seconds': 3, 'cost': ''}]  # Frame D.
    assert seen['cost'].startswith('5s ') and seen['marks'] == [hatch]


def released_from(game, caller, owner, iid, tile):
    place(game, caller, 'terraces-blocks', tile)
    owner.actions.perform(caller.session, iid, owner.state.engine.instances[iid].stages[0].targets[0])
    game.commit_commerce()
    game.step(2)
    return game.core.characters.sim.views[caller.session.id].previous['body']


def test_336_j_shows_only_where_a_jack_is_available(job):
    # The presentation lead's capture review on #336 (7276013830): at (73,25)
    # the loan terminal (71,25) is two tiles off, so J does nothing there.
    from karst41.door.chrome import focus_hint
    game, caller, owner, iid = job
    body = released_from(game, caller, owner, iid, (73, 25))
    assert body['jack_focus'] is None
    assert body['objective']['approach'] == [{'key': 'E', 'label': 'by hand', 'seconds': 5, 'cost': ''}]
    context = [(f"E {body['focus']['verb']}", body['focus']['label'])] if body.get('focus') else []
    row = focus_hint(body['hint'], 78, context, body['objective'])
    assert row.startswith('Next: Release the parcel hatch  E by hand 5s') and 'J ' not in row, row
    place(game, caller, 'terraces-blocks', (71, 25))
    game.step(2)
    body = game.core.characters.sim.views[caller.session.id].previous['body']
    assert body['jack_focus'] and [w['key'] for w in body['objective']['approach']] == ['E', 'J']


def test_336_a_carried_terminal_offers_j_through_the_same_jack_test(job):
    from karst41.content.schema import ObjectSpec
    from karst41.server.world.zone import ObjectState
    game, caller, owner, iid = job
    lattice = game.core.lattice
    carried = lambda actor, target: ObjectState(ObjectSpec('test-drone', actor.position, 'terminal', {}))
    lattice.mobile_terminal = carried
    body = released_from(game, caller, owner, iid, (73, 25))
    assert [w['key'] for w in body['objective']['approach']] == ['E', 'J']


def test_334_rule_5_the_holder_sees_the_target_object_and_route_exits_out_of_sight(job):
    game, caller, *_ = job
    place(game, caller, 'terraces-blocks', (40, 20))
    game.step(2)
    body = game.core.characters.sim.views[caller.session.id].previous['body']
    hatch = game.core.world.zones['terraces-blocks'].objects['stairwell-c-parcel-hatch'].spec.tile
    assert 'stairwell-c-parcel-hatch' not in {o['id'] for o in body['objects']}  # Not in sight...
    assert body['objective']['marks'] == [[*hatch, '+']]  # ...but marked for the job's holder.
    place(game, caller, 'sodium-tin-halo', (34, 9))
    game.step(2)
    body = game.core.characters.sim.views[caller.session.id].previous['body']
    assert body['objective']['marks'] == exits_to(game, 'sodium-tin-halo', 'sodium-row')


def test_334_rule_5_a_person_is_marked_only_while_in_sight(job):
    game, caller, *_ = job
    world = game.core.world
    place(game, caller, 'sodium-tin-halo', (34, 9))
    actor = world.actors[caller.session.player_id]
    assert guide(world, actor, 'sodium-tin-halo', (40, 10), person=True, seen=False).marks == ()
    assert guide(world, actor, 'sodium-tin-halo', (40, 10), person=True, seen=True).marks == ((40, 10),)
    assert guide(world, actor, 'sodium-tin-halo', (40, 10)).marks == ((40, 10),)  # An object needn't be seen.


def test_334_rule_5_a_person_out_of_sight_elsewhere_is_routed_to_the_stage_zone_not_their_live_one(job):
    # Head review on #336 (7272982635): an unseen person in another zone
    # must not give away the zone they are in now.
    from types import SimpleNamespace
    from unittest import mock
    game, caller, owner, iid = job
    world = game.core.world
    place(game, caller, 'sodium-tin-halo', (34, 9))
    actor = world.actors[caller.session.player_id]
    instance = owner.state.engine.instances[iid]
    courier = SimpleNamespace(id='courier', zone='core-plaza', position=(40, 10))
    target = SimpleNamespace(kind='npc', zone='terraces-blocks', object=None, tile=None)
    world.actors['courier'] = courier
    try:
        owner.scenes.unit = lambda *_: 'courier'
        fake = SimpleNamespace(targets=[target], counts={})
        with mock.patch('karst41.server.contracts.engine.target_key', lambda t: 'courier'):
            unseen = owner.guide(instance, fake, actor, {'actors': []})
            seen_body = {'actors': [{'id': 'courier'}]}
            assert (unseen.place, unseen.route) == ('Block Street', 'Sodium Row')  # The stage's zone.
            assert unseen.place != world.content.zones['core-plaza'].meta.name
            assert owner.guide(instance, fake, actor, seen_body).place == world.content.zones['core-plaza'].meta.name
    finally:
        del world.actors['courier']
        del owner.scenes.unit


def test_334_rule_5_a_private_interior_is_routed_only_to_its_door(housing):  # noqa: F811
    game, resident, outsider = housing
    apartments, _, unit = rent(game, resident)
    world = game.core.world
    actor = world.actors[outsider.session.player_id]
    place(game, outsider, unit.zone, world.free_tile(unit.zone, (6, 8), actor))
    inside = unit.tile(unit.room.meta.spawn)
    door = world.zones[unit.zone].objects[unit.door].spec.tile
    seen = guide(world, actor, unit.zone, inside)
    assert seen.marks == (tuple(door),) and not seen.beside
    home = world.actors[resident.session.player_id]
    assert guide(world, home, unit.zone, inside).marks == (inside,)  # The resident is marked in.


def test_334_rule_5_hidden_exits_are_never_routed_or_marked(job):
    game, caller, *_ = job
    world = game.core.world
    content = world.content
    halo = content.zones['sodium-tin-halo']
    hidden = tuple(replace(ex, hidden=True) for ex in halo.meta.exits)
    content.zones['sodium-tin-halo'] = replace(halo, meta=replace(halo.meta, exits=hidden))
    world.zones['sodium-tin-halo'].template = content.zones['sodium-tin-halo']
    place(game, caller, 'sodium-tin-halo', (34, 9))
    assert first_hop(content, 'sodium-tin-halo', 'terraces-blocks') is None
    seen = guide(world, world.actors[caller.session.player_id], 'terraces-blocks', (72, 24))
    assert (seen.route, seen.marks) == ('', ())
    assert seen.place == 'Block Street'  # Still says where; no way is known.


def test_334_ways_keys_and_seconds_come_from_the_engine_labels_from_content(job):
    game, caller, owner, iid = job
    pid = caller.session.player_id
    release = owner.content.contracts['vesper-first-thing'].stages[1]
    assert release.ways == {'E': 'by hand', 'J': 'loan terminal'}
    bare = replace(release, ways={})
    place(game, caller, 'terraces-blocks', (71, 25))  # A jack in reach (#336 7276013830).
    assert [(w['key'], w['label']) for w in owner.approach(pid, bare)] == [('E', 'by hand'), ('J', 'jack in')]
    alone = replace(bare, linked_control=None)
    assert owner.approach(pid, alone) == [{'key': 'E', 'label': 'by hand', 'seconds': 5, 'cost': ''}]
    assert owner.approach(pid, replace(alone, seconds=0)) == []  # Nothing to say: the row's E key stays.
    restrain = replace(alone, verb='clear', resolution='subdue', target=replace(alone.target, kind='npc'))
    [way] = owner.approach(pid, restrain)
    assert way['cost'].endswith(' shock') and way['seconds'] > 0  # A real cost joins its way.
    lattice = replace(alone, target=replace(alone.target, kind='core_room'))
    assert owner.approach(pid, lattice) == []


def test_334_the_validator_refuses_a_way_the_stage_does_not_offer():
    from karst41.content.validate import validate
    content = load_content(ROOT/'src/karst41/content')
    template = content.contracts['vesper-first-thing']
    check = template.stages[0]  # No linked control.
    stages = (replace(check, ways={'J': 'loan terminal'}), *template.stages[1:])
    content.contracts['vesper-first-thing'] = replace(template, stages=stages)
    problems = [p.message for p in validate(content)]
    assert any("way 'J' is not offered" in m for m in problems), problems


@pytest.mark.parametrize('zone, tile, toward', [('vatside-clinics', None, 'core-plaza'),
                                                ('core-plaza', (40, 10), 'sodium-row'),
                                                ('sodium-row', (40, 12), 'sodium-tin-halo')])
def test_334_the_errand_marks_its_way_with_the_same_route_search(zone, tile, toward):
    content = load_content(ROOT/'src/karst41/content')
    content.zones = {k: replace(z, meta=replace(z.meta, spawners=())) for k, z in content.zones.items()}
    game = HeadlessServer(content, character_state={})
    caller = game.connect()
    create(game, caller, archetype=0, card='none')
    player = game.core.contracts.game.players[caller.session.player_id]
    player.progress['errand'] = True
    place(game, caller, zone, tile or game.core.world.zones[zone].template.meta.spawn)
    game.step(2)
    body = game.core.characters.sim.views[caller.session.id].previous['body']
    assert body['lesson']['marks'] == exits_to(game, zone, toward)
    assert body['lesson']['text'].startswith('Card:')  # The text is as written.
