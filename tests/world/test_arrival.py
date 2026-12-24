"""Game 5.6. A hurried resident at the precise spots found on the live walk."""
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.npcs.templates import make_actor
from karst41.server.protocol import Frame
from tests.character_helpers import create, place
from tests.presentation.test_plaza import press
from tests.server.test_event_engine import advance, force
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


def beside(r: Reader, template: str, position: tuple[int, int]) -> None:
    person = make_actor(r.game.core.world.content.npcs[template], "0:bystander",
                        {"posted": True, "home": position})
    r.game.core.world.enter(person, r.actor.zone, position)
    for _ in range(5):
        r.advance()


def reader(city: ContentTree, at: tuple[int, int] = (46, 3)) -> Reader:
    r = Reader(city, "terraces-blocks", at, errand=True)
    r.player.progress.update(opening={"hints": [], "done": True},
                             hints_seen=["shift-runs", "read-back"])
    beside(r, "npc-resident", (45, 4))
    return r


@pytest.mark.parametrize("at", [(46, 3), (64, 3)])
def test_facing_the_gate_still_needs_e(city: ContentTree, at: tuple[int, int]) -> None:
    r = reader(city, at)
    assert r.display.body["lesson"]["marks"] == [[45, 2, "»"]]
    if at == (46, 3):
        assert r.display.body["focus"]["label"] == "Block resident"
    r.go(".")
    for _ in range(60):
        r.advance()
        if not r.avatar.walking:
            break
    assert r.actor.zone == "terraces-blocks" and not r.avatar.travel
    assert r.display.body["focus"]["label"] == "Meridian Plaza"
    press(r, "e")
    assert r.actor.zone == "core-plaza"
    assert not r.manager.sim.arrivals


def test_the_talker_and_table_are_separately_reachable(city: ContentTree) -> None:
    r = Reader(city, "sodium-tin-halo", (30, 13))
    beside(r, "npc-halo-unmoored-runner", (29, 13))
    assert r.display.body["focus"]["id"] == "0:bystander"
    for key in ("m", "w", "6", "enter"):
        r.go(key)
    assert r.actor.position == (30, 13)
    assert r.display.body["focus"]["label"] == "Ferrymen radio"
    assert "Ferrymen radio" in press(r, "e")
    press(r, "escape")
    r.client.send(Frame("intent", {"name": "walk_near", "args": {"target": "0:bystander"}}))
    r.advance()
    assert r.display.body["focus"]["id"] == "0:bystander"
    assert "Unmoored" in press(r, "e")
    press(r, "escape")
    r.go("down")
    assert r.actor.position == (30, 14)
    assert not r.manager.sim.arrivals


def test_freight_with_a_bystander_after_the_back_road(city: ContentTree) -> None:
    r = reader(city)
    assert force(r.game, "curfew")[0][0]["ok"]
    advance(r.game, 7)
    for _ in range(6):
        r.advance()
    r.go(".")
    assert r.display.body["focus"]["verb"] == "request entry to"
    paper = press(r, "e")
    assert all(t in paper for t in ("Sign as freight", "Curfew lifts in", "min (", "UTC"))
    press(r, "f")
    assert r.actor.zone == "terraces-blocks"
    assert r.display.body["focus"]["verb"] == "show papers for"
    press(r, "e")
    assert r.actor.zone == "core-plaza" and r.player.progress["freight"] == {"introduction": {}}
    place(r.game, r.client, "vatside-clinics", (77, 2))
    for _ in range(5):
        r.advance()
    assert r.display.body["focus"]["verb"] == "check gate to"
    assert "Sign as freight" not in press(r, "e")


def test_arrival_forgotten_on_disconnect(city: ContentTree) -> None:
    r = reader(city)
    r.go(".")
    assert r.manager.sim.arrival(r.session)
    r.game.core.sessions.disconnect(r.session)
    assert not r.manager.sim.arrivals


@pytest.mark.parametrize("x,expected", [(8, 17), (41, 36), (59, 55), (71, 74), (100, 93)])
def test_nearest_printed_entrance_to_the_same_desk(city: ContentTree, x: int, expected: int) -> None:
    r = Reader(city, "terraces-blocks", (x, 28))
    for key in ("m", "w", "4"):
        r.go(key)
    assert r.display.body["plan"]["points"][3] == [expected, 24]
    assert "first block" in r.screen()
    r.go("enter")
    for _ in range(60):
        r.advance()
        if not r.avatar.walking:
            break
    assert r.display.body["focus"]["label"] == "Residence Lobby"
    assert abs(r.actor.x - expected) <= 1
    press(r, "e")
    assert r.actor.zone == "terraces-lobby"


def test_a_shared_sign_cannot_advertise_an_unrelated_door(city: ContentTree) -> None:
    look = city.looks["terraces-blocks"]
    wrong = replace(look, entrances={"Lobby": ((17, 24), (45, 2))})
    assert "distinct public doors" in str(validate(replace(city, looks={**city.looks, look.id: wrong})))


