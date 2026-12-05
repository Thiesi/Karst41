"""#316 batch 2, item 3 (technical lead 7424706099): a lifted mission record stays `recorded`.

Once the contract that bound a mission record completed, its room row read
`needs contract`: `mission_of` no longer names a mission, so the source key
fell back to `:mission:unassigned`, the caller's receipt no longer matched
it, and `locked` was tested before `done`. A record the caller already
lifted under a mission now reads `recorded`, and done takes precedence over
locked. A record never lifted still needs its contract.
"""

from dataclasses import replace

from karst41.content.schema import DataSpec, EvidenceRecord, Stage, StageTarget
from tests.contracts.test_network import accept, inspect
from tests.lattice.test_encounters import enter
from tests.lattice.test_engine import intent, runners  # noqa: F401

LEDGER = 'lat-civic-ledger'


def staged(game, *records: DataSpec):
    content = game.core.loop.content
    core = content.cores[LEDGER]
    rooms = tuple(replace(room, data=(*room.data, *records)) if room.id == core.entry else room for room in core.rooms)
    content.cores[LEDGER] = replace(core, rooms=rooms)
    content.evidence['fixture-record'] = EvidenceRecord('fixture-record', 'optional',
        'You hold the signed record.', 'A local manifest', 'The load is reserved.', related_objective='network',
        related_stage='lift', question='Who changed the load?', next_action='Bring the record back.')
    return core


def row(game, caller, data_id: str) -> dict:
    inspect(game, caller)
    encounters = game.core.lattice.encounters
    presence = game.core.lattice.presences[caller.session.player_id]
    rows = encounters.rows(presence, encounters.menus[caller.session.id])
    return next(r for r in rows if r['cells'][0] == data_id)  # The fixture has no label: its id shows.


def test_a_record_lifted_under_a_completed_contract_reads_recorded(runners) -> None:
    game, caller, _, _ = runners
    data = DataSpec('fixture-evidence', 'evidence', 1800, asset='fixture-record', scope='mission')
    core = staged(game, data)
    presence = enter(game, caller, LEDGER)
    stage = Stage('lift', 'hack', StageTarget('core_room', core=LEDGER, room=core.entry, data=data.id),
                  'lift', 'lifted', 'fixture:lift')
    owner, iid = accept(game, caller, (stage,), ('fixture-record',))
    assert row(game, caller, data.id)['cells'][2] == 'ready'
    encounters = game.core.lattice.encounters
    source = game.core.lattice.sources.refresh(encounters.source(presence, data), data, game.clock.now_tick())
    game.core.lattice.encounters.menus.pop(caller.session.id, None)
    intent(game, caller, 'lat.lift', target=data.id, generation=source.generation)
    game.step(presence.procedure.until-game.clock.now_tick())
    game.commit_commerce()
    assert owner.state.engine.instances[iid].state == 'complete'
    assert owner.mission_of(presence.player_id, data.id) is None  # The contract no longer binds it.
    assert row(game, caller, data.id)['cells'][2] == 'recorded'


def test_a_mission_record_never_lifted_still_needs_its_contract(runners) -> None:
    game, caller, _, _ = runners
    data = DataSpec('fixture-evidence', 'evidence', 1800, asset='fixture-record', scope='mission')
    staged(game, data)
    enter(game, caller, LEDGER)
    assert row(game, caller, data.id)['cells'][2] == 'needs contract'


def lift_and_complete(game, client, data, core) -> None:
    """`client` takes a one-stage contract on `data`, lifts it, and the lift completes the contract."""
    presence = enter(game, client, LEDGER)
    stage = Stage('lift', 'hack', StageTarget('core_room', core=LEDGER, room=core.entry, data=data.id),
                  'lift', 'lifted', 'fixture:lift')
    owner, iid = accept(game, client, (stage,), ('fixture-record',))
    encounters = game.core.lattice.encounters
    source = game.core.lattice.sources.refresh(encounters.source(presence, data), data, game.clock.now_tick())
    encounters.menus.pop(client.session.id, None)
    intent(game, client, 'lat.lift', target=data.id, generation=source.generation)
    game.step(presence.procedure.until-game.clock.now_tick())
    game.commit_commerce()
    assert owner.state.engine.instances[iid].state == 'complete'


def test_another_players_lift_never_marks_the_callers_row_recorded(runners) -> None:
    """The receipt check reads only the caller's own identity (technical lead, 2a)."""
    game, caller, other, _ = runners
    data = DataSpec('fixture-evidence', 'evidence', 1800, asset='fixture-record', scope='mission')
    core = staged(game, data)
    lift_and_complete(game, other, data, core)
    assert row(game, other, data.id)['cells'][2] == 'recorded'
    enter(game, caller, LEDGER)
    assert row(game, caller, data.id)['cells'][2] == 'needs contract'


def test_a_lift_of_one_record_never_marks_another_record_recorded(runners) -> None:
    """The receipt check is scoped to this data id: a sibling record never lifted still needs its contract."""
    game, caller, _, _ = runners
    data = DataSpec('fixture-evidence', 'evidence', 1800, asset='fixture-record', scope='mission')
    sibling = DataSpec('fixture-evidence-2', 'evidence', 1800, asset='fixture-record', scope='mission')
    core = staged(game, data, sibling)
    lift_and_complete(game, caller, data, core)
    assert row(game, caller, data.id)['cells'][2] == 'recorded'
    assert row(game, caller, sibling.id)['cells'][2] == 'needs contract'
