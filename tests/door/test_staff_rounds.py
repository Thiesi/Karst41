"""Game 5.5 local experiment. A timetable can be wrong about a person."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.place_validation import validate_places
from karst41.server.clock import TICK_HZ
from karst41.server.protocol import Frame
from karst41.server.views import tram
from karst41.server.world.simulation import ROUNDS
from tests.character_helpers import act
from tests.presentation.test_tram_window import HUB, hold
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


@pytest.mark.parametrize("zone,spot,staff,count", [
    (HUB, (18, 26), ["Fare collector", "Kestrel porter"], 8),
    ("vatside-clinics", (3, 32), ["Linen hand"], 5),
])
@pytest.mark.parametrize("size", [(80, 24), (120, 36), (132, 50)])
def test_rows_refer_to_fixed_stops_even_when_staff_are_absent(city: ContentTree, zone: str,
        spot: tuple[int, int], staff: list[str], count: int, size: tuple[int, int]) -> None:
    r = Reader(city, zone, spot, size)
    r.go("m")
    assert "Staff rounds" in r.screen()
    r.go("r")
    assert len(r.display.body["rows"]) == count
    for i, sign in enumerate(tram.round_stops(city, zone)):
        r.go(str(i+1))
        r.advance()  # Cross the door's 100 ms redraw interval.
        text = r.screen()
        assert "Tram cycle   90 s" in text and "Staff can run late" in text
        assert "STAFF ROUNDS" in text and all(person in text for person in staff)
        assert text.count("DUE") == len(staff)
        assert sign[2] in text and sign[3] in text
        assert r.display.body["cursor"] == i and "@" in text
        assert not r.avatar.walking
    r.go("escape")
    assert r.display.kind == "zone" and r.actor.position == spot
    r.go("m")
    r.go("w")
    assert "R staff rounds" in r.screen()
    r.go("r")
    r.go("3")
    r.go("enter")
    assert r.avatar.walking and not r.avatar.walking.person
    assert r.avatar.walking.goals == (tram.round_stops(city, zone)[2][:2],)


def test_the_clocks_can_disagree_and_enter_does_not_change_places(city: ContentTree) -> None:
    r = Reader(city, HUB, (8, 4))
    r.go("e")
    assert "R staff rounds" in r.screen()
    r.go("r")
    r.go("3")
    sim = r.manager.sim
    assert sim.maps[r.session.id] == (2, ROUNDS)
    # No automatic selection when a shift changes. The worker on two
    # covers the held car while three starts its ordinary round.
    clock = r.game.clock
    bell = 90 * (int(clock.now_utc().timestamp()) // 90 + 1)
    hold(r.game, bell)

    def due(moment: float) -> list[str]:
        clock.advance(round((moment - clock.now_utc().timestamp()) * TICK_HZ) - 1)
        r.advance()
        assert r.display.body["cursor"] == 2
        return [row["cells"][0] for row in r.display.body["rows"] if row["cells"][-1] == "DUE"]

    assert due(bell-1) == ["Gate on Three", "Gate on Two"]
    old = r.display.revision
    assert due(bell+6) == ["Seats on Three", "Gate on Two"]
    assert due(bell+31) == ["Plaza steps", "Stamp window"]
    act(r.game, r.client, Frame("intent", {"name": "menu_select", "expected_revision": old,
                                          "args": {"row": "post-2", "key": "enter"}}))
    r.pump()
    assert not r.avatar.walking
    r.go("enter")
    assert r.avatar.walking and r.avatar.walking.goals == ((43, 6),)


@pytest.mark.parametrize("wait", [(0, 0, 0, 0, 0), (0, 1, 2, 1, 1), (0, 3, 2, 1, 1),
                                  (1, 1, 1, 0, 1), (1, 1, 1, 1, 1)])
def test_the_walk_out_of_the_kitchen_cannot_become_a_chat_line(
        city: ContentTree, wait: tuple[int, ...]) -> None:
    r = Reader(city, HUB, (67, 5), residents=True)
    for k in ('', 'e', 's', 'c'):
        if k:
            r.go(k)
        for _ in range(10):
            r.advance()
    assert "R for rounds" in r.screen()
    for key, delay in zip(('b', 'm', 'r', '4', 'enter', '>'), (*wait, 12)):
        for f in r.display.key(key, r.now()):
            r.client.send(f)
        for _ in range(delay):
            r.advance()
            assert r.display.prompt is None and not r.session.pending_prompts
    assert r.display.kind == 'zone' and r.display.body['walking']['title'] == 'Gate on Three'
    assert r.avatar.walking and r.avatar.walking.running
    assert r.avatar.walking.goals == (tram.round_stops(city, HUB)[3][:2],)


@pytest.mark.parametrize('stop', ['key', 'timeout', 'prompt', 'zone', 'point', 'terms', 'revision'])
def test_drop_the_waiting_enter_on_any_change_of_destination(city: ContentTree, stop: str) -> None:
    r = Reader(city, HUB, (67, 5))
    r.go('m')
    r.go('r')
    model = r.display
    assert len(model.key('4', r.now())) == 1
    assert model.key('enter', r.now()) == []
    assert model.directions
    body = deepcopy(model.body)
    body['cursor'] = 3
    if stop == 'key':
        assert model.key('escape', r.now())[0].data['name'] == 'menu_close'
    elif stop == 'prompt':
        model.receive(Frame('prompt', {'kind': 'line', 'id': 'new', 'max_len': 10, 'label': 'Name'}), r.now())
    elif stop == 'zone':
        body['plan']['zone'] = 'elsewhere'
    elif stop == 'point':
        body['plan']['points'][3] = [1, 2]
    elif stop == 'terms':
        body['rows'][3]['cells'][-1] += ' changed'
    elif stop == 'revision':
        model.receive(Frame('delta', {'base': -1, 'rev': 0, 'ops': []}), r.now())
    later = 3 if stop == 'timeout' else 0
    reply = model.receive(Frame('view', {'kind': 'menu', 'body': body, 'rev': model.revision+1}), r.now()+later)
    assert not reply and not model.directions and not r.avatar.walking


def test_the_directory_only_holds_walking_keys(city: ContentTree) -> None:
    r = Reader(city, HUB, (67, 5))
    r.advance(('m', 'w', 'r', '1', 'enter'))
    for _ in range(10):
        r.advance()
    assert r.avatar.walking and r.avatar.walking.goals == (tram.round_stops(city, HUB)[0][:2],)
    r.go('escape')
    r.go('m')
    r.go('w')
    assert r.display.key('2', r.now())[0].data['name'] == 'menu_select'
    r.display.key('y', r.now())
    assert not r.display.directions


def test_lost_property_round_trip_in_a_live_crowd(city: ContentTree) -> None:
    r = Reader(city, HUB, (67, 5), residents=True)
    for _ in range(10):
        r.advance()
    r.go("e")
    for _ in range(4):
        r.advance()
    r.go("s")
    for _ in range(4):
        r.advance()
    assert "Staff rounds on the map" in " ".join(r.screen().replace("║", " ").split())
    r.go("c")
    r.advance()
    assert "R for rounds" in r.screen()
    r.go("b")
    assert "recognise" not in r.display.body["street"]
    r.go("m")
    r.go("r")
    r.go("3")
    r.go("enter")
    for _ in range(120):
        r.advance()
        if not r.avatar.walking:
            break
    assert max(abs(r.actor.x-43), abs(r.actor.y-6)) == 1
    # Wait for the worker. They have to walk here from the previous post.
    clock = r.game.clock
    bell = 90 * (int(clock.now_utc().timestamp()) // 90 + 1)
    clock.advance(round((bell + 39 - clock.now_utc().timestamp()) * TICK_HZ))
    for _ in range(240):
        r.advance()
        street = r.display.body["street"]
        aid = street.get("recognise")
        if aid and street["people"][aid]["beside"]:
            break
    assert aid and "[,] Fare collector" in r.screen()
    r.go(",")
    r.advance()
    assert r.display.observing == aid and "E talk" in r.screen()
    r.go("e")
    for _ in range(4):
        r.advance()
    assert "Tell them where the glove is" in r.screen()
    assert "The glove?" not in r.screen()
    r.go("t")
    for _ in range(4):
        r.advance()
    assert "Once for each hand" in " ".join(r.screen().replace("║", " ").split())
    r.go("b")
    # At the chosen stop I can still find the worker for another word.
    # Take a step past the sign. The person is still in view but the
    # personal reminder ends with the favour.
    assert r.display.body["street"]["recognise"] == aid
    r.go("down")
    r.advance()
    assert r.manager.sim.arrival(r.session) is None
    assert aid in r.display.body["street"]["people"]
    assert "recognise" not in r.display.body["street"]


def test_a_known_name_on_a_scout_feed_is_not_enough(city: ContentTree) -> None:
    body: dict[str, Any] = {"nearby": [{"id": "a", "name": "Fare collector"}],
                            "street": {"people": {"b": {"face": "face-hub-collector"}}}}
    old = deepcopy(body)
    tram.recognise(city, HUB, body, {"stall": ["sixty-three"]}, None)
    assert body == old
    body["street"]["people"]["a"] = {}
    tram.recognise(city, HUB, body, None, None)
    assert "recognise" not in body["street"]
    tram.recognise(city, HUB, body, {"stall": ["sixty-three"]}, None)
    assert body["street"]["recognise"] == "a"
    body["street"].pop("recognise")
    tram.recognise(city, HUB, body, {"stall": ["sixty-three"], "hub-collector": ["hook"]}, None)
    assert "recognise" not in body["street"]


def test_public_duty_post_guard(city: ContentTree) -> None:
    sheet = city.looks[HUB].rounds[0]

    def refused(match: str, **fields: Any) -> None:
        altered = replace(city.looks[HUB], rounds=(replace(sheet, **fields),))
        bad = replace(city, looks={**city.looks, HUB: altered})
        errors: list[str] = []
        validate_places(bad, lambda _, __, message: errors.append(message))
        assert any(match in error for error in errors)

    refused("public, unarmed worker", worker="npc-plainclothes-warden")
    refused("public, unarmed worker", worker="npc-linen")
    refused("must match", posts=sheet.posts[:-1])
    refused("distinct names", posts=(("Ticket office", "Find the stamp."), *sheet.posts[1:]))
    refused("readable public stops", posts=(("abc", "bad\x1b"), *sheet.posts[1:]))
    refused("personal replies", between=(("stall", "hours"), ("hub-collector", "hook")))
