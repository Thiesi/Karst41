"""Game 9.3: actual lift/control receipts advance frozen mission state."""

from dataclasses import replace

import pytest

from karst41.content.schema import Allocation, DataSpec, Effect, EvidenceRecord, Stage, StageTarget
from tests.contracts.test_engine import template
from karst41.server.protocol import Frame
from tests.character_helpers import act
from tests.lattice.test_engine import runners, intent, jack
from tests.lattice.test_encounters import enter
from tests.lattice.test_interlock import flip, control_room


def accept(game, caller, stages, evidence=()):
    owner = game.core.contracts
    job = template('network', story=True, stages=stages, evidence_assets=evidence)
    owner.content.contracts[job.id] = job
    owner.state.engine.templates[job.id] = job
    draft = owner.state.fork()
    instance = draft.engine.accept(draft.engine.story_offer(job.id, caller.session.player_id),
                                  (owner.participant(caller.session.player_id),), owner.now())
    owner.write(draft)
    game.commit_commerce()
    return owner, instance.id


def inspect(game, caller):
    game.core.lattice.encounters.menus.pop(caller.session.id, None)
    act(game, caller, Frame('key', {'k': 'e', 't': 0}))


def test_game_9_1_network_survey_inspects_three_actual_distinct_cells_atomically(runners):
    game, caller, _, _ = runners
    presence = jack(game, caller)
    cells = list(game.core.lattice.sectors.cells[presence.sector])[:3]
    targets = tuple(StageTarget('cell', sector=presence.sector, cell=cell) for cell in cells)
    stage = Stage('inspect', 'survey', targets[0], 'inspect', 'observed', 'fixture:cells',
                  quantity=3, target_pool=targets[1:])
    owner, iid = accept(game, caller, (stage,))
    assert not owner.state.engine.instances[iid].stages[0].counts
    # Fixture positioning isolates inspection; ordinary navigation has S13 coverage.
    presence.cell = cells[0]
    inspect(game, caller)
    game.commit_commerce(error=True)
    assert not owner.state.engine.instances[iid].stages[0].counts
    for index, cell in enumerate(cells):
        presence.cell = cell
        lat = game.core.lattice
        session = caller.session
        entry = lat.sectors.cells[presence.sector][cell]
        if index == 1:  # Fail on the uplink, too. The retry stays here.
            inspect(game, caller)
            assert game.commit_commerce(error=True)
            assert not presence.destination
        key = Frame('key', {'k': 'e', 't': 0})
        assert lat.interaction(session, key).kind == 'survey'
        _, view = lat.encounters.view(session, presence, lat.view(session, presence))
        assert view['survey_key'] == 'E' and 'E record' in view['hint']
        inspect(game, caller)
        assert not presence.destination
        assert sum(owner.state.engine.instances[iid].stages[0].counts.values()) == index
        assert game.commit_commerce()
        assert sum(owner.state.engine.instances[iid].stages[0].counts.values()) == index+1
        _, done = lat.encounters.view(session, presence, lat.view(session, presence))
        assert 'survey_key' not in done
        inspect(game, caller)
        game.commit_commerce()
        assert sum(owner.state.engine.instances[iid].stages[0].counts.values()) == index+1
        if index == 0:
            # Plaza Exchange has a phone. A failed survey leaves E for
            # the retry. Only the next E after recording can make a call.
            call = owner.dialogue.menus[caller.session.id]
            assert call.contact.talker == 'plaza-operator'
            assert call.contact.lattice and not presence.destination
            act(game, caller, Frame('key', {'k': 'escape', 't': 0}))
            assert caller.session.id not in owner.dialogue.menus
        else:
            assert presence.destination == (entry.uplink.sector, entry.uplink.cell)
            # Finish with this stop before placing the next one.
            act(game, caller, Frame('key', {'k': 'escape', 't': 0}))
            assert not presence.destination and presence.cell == cell
    assert owner.state.engine.instances[iid].state == 'complete'
    assert presence.procedure is None


def test_game_9_1_core_inspection_uses_actual_room_and_not_a_caller_supplied_target(runners):
    game, caller, _, _ = runners
    presence = enter(game, caller, 'lat-civic-ledger')
    stage = Stage('inspect', 'survey', StageTarget('core_room', core=presence.core, room=presence.room),
                  'inspect', 'recorded', 'fixture:room')
    owner, iid = accept(game, caller, (stage,))
    inspect(game, caller)
    assert owner.state.engine.instances[iid].state == 'active'
    game.commit_commerce()
    assert owner.state.engine.instances[iid].state == 'complete'


