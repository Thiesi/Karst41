"""Game 9.4. The open serving slot is part of the shelf, not another job."""
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.character_helpers import act, create, place
from tests.contracts.test_first_job import first_job
from tests.lattice.test_engine import intent
from tests.lattice.test_interlock import flip

BLOCKS = "terraces-blocks"
CORE, CONTROL = "lat-stairwell-c", "parcel-release"


def press(game: Any, caller: Any, key: str = "e") -> None:
    act(game, caller, Frame("key", {"k": key, "t": 0}))


def released(repo_root: Path) -> tuple[Any, ...]:
    game, caller, owner, iid = first_job(repo_root)
    door = owner.world.zones[BLOCKS].objects["stairwell-c-parcel-hatch"]
    press(game, caller)
    game.step(50)
    game.commit_commerce()
    assert door.open and owner.state.engine.instances[iid].index == 2
    return game, caller, owner, iid, door


@pytest.mark.parametrize("x", (71, 72, 73))
def test_no_accidental_jack_from_either_side_of_the_tray(repo_root: Path, x: int) -> None:
    game, caller, owner, iid, _ = released(repo_root)
    place(game, caller, BLOCKS, (x, 25))
    focus, _ = game.core.interaction_views(caller.session)
    assert focus == {"verb": "take", "id": "stairwell-c-parcel", "label": "Vesper's parcel"}
    press(game, caller)
    game.commit_commerce(error=True)
    assert owner.state.engine.instances[iid].index == 2
    assert not any(i.mission == iid for i in owner.commerce.items.values())
    press(game, caller)
    game.commit_commerce()
    assert caller.session.player_id not in game.core.lattice.presences
    assert owner.state.engine.instances[iid].index == 3
    assert sum(i.mission == iid for i in owner.commerce.items.values()) == 1
    assert not owner.control_permit(caller.session.player_id, CORE, CONTROL)


@pytest.mark.parametrize("method", ("lever", "jack"))
def test_the_latch_can_reset_during_collection_without_losing_the_job(
        repo_root: Path, method: str) -> None:
    game, caller, owner, iid, door = released(repo_root)
    pid = caller.session.player_id
    clock = game.clock
    clock.advance(1200)
    game.step(5)
    game.commit_commerce()
    game.step(3)
    assert not door.open and owner.control_permit(pid, CORE, CONTROL)
    stage = owner.state.engine.instances[iid].stages[2]
    with pytest.raises(ValueError, match="Move next"):
        owner.actions.perform(caller.session, iid, stage.targets[0])
    focus, _ = game.core.interaction_views(caller.session)
    assert focus["verb"] == "reopen"
    if method == "lever":
        press(game, caller)
        press(game, caller, "escape")
        game.step(49)
        assert not door.open and caller.session.id not in owner.actions.channels
        press(game, caller)
        assert owner.actions.channels[caller.session.id].reopening
        game.step(50)
        game.commit_commerce(error=True)
        assert not door.open
        press(game, caller)
        game.step(50)
    else:
        lat = game.core.lattice
        lat.jack_in(caller.session, "stairwell-c-loan")
        game.commit_commerce()
        intent(game, caller, "lat.enter", core=CORE)
        flip(game, caller, CONTROL)
    game.commit_commerce()
    assert door.open and not owner.control_permit(pid, CORE, CONTROL)
    assert owner.state.engine.instances[iid].index == 2
    if method == "jack":
        intent(game, caller, "lat.jack_out")
        game.step(30)
    press(game, caller)
    game.commit_commerce()
    assert owner.state.engine.instances[iid].index == 3


def test_a_strangers_release_does_not_issue_a_second_parcel(repo_root: Path) -> None:
    game, caller, owner, iid, door = released(repo_root)
    second = game.connect({"user_id": 88, "handle": "Neighbour", "node_name": "door"})
    create(game, second, name="Neighbour", card="none")
    place(game, second, BLOCKS, (73, 25))
    assert door.open
    other = second.session.player_id
    assert not owner.control_permit(other, CORE, CONTROL)
    assert owner.actions.interaction(second.session, Frame("key", {"k": "e"})) is None
    pickup = owner.state.engine.instances[iid].stages[2].targets[0]
    with pytest.raises(ValueError, match="no longer active"):
        owner.actions.perform(second.session, iid, pickup)
    place(game, caller, BLOCKS, (71, 26))
    with pytest.raises(ValueError, match="Move next"):
        owner.actions.perform(caller.session, iid, pickup)
    assert not any(i.mission == iid for i in owner.commerce.items.values())


def test_no_slot_without_a_validated_linked_control_and_adjacent_shelf(repo_root: Path) -> None:
    city = load_content(repo_root / "src/karst41/content")
    spec = city.contracts["vesper-first-thing"]
    pickup = spec.stages[2]
    updated = replace(pickup, target=replace(pickup.target, object="corner-grocer"))
    city.contracts[spec.id] = replace(spec, stages=(*spec.stages[:2], updated, *spec.stages[3:]))
    assert "a pickup slot needs the shelf" in str(validate(city))
