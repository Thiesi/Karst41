"""Game 5.6. A desk reachable by its own name, with the wire still on J."""
from dataclasses import replace
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.character_helpers import place
from tests.presentation.test_plaza import press
from tests.world.test_arrival import beside, choose
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


@pytest.mark.parametrize("zone,spot,position,number,label,kind", [
    ("sodium-tin-halo", (8, 14), (9, 13), "5", "Halo market board", "market"),
    ("core-precinct", (41, 19), (42, 18), "3", "Bounty desk", "bounties"),
])
@pytest.mark.parametrize("size", [(80, 24), (132, 50)])
def test_5_6_three_ways_at_the_same_socket(city: ContentTree, zone: str,
        spot: tuple[int, int], position: tuple[int, int], number: str, label: str, kind: str,
        size: tuple[int, int]) -> None:
    r = Reader(city, zone, spot, size)
    core = r.game.core
    menus = core.market.views.menus
    beside(r, "npc-civilian", position)
    # A conversation takes precedence until the visitor chooses the desk.
    assert r.display.body["focus"]["id"] == "0:bystander"
    choose(r, number)
    action, jack = core.interaction_views(r.session)
    assert action and jack and action["id"] == jack["id"]
    assert action["label"] == label and (action["verb"], jack["verb"]) == ("open", "jack in at")
    keys = r.screen().splitlines()[-2]
    assert all(f in keys for f in ("E open " + label, "J jack in at " + label, "F9 services"))
    before = r.player.chits_hand, r.player.chits_bank
    assert kind.upper() in press(r, "e")
    assert menus[r.session.id].kind == kind and r.player.id not in core.lattice.presences
    assert core.interaction_views(r.session) == (None, None)
    press(r, "escape")
    assert r.session.id not in menus
    press(r, "f9")
    assert menus[r.session.id].kind == "terminal"
    press(r, "b")
    assert r.session.id not in menus
    press(r, "j")
    assert r.player.id in core.lattice.presences
    assert r.session.id not in menus
    assert r.actor.position == spot and (r.player.chits_hand, r.player.chits_bank) == before


@pytest.mark.parametrize("blocked", ["prompt", "map", "away", "unread"])
def test_a_desk_choice_cannot_be_carried_away(city: ContentTree, blocked: str) -> None:
    r = Reader(city, "sodium-tin-halo", (8, 14))
    core = r.game.core
    e = Frame("key", {"k": "e"})
    choice = core.resolve_interaction(r.session, e)
    assert choice and choice.choice.kind == "desk"
    if blocked == "prompt":
        r.session.pending_prompts["market"] = "fixture"
    elif blocked == "map":
        r.go("m")
    elif blocked == "away":
        place(r.game, r.client, "core-precinct", (41, 19))
    else:
        core.commerce.unread = lambda _: True
    assert choice.route.handler(r.session, e, r.game.clock.now_tick(), interaction=choice.choice)
    assert not core.market.views.menus and not core.lattice.presences


@pytest.mark.parametrize("size", [(80, 24), (96, 27), (132, 50)])
@pytest.mark.parametrize("keymap,jack", [("arrows", "J"), ("vi", "Ctrl-O")])
def test_one_market_board_three_actions_even_with_the_card(
        city: ContentTree, size: tuple[int, int], keymap: str, jack: str) -> None:
    r = Reader(city, "sodium-tin-halo", (8, 14), size, errand=True)
    r.display.selected_keymap = keymap
    row = r.screen().splitlines()[-2]
    assert r.display.body.get("lesson")
    assert all(group in row for group in ("Card:", "E open Halo market board",
                                          jack + " jack in", "? help", "F9 services"))
    if size[0] <= 96:
        assert row.count("Halo market board") == 1


@pytest.mark.parametrize("keymap,jack", [("arrows", "J"), ("vi", "Ctrl-O")])
@pytest.mark.parametrize("zone,tile,passer,desk", [
    ("core-plaza", (80, 29), (79, 29), "terminal"),
    ("sodium-tin-halo", (8, 14), (8, 15), "board"),
])
def test_a_passer_by_keeps_the_route_and_all_three_keys(
        city: ContentTree, zone: str, tile: tuple[int, int], passer: tuple[int, int],
        keymap: str, jack: str, desk: str) -> None:
    r = Reader(city, zone, tile, (80, 24), errand=True)
    beside(r, "npc-civilian", passer)
    r.display.selected_keymap = keymap
    row = r.screen().splitlines()[-2]
    assert all(group in row for group in ("Card:", "E talk to", jack + " jack in at",
                                          desk, "F9 services"))
    press(r, "f9")
    assert r.game.core.market.views.menus[r.session.id].kind == "terminal"