def test_game_9_3_actual_control_and_contract_progress_commit_or_rollback_together(runners) -> None:
    game, caller, other, outsider = runners
    presence = enter(game, caller, 'lat-civic-ledger')
    spec = control_room(game, presence)
    stage = Stage('flip', 'hack', StageTarget('core_control', core=presence.core, control=spec.id),
                  'flip', 'flipped', 'fixture:flip')
    owner, iid = accept(game, caller, (stage,))
    flip(game, caller)
    effect = game.core.commerce.outbox[0]
    assert effect['interlock_state'] and effect['contracts_state']['engine']['instances'][iid]['state'] == 'complete'
    game.commit_commerce(error=True)
    assert owner.state.engine.instances[iid].state == 'active'
    flip(game, caller)
    game.commit_commerce()
    assert owner.state.engine.instances[iid].state == 'complete'


def test_game_9_3_mission_lift_binds_before_stacking_and_never_consumes_public_stock(runners) -> None:
    game, caller, _, _ = runners
    content = game.core.loop.content
    core = content.cores['lat-civic-ledger']
    data = DataSpec('fixture-rations', 'item', 0, asset='con_kestrel_ration', amount=2, scope='mission')
    rooms = tuple(replace(room, data=(*room.data, data)) if room.id == core.entry else room for room in core.rooms)
    content.cores[core.id] = replace(core, rooms=rooms)
    presence = enter(game, caller, core.id)
    stage = Stage('lift', 'hack', StageTarget('core_room', core=core.id, room=core.entry, data=data.id),
                  'lift', 'lifted', 'fixture:rations')
    owner, iid = accept(game, caller, (stage,))
    player = owner.game.players[presence.player_id]
    public = {key: item.stack for key, item in owner.commerce.items.items()
              if item.owner == player.id and item.template == data.asset and not item.bound}
    assert public
    encounters = game.core.lattice.encounters
    key = encounters.source(presence, data)
    source = game.core.lattice.sources.refresh(key, data, game.clock.now_tick())
    intent(game, caller, 'lat.lift', target=data.id, generation=source.generation)
    game.step(presence.procedure.until-game.clock.now_tick())
    game.commit_commerce()
    supplied = [item for item in owner.commerce.items.values() if item.mission == iid]
    assert sum(item.stack for item in supplied) == 2
    assert all(item.bound and item.owner == player.id for item in supplied)
    assert {key: owner.commerce.items[key].stack for key in public} == public
    draft = owner.state.fork()
    owner.withdraw(draft, iid, player.id)
    owner.write(draft)
    game.commit_commerce()
    assert not any(item.mission == iid for item in owner.commerce.items.values())
    assert {key: owner.commerce.items[key].stack for key in public} == public


