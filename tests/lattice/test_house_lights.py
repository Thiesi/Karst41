"""Game §6.4 and architecture §5.5.4. What you can see of the show."""

from typing import Any

from karst41.server.clock import TICK_HZ
from karst41.server.views.zone_view import Perception, build
from tests.character_helpers import place
from tests.harness import FakeClient
from tests.lattice.test_encounters import enter
from tests.lattice.test_engine import actor, runners
from tests.lattice.test_interlock import flip


def test_the_lighting_comes_back_on_in_the_pit(runners: tuple[Any, ...]) -> None:
    game, a, b, c = runners
    zid = "sodium-row"
    place(game, a, zid, (40, 16))
    place(game, b, zid, (26, 19))
    place(game, c, zid, (20, 17))
    zone = game.core.world.zones[zid]
    lattice = game.core.lattice
    presence = enter(game, a, "lat-house-lights")
    instance = lattice.encounters.core(presence)
    # Isolate the actual control and targets from ICE in the archive.
    presence.room = next(r.id for r in instance.graph.rooms.values()
                         if any(ctrl.id == "row-lighting" for ctrl in r.controls))
    for ice in instance.ice.values():
        ice.integrity = 0

    def see(client: FakeClient) -> dict[str, Any]:
        return build(actor(game, client), zone, Perception(), game.core.loop.content,
                     80, 24, "17:33", False, game.clock.now_tick())

    assert see(b)["street"]["scene"] == "scene-mike"
    flip(game, a, "row-lighting")
    assert game.core.commerce.pending and see(b)["street"]["scene"] == "scene-mike"
    game.commit_commerce()
    assert see(b)["street"]["scene"] == "scene-unlit"
    assert zone.objects["house-lights-sign-grid"].state.get("enabled") is not False
    back = see(c)
    assert all(o["id"] != "row-stage" for o in back["objects"])
    assert back["street"].get("scene") != "scene-unlit"
    game.clock.advance(30 * TICK_HZ - 1)
    lattice.interlock.compose()
    assert see(b)["street"]["scene"] == "scene-unlit"
    game.clock.advance(1)
    lattice.interlock.compose()
    assert see(b)["street"]["scene"] == "scene-mike"