@pytest.mark.parametrize("size", [(80, 24), (96, 27), (132, 50)])
@pytest.mark.parametrize("keymap,jack", [("arrows", "J"), ("vi", "Ctrl-O")])
def test_both_first_visit_tips_keep_the_live_clinic_keys(
        city: ContentTree, size: tuple[int, int], keymap: str, jack: str) -> None:
    r = Reader(city, "vatside-clinics", (17, 7), size, errand=True)
    r.session.keymap_id = r.display.selected_keymap = keymap
    r.player.progress.update(opening={"hints": [], "done": True}, hints_seen=[])
    # The twelfth step ends at the desk. The second tip follows after 8 s.
    opening = r.game.core.opening
    opening.walked[r.session.id] = [(r.actor.zone, (16, 7)), 11]
    for name in ("Shift", "Ctrl-P"):
        r.session.needs_full_view = True
        r.advance()
        row = r.screen().splitlines()[-2]
        assert all(t in row for t in (name, "E open Public terminal", jack + " jack in", "F9 services"))
        assert r.display.body["lesson"]["marks"] and "..." not in row
        if size[0] == 132:
            assert r.display.body["lesson"]["text"] in row
        if name == "Shift":
            for _ in range(79):
                r.advance()


@pytest.mark.parametrize("size", [(80, 24), (96, 27), (132, 50)])
def test_card_distinguishes_the_way_in_from_the_way_out(
        city: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(city, "sodium-tin-halo", (7, 10), size, errand=True, residents=True)
    row = r.screen().splitlines()[-2]
    assert all(term in row for term in ("Card: Vesper", "far end of the bar",
                                        "[.] walk", "E go to Sodium Row", "? help"))
    r.go(".")
    for _ in range(130):
        if not r.avatar.walking:
            break
        r.advance()
    row = r.screen().splitlines()[-2]
    assert "E talk to Vesper" in row and "[.] walk" not in row
    press(r, "e")
    assert r.display.body.get("kind") == "talker"


@pytest.mark.parametrize("errand", [False, True])
def test_the_notices_key_survives_the_end_of_the_row(city: ContentTree, errand: bool) -> None:
    r = Reader(city, "core-plaza", (68, 29), errand=errand)
    beside(r, "npc-civilian", (68, 30))
    row = r.screen().splitlines()[-2]
    assert "F9 notices" in row and "J jack in at" in row
    press(r, "f9")
    assert "Notices" in r.screen()
    press(r, "enter")
    assert r.game.core.market.views.menus[r.session.id].kind == "notices"


@pytest.mark.parametrize("bad,params", [
    ("vendor", {"name": "Shop", "desk": "market"}),
    ("terminal", {"desk": "market"}),
    ("terminal", {"name": "Shop", "desk": "trader"}),
    ("terminal", {"name": "Board", "desk": "market", "contract_handler": "vesper"}),
])
def test_validate_named_desk(city: ContentTree, bad: str, params: dict[str, str]) -> None:
    key = "sodium-tin-halo"
    zone = city.zones[key]
    objects = tuple(replace(o, kind=bad, params=params) if o.id == "halo-market-board" else o
                    for o in zone.meta.objects)
    wrong = replace(zone, meta=replace(zone.meta, objects=objects))
    assert "desk needs a named" in str(validate(replace(city, zones={**city.zones, key: wrong})))


@pytest.mark.parametrize("label,target", [("Unknown", "halo-market-board"), ("Market", "halo-contract-board"),
                                          ("Vesper's end", "vesper"), ("Signal cabinet", "wrong")])
def test_validate_public_sign(city: ContentTree, label: str, target: str) -> None:
    key = "sodium-tin-halo"
    look = replace(city.looks[key], self_service={label: target})
    assert "self-service needs" in str(validate(replace(city, looks={**city.looks, key: look})))