def test_game_9_3_mission_lift_is_scoped_to_exact_room_data_and_joins_evidence_atomically(runners) -> None:
    game, caller, other, outsider = runners
    core = game.core.loop.content.cores['lat-civic-ledger']
    data = DataSpec('fixture-evidence', 'evidence', 1800, asset='fixture-record', scope='mission')
    rooms = tuple(replace(room, data=(*room.data, data)) if room.id == core.entry else room for room in core.rooms)
    game.core.loop.content.cores[core.id] = replace(core, rooms=rooms)
    presence = enter(game, caller, core.id)
    encounters = game.core.lattice.encounters
    stage = Stage('lift', 'hack', StageTarget('core_room', core=core.id, room=core.entry, data=data.id),
                  'lift', 'lifted', 'fixture:lift')
    game.core.loop.content.evidence['fixture-record'] = EvidenceRecord('fixture-record', 'optional',
        'You hold the signed record.', 'A local manifest', 'The load is reserved.', related_objective='network',
        related_stage='lift', question='Who changed the load?', next_action='Bring the record back.')
    owner, iid = accept(game, caller, (stage,), ('fixture-record',))
    scope = owner.mission_of(presence.player_id, data.id)
    assert scope == iid+':lift:0'
    assert owner.mission_of(presence.player_id, 'other-data') is None
    assert owner.mission_of(other.session.player_id, data.id) is None
    key = encounters.source(presence, data)
    assert scope in key and caller.session.user_id in key
    source = game.core.lattice.sources.refresh(key, data, game.clock.now_tick())
    intent(game, caller, 'lat.lift', target=data.id, generation=source.generation)
    assert presence.procedure
    game.step(presence.procedure.until-game.clock.now_tick())
    effect = game.core.commerce.outbox[0]
    assert effect['contracts_state']['journal'][presence.player_id]['fixture-record']['claim'] == 'The load is reserved.'
    game.commit_commerce(error=True)
    assert not owner.state.journal and owner.state.engine.instances[iid].state == 'active'
    source = game.core.lattice.sources.refresh(key, data, game.clock.now_tick())
    intent(game, caller, 'lat.lift', target=data.id, generation=source.generation)
    game.step(presence.procedure.until-game.clock.now_tick())
    effects = game.commit_commerce()
    assert effects[0]['contracts_state']['engine']['instances'][iid]['state'] == 'complete'
    assert owner.state.journal[presence.player_id]['fixture-record']['instance'] == iid
    assert owner.mission_of(presence.player_id, data.id) is None
    player = owner.game.players[presence.player_id]
    unit = player.progress['mission_sources'][key]['unit']
    assert player.progress['lattice_units'][unit]['mission'] == iid
    assert key in game.core.lattice.sources.sources
    # Withdrawing after the recorded objective retires the temporary
    # payload, source and identity metadata, but preserves the evidence.
    draft = owner.state.fork()
    owner.withdraw(draft, iid, player.id)
    owner.write(draft)
    game.commit_commerce(error=True)
    assert unit in player.progress['lattice_units']
    assert key in game.core.lattice.sources.sources
    draft = owner.state.fork()
    owner.withdraw(draft, iid, player.id)
    owner.write(draft)
    effects = game.commit_commerce()
    assert unit not in player.progress['lattice_units']
    assert key not in player.progress['mission_sources']
    assert key not in player.progress['lattice_receipts']
    assert key not in owner.game.identity(player.bbs_user_id)['lattice_receipts']
    assert key not in game.core.lattice.sources.sources
    assert key not in effects[0]['lattice_state']['sources']
    assert owner.state.journal[player.id]['fixture-record']['observation'] == 'You hold the signed record.'


def test_game_9_3_enter_objective_uses_real_admission_and_ordinary_exploration_adds_no_receipt(runners) -> None:
    game, caller, other, outsider = runners
    core = game.core.loop.content.cores['lat-civic-ledger']
    stage = Stage('enter', 'hack', StageTarget('core_room', core=core.id, room=core.entry),
                  'enter', 'entered', 'fixture:enter')
    owner, iid = accept(game, caller, (stage,))
    presence = enter(game, caller, core.id)
    assert owner.state.engine.instances[iid].state == 'active'
    game.commit_commerce()
    assert owner.state.engine.instances[iid].state == 'complete'
    assert presence.core == core.id
    assert not game.core.commerce.pending


def test_game_7_5_public_telemetry_reveals_actual_patrols_to_other_runners_until_expiry(runners) -> None:
    game, caller, other, outsider = runners
    owner = game.core.contracts
    players = [game.core.characters.players[c.session.player_id] for c in (caller, other, outsider)]
    for player, client in zip(players, (caller, other, outsider)):
        game.core.characters.snapshot(player, game.core.characters.sim.avatars[client.session.user_id])
    from tests.contracts.test_service_adapter import service, start
    from tests.contracts.test_service_effects import change
    fixture = game, owner, [caller, other, outsider], players
    sid, target = service(fixture)
    core = owner.content.cores['lat-civic-ledger']
    change(owner, sid, allocations=(Allocation('common', 'Publish patrols',
        (Effect('reveal', binding=StageTarget('core_room', core=core.id, room=core.entry),
                params={'what': 'patrol_route'}),)), Allocation('reserve', 'Workers')))
    instance = start(fixture, sid, (players[0].id,))
    owner.actions.perform(caller.session, instance.id, target)
    game.commit_commerce()
    one = enter(game, caller, core.id)
    two = enter(game, other, core.id)
    routes = owner.effects.patrols(players[1].id)
    assert routes and all('Runner' not in route for route in routes)
    actual = {ice.template.name for ice in owner.lat.encounters.core(two).ice.values() if ice.alive}
    assert all(route.split(':')[0] in actual for route in routes)
    body = owner.lat.view(other.session, two)
    _, body = owner.lat.encounters.view(other.session, two, body)
    assert body['published_patrol']
    game.clock.advance(12000)
    assert not owner.effects.patrols(players[0].id) and not owner.effects.patrols(players[1].id)
