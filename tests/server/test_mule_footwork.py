"""Game §§5.2 and 5.3. Walk home with the Mule, then turn round."""
from typing import Any

import pytest

from karst41.server.protocol import Frame
from karst41.server.rules.combat import distance
from karst41.server.world.actors import Actor
from tests.character_helpers import act, place
from tests.combat.test_engine import body
from tests.server.test_drone_combat import deploy
from tests.server.test_drone_ownership import operator


def step(game: Any, caller: Any, direction: str) -> None:
    act(game, caller, Frame("intent", {"name": "move", "args": {"dir": direction}}))


def test_equal_pace_long_diagonal_and_turnaround(operator: Any) -> None:
    game, a, b, player, engine = operator
    place(game, a, "core-plaza", (24, 16))
    mule = deploy(game, a, player, engine, "drn_kestrel_mule")
    game.core.world.enter(mule, "core-plaza", (23, 16))
    game.step(3)
    runner = body(game, a)
    skill = player.skills["drones"]
    for i in range(1, 21):
        last = runner.position
        step(game, a, "down_right")
        assert runner.position == (24+i, 16+i)
        assert mule.position == last and engine.in_range(player, mule)
    before = runner.position
    step(game, a, "up_left")
    assert runner.position == last and mule.position == before
    assert mule.cooldowns["move"] == runner.cooldowns["move"]
    assert engine.records(player)[mule.behaviour["item"]]["tile"] == list(mule.position)
    assert player.skills["drones"] == skill


@pytest.mark.parametrize("barrier", ["fight", "hold", "peer", "tether", "wall", "busy", "knockdown"])
def test_yield_never_pushes_anyone_or_tugs_a_connected_relay(
        operator: Any, barrier: str, monkeypatch: pytest.MonkeyPatch) -> None:
    game, a, b, player, engine = operator
    where = "core-plaza"
    place(game, a, where, (24, 16))
    here, there = (24, 16), (25, 17)
    caller = a
    drone = deploy(game, a, player, engine, "drn_ow_relay")
    game.core.world.enter(drone, where, there)
    game.step(4)
    if barrier == "peer":
        place(game, a, where, (26, 17))
        game.core.world.enter(drone, where, there)
        place(game, b, where, here)
        caller = b
    elif barrier == "fight":
        drone.cooldowns["combat"] = game.clock.now_tick() + 40
    elif barrier == "hold":
        engine.command(player, drone.behaviour["item"], "hold")
        game.commit_commerce()
    elif barrier == "tether":
        monkeypatch.setattr(engine, "connected", lambda d: True)
    elif barrier == "wall":
        game.core.world.enter(Actor("third", "Bystander"), where, (25, 16))
    elif barrier == "busy":
        drone.cooldowns["move"] = game.clock.now_tick() + 4
    else:
        drone.cooldowns["knockdown"] = game.clock.now_tick() + 4
    step(game, caller, "down_right")
    assert body(game, caller).position == here and drone.position == there


def test_a_wall_requires_a_walk_round_the_end(operator: Any) -> None:
    game, a, _, player, engine = operator
    place(game, a, "terraces-blocks", (44, 14))
    drone = deploy(game, a, player, engine, "drn_kestrel_mule")
    game.core.world.enter(drone, "terraces-blocks", (61, 14))
    # A full block of flats separates them. No straight cut through a
    # bedroom, no relocation within this street, no double speed.
    previous = drone.position
    way = []
    for _ in range(50):
        game.step(2)
        assert distance(previous, drone.position) <= 1.5
        way.append(drone.position)
        previous = drone.position
    assert min(y for _, y in way) <= 7
    assert distance(body(game, a).position, drone.position) <= 1.5
