"""Game 5.3, 5.4 and 8. Know what you bought and what you stand to lose."""

from pathlib import Path

import pytest

from karst41.content.loader import ContentTree, load_content
from karst41.server.commerce import CommerceMenu
from karst41.server.items import CONSUMABLE_SECONDS, make_item, protection
from tests.combat.test_firing_view import play
from tests.presentation.budget import Caller


@pytest.fixture(scope="module")
def row() -> ContentTree:
    return load_content(Path("src/karst41/content"))


@pytest.mark.parametrize("width,height,tier", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
def test_5_4_bag_pocket_and_seal(row: ContentTree, width: int, height: int, tier: str) -> None:
    c = Caller(row, width, height, tier, "sodium-row", presentation=True)
    shop = c.game.core.commerce
    p = shop.game.players[c.avatar.actor.id]
    gun = shop.items[p.equipment["weapon_side"]]
    image = play(c, "i", 2)
    assert c.display.body["kit"]["art"] == "item-issue"
    assert all(v in image for v in ("50 carried", "Kestrel Issue Sidearm", "At risk",
                                    "range 6.", "q equip", "u use", "Esc/B back"))
    assert not protection(p, gun)
    image = play(c, "s", 4)
    assert protection(p, shop.items[gun.id]) == "Secured" and "Secured 2/3" in image
    assert "Insurance replaces it." in " ".join(image.split())
    play(c, "e", 2)
    assert c.display.body["kit"]["state"] == "Secured"
    assert "unequip" in c.display.previous.screen_text()


@pytest.mark.parametrize("size", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
def test_5_3_keep_the_item_in_hand_while_choosing_a_key(
        row: ContentTree, size: tuple[int, int, str]) -> None:
    c = Caller(row, *size, "sodium-row", presentation=True)
    shop = c.game.core.commerce
    p = shop.game.players[c.avatar.actor.id]
    first = p.equipment["quick1"]
    p.progress["quick_abilities"] = {"2": "hymn_steady"}
    glass = "test-origin:item:4999999999"
    shop.items[glass] = make_item(glass, row.items["drug_sable_glass"], p.id, shop.clock.now_utc().isoformat())
    p.inventory.insert(0, glass)
    image = play(c, "i", 2)
    assert "Q replaces Sablier Med Patch on 1." in image
    image = play(c, "f", 2)
    assert "EQUIP / Glass" in image and "The old item goes back in your bag." in image
    assert "Quick 1   Sablier Med Patch" in image
    assert c.display.body["kit"]["art"] == "item-glass"
    image = play(c, "down", 2)
    assert "Quick 2   Ability / Steady" in image and "You keep the ability." in image
    assert "enter replace" in image and "evasion +10" in image
    play(c, "escape", 2)
    assert p.progress["quick_abilities"] == {"2": "hymn_steady"}
    assert p.equipment["quick1"] == first and glass not in p.equipment.values()
    for key in ("i", "f", "down", "down"):
        image = play(c, key, 2)
    assert "Quick 3   Empty" in image and "enter equip" in image
    assert c.display.body["kit"]["art"] == "item-glass"
    image = play(c, "enter", 4)
    assert "Equipped Glass in Quick 3." in image
    assert p.equipment["quick3"] == glass and p.equipment["quick1"] == first
    assert p.progress["quick_abilities"] == {"2": "hymn_steady"}
    for key in ("f", "down"):
        image = play(c, key, 2)
    assert "Moves from Quick 3." in image and "enter replace" in image
    play(c, "enter", 4)
    assert p.equipment["quick2"] == glass and "quick3" not in p.equipment
    assert p.progress["quick_abilities"] == {} and first in p.inventory


def test_5_3_one_can_still_reach_the_bag(row: ContentTree) -> None:
    c = Caller(row, 80, 24, "16", "sodium-row", presentation=True)
    shop = c.game.core.commerce
    p = shop.game.players[c.avatar.actor.id]
    del p.equipment["quick1"]
    ration = next(i for i in p.inventory if shop.items[i].template == "con_kestrel_ration")
    p.inventory.remove(ration)
    p.inventory.insert(0, ration)
    assert c.game.core.combat.patch_on_one(p, c.avatar.actor)
    image = play(c, "i", 2)
    assert "Q replaces Auto / Sablier Med Patch on 1." in image
    image = play(c, "f", 2)
    assert "Quick 1   Auto / Sablier Med Patch" in image and "Takes the patch off key 1." in image
    play(c, "enter", 4)
    assert p.equipment["quick1"] == ration
    assert not c.game.core.combat.patch_on_one(p, c.avatar.actor)


def customer(row: ContentTree) -> Caller:
    c = Caller(row, 80, 24, "256", "sodium-row", presentation=True, start=(13, 6))
    # A regular gets the first word on this tile. The drinks list remains
    # within reach, with no transfer of the talker's own access rights.
    assert "See the menu at Upstairs" in play(c, "e", 4)
    image = play(c, "o", 3)
    assert all(v in image for v in ("Upstairs Amber", "Enter buys one", "1 for 30 chits"))
    assert c.client.session.id not in c.game.core.commerce.reach
    return c


def test_8_pay_once_drink_once(row: ContentTree) -> None:
    c = customer(row)
    shop = c.game.core.commerce
    actor = c.avatar.actor
    p = shop.game.players[actor.id]
    cash = p.chits_hand
    before = len(p.inventory)
    image = play(c, "enter", 4)
    assert "u drink yours" in image and "You carry 1" in image
    assert p.chits_hand == cash - 30 and len(p.inventory) == before + 1
    actor.stamina = actor.stamina_max - 40
    actor.shock = 25
    image = play(c, "u", 4)
    assert "u drink yours" not in image and "Eat or drink again" in image
    assert "stamina +15" in image and "shock -10" in image
    assert p.chits_hand == cash - 30 and len(p.inventory) == before
    assert p.progress["item_cooldowns"]["food"] > shop.clock.now_utc().timestamp()
    assert CONSUMABLE_SECONDS == 10
    # Repeating it without a glass must never buy one or consume a ration.
    screen = shop.menus[c.client.session.id]
    with pytest.raises(ValueError, match="none loose"):
        shop.select(c.client.session, screen, "u", "con_row_amber")
    with pytest.raises(ValueError, match="counter"):
        shop.select(c.client.session, screen, "u", "con_kestrel_ration")
    image = play(c, "down", 2)
    assert "u eat yours" in image
    play(c, "u", 3)
    assert p.chits_hand == cash - 30 and len(p.inventory) == before


def test_8_order_never_reaches_into_a_protected_pocket(row: ContentTree) -> None:
    c = customer(row)
    shop = c.game.core.commerce
    p = shop.game.players[c.avatar.actor.id]
    rations = [shop.items[i] for i in p.inventory if shop.items[i].template == "con_kestrel_ration"]
    assert len(rations) == 2
    rations[0].secured = True
    p.equipment["quick2"] = rations[1].id
    assert "u eat yours" not in play(c, "down", 2)
    with pytest.raises(ValueError, match="none loose"):
        shop.select(c.client.session, shop.menus[c.client.session.id], "u", "con_kestrel_ration")
    rations[0].secured = False
    rations[0].mission = "job"
    assert "u eat yours" not in play(c, ticks=2)


def test_8_trade_program_lists_its_cost_and_use(row: ContentTree) -> None:
    c = Caller(row, 80, 24, "16", "sodium-tin-halo", start=(34, 11), presentation=True)
    shop = c.game.core.commerce
    screen = CommerceMenu("vendor", "vesper", cursor=2)
    shop.menus[c.client.session.id] = screen
    image = play(c, ticks=2)
    assert all(part in image for part in ("Compass", "1 rig slot", "Liar", "150 chits"))


@pytest.mark.parametrize("zone,spot,order,item,price,energy,shock", [
    ("sodium-tin-halo", (24, 5), "Order a drink", "con_halo_sour", 12, 10, -10),
    ("terraces-blocks", (95, 30), "Order a slice", "con_block_apple", 6, 10, 0),
    ("core-tram-hub", (67, 5), "Order a bowl", "con_hub_noodles", 10, 20, 0),
])
def test_17_1_order_pay_and_eat_at_a_neighbourhood_counter(
        row: ContentTree, zone: str, spot: tuple[int, int], order: str,
        item: str, price: int, energy: int, shock: int) -> None:
    c = Caller(row, 80, 24, "16", zone, presentation=True, start=spot)
    shop = c.game.core.commerce
    p = shop.game.players[c.avatar.actor.id]
    template = row.items[item]
    assert template.base_price == price and template.consumable.cooldown_class == "food"
    assert template.consumable.effects == ({"stamina": energy, "shock": shock} if shock else {"stamina": energy})
    assert order in play(c, "e", 4)
    start, count = p.chits_hand, len(p.inventory)
    image = play(c, "o", 3)
    assert template.name in image and f"1 for {price} chits" in image
    assert template.plate and c.display.body["kit"]["plate"] == template.plate
    assert "1 / 1" not in image and "Enter buys one." in image and "Buy-back budget" in image
    assert template.handling in image and "Quality 100%" in image
    assert start == p.chits_hand
    image = play(c, "enter", 4)
    assert template.taste and template.taste not in image
    assert f"u {template.serve} yours" in image
    assert p.chits_hand == start - price and len(p.inventory) == count + 1
    assert sum(shop.items[i].template == item for i in p.inventory) == 1
    image = play(c, "u", 4)
    assert f"stamina +{energy}" in image and "Eat or drink again" in image
    assert template.taste in image and "No change to stamina" in image
    assert p.chits_hand == start - price and len(p.inventory) == count
    assert p.progress["item_cooldowns"]["food"] > shop.clock.now_utc().timestamp()
