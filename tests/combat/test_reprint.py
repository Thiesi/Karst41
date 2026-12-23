"""Game 5.4. The last fall is personal history, never a remote cache query."""

from copy import deepcopy
from dataclasses import replace

import pytest

from karst41.content.loader import ContentTree
from karst41.server.combat import reprint
from karst41.server.contracts.panels import Panel
from karst41.server.rules import combat as rules
from tests.character_helpers import place
from tests.combat.test_engine import body, duel  # noqa: F401
from tests.combat.test_firing_view import play, runner, street  # noqa: F401


@pytest.mark.parametrize("w,h,tier", [(80, 24, "16"), (120, 36, "256"), (132, 50, "truecolor")])
def test_5_4_both_timers_bill_and_return_walk(street: ContentTree, w: int, h: int, tier: str) -> None:
    c = runner(street, w, h, tier)
    game, actor = c.game, c.avatar.actor
    engine = game.core.combat
    player = engine.game.players[actor.id]
    engine.hurt(engine.world.actors["drone0"], actor, 2000)
    ground = play(c, ticks=2)
    assert "CREW PICKUP" in ground and "press E" in ground and "Clone charge" not in ground
    assert "last_decant" not in player.progress
    paper = play(c, ticks=rules.ticks(rules.DOWN_SECONDS) - 1)
    assert "CONTINUITY RECORD" in paper and "Verifier界" in paper
    assert "Clone charge 20" in paper and "Debt owed 0" in paper
    assert "M, W / Where you fell" in paper and "5 min from death" in paper
    assert c.display.body["reprint"]["scan"] == "record-" + player.archetype
    saved = deepcopy(player.progress["last_decant"])
    play(c, ticks=rules.ticks(rules.DECANT_SECONDS))
    assert actor.zone == "vatside-vat-row" and saved == player.progress["last_decant"]
    assert saved["place"] == "terraces-blocks" and saved["tile"] == [103, 11]
    assert "CITY MAP" in play(c, "m", 2)
    assert "Where you fell" in play(c, "w", 2)
    assert "Back to Block Street." in play(c, "pagedown", 2)
    play(c, "enter", 3)
    assert c.avatar.walking.title == "Where you fell" and c.avatar.walking.goals == ((87, 2),)
    for _ in range(300):
        if not c.avatar.walking:
            break
        c.tick(game.clock.now_tick() * .101)
    assert c.avatar.walking is None and actor.zone == "vatside-vat-row"
    assert 0 < rules.distance(actor.position, (87, 2)) <= 1.5
    play(c, "e", 8)
    assert actor.zone == "terraces-blocks"
    assert "CITY MAP" in play(c, "m", 2)
    assert "Where you fell" in play(c, "w", 2)
    assert "If the cache is still there" in play(c, "pagedown", 2)


def test_5_4_no_secondhand_fall_or_live_look_at_loot(duel) -> None:
    game, one, two = duel
    engine, commerce = game.core.combat, game.core.commerce
    victim = engine.game.players[two.session.player_id]
    engine.hurt(body(game, one), body(game, two), 1000)
    game.step(rules.ticks(rules.DOWN_SECONDS))
    game.commit_commerce(error=True)
    assert "last_decant" not in victim.progress and not engine.recovery_sign(one.session)
    game.step()
    game.commit_commerce()
    game.step(rules.ticks(rules.DECANT_SECONDS))
    game.commit_commerce()
    game.step()
    before = engine.recovery_sign(two.session)
    assert before and "Clinic Row" in before[3] and not engine.recovery_sign(one.session)
    panel = Panel(opened=game.clock.now_tick(), tab="journal")
    panels = game.core.contracts.panels
    assert "receipt:decant" in {row["id"] for row in panels.rows(two.session, panel)}
    assert "receipt:decant" not in {row["id"] for row in panels.rows(one.session, panel)}
    text, _ = panels.card(two.session, panel, "receipt:decant")
    assert any("Gear left at Clinic Row" in line for line in text)
    assert commerce.caches
    commerce.caches.clear()  # Even removal cannot be noticed from the other street.
    assert engine.recovery_sign(two.session) == before
    data = victim.progress["last_decant"]
    assert not reprint.way(engine.world, body(game, two), victim, data["expires"])
    assert "closed" in reprint.account(data, engine.content, data["expires"])[-1]
    assert not set(data) & {"killer", "victim", "items", "id"}


def test_5_4_no_gear_dropped_never_offers_a_trip(duel) -> None:
    game, _, two = duel
    engine = game.core.combat
    player = engine.game.players[two.session.player_id]
    data = reprint.receipt(player, engine.now(), 50, 0, 50, 0, 0)
    player.progress["last_decant"] = data
    assert not engine.recovery_sign(two.session)
    assert reprint.account(data, engine.content, engine.now())[-1] == "You drop nothing."


