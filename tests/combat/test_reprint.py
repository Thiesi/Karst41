"""Game 5.4. The last fall is personal history, never a remote cache query."""

from copy import deepcopy

import pytest

from karst41.content.loader import ContentTree
from karst41.server.combat import reprint
from karst41.server.contracts.panels import Panel
from karst41.server.rules import combat as rules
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
