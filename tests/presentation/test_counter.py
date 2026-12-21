"""Game §§5.3, 5.4, 8.1. The controls and the teller, at both ends of a line."""
from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from tests.presentation.test_plaza import press
from tests.server.test_substances import give
from tests.world.test_on_foot import Reader


@pytest.fixture(scope="module")
def city() -> ContentTree:
    return load_content(Path("src/karst41/content"))


@pytest.mark.parametrize("size", [(80, 24), (94, 29), (120, 36), (132, 50)])
def test_menu_through_deploy_hold_and_recall(city: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(city, size=size)
    r.player.implants["head"] = give(r.game, r.client, "imp_ow_drone_uplink")
    iid = give(r.game, r.client, "drn_kestrel_mule")
    image = press(r, "o")
    for term in ("Kestrel Mule", "Hull 60/60", "Control range 8", "Packed", "Drone slots 0/1", "Esc/B"):
        assert term in image
    assert r.display.body["kit"]["art"] == "item-mule"
    image = press(r, "u")
    assert "Drone slots 1/1" in image and "In range" in image and "Follow" in image
    assert "Stays here" in press(r, "h")
    engine = r.game.core.progression.drones
    drone = engine.actors[iid]
    drone.health -= 7
    drone.cooldowns["combat"] = r.game.clock.now_tick() + 100
    image = press(r, "r")
    assert "53/60" in image and "Recall in" in image and iid in engine.actors
    drone.cooldowns["combat"] = 0
    for _ in range(5):
        r.advance()
    image = press(r, "r")
    assert "53/60" in image and "Packed" in image and iid in r.player.inventory


def test_link_status_never_names_an_unseen_position(city: ContentTree) -> None:
    r = Reader(city)
    r.player.implants["head"] = give(r.game, r.client, "imp_ow_drone_uplink")
    iid = give(r.game, r.client, "drn_ostrom_eye")
    press(r, "o")
    press(r, "u")
    press(r, "h")
    drone = r.game.core.progression.drones.actors[iid]
    r.game.core.world.enter(drone, "core-plaza", (24, 16))
    for _ in range(5):
        r.advance()
    assert r.display.body["kit"]["feed"] == "Out of range. Move closer to give orders."
    assert "Out of range" in r.screen()
    assert "Out of range" in press(r, "r")
    assert iid not in r.player.inventory


@pytest.mark.parametrize("size", [(80, 24), (100, 30), (132, 50)])
def test_bank_counts_money_as_it_changes_hands(city: ContentTree, size: tuple[int, int]) -> None:
    r = Reader(city, "core-plaza", (9, 5), size)
    image = press(r, "e")
    assert r.display.body["kit"]["art"] == "item-wicket"
    assert all(term in image for term in ("Hand 200", "Bank 0", "Up to 200", "Deposit", "Enter", "Esc/B"))
    assert "Deposit chits" in press(r, "enter")
    press(r, "escape")
    assert r.player.chits_hand == 200 and not r.player.chits_bank
    press(r, "enter")
    for digit in "109":
        r.go(digit)
    image = press(r, "enter")
    assert (r.player.chits_hand, r.player.chits_bank) == (91, 109)
    assert "Hand 91" in image and "Bank 109" in image
    assert "Up to 109" in press(r, "down")
    assert "Withdraw chits" in press(r, "enter")
    press(r, "escape")
    assert "Personal impound" in press(r, "down")
    assert "Fee-free collection" in press(r, "down")