def test_5_4_all_the_way_back_and_an_interrupted_transfer(duel) -> None:
    game, one, two = duel
    engine, commerce = game.core.combat, game.core.commerce
    victim = engine.game.players[two.session.player_id]
    ammo = next(i for i in victim.inventory if commerce.items[i].template == "ammo_9x")
    commerce.items[ammo].stack = 3
    engine.hurt(body(game, one), body(game, two), 1000)
    game.step(rules.ticks(rules.DOWN_SECONDS))
    assert game.commit_commerce()
    cid, cache = next(iter(commerce.caches.items()))
    total = len(cache["items"])
    game.step(rules.ticks(rules.DECANT_SECONDS))
    assert game.commit_commerce()
    place(game, two, "vatside-clinics", (27, 4))
    # A stack already in the new body's pack can take the whole old one.
    other = "test-origin:item:99100"
    commerce.items[other] = replace(commerce.items[ammo], id=other, owner=victim.id, stack=2)
    victim.inventory.append(other)
    before = deepcopy(victim.progress["last_decant"])
    assert before["dropped"] == total and before["expires"] == cache["expires"]
    assert before["recovered"] == 0 and engine.recovery_sign(two.session)
    commerce.propose(two.session, "inv.pickup", {"target": cid, "item": ammo})
    assert game.commit_commerce(error=True)
    assert victim.progress["last_decant"] == before and ammo in commerce.caches[cid]["items"]
    assert commerce.items[other].stack == 2

    from tests.presentation.test_client_foundations import display
    book = display(engine.content, 132, 50)
    game.frames_for(two)  # Put the earlier refusal behind us.
    messages: list[str] = []
    for n, iid in enumerate([ammo, *(i for i in cache["items"] if i != ammo)], 1):
        commerce.propose(two.session, "inv.pickup", {"target": cid, "item": iid})
        message = commerce.outbox[0]["message"]
        assert commerce.content.items[commerce.items[iid].template].name in message
        assert ("You got it all back." in message) == (n == total)
        assert iid not in message and cid not in message
        assert victim.progress["last_decant"]["recovered"] == n - 1
        saved, = game.commit_commerce()
        if n == 1:
            assert "(x3)" in message and ammo not in commerce.items and commerce.items[other].stack == 5
        bill = victim.progress["last_decant"]
        assert bill == saved["player"]["progress"]["last_decant"] == {**before, "recovered": n}
        assert bool(engine.recovery_sign(two.session)) == (n < total)
        assert (cid in saved["caches"]) == (n < total)
        messages.append(message)
        for frame in game.frames_for(two):
            if frame.type in ("log", "toast"):
                book.receive(frame, n)
        assert book.toast and book.toast[0] == message and not book.notice_hold
        assert [line["text"] for line in book.logs] == messages
        assert all(line.get("id") for line in book.logs)
    book.key("ctrl-p", total + 1)
    book.render(total + 1)
    view = book.layout.viewport
    history = "\n".join(book.previous.screen_text().splitlines()[view.y:view.bottom])
    assert "SCROLLBACK" in history and history.count("Picked up ") == total
    assert history.count("You got it all back.") == 1
    assert reprint.account(bill, engine.content, bill["expires"] + 1, journal=True)[-1] == (
        "You got every last thing back.")


def test_5_4_a_claim_follows_only_the_person_who_fell(duel) -> None:
    game, one, two = duel
    engine, commerce = game.core.combat, game.core.commerce
    killer = engine.game.players[one.session.player_id]
    victim = engine.game.players[two.session.player_id]
    engine.hurt(body(game, one), body(game, two), 1000)
    game.step(rules.ticks(rules.DOWN_SECONDS))
    assert game.commit_commerce()
    cid, cache = next(iter(commerce.caches.items()))
    place(game, one, "vatside-clinics", (26, 3))
    # Even another bill for the very same site and time proves nothing.
    before = deepcopy(victim.progress["last_decant"])
    killer.progress["last_decant"] = deepcopy(before)
    item = next(i for i in cache["items"] if commerce.items[i].template == "con_kestrel_ration")
    commerce.propose(one.session, "inv.pickup", {"target": cid, "item": item})
    assert "back" not in commerce.outbox[0]["message"]
    assert game.commit_commerce()
    assert victim.progress["last_decant"] == killer.progress["last_decant"] == before
    assert item not in commerce.caches[cid]["items"]
    game.step(rules.ticks(rules.DECANT_SECONDS))
    assert game.commit_commerce()
    place(game, two, "vatside-clinics", (27, 4))
    for iid in commerce.caches[cid]["items"]:
        commerce.propose(two.session, "inv.pickup", {"target": cid, "item": iid})
        assert game.commit_commerce()
    assert cid not in commerce.caches and engine.recovery_sign(two.session)
    data = victim.progress["last_decant"]
    assert data["recovered"] == data["dropped"] - 1
    assert killer.progress["last_decant"] == before
    assert "closed" in reprint.account(data, engine.content, data["expires"], journal=True)[-1]


def test_5_4_an_old_or_different_bill_cannot_be_stamped(duel) -> None:
    game, _, two = duel
    engine = game.core.combat
    player = engine.game.players[two.session.player_id]
    bill = reprint.receipt(player, engine.now(), 50, 0, 50, 0, 1)
    player.progress["last_decant"] = bill
    cache = {"victim": player.id, "zone": bill["place"], "tile": bill["tile"], "expires": bill["expires"]}
    for change in ({"zone": "elsewhere"}, {"tile": [0, 0]}, {"expires": cache["expires"] - 0.1}):
        assert not reprint.collect(player, {**cache, **change}) and bill["recovered"] == 0
    del bill["recovered"]
    assert not reprint.collect(player, cache) and "recovered" not in bill
    assert "Picked up" not in " ".join(reprint.account(bill, engine.content, engine.now(), journal=True))