def choose(r: Reader, key: str) -> None:
    for k in ("m", "w", key, "enter"):
        r.go(k)
    for _ in range(90):
        if not r.avatar.walking:
            break
        r.advance()
    assert not r.avatar.walking


@pytest.mark.parametrize("size", [(80, 24), (120, 36), (132, 50)])
def test_5_6_seat_and_visitor_at_the_same_table(city: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(city, "sodium-tin-halo", (20, 14), size)
    # The table stop on the regular's counter, doorway, table circuit.
    beside(r, "npc-halo-clause-regular", (20, 13))
    assert r.display.body["focus"]["label"] == "Clause regular"
    choose(r, "8")
    assert r.actor.position == (20, 14)
    assert r.display.body["focus"]["label"] == "the notches"
    assert "Clause band" in " ".join(press(r, "e").replace("║", "").split())
    assert r.display.kind == "zone"
    press(r, ",")
    assert r.display.observing == "0:bystander"
    assert "Count with them" in press(r, "e")
    press(r, "c")
    press(r, "escape")
    assert r.player.progress["told"] == {"halo-clause-regular": ["rubbing"]}
    choose(r, "8")
    assert r.display.body["focus"]["label"] == "the print"
    assert "thumbprint" in press(r, "e")
    assert r.display.kind == "zone"
    # An explicit approach to the person or stepping away restores talk.
    r.client.send(Frame("intent", {"name": "walk_near", "args": {"target": "0:bystander"}}))
    r.advance()
    assert r.display.body["focus"]["label"] == "Clause regular"
    choose(r, "8")
    assert r.display.body["focus"]["label"] == "the print"
    r.go("left")
    assert r.actor.position == (19, 14)
    assert r.display.body["focus"]["label"] == "Clause regular"


def test_another_sign_at_the_edge_of_a_table_is_not_that_table(city: ContentTree) -> None:
    r = Reader(city, "sodium-tin-halo", (20, 14))
    beside(r, "npc-halo-clause-regular", (20, 13))
    choose(r, "8")
    sim = r.manager.sim
    stop = sim.arrivals[r.session.id]
    for unrelated in (replace(stop, following=True), replace(stop, title="Where you fell"),
                      replace(stop, goals=((20, 12),))):
        sim.arrivals[r.session.id] = unrelated
        assert r.game.core.resolve_interaction(r.session, Frame("key", {"k": "e"})).choice.actor_id == "0:bystander"


@pytest.mark.parametrize("zone,spot,other,position,number,label,identifier", [
    ("core-plaza", (9, 5), "npc-civilian", (9, 6), "5", "Kestrel bank", "kestrel-bank"),
    ("core-plaza", (76, 5), "npc-civilian", (76, 4), "7", "Ostrom Showroom", "plaza-general-vendor"),
    ("sodium-tin-halo", (25, 7), "npc-cast-dolf", (24, 7), "4", "Tin Halo hardware", "halo-cabinet-hardware"),
])
def test_5_6_turn_from_a_neighbour_to_a_desk_and_back(city: ContentTree, zone: str,
        spot: tuple[int, int], other: str, position: tuple[int, int], number: str, label: str, identifier: str) -> None:
    r = Reader(city, zone, spot)
    beside(r, other, position)
    assert r.display.body["focus"]["id"] == "0:bystander"
    choose(r, number)
    assert r.actor.position == spot and r.display.body["focus"]["label"] == label
    press(r, "e")
    core = r.game.core
    if number == "4":
        assert core.lattice.interlock.menus[r.session.id] == (zone, identifier, False)
    else:
        assert core.commerce.menus[r.session.id].target == identifier
    press(r, "escape")
    assert r.display.body["focus"]["label"] == label
    # Already within reach. Look offers E directly, without a walk.
    # This conversation attaches to the selected person even while
    # the ordinary street action still refers to the desk.
    r.go(",")
    assert r.display.observing == "0:bystander"
    shown = r.display.body["street"]["people"][r.display.observing]
    assert shown["beside"] and shown["talk"] and "E talk" in r.screen()
    assert r.display.body["focus"]["label"] == label
    words = press(r, "e")
    assert r.display.kind == "menu"
    assert ("Dolf" if number == "4" else "Plaza resident") in words


@pytest.mark.parametrize("counter,key,name", [((9, 5), "5", "Kestrel bank"), ((76, 5), "7", "Ostrom Showroom")])
def test_5_6_another_caller_at_the_wicket(city: ContentTree, counter: tuple[int, int], key: str, name: str) -> None:
    r = Reader(city, "core-plaza", (counter[0], 10))
    first = r.game.connect({"user_id": 2, "handle": "Window", "node_name": "P2"})
    create(r.game, first, name="Window", card="none")
    place(r.game, first, "core-plaza", counter)
    for _ in range(8):
        r.advance()
    choose(r, key)
    assert r.actor.position != counter
    assert r.manager.sim.avatars[first.session.user_id].actor.position == counter
    assert r.display.body["focus"]["label"] == name
    press(r, "e")
    assert r.game.core.commerce.menus[r.session.id].kind == ("bank" if key == "5" else "vendor")
